"""Original scrolling scene and deterministic, synthetic camera timing check."""

import json
import math
import os
import time
from pathlib import Path
from unittest.mock import patch

import av
import cv2 as cv
import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication

from dither.config import Settings
from dither.optimize import choose
from dither.stills import read_image
from dither.studio import Studio
from dither.video import Encode, Reader, export_movie
from tests.test_patterns import city

TEMP = Path("qa/tmp")
QA = Path("qa/v1")
SAMPLES = Path("examples/v1")
SKY = city()[:, :, :3].copy()


def scene(i):
    # A constant overlay, parallax scenery, two crossing vehicles and a cut.
    night = i < 60
    phase = i % 60
    sky = np.roll(SKY, -phase * (3 if night else 19), axis=1)
    light = 0.19 + phase / 220 if night else 0.84 + math.cos(phase * 0.16) * 0.14
    art = np.uint8(sky * light)
    for y in (340, 368, 395, 424):
        cv.line(art, (0, y), (767, y), (80, 83, 126), 1)
    for k in range(15):
        x = (k * 60 - phase * 22) % 900 - 40
        cv.line(art, (x, 376), (x - 24, 431), (111, 112, 190), 3)
    for k in (0, 1):
        x = 90 + phase * 10 if k == 0 else 690 - phase * 10
        y = (
            186 + int(75 * math.sin(i * 0.17))
            if not k
            else 298 + int(51 * math.cos(i * 0.14))
        )
        sign = 1 if k == 0 else -1

        def point(dx, dy):
            return (x + dx * sign, y + dy)

        for lane in (-10, 0, 10):
            cv.line(
                art,
                point(-29, lane),
                point(-94 + abs(lane) * 3, lane),
                (250, 143, 52),
                4,
            )
        cv.fillPoly(
            art,
            [np.array([point(-48, -32), point(51, 0), point(-48, 32), point(-23, 0)])],
            (50, 235, 251) if not k else (255, 90, 67),
        )
        cv.circle(art, (x, y), 9, (255, 255, 249), -1)
    cv.putText(
        art,
        "FLIGHT  02",
        (29, 52),
        cv.FONT_HERSHEY_DUPLEX,
        1.12,
        (239, 239, 255),
        2,
        cv.LINE_AA,
    )
    for x in range(569, 745, 24):
        cv.rectangle(art, (x, 31), (x + 16, 49), (216, 235, 252), -1)
    return art


def motion():
    source = TEMP / "flight.mp4"
    dest = SAMPLES / "flight.mp4"
    with av.open(str(source), "w") as out:
        stream = out.add_stream("libx264", rate=30)
        stream.width, stream.height = 768, 432
        stream.pix_fmt = "yuv420p"
        for i in range(120):
            f = av.VideoFrame.from_ndarray(scene(i), format="rgb24")
            f.pts = i
            out.mux(stream.encode(f))
        out.mux(stream.encode())
    reader = Reader(source)
    try:
        first = reader.read()
        s = choose(first, Settings(), samples=reader.samples(first, lambda: None))
    finally:
        reader.close()
    codec = export_movie(dest, source, s, Encode(quality=94))
    with av.open(str(dest)) as stream:
        count = 0
        for f in stream.decode(video=0):
            assert (f.width, f.height) == (768, 432)
            assert abs(f.time - count / 30) < 0.001
            if count in (14, 31, 59, 60, 93, 105):
                Image.fromarray(f.to_ndarray(format="rgb24")).save(
                    TEMP / f"flight-{count}.png"
                )
            count += 1
        assert count == 120 and abs(stream.duration / 1e6 - 4) < 0.01
    return dict(
        codec=codec, frames=count, fps=30, grid_columns=s.columns, stability=s.stability
    )


def simulated(app, gpu):
    # Timings begin at latest() on the Qt capture tick and end at UI delivery.
    # Neither a driver nor physical hardware contributes to these measurements.
    frames = []
    src = read_image("tests/astronaut.png")
    for i in range(12):
        frames.append(
            cv.warpAffine(
                src,
                np.float32([[1.4, 0, 230 + i * 2], [0, 1.4, 0]]),
                (1280, 720),
                borderMode=cv.BORDER_REFLECT,
            )
        )
    stamps = {}

    class Fixture:
        error = None

        def __init__(self, *args):
            self.tick = 0
            self.start = time.monotonic()

        def latest(self):
            now = time.monotonic()
            idx = int((now - self.start) * 30)
            if idx < self.tick:
                return
            self.tick = idx + 1
            data = frames[idx % len(frames)]
            stamps[id(data)] = now
            return data

        def close(self):
            pass

    with (
        patch("dither.live_ui.devices", return_value=[(0, "Fixture")]),
        patch("dither.live_ui.Capture", Fixture),
    ):
        w = Studio()
        w.change_mode(True)
        w.store.data["gpu"] = gpu
        w.store.data["models"] = True
        w.show()
        times = []
        age = []

        def measured(data):
            if data.get("src") is not None:
                now = time.monotonic()
                times.append(now)
                age.append((now - stamps[id(data["src"])]) * 1000)

        w.jobs.preview.connect(measured)
        try:
            w.camera()
            end = time.monotonic() + 15
            while len(times) < 151 and time.monotonic() < end:
                app.processEvents()
                time.sleep(0.001)
            assert len(times) >= 151
            device = w.device.text()
            assert not w.camera_bar.rec and not w.camera_bar.virtual
        finally:
            w.close()
        assert not w.camera_bar.cap and not w.camera_bar.tick.isActive()
        return dict(
            frames=150,
            device=device,
            fps=round(149 / (times[150] - times[1]), 2),
            first_ms=round(age[0], 2),
            median_ms=round(float(np.median(age[1:])), 2),
            p95_ms=round(float(np.percentile(age[1:], 95)), 2),
        )


if __name__ == "__main__":
    for d in (QA, SAMPLES, TEMP):
        d.mkdir(exist_ok=True, parents=True)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication([])
    with patch("dither.config.HOME", TEMP / "motion-profile"):
        result = {
            "synthetic_cpu": simulated(app, False),
            "synthetic_gpu": simulated(app, True),
            "flight": motion(),
        }
    print(result)
    (QA / "motion.json").write_text(json.dumps(result, indent=2))
