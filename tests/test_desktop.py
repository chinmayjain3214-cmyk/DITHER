"""Desktop behavior with a deterministic simulated DirectShow source only."""

import os
import tempfile
import time
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from PySide6.QtWidgets import QApplication

from dither.studio import Studio


class SimulatedCapture:
    def __init__(self):
        self.release_count = 0
        self.fail = False
        self.reads = 0

    def set(self, *args):
        return True

    def isOpened(self):
        return True

    def read(self):
        time.sleep(0.015)
        self.reads += 1
        img = np.zeros((240, 320, 3), np.uint8)
        img[:, 20:85] = [10, 60, 230]
        return not self.fail, img

    def release(self):
        self.release_count += 1


class DesktopTests(TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"}):
            cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        profile = tempfile.TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        self.home = Path(profile.name)
        self.enterContext(patch("dither.config.HOME", self.home))
        self.enterContext(
            patch(
                "dither.live_ui.devices",
                return_value=[(0, "Test camera A"), (1, "Test camera B")],
            )
        )
        self.cams = [SimulatedCapture(), SimulatedCapture()]
        self.mock = self.enterContext(
            patch("dither.camera.cv.VideoCapture", side_effect=self.cams)
        )
        self.errors = []
        self.enterContext(patch.object(Studio, "error", side_effect=self.errors.append))
        self.window = Studio()
        self.window.store.data["gpu"] = False
        self.window.store.data["models"] = False
        self.window.show()
        self.addCleanup(self.window.close)

    def wait_for(self, test):
        end = time.monotonic() + 7
        while time.monotonic() < end:
            self.app.processEvents()
            if test():
                return
            time.sleep(0.008)
        self.fail(f"Timed out. Errors {self.errors}")

    def test_simulated_switch_disconnect(self):
        w = self.window
        w.camera()
        bar = w.camera_bar
        self.assertFalse(self.mock.called)
        bar.start.click()
        self.wait_for(lambda: w.pixels is not None)
        self.assertEqual(w.source.shape, (240, 320, 4))
        self.assertTrue(w.source[80, 40, 0] > 200)
        bar.mirror.setChecked(True)
        self.wait_for(lambda: w.source[80, 279, 0] > 200)
        bar.start.click()
        self.assertEqual(self.cams[0].release_count, 1)
        self.assertIsNone(w.source)
        self.assertIsNone(w.pixels)
        bar.inputs.setCurrentIndex(1)
        bar.start.click()
        self.wait_for(lambda: w.pixels is not None)
        self.assertEqual(self.mock.call_args.args[0], 1)
        self.cams[1].fail = True
        self.wait_for(lambda: bool(self.errors))
        self.assertEqual(self.cams[1].release_count, 1)
        self.assertIsNone(bar.cap)
        self.assertIn("disconnect", self.errors[-1])
        self.assertFalse(list(self.home.glob("*.mp4")))

    def test_history_presets_privacy(self):
        w = self.window
        w.open_file(Path(__file__).parent / "chelsea.png")
        self.wait_for(lambda: w.source is not None)
        w.panel.controls["style"][2].click()
        w.panel.controls["brightness"][1].setValue(25)
        with patch(
            "dither.studio.QInputDialog.getText", return_value=("Dot print", True)
        ):
            w.save_preset()
        w.reset()
        w.preset(1)
        self.assertEqual((w.s.style, w.s.brightness), ("Braille", 25))
        w.persist()
        self.assertEqual(w.store.data["recent"], [])
        self.assertIn("recover", w.store.data)
        w.landing()
        self.assertNotIn("recover", w.store.data)
        self.assertFalse(self.errors)
