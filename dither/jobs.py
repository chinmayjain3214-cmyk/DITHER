"""One serialized preview owner. Superseded image work exits between stages."""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import cv2 as cv
import numpy as np
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

from .backend import warm_gpu
from .engine import Renderer, sample
from .stills import export_image, read_image, save_png
from .temporary import Draft, collect_abandoned, save_copy
from .ui import qimage
from .video import Encode, Reader, export_movie
from .vision import optimize


class Jobs(QObject):
    preview = Signal(object)
    written = Signal(object)
    progress = Signal(float)
    converting = Signal(object, float)
    converted = Signal(object)

    def __init__(self):
        super().__init__()
        self.preview_pool = ThreadPoolExecutor(1, "preview")
        self.export_pool = ThreadPoolExecutor(1, "export")
        self.generation = 0
        self.draft = self.review = None
        self.export_pool.submit(collect_abandoned)
        self.reader = None
        self.renderer = Renderer()
        self.last = None
        self.abort = threading.Event()
        self.paused = threading.Event()
        self.exporting = False

    def reset(self):
        self.generation += 1
        closed = self.preview_pool.submit(self.close_reader)
        if self.draft:
            old, self.draft = self.draft, None
            old.cancel.set()

            # This executes after the encoder AND after the decoder is closed.
            def cleanup():
                closed.result()
                old.discard()

            self.export_pool.submit(cleanup)

    def close_reader(self):
        if self.review:
            self.review.close()
            self.review = None
        if self.reader:
            self.reader.close()
        self.reader = None
        self.renderer = Renderer()

    def submit(self, mode, source, s, action="redraw", seek=None, limit=1800):
        if s.gpu:
            warm_gpu()
        self.generation += 1
        key = self.generation
        if self.last:
            self.last.cancel()
        self.last = self.preview_pool.submit(
            self.render, key, mode, source, s, action, seek, limit
        )

    def retrace(self, s, check):
        reader = self.reader
        target = reader.time
        begin = next(
            (t for t, regions in reversed(s.corrections) if t <= target + 0.0001), None
        )
        if begin is None or not s.at_time(target).regions or target - begin < 0.0001:
            return False
        if (target - begin) * reader.fps > 96:
            return False
        self.renderer.signature = None
        frame = reader.read(begin, check=check)
        for _ in range(96):
            if frame is None or reader.time >= target - 0.0001:
                return frame is not None
            check()
            self.renderer.track_only(frame, s.at_time(reader.time))
            frame = reader.read(check=check)
        reader.read(target, check=check)
        return False

    def render(self, key, mode, src, s, action, seek, limit):
        def check():
            if key != self.generation:
                raise InterruptedError()

        try:
            check()
            t = time.perf_counter()
            if action == "review":
                draft = src
                if not self.review:
                    self.review = Reader(draft.path)
                frame = self.review.read(seek, check=check)
                check()
                if frame is None:
                    self.preview.emit(dict(key=key, end=True))
                    return
                self.preview.emit(
                    dict(
                        key=key,
                        action=action,
                        image=qimage(frame),
                        movie=(
                            self.review.time,
                            self.review.duration,
                            float(self.review.fps),
                            self.review.interval,
                        ),
                    )
                )
                return
            if action == "load":
                self.close_reader()
                if mode == "Image":
                    src = read_image(src)
                else:
                    self.reader = Reader(src, s.gpu)
                    src = self.reader.read()
                    if src is None:
                        raise ValueError("No video frames found.")
            elif action in ("seek", "step"):
                src = (
                    self.reader.read(catch_up=seek, check=check)
                    if action == "step"
                    else self.reader.read(seek, check=check)
                )
                if src is None:
                    self.preview.emit(dict(key=key, end=True))
                    return
            check()
            if action in ("load", "auto"):
                samples = self.reader.samples(src, check) if mode == "Video" else None
                s = optimize(src, s, mode == "Camera", samples, check)
            h, w = src.shape[:2]
            wh = s.target(w, h)
            factor = min(1, limit / max(wh))
            replayed = (
                mode == "Video"
                and action in ("seek", "redraw", "auto")
                and bool(s.corrections)
                and self.retrace(s, check)
            )
            result = self.renderer.render(
                src,
                s.at_time(self.reader.time) if self.reader else s,
                replayed or action in ("step", "live"),
                check,
                limit,
            )
            check()
            original, _ = sample(src, result.pixels.shape[:2][::-1], s)
            pixels = result.pixels
            if s.transparent:
                # Neutral checkerboard only in preview.
                y, x = np.ogrid[: pixels.shape[0], : pixels.shape[1]]
                bg = np.uint8(26 + 14 * ((x // 10 + y // 10) % 2))
                pixels = pixels.copy()
                for c in range(3):
                    pixels[:, :, c] = cv.add(
                        cv.multiply(pixels[:, :, c], pixels[:, :, 3], scale=1 / 255),
                        cv.multiply(bg, 255 - pixels[:, :, 3], scale=1 / 255),
                    )
                pixels[:, :, 3] = 255
            mask = np.ascontiguousarray(result.cells[:, :, 10])
            mask_img = QImage(
                mask.data,
                mask.shape[1],
                mask.shape[0],
                mask.strides[0],
                QImage.Format_Grayscale8,
            ).copy()
            self.preview.emit(
                dict(
                    key=key,
                    src=src,
                    settings=s,
                    action=action,
                    wh=wh,
                    device=result.backend,
                    original=qimage(original),
                    image=qimage(pixels),
                    mask=mask_img,
                    grid=mask.shape[::-1],
                    movie=(
                        self.reader.time,
                        self.reader.duration,
                        float(self.reader.fps),
                        self.reader.interval,
                    )
                    if self.reader
                    else None,
                    pixels=pixels,
                    ms=(time.perf_counter() - t) * 1000,
                    proxy=factor < 1,
                    missing=result.atlas.missing,
                )
            )
        except InterruptedError:
            pass
        except Exception as e:
            logging.error("Preview failed (%s)", type(e).__name__)
            self.preview.emit(
                dict(key=key, error=str(e) or type(e).__name__, action=action)
            )

    def convert(self, source, s):
        if self.draft and self.draft.error is None and not self.draft.cancel.is_set():
            return self.draft
        draft = self.draft = Draft(source, s)
        self.export_pool.submit(self.produce, draft)
        return draft

    def produce(self, draft):
        last = -1.0

        def report(value):
            nonlocal last
            draft.check()
            if value < last or value - last >= 0.002 or value >= 1:
                last = draft.fraction = max(0.0, value)
                self.converting.emit(draft, value)

        try:
            draft.check()
            draft.allocate()
            export_movie(
                draft.path,
                draft.source,
                draft.settings,
                Encode(quality=94),
                report,
                draft.check,
            )
            draft.check()
            draft.ready = True
        except InterruptedError:
            draft.cancel.set()
        except Exception as ex:
            draft.error = str(ex) or type(ex).__name__
            logging.error("Movie preparation failed (%s)", type(ex).__name__)
        finally:
            if not draft.ready:
                draft.discard()
            self.converted.emit(draft)

    def save(self, path, src, s, opts, video):
        self.abort.clear()
        self.paused.clear()
        self.exporting = True
        self.export_pool.submit(self.write, path, src, s, opts, video)

    def write(self, path, src, s, opts, video):
        def check():
            while self.paused.is_set() and not self.abort.wait(0.05):
                pass
            if self.abort.is_set():
                raise InterruptedError()

        try:
            if video == "copy":
                save_copy(src, path, check, self.progress.emit)
                codec = "MP4"
            elif video == "png":
                save_png(path, src, check)
                codec = "PNG"
            elif video:
                codec = export_movie(path, src, s, opts, self.progress.emit, check)
            else:
                export_image(path, src, s, opts.quality, check)
                codec = path.suffix[1:].upper()
            self.written.emit(("ok", path, codec))
        except InterruptedError:
            self.written.emit(("cancel", None, None))
        except Exception as e:
            logging.error("Export failed (%s)", type(e).__name__)
            self.written.emit(("error", None, str(e) or type(e).__name__))

    def shutdown(self):
        self.abort.set()
        self.reset()
        self.preview_pool.shutdown()
        self.export_pool.shutdown()
