"""Per-conversion storage. A held file lock protects concurrent DITHER sessions."""

import logging
import msvcrt
import os
import tempfile
import threading
import time
from pathlib import Path

from . import config
from .stills import atomic


def cache_root():
    root = Path(os.environ.get("DITHER_CACHE", config.HOME / "Conversions"))
    if not os.environ.get("DITHER_HOME") and not os.environ.get("DITHER_CACHE"):
        # Keep large transient media on the project drive for local builds.
        if (config.ROOT / "dither" / "studio.py").is_file():
            root = config.ROOT / ".cache" / "conversions"
        elif config.ROOT.drive.lower() == "d:" and os.access(
            config.ROOT.parent, os.W_OK
        ):
            root = config.ROOT.parent / "DitherTemp"
    return root


def lock(path):
    handle = path.open("a+b")
    try:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        return handle
    except OSError:
        handle.close()
        raise


def clean(folder, handle):
    try:
        for child in folder.iterdir():
            if child.name == "render.mp4" or (
                child.name.startswith(".dither-") and child.suffix == ".mp4"
            ):
                child.unlink(missing_ok=True)
    finally:
        handle.close()
    (folder / "owner.lock").unlink(missing_ok=True)
    folder.rmdir()


def collect_abandoned():
    root = cache_root()
    if not root.is_dir():
        return
    for folder in root.glob("dither-*"):
        try:
            if (
                folder.is_junction()
                or folder.is_symlink()
                or not (folder / "owner.lock").is_file()
            ):
                continue
            handle = lock(folder / "owner.lock")
            clean(folder, handle)
        except OSError:
            # A live producer, open decoder, or a folder with unrelated files.
            continue


class Draft:
    def __init__(self, source, settings):
        self.source = source
        self.settings = settings
        self.cancel = threading.Event()
        self.path = self.owner = None
        self.started = time.monotonic()
        self.ready = False
        self.fraction = 0.0
        self.error = None

    def allocate(self):
        root = cache_root()
        root.mkdir(exist_ok=True, parents=True)
        folder = Path(tempfile.mkdtemp(prefix="dither-", dir=root))
        self.owner = lock(folder / "owner.lock")
        self.path = folder / "render.mp4"

    def check(self):
        if self.cancel.is_set():
            raise InterruptedError()

    def discard(self):
        if self.owner:
            try:
                clean(self.path.parent, self.owner)
            except OSError:
                logging.warning("Temporary video still open. Cleanup deferred.")
            self.owner = None


def save_copy(source, destination, check, report):
    # Destination-side replacement is atomic even across different volumes.
    size = source.stat().st_size
    if source.resolve() == destination.resolve():
        raise ValueError("Choose a permanent save location.")
    with atomic(destination, size) as tmp:
        with source.open("rb") as src, tmp.open("wb") as dst:
            while chunk := src.read(2**20):
                check()
                dst.write(chunk)
                report(dst.tell() / size)
        check()
        if tmp.stat().st_size != size:
            raise OSError("The file could not be copied completely.")
