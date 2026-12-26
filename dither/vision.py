"""Scene-aware saliency, optional people models and manual region propagation."""

import logging
from dataclasses import replace

import cv2 as cv
import numpy as np

from .config import ASSETS

cv.setNumThreads(4)


def optimize(rgba, s, live=False):
    h, w = rgba.shape[:2]
    probe = cv.resize(rgba, (256, 160), interpolation=cv.INTER_AREA)
    light = cv.cvtColor(probe, cv.COLOR_RGBA2GRAY)
    lo, med, hi = np.percentile(light, [3, 50, 97])
    detail = cv.Laplacian(light, cv.CV_32F).std()
    noise = np.mean(cv.absdiff(light, cv.medianBlur(light, 3)))
    width = s.target(w, h)[0]
    cols = int(np.clip(width**0.51 * (3.9 + min(detail, 85) / 92), 108, 520))
    return replace(
        s,
        columns=cols,
        size=0,
        density="Manual",
        brightness=int(np.clip((111 - med) * 0.08, -8, 10)),
        gamma=int(np.clip(105 + (110 - med) * 0.25, 88, 134)),
        contrast=int(np.clip(102 + (187 - hi + lo) * 0.12, 96, 125)),
        sharpness=int(np.clip(31 - detail * 0.2, 6, 32)),
        edge=int(np.clip(54 + detail * 0.24, 55, 82)),
        denoise=int(np.clip(5 + noise * 1.6, 5, 50)),
        profile="Performance" if live else s.profile,
    )


def saliency(rgb):
    # Estimate a background palette from all four borders. Mix local contrast
    # and distinctness so small high-frequency objects can outrank the centre.
    h, w = rgb.shape[:2]
    lab = cv.cvtColor(rgb, cv.COLOR_RGB2LAB).astype(np.float32)
    rim = np.concatenate(
        (
            lab[:5].reshape(-1, 3),
            lab[-5:].reshape(-1, 3),
            lab[:, :5].reshape(-1, 3),
            lab[:, -5:].reshape(-1, 3),
        )
    )
    dev = (lab - np.median(rim, axis=0)) / (rim.std(axis=0) + 12)
    contrast = np.linalg.norm(dev, axis=2)
    detail = cv.GaussianBlur(
        np.linalg.norm(lab - cv.GaussianBlur(lab, (0, 0), 5), axis=2), (0, 0), 3
    )
    y, x = np.ogrid[-1 : 1 : h * 1j, -1 : 1 : w * 1j]
    prior = np.exp(-1.35 * (x * x + y * y))
    score = (
        0.62 * np.minimum(contrast / 3, 1)
        + 0.31 * np.minimum(detail / 19, 1)
        + 0.27 * prior
    )
    return np.clip((score - 0.31) * 1.85, 0, 1).astype(np.float32)


def manual_regions(rgb, regions):
    h, w = rgb.shape[:2]
    mask = np.zeros((h, w), np.float32)
    for x, y, u, v, add in regions:
        x, u = sorted((round(x * w), round(u * w)))
        y, v = sorted((round(y * h), round(v * h)))
        if u - x < 4 and v - y < 4:
            # Flood from a click in Lab, stopping at colour discontinuities.
            flood = np.zeros((h + 2, w + 2), np.uint8)
            cv.floodFill(
                cv.cvtColor(cv.GaussianBlur(rgb, (5, 5), 0), cv.COLOR_RGB2LAB),
                flood,
                (min(w - 1, max(0, x)), min(h - 1, max(0, y))),
                0,
                (32, 20, 20),
                (32, 20, 20),
                4 | cv.FLOODFILL_MASK_ONLY | cv.FLOODFILL_FIXED_RANGE,
            )
            mask[flood[1:-1, 1:-1] > 0] = float(add)
        else:
            mask[max(y, 0) : v, max(x, 0) : u] = float(add)
    return mask


class Vision:
    def __init__(self):
        self.frame = 0
        self.old = self.mask = self.people = self.faces = None
        self.net = self.face = None
        self.disabled = False

    def detect(self, rgb):
        h, w = rgb.shape[:2]
        try:
            if self.net is None:
                self.net = cv.dnn.readNetFromONNX(str(ASSETS / "person.onnx"))
                self.face = cv.FaceDetectorYN.create(
                    str(ASSETS / "face.onnx"), "", (320, 320), 0.75, 0.3
                )
            self.net.setInput(
                cv.dnn.blobFromImage(rgb, 1 / 127.5, (192, 192), (127.5,) * 3)
            )
            pred = self.net.forward()[0, 1]
            self.people = cv.resize(pred, (w, h))
            self.faces = np.zeros((h, w), np.float32)
            small = cv.resize(cv.cvtColor(rgb, cv.COLOR_RGB2BGR), (320, 320))
            boxes = self.face.detect(small)[1]
            if boxes is not None:
                for x, y, a, b, *_ in boxes:
                    cv.ellipse(
                        self.faces,
                        (int((x + a / 2) * w / 320), int((y + b / 2) * h / 320)),
                        (int(a * w / 510), int(b * h / 510)),
                        0,
                        0,
                        360,
                        1,
                        -1,
                    )
        except Exception:
            logging.exception("Local models unavailable, using saliency")
            self.disabled = True
            self.people = self.faces = None

    def analyze(self, rgba, rows, cols, s, temporal):
        w, h = 224, 144
        rgb = cv.resize(rgba, (w, h), interpolation=cv.INTER_AREA)[:, :, :3].copy()
        gray = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
        cut = not temporal or self.old is None
        maps = None
        if not cut:
            delta = cv.absdiff(self.old, gray)
            cut = delta.mean() > 46 or np.mean(delta > 48) > 0.48
            if not cut and delta.mean() > 0.65:
                flow = cv.calcOpticalFlowFarneback(
                    gray, self.old, None, 0.5, 3, 17, 2, 5, 1.1, 0
                )
                yy, xx = np.indices(gray.shape, np.float32)
                maps = (xx + flow[:, :, 0], yy + flow[:, :, 1])
                for field in ("mask", "people", "faces"):
                    data = getattr(self, field)
                    if data is not None:
                        setattr(self, field, cv.remap(data, *maps, cv.INTER_LINEAR))
        if cut:
            self.frame = 0
            self.mask = self.people = self.faces = None
        if s.regions:
            if self.mask is None:
                self.mask = manual_regions(rgb, s.regions)
            m = self.mask
        else:
            if (
                s.models
                and not self.disabled
                and self.frame
                % ({"Performance": 16, "Balanced": 8, "Ultra": 4}[s.profile])
                == 0
            ):
                self.detect(rgb)
            if self.people is not None and self.people.max() > 0.72:
                m = self.people
            else:
                m = saliency(rgb)
            if self.faces is not None:
                m = np.maximum(m, self.faces)
            if self.mask is not None:
                m = cv.addWeighted(m, 0.42, self.mask, 0.58, 0)
            self.mask = m
        self.old = gray
        self.frame += 1
        m = cv.GaussianBlur(m, (0, 0), 1.4)
        return (
            cv.resize((np.clip(m, 0, 1) * 255).astype(np.uint8), (cols, rows)),
            cut,
            maps,
        )
