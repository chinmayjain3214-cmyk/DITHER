import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import av
import numpy as np

from dither.audio import pcm
from dither.config import Settings
from dither.engine import Renderer
from dither.optimize import choose
from dither.temporary import Draft, collect_abandoned, save_copy
from dither.video import Encode, Reader, export_movie
from tests.test_patterns import city
from tests.test_video import film


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.enterContext(patch.dict("os.environ", {"DITHER_CACHE": temp.name}))
        self.s = Settings(gpu=False, models=False)

    def test_draft_recovery_and_storage(self):
        active = Draft(None, None)
        active.allocate()
        self.addCleanup(active.discard)
        active.path.write_bytes(b"test")
        abandoned = Draft(None, None)
        abandoned.allocate()
        abandoned.path.write_bytes(b"stale")
        abandoned.owner.close()
        collect_abandoned()
        self.assertFalse(abandoned.path.parent.exists())
        self.assertTrue(active.path.exists())
        dest = self.base / "existing.mp4"
        dest.write_bytes(b"original")
        with patch("dither.stills.shutil.disk_usage", return_value=Mock(free=2)):
            with self.assertRaisesRegex(OSError, "Insufficient space"):
                save_copy(active.path, dest, Mock(), Mock())
        with self.assertRaises(InterruptedError):
            save_copy(active.path, dest, Mock(side_effect=InterruptedError), Mock())
        self.assertEqual(dest.read_bytes(), b"original")
        self.assertFalse(list(self.base.glob(".dither-*")))

    def test_sound_seek_packets_and_vfr(self):
        src = self.base / "test.mp4"
        film(src)
        reader = Reader(src)
        self.addCleanup(reader.close)
        first = reader.read()
        first_interval = reader.interval
        samples = reader.samples(first, lambda: None)
        self.assertEqual(len(samples), 6)
        self.assertEqual(reader.time, 0)
        reader.read()
        self.assertGreater(first_interval, reader.interval)
        reader.read(catch_up=0.8)
        self.assertGreaterEqual(reader.time + reader.interval, 0.8)
        out = self.base / "output.mp4"
        export_movie(out, src, self.s, Encode(encoder="CPU"))

        def packets(path):
            with av.open(str(path)) as stream:
                return [bytes(p) for p in stream.demux(audio=0) if p.size]

        self.assertEqual(packets(src), packets(out))
        stop = threading.Event()
        for start in (0, 0.25, 1.29):
            data = b"".join(pcm(out, start, stop))
            audio = np.frombuffer(data, np.int16)[::2]
            self.assertAlmostEqual(
                np.argmax(audio > 500) / 48000,
                (1 if start > 1 else 0) + 1 / 3 - start,
                delta=0.001,
            )
        stop.set()
        self.assertFalse(list(pcm(out, 0, stop)))

    def test_dark_motion_and_small_inputs(self):
        a = city()
        dark = a.copy()
        dark[:, :, :3] //= 6
        normal = choose(a, self.s)
        shadows = choose(dark, self.s)
        self.assertGreater(shadows.gamma, normal.gamma)
        still = choose(a, self.s, samples=[a, a])
        fast = choose(a, self.s, samples=[a, 255 - a])
        self.assertLess(fast.stability, still.stability)
        for src in (a[:8, :7], a[:200, :90], a[:20, :42], a[:1, :1]):
            result = Renderer().render(src, choose(src, self.s))
            self.assertEqual(result.pixels.shape, src.shape)
