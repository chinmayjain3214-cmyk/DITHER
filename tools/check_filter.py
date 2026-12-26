"""Deliver two deterministic ASCII frames through the actual DirectShow DLL."""

import subprocess
import time
from pathlib import Path

import numpy as np

from dither.camera import NAME, devices
from dither.config import Settings
from dither.engine import Renderer
from dither.virtual import Sender

if any(name == NAME or "Unity Video Capture" in name for _, name in devices()):
    raise RuntimeError(
        "Close any external virtual camera consumer and test on a clean machine."
    )
r = Renderer()


def picture(color):
    img = np.empty((1080, 1920, 4), np.uint8)
    img[:] = color
    return r.render(
        img, Settings(models=False, gpu=False, background="Source", intensity=95)
    ).pixels


frames = [picture([255, 0, 0, 255]), picture([0, 0, 255, 255])]
with Sender() as sender:
    p = subprocess.Popen(
        [
            ".cache/check_filter.exe",
            str(Path(".cache/UnityCaptureFilter64.dll").resolve()),
        ]
    )
    start = time.monotonic()
    sent = 0
    while p.poll() is None and time.monotonic() - start < 10:
        sent += sender.send(frames[int((time.monotonic() - start) * 3) % 2])
        time.sleep(0.035)
    print("Frames published", sent)
    raise SystemExit(p.wait(timeout=8))
