"""Desktop behavior with a deterministic simulated DirectShow source only."""

import os
import tempfile
import threading
import time
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import av
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from dither.config import Store
from dither.stills import read_image
from dither.studio import Studio
from dither.video import Encode, export_movie
from tests.test_video import film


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
        self.enterContext(
            patch.dict(os.environ, {"DITHER_CACHE": str(self.home / "drafts")})
        )
        self.window = Studio()
        self.window.sound.enabled = False
        self.assertTrue(self.window.simple)
        self.window.change_mode(False)
        self.window.store.data["gpu"] = False
        self.window.store.data["models"] = False
        self.window.show()
        self.addCleanup(self.window.close)

    def wait_for(self, test):
        end = time.monotonic() + 18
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

    def save(self, name):
        target = self.home / name
        with patch(
            "dither.experience.QFileDialog.getSaveFileName",
            return_value=(str(target), ""),
        ):
            self.window.export()
        self.wait_for(lambda: not self.window.jobs.exporting)
        self.assertTrue(target.exists(), self.errors)
        return target

    def test_simple_keyboard_automatic_and_manual(self):
        w = self.window
        self.assertEqual(Store().data["experience"], "Advanced")
        b = w.home.selector.group.button(1)
        b.setFocus()
        QTest.keyClick(b, Qt.Key_Left)
        self.assertTrue(w.simple)
        self.assertEqual(Store().data["experience"], "Simple")
        w.open_file(Path(__file__).parent / "astronaut.png")
        w.change_mode(False)
        w.change_mode(True)
        self.wait_for(lambda: w.source is not None)
        src, art, auto = w.source, w.pixels.copy(), w.s
        self.assertTrue(w.panel.isHidden() and w.lightbar.save.isEnabled())
        self.assertEqual((auto.mode, auto.style), ("Pure ASCII", "Precision"))
        self.assertEqual(src.shape, art.shape)
        w.change_mode(False)
        self.assertEqual(auto, w.s)
        w.panel.controls["brightness"][1].setValue(23)
        self.wait_for(lambda: not w.busy and not w.debounce.isActive())
        self.assertFalse(np.array_equal(w.pixels, art))
        for _ in range(6):
            w.change_mode(True)
            w.undo()
            w.change_mode(False)
            self.assertEqual(w.s.brightness, 23)
        w.change_mode(True)
        self.assertFalse(w.lightbar.save.isEnabled())
        self.wait_for(lambda: not w.busy)
        self.assertIs(src, w.source)
        self.assertEqual(w.s, auto)
        np.testing.assert_array_equal(read_image(self.save("result.png")), art)
        w.change_mode(False)
        w.undo()
        self.assertEqual(auto, w.s)
        w.redo()
        self.assertEqual(w.s.brightness, 23)
        self.assertFalse(self.errors)

    def test_inflight_single_movie_and_copy(self):
        w = self.window
        path = self.home / "input.mp4"
        film(path)
        gate = threading.Event()

        def gated(dest, src, s, opts, report, check):
            while not gate.wait(0.01):
                check()
            return export_movie(dest, src, s, Encode(encoder="CPU"), report, check)

        with patch("dither.jobs.export_movie", side_effect=gated) as run:
            w.change_mode(True)
            w.open_file(path)
            self.wait_for(lambda: run.called)
            job = w.jobs.draft
            for _ in range(5):
                w.change_mode(False)
                self.assertFalse(w.export_btn.isEnabled())
                w.change_mode(True)
            self.assertIs(job, w.jobs.draft)
            gate.set()
            self.wait_for(lambda: w.reviewing and not w.busy)
            self.assertTrue(w.finished_movie())
            self.assertEqual(job.fraction, 1.0)
            self.assertTrue(w.lightbar.save.isEnabled())
            w.draw("seek", seek=1.0)
            self.wait_for(lambda: not w.busy)
            self.assertAlmostEqual(w.t, 1.0, places=3)
            target = self.save("copy.mp4")
            self.assertEqual(job.path.read_bytes(), target.read_bytes())
            self.assertEqual(run.call_count, 1)
            w.change_mode(False)
            self.wait_for(lambda: not w.busy)
            self.assertAlmostEqual(w.t, 1.0, places=3)
            w.landing()
            self.wait_for(lambda: not job.path.parent.exists())
            self.assertTrue(target.is_file())
        self.assertFalse(self.errors)

    def test_conversion_cancel_retry_and_early_exit(self):
        w = self.window
        path = self.home / "input.mp4"
        film(path)

        def interrupted(dest, src, s, opts, report, check):
            report(0.3)
            while True:
                time.sleep(0.01)
                check()

        w.change_mode(True)
        w.open_file(path)
        w.cancel_movie.click()
        self.assertIs(w.stack.currentWidget(), w.home)
        w.change_mode(False)
        w.camera()
        self.assertTrue(w.panel.isEnabled())
        w.landing()
        w.change_mode(True)
        with patch("dither.jobs.export_movie", side_effect=interrupted):
            w.open_file(path)
            self.wait_for(lambda: w.convert_bar.value() == 300)
            job = w.jobs.draft
            w.cancel_movie.click()
            self.wait_for(lambda: w.retry_movie.isVisible())
            self.assertFalse(job.path.parent.exists())
        w.retry_movie.click()
        self.wait_for(lambda: w.finished_movie() or self.errors)
        self.assertFalse(self.errors)
        self.assertIsNot(job, w.jobs.draft)
        folder = w.jobs.draft.path.parent
        w.landing()
        self.wait_for(lambda: not folder.exists())

    def test_simple_camera_and_disconnected(self):
        w = self.window
        w.change_mode(True)
        with patch("dither.live_ui.devices", return_value=[]):
            w.camera()
            self.assertIn("No camera", w.canvas.hint)
            self.assertFalse(self.mock.called)
        w.flip_cam.click()
        self.wait_for(lambda: w.source is not None)
        self.assertTrue(w.camera_bar.isHidden())
        self.assertFalse(w.camera_bar.rec or w.camera_bar.virtual)
        saved = read_image(self.save("snapshot.png"))
        self.assertEqual(saved.shape, (240, 320, 4))
        w.flip_cam.click()
        self.wait_for(lambda: w.source is not None)
        self.assertEqual(self.cams[0].release_count, 1)
        w.change_mode(False)
        self.assertTrue(w.camera_bar.isVisible())
        w.change_mode(True)
        w.landing()
        self.assertEqual(self.cams[1].release_count, 1)
        self.assertFalse(self.errors)

    def test_broken_media_recovers(self):
        w = self.window
        w.change_mode(True)
        for suffix in ("mp4", "abc"):
            path = self.home / ("broken." + suffix)
            path.write_bytes(b"broken")
            w.open_file(path)
            self.wait_for(lambda: w.stack.currentWidget() == w.home)
            self.assertFalse(w.jobs.draft)
        self.assertEqual(len(self.errors), 2)
        self.assertFalse(self.mock.called)

    def test_live_recording_and_missing_virtual_device(self):
        w = self.window
        w.change_mode(True)
        w.camera()
        self.wait_for(lambda: w.pixels is not None)
        bar = w.camera_bar
        dest = self.home / "record.mp4"
        with patch(
            "dither.live_ui.QFileDialog.getSaveFileName", return_value=(str(dest), "")
        ):
            w.rec_btn.click()
        self.wait_for(lambda: "Recording" in w.live_badge.text() and bar.rec.ready)
        self.assertFalse(w.flip_cam.isEnabled())
        active = bar.rec
        w.change_mode(False)
        self.assertIs(bar.rec, active)
        w.change_mode(True)
        w.rec_btn.click()
        self.assertIsNone(bar.rec)
        self.assertFalse(active.thread.is_alive())
        with av.open(str(dest)) as stream:
            self.assertFalse(stream.streams.audio)
            self.assertIsNotNone(next(stream.decode(video=0), None))
        self.assertFalse(self.errors)
        with patch("dither.camera.devices", return_value=[]):
            w.vcam_btn.click()
            self.wait_for(lambda: bool(self.errors))
            self.assertIn("not registered", self.errors[-1])
            self.assertIsNone(bar.virtual)
        w.landing()
        self.assertIsNone(bar.cap)

    def test_custom_input_and_history(self):
        w = self.window
        w.open_file(Path(__file__).parent / "chelsea.png")
        self.wait_for(lambda: w.source is not None)
        w.panel.controls["style"][3].click()
        field = w.panel.controls["custom"][0]
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, "010 OASIS")
        QTest.keyClick(field, Qt.Key_Return)
        self.wait_for(lambda: not w.debounce.isActive() and not w.busy)
        self.assertEqual(w.s.custom, "010 OASIS")
        w.change_mode(True)
        self.wait_for(lambda: not w.busy)
        self.assertEqual(w.s.style, "Precision")
        w.change_mode(False)
        self.wait_for(lambda: not w.busy)
        self.assertEqual((w.s.style, field.text()), ("Custom", "010 OASIS"))
        self.assertFalse(self.errors)

    def test_export_pause_abort_and_source_guard(self):
        w = self.window
        path = self.home / "test.mp4"
        film(path)
        w.open_file(path)
        self.wait_for(lambda: w.source is not None)
        dst = self.home / "current.mp4"
        dst.write_bytes(b"keep")
        gate = threading.Event()
        began = threading.Event()

        def export(dest, src, s, opts, report, check):
            began.set()
            gate.wait(2)
            check()
            return export_movie(dest, src, s, Encode(encoder="CPU"), report, check)

        with (
            patch("dither.jobs.export_movie", side_effect=export),
            patch("dither.studio.ExportDialog.exec", return_value=1),
            patch(
                "dither.studio.QFileDialog.getSaveFileName", return_value=(str(dst), "")
            ),
        ):
            w.export()
            self.wait_for(began.is_set)
            w.pause_export()
            gate.set()
            w.open_file(Path(__file__).parent / "chelsea.png")
            self.assertEqual(w.path, path)
            self.assertTrue(w.jobs.paused.is_set())
            self.assertIn("cancel", self.errors[-1])
            w.jobs.abort.set()
            self.wait_for(lambda: not w.jobs.exporting)
            self.assertEqual(dst.read_bytes(), b"keep")
