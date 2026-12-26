"""Repeatable local freeze, license inventory and manifest-based uninstallation."""

import hashlib
import importlib.metadata as metadata
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import av

root = Path(__file__).resolve().parents[1]
os.chdir(root)
dist = root / "dist/DITHER"
cache = root / ".cache"
output = root / "release"
output.mkdir(exist_ok=True)
os.environ["PYINSTALLER_CONFIG_DIR"] = str(cache / "pyinstaller")
os.environ["TMP"] = os.environ["TEMP"] = str(cache / "tmp")


def freeze():
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--onedir",
            "--windowed",
            "--noupx",
            "--name=DITHER",
            "--icon=assets/dither.ico",
            "--version-file=tools/version.txt",
            "--add-data=assets:assets",
            "--add-data=native/match.cl:native",
            "--add-binary=native/render.dll:native",
            "--collect-all=av",
            "--collect-all=cv2_enumerate_cameras",
            "--exclude-module=tkinter",
            "--exclude-module=matplotlib",
            "--exclude-module=scipy",
            "--exclude-module=IPython",
            "--exclude-module=PySide6.QtQml",
            "--exclude-module=PySide6.QtQuick",
            "main.py",
        ],
        check=True,
    )


def notices():
    dest = dist / "Notices"
    dest.mkdir(exist_ok=True)
    for name in [
        "av",
        "numpy",
        "opencv-python-headless",
        "cv2-enumerate-cameras",
        "Pillow",
        "PySide6-Essentials",
        "shiboken6",
    ]:
        pkg = metadata.distribution(name)
        for f in pkg.files:
            if ".dist-info" not in str(f):
                continue
            if "/licenses/" not in str(f) and not f.name.startswith(
                ("LICENSE", "COPYING", "AUTHORS")
            ):
                continue
            target = dest / name / Path(*f.parts[1:])
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(pkg.locate_file(f), target)
    shutil.copy2(Path(sys.base_prefix) / "LICENSE.txt", dest / "Python-LICENSE.txt")
    (dest / "ffmpeg-build.json").write_text(json.dumps(av._core.library_meta, indent=2))
    for n in (
        "THIRD_PARTY_LICENSES.md",
        "README.md",
        "KNOWN_ISSUES.md",
        "RELEASE_NOTES.md",
    ):
        if Path(n).exists():
            shutil.copy2(n, dist / n)


def installer():
    notices()
    files = sorted(dist.rglob("*"))
    with (cache / "manifest.nsh").open("w", encoding="utf8") as fp:
        for f in files:
            if f.is_file():
                print(f'Delete "$INSTDIR\\{f.relative_to(dist)}"', file=fp)
        for f in reversed(files):
            if f.is_dir():
                print(f'RMDir "$INSTDIR\\{f.relative_to(dist)}"', file=fp)
    camera = cache / "UnityCaptureFilter64.dll"
    assert (
        hashlib.sha256(camera.read_bytes()).hexdigest()
        == "72812f5363d8ecb45632253f8c8c888844b1b62e27616f3c8cc21064ccde25e5"
    )
    for script in ("camera", "studio"):
        subprocess.run(
            [str(cache / "nsis/Bin/makensis.exe"), "/V2", f"tools/{script}.nsi"],
            check=True,
        )
    shutil.make_archive(
        str(output / "DITHER-0.9.0-Portable-x64"), "zip", dist.parent, dist.name
    )
    with (output / "SHA256SUMS.txt").open("w") as f:
        for p in sorted(output.glob("DITHER-0.9.0-*")):
            print(hashlib.sha256(p.read_bytes()).hexdigest(), p.name, file=f)


if __name__ == "__main__":
    if "--installer-only" not in sys.argv:
        freeze()
    if "--freeze-only" not in sys.argv:
        installer()
