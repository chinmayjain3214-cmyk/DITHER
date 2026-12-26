"""Run with python -m tools.benchmark. All inputs local and deterministic."""

import ctypes as c
import gc
import json
import time
from pathlib import Path

import av
import cv2 as cv
import numpy as np
from PIL import Image

from dither.config import Settings
from dither.engine import Renderer
from dither.stills import export_image, read_image
from dither.video import Encode, export_movie
from tests.test_video import film


class Counters(c.Structure):
    _fields_ = [
        ("size", c.c_uint32),
        ("faults", c.c_uint32),
        ("peak", c.c_size_t),
        ("rss", c.c_size_t),
        ("rest", c.c_size_t * 7),
    ]


def memory():
    counters = Counters()
    counters.size = c.sizeof(counters)
    if not c.windll.psapi.GetProcessMemoryInfo(
        c.c_void_p(-1), c.byref(counters), c.sizeof(counters)
    ):
        raise c.WinError()
    return round(counters.rss / 1048576, 1), round(counters.peak / 1048576, 1)


def run():
    tmp = Path("qa/tmp/v1-bench")
    tmp.mkdir(exist_ok=True, parents=True)
    examples = Path("examples/v1")
    examples.mkdir(exist_ok=True, parents=True)
    Path("qa/v1").mkdir(exist_ok=True, parents=True)
    src = read_image("tests/astronaut.png")
    log = {}

    def add(name, value):
        print(name, value, flush=True)
        log[name] = value
        Path("qa/v1/results.json").write_text(json.dumps(log, indent=2))

    for gpu in [False, True]:
        r = Renderer()
        s = Settings(profile="Performance", gpu=gpu, columns=160)
        frames = [
            cv.warpAffine(
                src,
                np.float32([[1.4, 0, 230 + a * 2], [0, 1.4, 0]]),
                (1280, 720),
                borderMode=cv.BORDER_REFLECT,
            )
            for a in range(12)
        ]
        times = []
        for i in range(101):
            t = time.perf_counter()
            frame = r.render(frames[i % 12], s, True)
            times.append((time.perf_counter() - t) * 1000)
        name = "720p Performance " + frame.backend
        add(
            name,
            dict(
                first_ms=round(times[0], 2),
                mean_fps=round(1000 / np.mean(times[1:]), 2),
                median_ms=round(np.median(times[1:]), 2),
                p95_ms=round(np.percentile(times[1:], 95), 2),
            ),
        )
    del frames, frame
    for w, h in [(3840, 2160), (7680, 4320)]:
        s = Settings(width=w, height=h, columns=w // 10, profile="Ultra", fit="Fit")
        r = Renderer()
        times = []
        for _ in range(4):
            t = time.perf_counter()
            f = r.render(src, s)
            times.append(round((time.perf_counter() - t) * 1000, 2))
            assert f.pixels.shape == (h, w, 4)
            del f
        t = time.perf_counter()
        export_image(tmp / f"{w}.png", src, s, quality=45)
        elapsed = time.perf_counter() - t
        with Image.open(tmp / f"{w}.png") as img:
            img.load()
            assert img.size == (w, h)
        add(
            f"Ultra {w}",
            dict(
                render_ms=times,
                encode_with_render_seconds=round(elapsed, 3),
                process_peak_mib=memory()[1],
            ),
        )
    s = Settings(
        width=1800,
        height=1800,
        profile="Ultra",
        columns=225,
        background="Source",
        intensity=27,
    )
    f = export_image(examples / "portrait.png", src, s)
    ref = cv.resize(src[:, :, :3], (64, 64), interpolation=cv.INTER_AREA)
    small = cv.resize(f.pixels[:, :, :3], (64, 64), interpolation=cv.INTER_AREA)

    def corr(a, b):
        return round(float(np.corrcoef(a.ravel(), b.ravel())[0, 1]), 4)

    def edges(a):
        gray = cv.cvtColor(a, cv.COLOR_RGB2GRAY)
        return cv.magnitude(
            cv.Sobel(gray, cv.CV_32F, 1, 0), cv.Sobel(gray, cv.CV_32F, 0, 1)
        )

    add(
        "Portrait at 64 square",
        dict(
            rgb_corr=corr(ref, small),
            edge_corr=corr(edges(ref), edges(small)),
            mean_channels_ref=ref.mean((0, 1)).round(1).tolist(),
            mean_channels_art=small.mean((0, 1)).round(1).tolist(),
        ),
    )
    export_image(
        examples / "chelsea.png",
        read_image("tests/chelsea.png"),
        Settings(width=1804, height=1200, columns=234, profile="Ultra"),
    )
    # Stationary camera with very light sensor noise, repeat exactly for both paths.
    for stability in [0, 72]:
        rng = np.random.default_rng(42)
        s = Settings(models=False, stability=stability, columns=100)
        r = Renderer()
        vals = []
        old = None
        for i in range(26):
            noisy = np.uint8(
                np.clip(
                    src.astype(np.int16)
                    + rng.integers(-5, 6, src.shape, dtype=np.int16),
                    0,
                    255,
                )
            )
            noisy[:, :, 3] = 255
            indices = r.render(noisy, s, stability != 0).indices()
            if i:
                vals.append(np.mean(indices != old))
            old = indices
        add(
            f"Stationary noise changed cells percent stability {stability}",
            round(float(np.mean(vals)) * 100, 2),
        )
    # A real streaming transcode with repeated motion, not a retained list of frames.
    film(tmp / "long.mp4", seconds=120)
    gc.collect()
    rss = []

    def sample(p):
        if len(rss) <= p * 12:
            rss.append(memory()[0])

    start = time.perf_counter()
    codec = export_movie(
        tmp / "long-out.mp4",
        tmp / "long.mp4",
        Settings(profile="Performance", gpu=False),
        Encode(encoder="CPU"),
        sample,
    )
    elapsed = time.perf_counter() - start
    with av.open(str(tmp / "long-out.mp4")) as out:
        dur = out.duration / 1e6
        frames = sum(1 for _ in out.decode(video=0))
    assert frames == 2880
    add(
        "120 s VFR 384x216 24 fps",
        dict(
            codec=codec,
            frames=frames,
            duration=dur,
            seconds=round(elapsed, 2),
            rss_mib=rss,
        ),
    )
    film(tmp / "input.mp4")
    add(
        "1280x720 hardware video",
        export_movie(
            examples / "motion.mp4",
            tmp / "input.mp4",
            Settings(
                width=1280, height=720, columns=184, background="Source", intensity=33
            ),
            Encode(audio=False),
        ),
    )


if __name__ == "__main__":
    run()
