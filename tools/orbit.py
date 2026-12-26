"""Original procedural reference for motion, gradients, fine rings and silhouettes."""

import time
from fractions import Fraction
from pathlib import Path

import av
import cv2 as cv
import numpy as np

from dither.config import Settings
from dither.stills import export_image
from dither.video import Encode, export_movie


class Orbit:
    def __init__(self):
        self.y, self.x = np.indices((540, 960), dtype=np.float32)
        rng = np.random.default_rng(42)
        self.sky = np.zeros((540, 960, 3), np.float32)
        self.sky[:] = [8, 15, 35]
        self.sky += np.exp(-(((self.y - 470) / 95) ** 2))[:, :, None] * np.float32(
            [133, 40, 47]
        )
        self.sky += np.exp(
            -(((self.x - 500) / 330) ** 2) - ((self.y - 260) / 202) ** 2
        )[:, :, None] * np.float32([47, 44, 65])
        for i in range(550):
            x, y = rng.integers([0, 0], [960, 540])
            cv.circle(
                self.sky, (int(x), int(y)), int(i % 12 == 0) + 1, (155, 196, 246), -1
            )
        self.patch = (slice(68, 412), slice(293, 637))
        x, y = (self.x[self.patch] - 465) / 172, (self.y[self.patch] - 240) / 172
        self.z = np.sqrt(np.clip(1 - x * x - y * y, 0, 1))
        self.ny = y * 0.94 + x * 0.342
        self.nx = x * 0.94 - y * 0.342
        self.phi = np.arctan2(self.nx, self.z)
        self.diffuse = np.maximum(-x * 0.62 - y * 0.65 + self.z * 0.41, 0)
        self.mask = self.z > 0
        self.mountains = []
        for n in range(4):
            base = 440 + n * 32
            curve = np.zeros(1536)
            for step, amp in [(128, 70), (64, 22), (24, 9), (9, 3), (3, 2)]:
                knots = np.arange(0, len(curve) + step, step)
                curve += np.interp(
                    np.arange(len(curve)), knots, rng.uniform(-amp, amp, len(knots))
                )
            self.mountains.append(
                base + curve - np.maximum(0, np.abs(np.arange(1536) - 730) - 220) * 0.21
            )

    def draw(self, t):
        sky = self.sky.copy()
        clouds = np.sin(6 * self.phi + 4 * t + 16 * self.ny) + 0.5 * np.sin(
            12 * self.phi - 3 * t + 42 * self.ny
        )
        belt = (
            0.5
            + 0.29 * np.cos(22 * self.ny + clouds * 0.3)
            + 0.15 * np.cos(54 * self.ny + clouds * 0.6)
            + 0.05 * np.cos(112 * self.ny + clouds)
        )
        gas = np.float32([224, 75, 39]) + belt[:, :, None] * np.float32([60, 154, 124])
        shade = 0.08 + 0.97 * self.diffuse
        shade *= np.where((self.ny > 0.04) & (self.ny < 0.095), 0.62, 1)
        gas = gas * shade[:, :, None] + (1 - self.z[:, :, None]) ** 3 * np.float32(
            [136, 105, 130]
        )
        sky[self.patch][self.mask] = gas[self.mask]
        # Project a tilted ring system. Mask the far side behind the sphere.
        angle = 0.34 + 0.05 * np.sin(t)
        x, y = self.x - 465, self.y - 240
        u, v = (
            x * np.cos(angle) - y * np.sin(angle),
            y * np.cos(angle) + x * np.sin(angle),
        )
        r = np.hypot(u, v / 0.23)
        ring = (
            (r > 206)
            & (r < 372)
            & ((r < 320) | (r > 334))
            & ((v > 0) | (x * x + y * y > 172**2))
        )
        glow = (
            0.58
            + 0.17 * np.cos(r * 0.1)
            + 0.11 * np.sin(0.9 * r)
            + 0.11 * np.sin(0.34 * r)
            + 0.1 * np.cos(r * 0.52 + 3 * t)
        )
        sky[ring] = glow[ring, None] * np.float32([170, 216, 248])
        for i, m in enumerate(self.mountains):
            offset = int(240 + np.sin(t) * (18 + 24 * i))
            profile = m[offset : offset + 960]
            ridge = np.vstack(
                ([0, 540], np.stack((np.arange(960), profile), axis=1), [959, 540])
            ).astype(np.int32)
            cv.fillPoly(
                sky,
                [ridge],
                [(79, 62, 100), (39, 38, 81), (20, 23, 56), (7, 12, 28)][i],
            )
            cv.polylines(sky, [ridge], False, (152 - 34 * i, 111 - 24 * i, 111), 2)
        return cv.cvtColor(np.clip(sky, 0, 255).astype(np.uint8), cv.COLOR_RGB2RGBA)


def main():
    scene = Orbit()
    dst = Path("qa/tmp/orbit.mp4")
    dst.parent.mkdir(exist_ok=True, parents=True)
    out = Path("examples")
    out.mkdir(exist_ok=True)
    s = Settings(
        width=1920,
        height=1080,
        profile="Ultra",
        columns=258,
        models=False,
        background="Source",
        intensity=28,
    )
    export_image(out / "orbit.png", scene.draw(0.3), s)
    with av.open(str(dst), "w") as writer:
        v = writer.add_stream("libx264", rate=24)
        v.cctx.width, v.cctx.height = 960, 540
        v.cctx.pix_fmt = "yuv420p"
        v.cctx.options = {"crf": "14", "preset": "veryfast"}
        for i in range(144):
            frame = av.VideoFrame.from_ndarray(
                scene.draw(i * 2 * np.pi / 144), format="rgba"
            )
            frame.pts = i
            frame.time_base = Fraction(1, 24)
            writer.mux(v.encode(frame))
        writer.mux(v.encode())
    start = time.perf_counter()
    export_movie(
        out / "orbit.mp4", dst, s, Encode(quality=92, encoder="CPU", audio=False)
    )
    with av.open(str(out / "orbit.mp4")) as f:
        assert sum(1 for _ in f.decode(video=0)) == 144
        print(
            "144 frames",
            f.duration / 1e6,
            "seconds; encode and verify",
            time.perf_counter() - start,
        )


if __name__ == "__main__":
    main()
