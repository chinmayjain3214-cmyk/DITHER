import ctypes
from dataclasses import dataclass
from math import ceil

import cv2 as cv
import numpy as np
from PIL import ImageColor

from . import backend
from .atlas import build, metrics
from .config import PROFILES
from .vision import Vision


def check_memory(w, h, rows, cols, cw, ch, s, preview):
    # Reject physically impossible allocations before Windows starts paging.
    info = (ctypes.c_ulonglong * 8)()
    info[0] = ctypes.sizeof(info)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
        capacity = min(info[4], info[2] + info[1] // 5)
        chars = (
            256
            if s.style == "Braille"
            else min(1024, len(s.custom))
            if s.style == "Custom"
            else 100
        )
        scale = min(1, preview / max(w, h)) if preview else 1
        need = (
            w * h * scale * scale * (18 if s.mode == "Hybrid" else 8)
            + rows * cols * 480
            + cw * ch * (chars * 2 + 48)
        )
        if need > capacity:
            raise MemoryError(
                "Not enough free memory for this canvas and grid. Reduce its dimensions, reduce columns or close other applications."
            )


@dataclass
class Frame:
    pixels: np.ndarray
    cells: np.ndarray
    atlas: object
    box: tuple
    backend: str
    cut: bool

    def indices(self):
        return self.cells[:, :, 0].astype(np.int32) + 256 * self.cells[:, :, 1].astype(
            np.int32
        )


def placement(shape, w, h, s):
    sh, sw = shape[:2]
    padding = round(min(w, h) * s.padding / 100)
    usable_w, usable_h = w - 2 * padding, h - 2 * padding
    scale = (max if s.fit == "Fill" else min)(usable_w / sw, usable_h / sh)
    x = padding + (usable_w - sw * scale) * s.x / 100
    y = padding + (usable_h - sh * scale) * s.y / 100
    box = (
        max(round(x), padding),
        max(round(y), padding),
        min(round(x + sw * scale), w - padding),
        min(round(y + sh * scale), h - padding),
    )
    return x, y, scale, box


def sample(source, wh, s, grid=None):
    w, h = wh
    x, y, scale, box = placement(source.shape, w, h, s)
    sh, sw = source.shape[:2]
    width, height, dx, dy = (w, h, 1, 1) if grid is None else grid
    if (width, height) == (sw, sh) and scale == 1 and dx == dy == 1:
        return source, box
    rx, ry = scale * dx, scale * dy
    # Prefilter minification before affine positioning. Pixel centres share the
    # same transform in preview, export, comparison and manual mask views.
    if rx < 0.9 or ry < 0.9:
        size = (max(1, min(sw, round(sw * rx))), max(1, min(sh, round(sh * ry))))
        source = cv.resize(source, size, interpolation=cv.INTER_AREA)
        rx *= sw / size[0]
        ry *= sh / size[1]
    matrix = np.float32(
        [[rx, 0, x * dx + (rx - 1) / 2], [0, ry, y * dy + (ry - 1) / 2]]
    )
    view = cv.warpAffine(
        source,
        matrix,
        (width, height),
        flags=cv.INTER_LINEAR if grid else cv.INTER_CUBIC,
        borderMode=cv.BORDER_REPLICATE,
    )
    left, t, r, b = [round(v * m) for v, m in zip(box, (dx, dy, dx, dy))]
    view[:t] = 0
    view[b:] = 0
    view[:, :left] = 0
    view[:, r:] = 0
    return view, box


def process(rgba, mask, s):
    rgb = cv.cvtColor(rgba, cv.COLOR_RGBA2RGB)
    if s.denoise > 0 and s.profile != "Performance":
        rgb = cv.bilateralFilter(rgb, 5, 3 + s.denoise * 0.52, 2)
    ramp = np.arange(256, dtype=np.float32) / 255
    ramp = (
        (ramp ** (100 / s.gamma) - 0.5) * (s.contrast / 100) + 0.5 + s.brightness / 255
    )
    lut = np.uint8(np.clip(ramp * 255 + 0.5, 0, 255))
    rgb = cv.LUT(rgb, 255 - lut if s.invert else lut)
    lum = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
    if s.saturation != 100:
        rgb = cv.addWeighted(
            rgb,
            s.saturation / 100,
            cv.cvtColor(lum, cv.COLOR_GRAY2RGB),
            1 - s.saturation / 100,
            0,
        )
    influence = cv.resize(
        mask, (lum.shape[1], lum.shape[0]), interpolation=cv.INTER_LINEAR
    )
    if s.simplify:
        amount = np.uint8((255 - influence) * (s.simplify / 100))
        # Convex blend with wider neighbourhood in the background.
        blurred = cv.GaussianBlur(rgb, (11, 11), 3.2)
        m = cv.cvtColor(amount, cv.COLOR_GRAY2RGB)
        rgb = cv.add(
            cv.multiply(rgb, 255 - m, scale=1 / 255),
            cv.multiply(blurred, m, scale=1 / 255),
        )
        lum = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
    if s.detail and s.profile != "Performance":
        eq = cv.createCLAHE(clipLimit=1.6, tileGridSize=(8, 8)).apply(lum)
        diff = cv.subtract(eq, lum, dtype=cv.CV_16S).clip(-42, 42)
        strength = (0.15 + s.emphasis / 260 * influence.astype(np.float32) / 255) * (
            s.detail / 100
        )
        lum = cv.add(lum, diff * strength, dtype=cv.CV_8U)
    if s.sharpness:
        amount = s.sharpness / 95
        lum = cv.addWeighted(
            lum, 1 + amount, cv.GaussianBlur(lum, (5, 5), 1.2), -amount, 0
        )
    if s.color != "Original" and s.background in ("Source", "Adaptive"):
        # Keep source-derived fills consistent with the selected ink.
        rgb = cv.cvtColor(lum, cv.COLOR_GRAY2RGB)
        if s.color == "Custom":
            rgb = np.uint8(
                rgb.astype(np.float32)
                * np.float32(ImageColor.getrgb(s.foreground)[:3])
                / 255
            )
    out = cv.cvtColor(rgb, cv.COLOR_RGB2RGBA)
    out[:, :, 3] = rgba[:, :, 3]
    return out, lum


class Renderer:
    def __init__(self):
        self.vision = Vision()
        self.history = None
        self.signature = None

    def track_only(self, source, s):
        """Reconstruct manual motion on a seek without matching or painting glyphs."""
        w, h = s.target(*source.shape[:2][::-1])
        cw, ch, _ = metrics(s, w)
        cols, rows = ceil(w / cw), ceil(h / ch)
        check_memory(w, h, rows, cols, cw, ch, s, 1800)
        rgba, _ = sample(source, (w, h), s, (4 * cols, 4 * rows, 4 / cw, 4 / ch))
        key = (repr(s), rows, cols)
        self.vision.analyze(rgba, rows, cols, s, self.signature == key, w / h)
        self.signature = key
        self.history = None

    def render(self, source, s, temporal=False, check=lambda: None, preview=0):
        if source.dtype != np.uint8 or source.ndim != 3 or source.shape[-1] != 4:
            raise ValueError("Expected an RGBA frame.")
        if not (
            0 <= s.padding <= 40
            and 0 <= s.x <= 100
            and 0 <= s.y <= 100
            and s.columns > 0
            and s.gamma > 0
        ):
            raise ValueError(
                "Invalid rendering parameters. Reset the current adjustments."
            )
        h0, w0 = source.shape[:2]
        w, h = s.target(w0, h0)
        if min(w, h) < 1:
            raise ValueError("Enter positive canvas dimensions.")
        cw, ch, size = metrics(s, w)
        cols, rows = ceil(w / cw), ceil(h / ch)
        if max(w, h, cols * 4, rows * 4) > 2147483647 or rows * cols > 2147483647 // 16:
            raise ValueError(
                "This character grid exceeds the native buffer address range."
            )
        check_memory(w, h, rows, cols, cw, ch, s, preview)
        atlas = build(s.style, s.font, s.weight, s.custom, s.typography, cw, ch, size)
        check()
        rgba, box = sample(source, (w, h), s, (4 * cols, 4 * rows, 4 / cw, 4 / ch))
        key = (repr(s), rows, cols)
        temporal = temporal and key == self.signature
        mask, cut, maps = self.vision.analyze(rgba, rows, cols, s, temporal, w / h)
        check()
        rgba, lum = process(rgba, mask, s)
        prev = self.history
        if cut or prev is None:
            prev = np.zeros((rows, cols, 12), np.uint8)
        elif maps is not None:
            mh, mw = maps[0].shape
            xx = (cv.resize(maps[0], (cols, rows)) + 0.5) * cols / mw - 0.5
            yy = (cv.resize(maps[1], (cols, rows)) + 0.5) * rows / mh - 0.5
            prev = cv.remap(prev, xx, yy, cv.INTER_NEAREST)
        params = np.array(
            [
                cols,
                len(atlas.chars),
                PROFILES.index(s.profile),
                s.emphasis / 100,
                s.simplify / 100,
                s.detail / 100,
                s.edge / 100,
                ("Original", "Grayscale", "Monochrome", "Custom").index(s.color),
                s.stability / 100 if not cut else 0,
                s.style == "Braille",
                ("Black", "Adaptive", "Source", "Custom").index(s.background),
                s.intensity / 100,
                *ImageColor.getrgb(s.foreground)[:3],
                *ImageColor.getrgb(s.backdrop)[:3],
                s.isolate,
            ],
            np.float32,
        )
        cells, device = backend.match(
            rgba, lum, mask, atlas.features, prev, params, s.gpu
        )
        self.history = cells
        self.signature = key
        check()
        # Proxy rasterization uses the exact export grid and selected glyphs.
        # Downsample the atlas before painting instead of building an 8K bitmap.
        if preview and max(w, h) > preview:
            factor = preview / max(w, h)
            pw, ph = max(1, round(w * factor)), max(1, round(h * factor))
            tw, th = max(1, round(cw * factor)), max(1, round(ch * factor))
            glyphs = np.stack(
                [
                    cv.resize(g, (tw, th), interpolation=cv.INTER_AREA)
                    for g in atlas.pixels
                ]
            )
            pbox = tuple(
                round(v * m) for v, m in zip(box, (tw / cw, th / ch, tw / cw, th / ch))
            )
            raw = backend.paint(
                cells,
                glyphs,
                max(1, round(w * tw / cw)),
                max(1, round(h * th / ch)),
                pbox,
                s.transparent,
            )
            pixels = cv.resize(raw, (pw, ph), interpolation=cv.INTER_LINEAR)
            w, h = pw, ph
        else:
            pixels = backend.paint(cells, atlas.pixels, w, h, box, s.transparent)
        if s.mode == "Hybrid" and s.hybrid:
            layer, _ = sample(source, (w, h), s)
            # Hybrid respects the selected colour space and inversion.
            if s.invert or s.color != "Original" or s.saturation != 100:
                layer = layer.copy()
                rgb = layer[:, :, :3]
                if s.invert:
                    rgb[:] = 255 - rgb
                gray = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
                if s.color == "Custom":
                    rgb[:] = np.uint8(
                        gray[:, :, None].astype(np.float32)
                        * np.array(ImageColor.getrgb(s.foreground)[:3])
                        / 255
                    )
                elif s.color != "Original":
                    rgb[:] = gray[:, :, None]
                else:
                    rgb[:] = cv.addWeighted(
                        rgb,
                        s.saturation / 100,
                        cv.cvtColor(gray, cv.COLOR_GRAY2RGB),
                        1 - s.saturation / 100,
                        0,
                    )
            if s.isolate:
                layer = layer.copy()
                layer[:, :, 3] = cv.multiply(
                    layer[:, :, 3], cv.resize(mask, (w, h)), scale=1 / 255
                )
            blend = s.hybrid / 100
            if not s.transparent:
                layer = layer.copy()
                for c in range(3):
                    layer[:, :, c] = cv.multiply(
                        layer[:, :, c], layer[:, :, 3], scale=1 / 255
                    )
                layer[:, :, 3] = 255
            pixels = cv.addWeighted(pixels, 1 - blend, layer, blend, 0)
        return Frame(pixels, cells, atlas, box, device, cut)
