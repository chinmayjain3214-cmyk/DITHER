"""Local still-image decode, atomic writes and vector/text serialization."""

import io
import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

from .engine import Renderer


def read_image(path):
    try:
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            if icc := im.info.get("icc_profile"):
                try:
                    alpha = im.convert("RGBA").getchannel("A")
                    im = ImageCms.profileToProfile(
                        im,
                        io.BytesIO(icc),
                        ImageCms.createProfile("sRGB"),
                        outputMode="RGB",
                    )
                    im.putalpha(alpha)
                except (ValueError, ImageCms.PyCMSError):
                    pass
            return np.array(im.convert("RGBA"))
    except UnidentifiedImageError as e:
        raise ValueError(
            "Unsupported or damaged image. Try PNG, JPEG, TIFF or WebP."
        ) from e


@contextmanager
def atomic(path, required=0):
    path = Path(path)
    if shutil.disk_usage(path.parent).free < required + 1024 * 1024:
        raise OSError(
            "Insufficient space on the destination drive. Choose a different folder."
        )
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=".dither-", suffix=path.suffix, delete=False
    ) as fp:
        tmp = Path(fp.name)
    try:
        yield tmp
        if not tmp.stat().st_size:
            raise ValueError("The encoder did not produce output.")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def hexcolor(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def svg(path, f, s, check):
    # Compact vector paths grouped by opacity and instanced per glyph.
    # Retains precise measured metrics without requiring the font on the viewer.
    h, w = f.pixels.shape[:2]
    a = f.atlas
    left, t, r, b = f.box
    with path.open("w", encoding="utf8") as fp:
        write = fp.write
        write(
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
        )
        write(
            f'<defs><clipPath id="clip"><rect x="{left}" y="{t}" width="{r - left}" height="{b - t}"/></clipPath>'
        )
        for n, g in enumerate(a.pixels):
            write(f'<g id="g{n}">')
            bands = {}
            for y, row in enumerate(g):
                for x, value in enumerate(row):
                    if value:
                        bands.setdefault(int(value), []).append(f"M{x} {y}h1v1h-1z")
            for level, commands in bands.items():
                write(
                    f'<path fill-opacity="{level / 255:.4f}" d="{"".join(commands)}"/>'
                )
            write("</g>")
        write("</defs>\n")
        if not s.transparent:
            write('<rect width="100%" height="100%" fill="black"/>')
        write('<g clip-path="url(#clip)" shape-rendering="crispEdges">\n')
        for j, row in enumerate(f.indices()):
            check()
            for i, n in enumerate(row):
                c = f.cells[j, i]
                if not c[8]:
                    continue
                write(
                    f'<g transform="translate({i * a.cw} {j * a.ch})" opacity="{c[8] / 255:.4f}">'
                )
                if not s.transparent and any(c[5:8]):
                    write(
                        f'<rect width="{a.cw}" height="{a.ch}" fill="{hexcolor(c[5:8])}"/>'
                    )
                write(f'<use xlink:href="#g{n}" fill="{hexcolor(c[2:5])}"/></g>')
        write("</g></svg>")


def save_png(path, pixels, check):
    with atomic(path, pixels.shape[0] * pixels.shape[1]) as tmp:
        check()
        Image.fromarray(pixels).save(tmp, format="PNG", compress_level=4)
        with Image.open(tmp) as img:
            img.verify()
        check()


def export_image(path, source, s, quality=94, check=lambda: None):
    ext = Path(path).suffix.lower()
    if ext in (".jpg", ".jpeg") and s.transparent:
        raise ValueError(
            "JPEG needs an opaque background. Turn transparency off or use PNG."
        )
    if ext in (".svg", ".txt") and s.mode == "Hybrid":
        raise ValueError("Choose Pure ASCII for character-only SVG or TXT.")
    w, h = s.target(source.shape[1], source.shape[0])
    with atomic(path, w * h) as tmp:
        f = Renderer().render(source, s, check=check)
        check()
        if ext == ".svg":
            svg(tmp, f, s, check)
        elif ext == ".txt":
            with tmp.open("w", encoding="utf8") as fp:
                for j, row in enumerate(f.indices()):
                    fp.write(
                        "".join(
                            f.atlas.chars[n] if f.cells[j, i, 8] >= 80 else " "
                            for i, n in enumerate(row)
                        )
                        + "\n"
                    )
        elif ext in (".png", ".webp", ".jpg", ".jpeg"):
            img = Image.fromarray(f.pixels)
            if ext in (".jpg", ".jpeg"):
                img = img.convert("RGB")
            img.save(
                tmp,
                quality=quality,
                subsampling=0,
                compress_level=round(quality * 9 / 100),
                lossless=quality == 100,
            )
            with Image.open(tmp) as test:
                test.verify()
        else:
            raise ValueError("Unsupported output extension.")
        check()
    return f
