import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import av
import cv2 as cv
import numpy as np

from dither.config import Settings
from dither.video import Encode, Reader, export_movie


def film(path, seconds=2, vfr=True):
    with av.open(str(path), "w") as out:
        v = out.add_stream("libx264", rate=24)
        v.cctx.width, v.cctx.height = 384, 216
        v.cctx.pix_fmt = "yuv420p"
        v.cctx.options = {"crf": "13", "bf": "0"}
        v.codec_context.time_base = Fraction(1, 48)
        audio = out.add_stream("aac", rate=48000)
        audio.cctx.layout = "stereo"
        for i in range(24 * seconds):
            # Original moving geometric scene with pan, cut and stationary texture.
            img = np.zeros((216, 384, 3), np.uint8)
            img[:] = [15, 24, 41] if i < 24 else [106, 53, 52]
            for k in range(12):
                cv.line(img, (0, 18 * k), (383, 18 * k), (37, 53, 68), 1)
            cv.circle(
                img, (70 + int(240 * i / (24 * seconds)), 98), 51, (255, 158, 60), -1
            )
            cv.rectangle(img, (165, 54), (237, 126), (35, 175, 185), 4)
            cv.putText(
                img,
                "DITHER",
                (30, 188),
                cv.FONT_HERSHEY_DUPLEX,
                1.4,
                (230, 231, 228),
                2,
                cv.LINE_AA,
            )
            f = av.VideoFrame.from_ndarray(img, format="rgb24")
            f.pts = i * 2 + (i % 2 if vfr else 0)
            f.time_base = Fraction(1, 48)
            for p in v.encode(f):
                out.mux(p)
            a = np.zeros((2, 2000), np.float32)
            if i % 24 == 8:
                a[:, :120] = 0.08
            sound = av.AudioFrame.from_ndarray(a, format="fltp", layout="stereo")
            sound.sample_rate = 48000
            sound.time_base = Fraction(1, 48000)
            sound.pts = i * 2000
            for p in audio.encode(sound):
                out.mux(p)
        for stream in (v, audio):
            for p in stream.encode(None):
                out.mux(p)


class TestVideo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.temp.name)
        cls.source = cls.folder / "input.mp4"
        film(cls.source)
        cls.settings = Settings(models=False, profile="Performance", gpu=False)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_movie(self):
        for ext in ("mp4", "webm", "gif"):
            path = self.folder / ("out." + ext)
            export_movie(path, self.source, self.settings, Encode(encoder="CPU"))
            with av.open(str(path)) as container:
                self.assertEqual(bool(container.streams.audio), ext != "gif")
                times = [f.time for f in container.decode(video=0)]
                self.assertEqual(len(times), 48)
                self.assertLess(abs(times[-1] - 95 / 48), 0.025)
                self.assertGreater(np.ptp(np.diff(times)), 0.02)
                self.assertLess(abs(container.duration / 1e6 - 2), 0.08)
            if ext != "gif":
                with av.open(str(path)) as container:
                    impulses = [
                        f.time
                        for f in container.decode(audio=0)
                        if np.max(f.to_ndarray()) > 0.025
                    ]
                    self.assertAlmostEqual(impulses[0], 8 / 24, delta=0.04)
                    self.assertAlmostEqual(impulses[-1], 1 + 8 / 24, delta=0.04)

    def test_seek_rate(self):
        r = Reader(self.source)
        self.assertEqual(r.read(1.15).shape, (216, 384, 4))
        self.assertGreaterEqual(r.time, 1.14)
        r.read(0)
        r.read()
        r.read()
        r.previous()
        self.assertAlmostEqual(r.time, 3 / 48, places=4)
        r.read()
        self.assertAlmostEqual(r.time, 4 / 48, places=4)
        r.close()
        path = self.folder / "fps.mp4"
        export_movie(
            path, self.source, self.settings, Encode(encoder="CPU", fps=12, audio=False)
        )
        with av.open(str(path)) as f:
            self.assertEqual(len(f.streams.audio), 0)
            self.assertEqual(len(list(f.decode(video=0))), 24)

    def test_manual_correction_time(self):
        first = [[0.0, 0.1, 0.4, 0.6, True]]
        later = [[0.2, 0.2, 0.6, 0.7, True]]
        s = Settings(corrections=[[0.25, first], [0.75, later]])
        self.assertEqual(s.at_time(0.1).regions, [])
        self.assertEqual(s.at_time(0.25).regions, first)
        self.assertEqual(s.at_time(0.749).regions, first)
        self.assertEqual(s.at_time(0.8).regions, later)

    def test_cancel(self):
        path = self.folder / "old.mp4"
        path.write_bytes(b"preserve")

        def cancel(p):
            if p > 0.2:
                raise InterruptedError()

        with self.assertRaises(InterruptedError):
            export_movie(
                path, self.source, self.settings, Encode(encoder="CPU"), cancel
            )
        self.assertEqual(path.read_bytes(), b"preserve")
        self.assertEqual(list(self.folder.glob(".dither-*")), [])
