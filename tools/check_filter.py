"""Verify orientation and channel order through an isolated DirectShow instance."""

import subprocess
import time
import winreg
from pathlib import Path

import numpy as np

from dither.config import Settings
from dither.engine import Renderer
from dither.virtual import Sender, close, open_mutex


class TestSender(Sender):
    # Slot 74. Never use the registered camera's unsuffixed channel here.
    _suffix = "z"


def picture(w, h, swap):
    img = np.empty((h, w, 4), np.uint8)
    red, blue = (255, 0, 0, 255), (0, 0, 255, 255)
    img[: h // 2, : w // 2] = blue if swap else red
    img[h // 2 :, : w // 2] = red if swap else blue
    img[: h // 2, w // 2 :] = (0, 255, 0, 255)
    img[h // 2 :, w // 2 :] = (255, 255, 0, 255)
    return (
        Renderer()
        .render(
            img, Settings(models=False, gpu=False, background="Source", intensity=95)
        )
        .pixels
    )


def run(w, h):
    frames = [picture(w, h, swap) for swap in (False, True)]
    busy = open_mutex(0x100000, False, "UnityCapture_Mutxz")
    if busy:
        close(busy)
        raise RuntimeError("Test channel is already in use.")
    with TestSender() as sender:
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
        print(f"Input {w} x {h}, frames published {sent}", flush=True)
        return p.wait(timeout=8)


if __name__ == "__main__":
    key = r"CLSID\{5C2CD55C-92AD-4999-8666-912BD3E7005B}"
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, key):
            raise RuntimeError("The dedicated test slot is registered on this system.")
    except FileNotFoundError:
        pass
    for size in [(1280, 720), (640, 480), (1920, 1080)]:
        result = run(*size)
        if result:
            raise SystemExit(result)
