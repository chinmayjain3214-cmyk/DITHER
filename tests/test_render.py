import tempfile
import unittest
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from dither.config import STYLES, Settings
from dither.engine import Renderer
from dither.stills import export_image, read_image
from dither.vision import optimize

HERE = Path(__file__).parent


def target(x=160):
    img = np.zeros((240, 320, 4), np.uint8)
    img[:, :, 3] = 255
    cv.circle(img, (x, 120), 78, (255, 255, 255, 255), -1)
    return img


class TestRender(unittest.TestCase):
    def setUp(self):
        self.s = Settings(gpu=False, models=False, width=800, height=600, columns=160)
        self.r = Renderer()

    def test_geometry(self):
        for fit in ("Fit", "Fill", "Original ratio"):
            s = replace(self.s, width=942, fit=fit, tracking=15, leading=5)
            f = self.r.render(target(), s)
            y, x = np.where(f.pixels[:, :, 0] > 70)
            self.assertLess(abs(np.ptp(x) / np.ptp(y) - 1), 0.035)
            self.assertEqual(f.pixels.shape[:2], s.target(320, 240)[::-1])
        img = target()
        img[:, :, :3] = 0
        img[50:190, 90:230, :3] = 255
        f = self.r.render(img, replace(self.s, font="IBM Plex Mono", leading=-15))
        y, x = np.where(f.pixels[:, :, 0] > 70)
        self.assertLess(abs(np.ptp(x) / np.ptp(y) - 1), 0.04)

    def test_styles(self):
        for style in STYLES:
            f = self.r.render(
                target(), replace(self.s, style=style, custom="ABC", transparent=True)
            )
            self.assertEqual(f.pixels[:, :, 3].min(), 0)
            self.assertGreater(f.pixels[:, :, 3].max(), 170)
            self.assertLess(f.indices().max(), len(f.atlas.chars))
            if style == "Custom":
                self.assertEqual(set(f.atlas.chars), set("ABC"))
            if style == "Braille":
                self.assertEqual(len(f.atlas.chars), 256)

    def test_colour_and_adjustment(self):
        src = read_image(HERE / "chelsea.png")
        f = self.r.render(src, self.s)
        self.assertGreater(np.std(f.pixels[:, :, :3].mean(axis=(0, 1))), 1)
        mono = self.r.render(src, replace(self.s, color="Grayscale"))
        self.assertTrue(np.array_equal(mono.pixels[:, :, 0], mono.pixels[:, :, 2]))
        self.assertNotEqual(optimize(src, self.s), optimize(target(), self.s))
        h = self.r.render(src, replace(self.s, mode="Hybrid"))
        self.assertFalse(np.array_equal(f.pixels, h.pixels))

    def test_subject(self):
        s = replace(
            self.s,
            regions=[(0.2, 0.1, 0.8, 0.9, True), (0.45, 0.45, 0.55, 0.55, False)],
            isolate=True,
        )
        f = self.r.render(target(), s)
        self.assertEqual(f.cells[len(f.cells) // 2, 80, 8], 0)
        self.assertGreater(f.cells[len(f.cells) // 2, 60, 8], 230)
        img = read_image(HERE / "astronaut.png")
        self.r.render(img, replace(self.s, models=True))
        self.assertFalse(self.r.vision.disabled)
        self.assertGreater(self.r.vision.people.max(), 0.9)
        self.assertGreater(self.r.vision.faces.max(), 0.9)

    def test_temporal(self):
        s = replace(self.s, regions=[(0.27, 0.24, 0.72, 0.74, True)])
        first = self.r.render(target(), s, True)
        other = self.r.render(target(), s, True)
        self.assertFalse(other.cut)
        self.assertTrue(np.array_equal(first.indices(), other.indices()))
        moved = self.r.render(target(180), s, True)
        self.assertFalse(moved.cut)
        white = target()
        white[:] = 255
        self.assertTrue(self.r.render(white, s, True).cut)

    def test_motion_no_trail(self):
        r = Renderer()
        s = replace(self.s, width=0, height=0, regions=[(0.2, 0.22, 0.6, 0.78, True)])
        positions = []
        for i in range(12):
            f = r.render(target(115 + i * 8), s, True)
            y, x = np.where(f.cells[:, :, 10] > 128)
            positions.append(x.mean() * f.atlas.cw)
        self.assertAlmostEqual(positions[-1] - positions[0], 88, delta=8)
        self.assertEqual(f.pixels[:, :115, :3].max(), 0)

    def test_gpu_parity(self):
        src = read_image(HERE / "astronaut.png")
        cpu = self.r.render(src, self.s)
        gpu = self.r.render(src, replace(self.s, gpu=True))
        if gpu.backend == "CPU":
            self.skipTest("GPU unavailable")
        self.assertLess(np.mean(cpu.pixels != gpu.pixels), 0.002)

    def test_exact_proxy_grid(self):
        src = read_image(HERE / "chelsea.png")
        s = replace(self.s, width=2160, height=3840, fit="Fill", x=20)
        proxy = self.r.render(src, s, preview=960)
        full = self.r.render(src, s)
        self.assertTrue(np.array_equal(proxy.cells, full.cells))
        self.assertEqual(proxy.pixels.shape, (960, 540, 4))
        with self.assertRaises(MemoryError):
            self.r.render(src, replace(s, width=100000, height=100000))

    def test_files(self):
        with tempfile.TemporaryDirectory() as folder:
            for ext in ("png", "jpg", "webp", "svg", "txt"):
                path = Path(folder) / ("test." + ext)
                result = export_image(path, target(), self.s)
                if ext == "txt":
                    lines = path.read_text("utf8").splitlines()
                    self.assertEqual(len(lines), result.cells.shape[0])
                    self.assertTrue(all(len(x) == result.cells.shape[1] for x in lines))
                elif ext == "svg":
                    self.assertFalse(
                        any(x.tag.endswith("image") for x in ET.parse(path).iter())
                    )
                else:
                    with Image.open(path) as im:
                        im.load()
                        self.assertEqual(im.size, (800, 600))
                        if ext == "png":
                            self.assertTrue(
                                np.array_equal(np.asarray(im), result.pixels)
                            )
            before = path.read_bytes()
            with self.assertRaises(InterruptedError):
                export_image(
                    path,
                    target(),
                    self.s,
                    check=lambda: (_ for _ in ()).throw(InterruptedError()),
                )
            self.assertEqual(before, path.read_bytes())


if __name__ == "__main__":
    unittest.main()
