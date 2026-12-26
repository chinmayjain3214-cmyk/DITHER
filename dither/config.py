import ctypes
import json
import logging
import os
import sys
import tempfile
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
ASSETS = ROOT / "assets"
HOME = Path(
    os.environ.get(
        "DITHER_HOME", Path(os.getenv("LOCALAPPDATA", Path.home())) / "Dither"
    )
)
if "--verify" in sys.argv and "DITHER_HOME" not in os.environ:
    HOME = Path(sys.argv[sys.argv.index("--verify") + 1]) / "test-profile"

STYLES = ("Precision", "Classic", "Braille", "Custom")
PROFILES = ("Performance", "Balanced", "Ultra")
SIZES = [
    (1366, 768),
    (1920, 1080),
    (2560, 1440),
    (3840, 2160),
    (7680, 4320),
    (2560, 1080),
    (3440, 1440),
    (5120, 1440),
    (1080, 1920),
    (1080, 2400),
    (1440, 3200),
]
CUSTOM = {
    "Binary": "01",
    "Numbers": "0123456789",
    "Alphabet": "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "Symbols": "*/<>+~!#$%&@?=",
}


@dataclass
class Settings:
    style: str = "Precision"
    mode: str = "Pure ASCII"
    profile: str = "Balanced"
    font: str = "JetBrains Mono"
    typography: str = "Modern"
    weight: int = 700
    custom: str = "DITHER"
    density: str = "Fine"
    columns: int = 192
    size: int = 0
    tracking: int = 0
    leading: int = 0
    color: str = "Original"
    foreground: str = "#FFFFFF"
    background: str = "Black"
    backdrop: str = "#101010"
    intensity: int = 36
    brightness: int = 0
    contrast: int = 103
    gamma: int = 106
    sharpness: int = 18
    saturation: int = 100
    invert: bool = False
    emphasis: int = 55
    edge: int = 65
    detail: int = 60
    simplify: int = 20
    denoise: int = 12
    stability: int = 72
    hybrid: int = 24
    isolate: bool = False
    transparent: bool = False
    fit: str = "Fit"
    padding: int = 0
    x: int = 50
    y: int = 50
    width: int = 0
    height: int = 0
    regions: list = field(default_factory=list)
    corrections: list = field(default_factory=list)
    models: bool = True
    gpu: bool = True

    def target(self, w, h):
        if not (self.width and self.height):
            return (w, h)
        return (
            self.width,
            max(1, round(h * self.width / w))
            if self.fit == "Original ratio"
            else self.height,
        )

    def at_time(self, seconds):
        """Apply the last manual correction at or before this display timestamp."""
        if not self.corrections:
            return self
        from dataclasses import replace

        active = []
        for start, regions in self.corrections:
            if start > seconds + 0.0001:
                break
            active = regions
        return replace(self, regions=active, corrections=[])

    def data(self):
        return asdict(self)

    @classmethod
    def load(cls, data):
        return cls(**{f.name: data[f.name] for f in fields(cls) if f.name in data})


class Store:
    def __init__(self):
        HOME.mkdir(exist_ok=True, parents=True)
        self.path = HOME / "studio.json"
        effects = ctypes.c_int(1)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(effects), 0)
        self.data = {
            "experience": "Simple",
            "presets": {},
            "recent": [],
            "remember": False,
            "gpu": True,
            "motion": bool(effects.value),
        }
        try:
            self.data.update(json.loads(self.path.read_text("utf8")))
        except (OSError, ValueError, TypeError):
            pass

    def save(self):
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent, delete=False
            ) as stream:
                tmp = Path(stream.name)
                json.dump(self.data, stream, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            logging.warning(
                "Unable to write preferences. Check disk space and folder permissions."
            )
            if tmp:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass
