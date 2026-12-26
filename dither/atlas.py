"""Font metrics and normalized descriptors in raster space."""

from dataclasses import dataclass
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .config import ASSETS

PRECISION = " .,:;!iIl|/\\-_=+~^'’`\"()[]{}<>?xXzZcCoOuUvVtTjJsSnNrRaAeEfhkKpqbdgGyYHLFBDPQRwWmNM#@%&$*0123456789"
CLASSIC = " .:-=+*#%@"


@dataclass
class Atlas:
    chars: list
    pixels: np.ndarray
    features: np.ndarray
    cw: int
    ch: int
    missing: str


def font_at(name, size, weight):
    path = "Plex.ttf" if name.startswith("IBM") else "JetBrains.ttf"
    ft = ImageFont.truetype(
        str(ASSETS / path), size, layout_engine=ImageFont.Layout.BASIC
    )
    if path == "JetBrains.ttf":
        ft.set_variation_by_axes([weight])
    return ft


def metrics(s, w):
    probe = font_at(s.font, 100, s.weight)
    advance = probe.getlength("M") / 100
    height = sum(probe.getmetrics()) / 100
    width = advance * (1 + s.tracking / 100)
    size = s.size or max(5, round(w / s.columns / width))
    cw = max(3, round(size * width))
    ch = max(5, round(size * height * (0.88 + s.leading / 100)))
    return cw, ch, size


def describe(img):
    grey = img.astype(np.float32) / 255
    patch = cv2.resize(grey, (4, 4), interpolation=cv2.INTER_AREA)
    patch = (patch - patch.mean()) / max(float(patch.std()), 0.015)
    y, x = np.mgrid[-1.5:2, -1.5:2]
    area = grey.mean()
    stroke = cv2.distanceTransform((grey > 0.42).astype(np.uint8), cv2.DIST_L2, 3)
    texture = (
        np.abs(np.diff(grey, axis=0)).mean() + np.abs(np.diff(grey, axis=1)).mean()
    )
    density = 0.76 * area + 0.24 * np.sqrt(grey).mean()
    return [
        *patch.flatten(),
        density,
        (patch * x).mean(),
        (patch * y).mean(),
        (patch * x * y).mean(),
        texture,
        area,
        stroke.max(),
        grey.std(),
    ]


def dots(n, w, h):
    buf = Image.new("L", (w * 4, h * 4))
    draw = ImageDraw.Draw(buf)
    for i, b in enumerate((1, 8, 2, 16, 4, 32, 64, 128)):
        if n & b:
            x, y = w * (1 + 2 * (i % 2)), h * (i // 2 + 0.5)
            r = min(w * 0.84, h * 0.41)
            draw.ellipse((x - r, y - r, x + r - 1, y + r - 1), fill=255)
    return buf


@lru_cache(maxsize=12)
def build(style, font, weight, custom, typography, cw, ch, size):
    face = font_at(font, size * 4, weight)
    asc, desc = face.getmetrics()
    braille = style == "Braille"
    charset = (
        "".join(chr(0x2800 + i) for i in range(256))
        if braille
        else (
            CLASSIC
            if style == "Classic"
            else custom
            if style == "Custom"
            else PRECISION
        )
    )
    chars = list(dict.fromkeys(c for c in charset if c.isprintable()))
    if not chars or len(chars) > 1024:
        raise ValueError("Use 1 to 1024 distinct printable characters.")
    fallback = bytes(face.getmask(chr(0x10FFFF)))
    missing = ""
    items = []
    for c in chars:
        if braille:
            buf = dots(ord(c) - 0x2800, cw, ch)
        else:
            if c != " " and bytes(face.getmask(c)) == fallback:
                missing += c
                continue
            buf = Image.new("L", (cw * 4, ch * 4))
            d = ImageDraw.Draw(buf)
            d.text(
                (cw * 2, (ch * 4 + asc - desc) // 2),
                c,
                font=face,
                anchor="ms",
                fill=255,
            )
        px = cv2.resize(np.asarray(buf), (cw, ch), interpolation=cv2.INTER_AREA)
        if typography == "Terminal":
            px = np.where(px >= 95, 255, 0).astype(np.uint8)
        items.append((c, px, describe(px)))
    if not items or not any(t[2][21] > 0 for t in items):
        raise ValueError("No visible glyphs. Change font, size or character set.")
    if not braille:
        items.sort(key=lambda t: t[2][16])
    names, pixels, features = zip(*items)
    features = np.array(features, np.float32)
    density = features[:, 16]
    density[:] = (density - density.min()) / max(float(np.ptp(density)), 0.001)
    return Atlas(list(names), np.stack(pixels), features, cw, ch, missing)
