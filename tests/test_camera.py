import ctypes
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import av
import numpy as np

from dither import virtual
from dither.camera import LiveOutput, contain
from dither.config import Settings
from dither.engine import Renderer

from .test_render import target


class TestCamera(unittest.TestCase):
    def test_virtual_row_order_and_mirror(self):
        # Stand in for the mapped filter buffer. Distinct pixels in every
        # position expose vertical, horizontal and channel-order errors.
        frame = np.arange(3 * 5 * 4, dtype=np.uint8).reshape(3, 5, 4)
        memory = ctypes.create_string_buffer(32 + frame.nbytes)
        address = ctypes.addressof(memory)
        virtual.dword.from_address(address).value = frame.nbytes
        for name in (
            "create_event",
            "open_mutex",
            "open_event",
            "open_map",
            "release",
            "close",
            "unmap",
            "signal",
        ):
            self.enterContext(patch.object(virtual, name, return_value=1))
        self.enterContext(patch.object(virtual, "map_view", return_value=address))
        self.enterContext(patch.object(virtual, "wait", return_value=0))
        with virtual.Sender() as sender:
            for incoming in (frame, frame[:, ::-1].copy()):
                original = incoming.copy()
                self.assertTrue(sender.send(incoming))
                raw = np.frombuffer(memory, offset=32, dtype=np.uint8).reshape(
                    frame.shape
                )
                np.testing.assert_array_equal(raw[::-1], original)
                np.testing.assert_array_equal(incoming, original)
        self.assertFalse(raw.any())

    def test_record_simulated(self):
        r = Renderer()
        s = Settings(profile="Performance", gpu=False, models=False)
        img = r.render(target(), s).pixels
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "recording.mp4"
            live = LiveOutput((640, 360), 20, img, path)
            for i in range(12):
                live.latest = r.render(target(150 + i * 2), s, True).pixels
                time.sleep(0.03)
            live.close()
            self.assertIsNone(live.error)
            with av.open(str(path)) as out:
                frames = list(out.decode(video=0))
                self.assertGreaterEqual(len(frames), 5)
                self.assertEqual(frames[0].width, 640)
        self.assertEqual(np.max(contain(img, (640, 360))[:, :65]), 0)
