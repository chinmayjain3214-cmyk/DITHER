"""One serialized preview owner. Superseded image work exits between stages."""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import cv2 as cv
import numpy as np
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

from .engine import Renderer, sample
from .stills import export_image, read_image
from .ui import qimage
from .video import Reader, export_movie
from .vision import optimize


class Jobs(QObject):
    preview = Signal(object)
    written = Signal(object)
    progress = Signal(float)

    def __init__(self):
        super().__init__()
        self.preview_pool = ThreadPoolExecutor(1, "preview")
        self.export_pool = ThreadPoolExecutor(1, "export")
        self.generation = 0
        self.reader = None
        self.renderer = Renderer()
        self.last = None
        self.abort = threading.Event()
        self.paused = threading.Event()
        self.exporting = False

    def reset(self):
        self.generation += 1
        self.preview_pool.submit(self.close_reader)

    def close_reader(self):
        if self.reader:
            self.reader.close()
        self.reader = None
        self.renderer = Renderer()

    def submit(self, mode, source, s, action="redraw", seek=None, limit=1800):
        self.generation += 1
        key = self.generation
        if self.last:
            self.last.cancel()
        self.last = self.preview_pool.submit(
            self.render, key, mode, source, s, action, seek, limit
        )

    def render(self, key, mode, src, s, action, seek, limit):
        def check():
            if key != self.generation:
                raise InterruptedError()

        try:
            check()
            t = time.perf_counter()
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
                src = self.reader.read(seek)
                if src is None:
                    self.preview.emit(dict(key=key, end=True))
                    return
            check()
            if action in ("load", "auto"):
                s = optimize(src, s, mode == "Camera")
            h, w = src.shape[:2]
            wh = s.target(w, h)
            factor = min(1, limit / max(wh))
            result = self.renderer.render(
                src,
                s.at_time(self.reader.time) if self.reader else s,
                action in ("step", "live"),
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
            if video:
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
