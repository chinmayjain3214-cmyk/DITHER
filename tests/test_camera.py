import tempfile
from pathlib import Path
import time
import unittest
import av
import numpy as np
from dither.engine import Renderer
from dither.config import Settings
from dither.camera import LiveOutput,contain
from .test_render import target

class TestCamera(unittest.TestCase):
    def test_record_simulated(self):
        r=Renderer()
        s=Settings(profile="Performance",gpu=False,models=False)
        img=r.render(target(),s).pixels
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"recording.mp4"
            live=LiveOutput((640,360),20,img,path)
            for i in range(12):
                live.latest=r.render(target(150+i*2),s,True).pixels
                time.sleep(0.03)
            live.close()
            self.assertIsNone(live.error)
            with av.open(str(path)) as out:
                frames=list(out.decode(video=0))
                self.assertGreaterEqual(len(frames),5)
                self.assertEqual(frames[0].width,640)
        self.assertEqual(np.max(contain(img,(640,360))[:,:65]),0)
