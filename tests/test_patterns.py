import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import numpy as np
from PIL import Image

from dither.config import Settings
from dither.engine import Renderer
from dither.stills import export_image, read_image


def city():
    x = np.linspace(0, 255, 768, dtype=np.uint8)
    a = np.zeros((432, 768, 4), np.uint8)
    a[:, :, 3] = 255
    a[:, :, 0] = x
    a[:, :, 1] = x[::-1]
    a[:, :, 2] = 130
    for i in range(16):
        y = 310 - int(80 * np.cos(i * 2))
        cv.rectangle(a, (i * 48, y), (i * 48 + 43, 431), (26, 27, 46, 255), -1)
        for j in range(y + 4, 430, 9):
            cv.line(a, (i * 48 + 2, j), (i * 48 + 41, j), (255, 200, 120, 255), 1)
    cv.circle(a, (486, 160), 12, (235, 235, 235, 255), -1)
    return a


class TestPatterns(unittest.TestCase):
    def setUp(self):
        self.s = Settings(gpu=False, models=False, profile="Ultra", columns=160)
        self.r = Renderer()

    def test_gradient_and_background(self):
        src = city()
        img = self.r.render(src, self.s)
        rgb = img.cells[3, :, 2:5].astype(float)
        # Foreground gain intentionally varies with local ink coverage.
        # Check hue over all cells and channel response over complete cells.
        ratio = rgb[:, 0] / (rgb[:, 0] + rgb[:, 1] + 1)
        self.assertGreater(np.corrcoef(np.arange(len(rgb)), ratio)[0, 1], 0.999)
        rgb = rgb[img.cells[3, :, 8] == 255]
        xx = np.arange(len(rgb))
        self.assertGreater(np.corrcoef(xx, rgb[:, 0])[0, 1], 0.97)
        self.assertLess(np.corrcoef(xx, rgb[:, 1])[0, 1], -0.97)
        self.assertTrue((img.cells[:, :, 5:8] == 0).all())
        variant = replace(
            self.s,
            background="Source",
            simplify=100,
            regions=[[0.57, 0.22, 0.71, 0.46, True]],
        )
        f = self.r.render(src, variant)
        self.assertGreater(f.cells[:, :, 5:8].mean(), 15)
        self.assertLess(f.cells[-4:, :, 11].mean(), img.cells[-4:, :, 11].mean())

    def test_low_high_and_fallback(self):
        light = np.linspace(0, 255, 20).astype(np.uint8)
        levels = []
        for level in light:
            src = np.full((128, 128, 4), level, np.uint8)
            src[:, :, 3] = 255
            levels.append(self.r.render(src, self.s).pixels[:, :, 0].mean())
        self.assertGreater(np.corrcoef(light, levels)[0, 1], 0.95)
        with patch("dither.backend._failed", True):
            f = self.r.render(city(), replace(self.s, gpu=True))
            self.assertEqual(f.backend, "CPU")

    def test_corrupt_and_orientation(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "turned.jpg"
            p.write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                read_image(p)
            exif = Image.Exif()
            exif[274] = 6
            Image.new("RGB", (42, 91)).save(p, exif=exif)
            self.assertEqual(read_image(p).shape, (42, 91, 4))
            with self.assertRaises(ValueError):
                export_image(p, city(), replace(self.s, transparent=True))
            self.assertEqual(read_image(p).shape, (42, 91, 4))
