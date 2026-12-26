"""Automatic render samples and a long VFR regression. Run via python -m tools.acceptance."""

import json
import time
from pathlib import Path

import av
import cv2 as cv
import numpy as np
from PIL import Image

from dither.config import Settings
from dither.optimize import choose
from dither.stills import export_image, read_image
from dither.video import Encode, Reader, export_movie
from tests.test_video import film
from tools.benchmark import memory


def measure(src, art):
    def small(frame):
        return cv.resize(frame[:, :, :3], (64, 64), interpolation=cv.INTER_AREA).astype(
            np.float32
        )

    a, b = small(src), small(art)

    def edges(rgb):
        gray = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
        return cv.magnitude(
            cv.Sobel(gray, cv.CV_32F, 1, 0), cv.Sobel(gray, cv.CV_32F, 0, 1)
        )

    def corr(a, b):
        return round(float(np.corrcoef(a.ravel(), b.ravel())[0, 1]), 4)

    return dict(
        rgb_corr=corr(a, b),
        edge_corr=corr(edges(a), edges(b)),
        mean_source=round(float(a.mean()), 2),
        mean_output=round(float(b.mean()), 2),
        mae=round(float(np.abs(a - b).mean()), 2),
    )


def run():
    out = Path("examples/v1")
    folder = Path("qa/v1")
    tmp = Path("qa/tmp")
    for d in (out, folder, tmp):
        d.mkdir(exist_ok=True, parents=True)
    stats = {}

    def log(name, **data):
        stats[name] = data
        (folder / "acceptance.json").write_text(json.dumps(stats, indent=2))
        print(name, data, flush=True)

    for name in ("astronaut", "chelsea"):
        src = read_image(Path("tests") / (name + ".png"))
        old = folder / (name + "-090.png")
        if old.exists():
            log(name + " 0.9", **measure(src, read_image(old)))
        s = choose(src, Settings())
        dest = out / ("simple-" + name + ".png")
        f = export_image(dest, src, s)
        assert np.array_equal(read_image(dest), f.pixels)
        log(
            name + " 1.0",
            **measure(src, f.pixels),
            columns=s.columns,
            grid=list(f.cells.shape[:2][::-1]),
            fill=s.intensity,
        )
    movie = tmp / "orbit.mp4"
    if movie.exists():
        r = Reader(movie)
        try:
            src = r.read()
            samples = r.samples(src, lambda: None)
            s = choose(src, Settings(), samples=samples)
        finally:
            r.close()
        target = out / "simple-orbit.mp4"
        codec = export_movie(target, movie, s, Encode(quality=94))
        with av.open(str(target)) as check:
            count = 0
            for frame in check.decode(video=0):
                if count in (0, 48, 96):
                    Image.fromarray(frame.to_ndarray(format="rgb24")).save(
                        folder / f"orbit-{count}.png"
                    )
                count += 1
            assert count == 144 and abs(check.duration / 1e6 - 6) < 0.05
            log(
                "Orbit",
                frames=count,
                seconds=check.duration / 1e6,
                codec=codec,
                columns=s.columns,
                stability=s.stability,
            )
    movie = tmp / "ten-minutes.mp4"
    if not movie.exists():
        film(movie, seconds=600)
    target = tmp / "ten-1.0.mp4"
    rss = []

    def point(p):
        if len(rss) <= p * 20:
            rss.append(memory()[0])

    start = time.perf_counter()
    codec = export_movie(
        target,
        movie,
        Settings(gpu=False, profile="Performance"),
        Encode(encoder="CPU"),
        point,
    )
    elapsed = time.perf_counter() - start
    with av.open(str(target)) as check:
        count = sum(1 for _ in check.decode(video=0))
        duration = check.duration / 1e6
        assert count == 14400 and abs(duration - 600) < 0.06

    def packets(path):
        with av.open(str(path)) as check:
            for p in check.demux(audio=0):
                if p.size:
                    yield bytes(p), round(float(p.pts * p.time_base), 5)

    n = 0
    for original, saved in zip(packets(movie), packets(target), strict=True):
        assert original == saved
        n += 1
    log(
        "600s VFR",
        frames=count,
        codec=codec,
        seconds=round(elapsed, 2),
        duration=duration,
        aac_packets=n,
        rss_mib=rss,
    )


if __name__ == "__main__":
    run()
