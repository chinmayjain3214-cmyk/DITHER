"""Local source analysis and candidate comparisons. No UI or media output here."""

import os
from dataclasses import dataclass, replace

import cv2 as cv
import numpy as np

from .vision import Vision, saliency


def thumb(frame, longest=384):
    h, w = frame.shape[:2]
    scale = min(1, longest / max(w, h))
    return cv.resize(
        frame,
        (max(2, round(w * scale)), max(2, round(h * scale))),
        interpolation=cv.INTER_AREA,
    )


def bounded(x, lo, hi):
    return int(np.clip(round(float(x)), lo, hi))


@dataclass(frozen=True)
class Features:
    low: float
    mid: float
    high: float
    edge: float
    texture: float
    noise: float
    chroma: float
    face: float
    subject: float
    separation: float
    motion: float


def characterize(samples, models, check):
    vision = Vision()
    stats = []
    speeds = []
    previous = None
    for i, frame in enumerate(samples):
        check()
        rgb = cv.cvtColor(frame, cv.COLOR_RGBA2RGB)
        grey = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
        lo, mid, hi = np.percentile(grey, (4, 50, 96))
        texture = np.std(cv.Laplacian(grey, cv.CV_32F))
        fine = cv.absdiff(grey, cv.medianBlur(grey, 3))
        edges = cv.Canny(grey, 45, 110)
        flat = cv.dilate(edges, np.ones((3, 3), np.uint8)) == 0
        noise = float(np.mean(fine[flat])) if flat.any() else 1.0
        chroma = np.mean(np.ptp(rgb, axis=2))
        focus = saliency(rgb)
        face = 0.0
        if models and not vision.disabled and i % 2 == 0:
            vision.detect(rgb)
            if vision.people is not None:
                if vision.people.max() > 0.72:
                    focus = vision.people
                face = float(np.mean(vision.faces > 0))
                focus = np.maximum(vision.faces, focus)
        important = focus > 0.5
        separation = 0.0
        if important.any() and not important.all():
            separation = (
                float(
                    np.linalg.norm(
                        rgb[important].mean(axis=0) - rgb[~important].mean(axis=0)
                    )
                )
                / 255
            )
        stats.append(
            [
                lo,
                mid,
                hi,
                (edges > 0).mean(),
                texture,
                noise,
                chroma,
                face,
                important.mean(),
                separation,
            ]
        )
        if i % 2 and previous is not None:
            # Only compare adjacent pairs. Distant samples measure content, not velocity.
            diff = cv.absdiff(grey, previous)
            speeds.append(0.52 * (diff > 14).mean() + 0.48 * min(1, diff.mean() / 28))
        previous = grey
    values = np.mean(stats, axis=0)
    values[7] = max(row[7] for row in stats)
    return Features(*values, float(np.mean(speeds)) if speeds else 0.0)


def candidates(wh, s, f, live, movie):
    w, h = wh
    portrait = min(1, f.face * 18) ** 0.5
    complexity = min(1, 0.65 * f.edge * 6 + 0.35 * f.texture / 70)
    noise = min(1, f.noise / 7)
    shadow = max(0, (112 - f.mid) / 112)
    small = 1.0 if 0.005 < f.subject < 0.20 else 0.0
    cores = os.cpu_count() or 2
    scale = (w * h / 2073600) ** 0.25
    pitch = (1.95 + 5.8 * scale) / (
        1 + 0.22 * complexity + 0.19 * portrait + 0.11 * small
    )
    cols = bounded(w / max(pitch, 3), 12, 1050)
    if live:
        budget = 205 if s.gpu and cores >= 6 else 155 if cores >= 4 else 96
        cols = min(cols, budget)
    profile = (
        "Performance"
        if live
        else (
            "Balanced"
            if movie and (f.motion > 0.18 or w * h > 2400000 or cores < 6)
            else "Ultra"
        )
    )
    base = replace(
        s,
        columns=cols,
        size=0,
        density="Manual",
        profile=profile,
        weight=bounded(696 + 42 * portrait + 46 * shadow - 23 * complexity, 610, 795),
        brightness=bounded((110 - f.mid) * 0.051, -6, 7),
        gamma=bounded(104 + (113 - f.mid) * 0.19 + 8 * shadow, 93, 135),
        contrast=bounded(101 + (183 - f.high + f.low) * 0.11, 95, 120),
        saturation=bounded(103 - 0.042 * f.chroma, 97, 103),
        sharpness=bounded(28 + 7 * portrait - 13 * noise - 7 * complexity, 8, 38),
        emphasis=bounded(46 + 38 * portrait + 14 * small + 6 * f.separation, 40, 95),
        edge=bounded(59 + 21 * complexity + 11 * portrait - 9 * noise, 45, 92),
        detail=bounded(60 + 18 * portrait + 12 * complexity - 22 * noise, 40, 90),
        simplify=bounded(
            12 + 25 * portrait + 17 * noise + 9 * small - 7 * complexity, 6, 55
        ),
        denoise=bounded(6 + 43 * noise, 6, 55),
        stability=bounded(83 + 9 * noise - 54 * f.motion - 10 * complexity, 27, 94),
        background="Source",
        intensity=bounded(30 + 12 * shadow + f.chroma * 0.07 - 6 * complexity, 23, 47),
    )
    yield base
    yield replace(
        base,
        columns=bounded(cols * 1.22, 12, 1280),
        weight=min(800, base.weight + 38),
        intensity=min(50, base.intensity + 7),
        gamma=max(90, base.gamma - 4),
    )
    yield replace(
        base,
        columns=bounded(cols * 0.85, 12, 1100),
        edge=min(98, base.edge + 9),
        intensity=max(18, base.intensity - 4),
        detail=min(96, base.detail + 9),
    )


