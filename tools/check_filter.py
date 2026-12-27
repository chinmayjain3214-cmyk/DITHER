"""Verify orientation and channel order through an isolated DirectShow instance."""

import subprocess
import time
import winreg
from pathlib import Path
from unittest.mock import patch

import numpy as np

from dither.camera import NAME, LiveOutput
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


def receiver():
    busy = open_mutex(0x100000, False, "UnityCapture_Mutxz")
    if busy:
        close(busy)
        raise RuntimeError("Test channel is already in use.")
    return subprocess.Popen(
        [
            ".cache/check_filter.exe",
            str(Path(".cache/UnityCaptureFilter64.dll").resolve()),
        ]
    )


def run(w, h):
    frames = [picture(w, h, swap) for swap in (False, True)]
    with TestSender() as sender:
        p = receiver()
        start = time.monotonic()
        sent = 0
        while p.poll() is None and time.monotonic() - start < 10:
            sent += sender.send(frames[int((time.monotonic() - start) * 3) % 2])
            time.sleep(0.035)
        print(f"Input {w} x {h}, frames published {sent}", flush=True)
        return p.wait(timeout=8)


def wait_until(condition, seconds=3):
    end = time.monotonic() + seconds
    while not condition():
        if time.monotonic() >= end:
            raise RuntimeError("Timed out during virtual camera connection check")
        time.sleep(0.01)


def receiver_first():
    """Open the client before virtual output, then disconnect and reconnect."""
    frames = [picture(1280, 720, swap) for swap in (False, True)]
    p = receiver()

    def listening():
        handle = open_mutex(0x100000, False, "UnityCapture_Mutxz")
        if handle:
            close(handle)
        return bool(handle)

    wait_until(listening)
    # Allow the filter to enter its no-input state before DITHER starts.
    time.sleep(0.5)
    with (
        patch("dither.virtual.Sender", TestSender),
        patch("dither.camera.devices", return_value=[(0, NAME)]),
    ):
        live = LiveOutput((1280, 720), 30, frames[0])
        try:
            for attempt in range(2):
                if attempt:
                    wait_until(lambda: not live.ready)
                    p = receiver()
                wait_until(lambda: live.ready or live.error)
                if live.error:
                    raise RuntimeError(live.error)
                time.sleep(0.3)
                live.latest = frames[1]
                if p.wait(timeout=8):
                    raise RuntimeError("Receiver did not see both patterns")
                live.latest = frames[0]
                print(
                    "Receiver reconnected"
                    if attempt
                    else "Receiver-first startup passed",
                    flush=True,
                )
        finally:
            live.close()
        if live.error or live.ready or live.thread.is_alive():
            raise RuntimeError(live.error or "Virtual sender did not shut down")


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

    receiver_first()
