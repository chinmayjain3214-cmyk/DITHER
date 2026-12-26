"""Explicit capture and two independent, bounded live outputs."""

import queue
import threading
import time

import av
import cv2 as cv
import numpy as np
from cv2_enumerate_cameras import enumerate_cameras

from .stills import atomic
from .video import Encode, Writer, verify_video

NAME = "DITHER Camera"


def devices():
    return [(c.index, c.name) for c in enumerate_cameras(cv.CAP_DSHOW)]


class Capture:
    def __init__(self, index, wh, fps):
        self.stop = threading.Event()
        self.frames = queue.Queue(maxsize=1)
        self.error = None
        self.thread = threading.Thread(
            target=self.read, args=(index, wh, fps), daemon=True
        )
        self.thread.start()

    def read(self, index, wh, fps):
        cap = None
        try:
            cap = cv.VideoCapture(index, cv.CAP_DSHOW)
            if not cap.isOpened():
                raise OSError(
                    "Camera unavailable. Check Windows camera permissions and close other capture apps."
                )
            cap.set(cv.CAP_PROP_FRAME_WIDTH, wh[0])
            cap.set(cv.CAP_PROP_FRAME_HEIGHT, wh[1])
            cap.set(cv.CAP_PROP_FPS, fps)
            while not self.stop.is_set():
                ok, bgr = cap.read()
                if not ok:
                    raise OSError(
                        "Camera disconnected. Reconnect and start capture again."
                    )
                frame = cv.cvtColor(bgr, cv.COLOR_BGR2RGBA)
                try:
                    self.frames.get_nowait()
                except queue.Empty:
                    pass
                self.frames.put_nowait(frame)
        except Exception as e:
            self.error = str(e)
        finally:
            if cap is not None:
                cap.release()

    def latest(self):
        try:
            return self.frames.get_nowait()
        except queue.Empty:
            return None

    def close(self):
        self.stop.set()
        self.thread.join(1.2)


def contain(frame, wh):
    h, w = frame.shape[:2]
    if (w, h) == wh:
        return frame
    scale = min(wh[0] / w, wh[1] / h)
    a, b = max(1, round(w * scale)), max(1, round(h * scale))
    dx, dy = (wh[0] - a) // 2, (wh[1] - b) // 2
    dst = np.zeros((wh[1], wh[0], 4), np.uint8)
    dst[dy : dy + b, dx : dx + a] = cv.resize(
        frame, (a, b), interpolation=cv.INTER_AREA
    )
    return dst


class LiveOutput:
    """Run a clock independent of capture. Hold the latest completed frame."""

    def __init__(self, wh, fps, first, path=None):
        self.wh, self.fps, self.path = wh, fps, path
        self.latest = first
        self.error = None
        self.ready = False
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        try:
            if self.path:
                with atomic(self.path) as tmp:
                    with av.open(str(tmp), "w") as out:
                        writer = Writer(
                            out, self.wh, self.fps, ".mp4", Encode(encoder="CPU")
                        )
                        self.loop(
                            lambda a, i: writer.push(a, i / self.fps, 1 / self.fps)
                        )
                        writer.finish()
                    verify_video(tmp)
            else:
                from .virtual import Sender

                if NAME not in [n for _, n in devices()]:
                    raise OSError(
                        "DITHER Camera is not registered. Run the optional x64 camera installer, then restart the receiving app."
                    )
                with Sender() as camera:
                    self.loop(lambda a, i: camera.send(a))
        except Exception as e:
            self.error = str(e)
        finally:
            self.latest = None
            self.ready = False

    def loop(self, send):
        start = time.monotonic()
        i = 0
        while i == 0 or not self.stop.is_set():
            sent = send(contain(self.latest, self.wh), i)
            self.ready = sent is not False
            i = max(i + 1, round((time.monotonic() - start) * self.fps))
            self.stop.wait(max(0, start + i / self.fps - time.monotonic()))

    def close(self):
        self.stop.set()
        self.thread.join()