def score(reference, rendered, subject):
    # Measure structure at viewing distance while reserving contrast for ink.
    h, w = reference.shape[:2]
    size = (max(5, w // 5), max(5, h // 5))
    ref = (
        cv.resize(reference[:, :, :3], size, interpolation=cv.INTER_AREA).astype(
            np.float32
        )
        / 255
    )
    art = (
        cv.resize(rendered.pixels[:, :, :3], size, interpolation=cv.INTER_AREA).astype(
            np.float32
        )
        / 255
    )
    weights = 1 + cv.resize(subject, size) * 1.4
    a = cv.cvtColor(ref, cv.COLOR_RGB2GRAY)
    b = cv.cvtColor(art, cv.COLOR_RGB2GRAY)
    gain = np.clip(a.mean() / max(0.02, b.mean()), 0.85, 1.72)
    tone = np.abs(a - b * gain)
    edges = sum(
        np.abs(cv.Sobel(a, cv.CV_32F, dx, dy) - cv.Sobel(b * gain, cv.CV_32F, dx, dy))
        for dx, dy in [(1, 0), (0, 1)]
    )
    chroma = np.mean(
        np.abs((ref - a[:, :, None]) - (art - b[:, :, None]) * gain), axis=2
    )
    separation = (
        cv.absdiff(rendered.cells[:, :, 2:5], rendered.cells[:, :, 5:8]).mean() / 255
    )
    return float(
        np.average(tone + 0.13 * edges + 0.55 * chroma, weights=weights)
        + 0.24 * abs(a.mean() - b.mean())
        + 0.15 * max(0, 0.31 - separation)
    )


def choose(frame, s, live=False, samples=None, check=lambda: None):
    from .engine import Renderer

    h, w = frame.shape[:2]
    reference = thumb(frame, 480)
    f = characterize(samples or [reference], s.models, check)
    options = candidates(s.target(w, h), s, f, live, samples is not None)
    if live:
        return next(options)
    best = None
    # Select on a representative, non-blank sample when a movie opens on black.
    if samples:
        reference = max(samples, key=lambda a: cv.cvtColor(a, cv.COLOR_RGBA2GRAY).std())
    focus = saliency(reference[:, :, :3])
    for choice in options:
        check()
        trial = replace(
            choice,
            width=min(800, w),
            height=max(1, round(h * min(800, w) / w)),
            fit="Fit",
            padding=0,
            columns=max(12, round(choice.columns * min(1, 800 / w))),
            regions=[],
            corrections=[],
            gpu=False,
            models=False,
            transparent=False,
        )
        if trial.height > 800:
            trial = replace(
                trial,
                height=800,
                width=max(1, round(w * 800 / h)),
                columns=max(12, round(choice.columns * 800 / h)),
            )
        result = Renderer().render(reference, trial, check=check)
        loss = score(reference, result, focus)
        if best is None or loss < best[0]:
            best = (loss, choice)
    return best[1]
