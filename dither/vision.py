"""Scene-aware saliency, optional people models and manual region propagation."""

import logging

import cv2 as cv
import numpy as np

from .config import ASSETS

cv.setNumThreads(4)


def optimize(rgba, s, live=False, samples=None, check=lambda: None):
    from .optimize import choose

    return choose(rgba, s, live, samples, check)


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
        self.anchor = None

    def remember(self, gray):
        self.anchor = None
        x, y, w, h = cv.boundingRect(np.uint8(self.mask > 0.5))
        # A distinctive patch with border context can re-anchor a displaced
        # selection. Large, tiny and featureless masks stay on optical flow.
        if w * h > gray.size * 0.48 or min(w, h) < 5:
            return
        left, top = max(0, x - 6), max(0, y - 6)
        patch = gray[top : y + h + 6, left : x + w + 6]
        if patch.std() > 13:
            self.anchor = (patch.copy(), left, top, self.mask.copy())

    def reacquire(self, gray):
        if self.anchor is None:
            return
        patch, x, y, original = self.anchor
        confidence = cv.matchTemplate(gray, patch, cv.TM_CCOEFF_NORMED)
        _, peak, _, (u, v) = cv.minMaxLoc(confidence)
        if peak < 0.86:
            return
        # Repeated structures are ambiguous. Keep the flow estimate there.
        dy, dx = max(2, patch.shape[0] // 3), max(2, patch.shape[1] // 3)
        confidence[max(0, v - dy) : v + dy + 1, max(0, u - dx) : u + dx + 1] = -1
        if confidence.max() > peak - 0.065:
            return
        mapped = cv.warpAffine(
            original, np.float32([[1, 0, u - x], [0, 1, v - y]]), gray.shape[::-1]
        )
        if np.abs(mapped - self.mask).sum() > 0.1 * original.sum():
            self.mask = mapped

    def detect(self, rgb):
        h, w = rgb.shape[:2]
        try:
            if self.net is None:
                self.net = cv.dnn.readNetFromONNX(str(ASSETS / "person.onnx"))
                self.face = cv.FaceDetectorYN.create(
                    str(ASSETS / "face.onnx"), "", (320, 320), 0.75, 0.3
                )
            # Letterbox the subject before inference. Reverse the padding for
            # both outputs, including detections outside the content area.
            side = 320
            scale = side / max(h, w)
            a, b = max(1, round(w * scale)), max(1, round(h * scale))
            left, top = (side - a) // 2, (side - b) // 2
            padded = np.zeros((side, side, 3), np.uint8)
            padded[top : top + b, left : left + a] = cv.resize(rgb, (a, b))
            self.net.setInput(
                cv.dnn.blobFromImage(padded, 1 / 127.5, (192, 192), (127.5,) * 3)
            )
            pred = cv.resize(self.net.forward()[0, 1], (side, side))
            self.people = cv.resize(pred[top : top + b, left : left + a], (w, h))
            self.faces = np.zeros((h, w), np.float32)
            boxes = self.face.detect(cv.cvtColor(padded, cv.COLOR_RGB2BGR))[1]
            if boxes is not None:
                for x, y, fw, fh, *_ in boxes:
                    cv.ellipse(
                        self.faces,
                        (
                            int((x + fw / 2 - left) / scale),
                            int((y + fh / 2 - top) / scale),
                        ),
                        (
                            max(1, int(fw * 0.63 / scale)),
                            max(1, int(fh * 0.63 / scale)),
                        ),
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

    def analyze(self, rgba, rows, cols, s, temporal, aspect=None):
        aspect = aspect or rgba.shape[1] / rgba.shape[0]
        w, h = (
            max(32, min(256, round(208 * aspect**0.5))),
            max(32, min(256, round(208 / aspect**0.5))),
        )
        rgb = cv.resize(rgba, (w, h), interpolation=cv.INTER_AREA)[:, :, :3].copy()
        gray = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
        cut = not temporal or self.old is None or self.old.shape != gray.shape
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
                self.remember(gray)
            elif maps is not None:
                self.reacquire(gray)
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
