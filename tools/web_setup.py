"""Build an installer with a fixed payload and a file-by-file uninstall manifest."""

import hashlib
import json
import os
import subprocess
import urllib.request
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
PYTHON_URL = "https://www.python.org/ftp/python/3.13.13/python-3.13.13-embed-amd64.zip"
PYTHON_SHA = "8766a8775746235e23cf5aee5027ab1060bb981d93110577adcf3508aa0cbd55"


def entries(archive, url, digest, directory):
    archive.parent.mkdir(parents=True, exist_ok=True)
    if not archive.is_file():
        urllib.request.urlretrieve(url, archive)
    with archive.open("rb") as data:
        if hashlib.file_digest(data, "sha256").hexdigest() != digest:
            raise ValueError(f"Unexpected checksum for {archive.name}")
    with ZipFile(archive) as package:
        for info in package.infolist():
            path = Path(info.filename)
            if (
                path.anchor
                or ".." in path.parts
                or any(c in info.filename for c in '$":*?')
            ):
                raise ValueError(f"Unexpected archive entry {path}")
            if not info.is_dir():
                yield directory / path


def build():
    os.chdir(ROOT)
    (ROOT / "release").mkdir(exist_ok=True)
    runtime = Path("runtime")
    files = set(entries(CACHE / "python-embed.zip", PYTHON_URL, PYTHON_SHA, runtime))
    for spec in json.loads(
        Path("tools/windows-wheels.json").read_text("utf8")
    ).values():
        url = spec["url"]
        files.update(
            entries(
                CACHE / "wheels" / url.split("/")[-1],
                url,
                spec["sha256"],
                runtime / "packages",
            )
        )

    payload = [
        Path(name)
        for name in (
            "main.py",
            "THIRD_PARTY_LICENSES.md",
            "KNOWN_ISSUES.md",
            "native/match.cl",
            "native/render.dll",
            "tools/install_runtime.py",
            "tools/windows-wheels.json",
        )
    ]
    # Only include the assets and modules checked into the project.
    tracked = subprocess.check_output(
        ["git", "ls-files", "assets", "dither/*.py"], text=True
    )
    payload.extend(Path(line) for line in tracked.splitlines())
    if (
        Path("dither/studio.py") not in payload
        or Path("assets/dither.ico") not in payload
    ):
        raise ValueError("Build the installer from a Git checkout.")
    with (CACHE / "web-install.nsh").open("w", encoding="utf8") as out:
        print(f'!define PY_URL "{PYTHON_URL}"', file=out)
        print(f'!define PY_SHA "{PYTHON_SHA}"', file=out)
        print("!macro Payload", file=out)
        for item in sorted(payload):
            dest = Path(item.name) if item.parent == Path("tools") else item
            files.add(dest)
            print(f'  SetOutPath "$INSTDIR\\studio\\{dest.parent}"', file=out)
            print(f'  File "..\\{item}"', file=out)
        print("!macroend", file=out)
    dirs = {directory for f in files for directory in f.parents} - {Path(".")}
    with (CACHE / "web-remove.nsh").open("w", encoding="utf8") as out:
        for f in sorted(files):
            print(f'Delete "$INSTDIR\\studio\\{f}"', file=out)
        for d in sorted(dirs, reverse=True):
            print(f'RMDir "$INSTDIR\\studio\\{d}"', file=out)
        print('RMDir "$INSTDIR\\studio"', file=out)
    subprocess.run(
        [str(CACHE / "nsis/Bin/makensis.exe"), "/V2", "tools/web.nsi"], check=True
    )


if __name__ == "__main__":
    build()
