"""Install the pinned Windows wheels into the private runtime."""

import hashlib
import json
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent


def fetch(spec, dest):
    if not spec["url"].startswith("https://files.pythonhosted.org/packages/"):
        raise ValueError("Unexpected package host")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(spec["url"], timeout=60) as response:
                with dest.open("wb") as output:
                    total = int(response.headers.get("Content-Length", 0))
                    threshold = 25
                    while chunk := response.read(256 * 1024):
                        output.write(chunk)
                        if (
                            total >= 10_000_000
                            and output.tell() * 100 >= total * threshold
                        ):
                            print(f"  {threshold}% downloaded", flush=True)
                            threshold += 25
            with dest.open("rb") as data:
                if hashlib.file_digest(data, "sha256").hexdigest() != spec["sha256"]:
                    raise ValueError("Package checksum mismatch")
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def install():
    runtime = ROOT / "runtime"
    packages = runtime / "packages"
    manifest = json.loads((ROOT / "windows-wheels.json").read_text("utf8"))
    if shutil.disk_usage(runtime).free < 800 * 1024**2:
        raise OSError("Free at least 800 MiB on the installation drive.")
    packages.mkdir()
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        archive = Path(tmp) / "package.zip"
        for idx, (name, spec) in enumerate(manifest.items(), 1):
            print(f"[{idx}/{len(manifest)}] Downloading {name}", flush=True)
            fetch(spec, archive)
            with ZipFile(archive) as wheel:
                # These locked Windows wheels use only purelib/platlib paths.
                for info in wheel.infolist():
                    item = Path(info.filename)
                    if (
                        not item.parts
                        or item.parts[0].endswith(".data")
                        or item.is_absolute()
                        or ".." in item.parts
                    ):
                        raise ValueError("Unsupported wheel layout")
                wheel.extractall(packages)
    (runtime / "python313._pth").write_text(
        "python313.zip\n.\npackages\n..\n", encoding="ascii"
    )


if __name__ == "__main__":
    try:
        install()
    except Exception as exc:
        print(f"Installation failed. {exc}", file=sys.stderr)
        sys.exit(1)
