"""Procedural ASCII sculpture and the editor's pan/zoom and mask coordinate space."""

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from .atlas import build
from .backend import paint
from .config import ASSETS
from .experience import Selector
from .ui import button, icon, label, layout, qimage, row


def knot():
    t = np.linspace(0, 2 * np.pi, 480, endpoint=False, dtype=np.float32)
    u = np.linspace(0, 2 * np.pi, 92, endpoint=False, dtype=np.float32)[None, :, None]
    path = np.stack(
        (np.sin(t) + 2 * np.sin(2 * t), np.cos(t) - 2 * np.cos(2 * t), -np.sin(3 * t)),
        1,
    )

    def unit(v):
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    tangent = unit(np.roll(path, -1, 0) - np.roll(path, 1, 0))
    radial = unit(np.cross(tangent, np.float32([0, 0, 1])))
    normals = radial[:, None, :] * np.cos(u) + np.cross(tangent, radial)[
        :, None, :
    ] * np.sin(u)
    points = path[:, None, :] + normals * (
        0.64 + 0.035 * np.cos(12 * u + 6 * t[:, None, None])
    )
    return points.reshape(-1, 3), normals.reshape(-1, 3)


class Sculpture(QWidget):
    def __init__(self, window):
        super().__init__()
        self.host = window
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.points, self.normals = knot()
        self.a = build(
            "Custom", "JetBrains Mono", 610, " .,:;-=+*!/iX%MW#@", "Modern", 6, 11, 10
        )
        self.t = 0
        self.offset = np.zeros(2)
        self.goal = np.zeros(2)
        self.paused = False
        self.timer = QTimer(self, interval=48)
        self.timer.timeout.connect(self.tick)
        self.setToolTip("Move to rotate   /   Click to pause or resume")

    def resume(self):
        if (
            self.host.store.data["motion"]
            and not self.paused
            and self.isVisible()
            and not self.window().isMinimized()
        ):
            self.timer.start()
        else:
            self.timer.stop()

    def showEvent(self, e):
        self.resume()

    def hideEvent(self, e):
        self.timer.stop()

    def mouseMoveEvent(self, e):
        self.goal = np.array(
            [
                e.position().x() / self.width() - 0.5,
                e.position().y() / self.height() - 0.5,
            ]
        )

    def mousePressEvent(self, e):
        self.paused = not self.paused
        self.resume()

    def leaveEvent(self, e):
        self.goal *= 0

    def tick(self):
        self.t += 0.012
        self.offset += (self.goal - self.offset) * 0.105
        self.update()

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        if min(w, h) < 16:
            return
        a = self.a
        cols, rows = w // a.cw, h // a.ch
        t = self.t
        ax = 0.14 + 0.28 * math.sin(t * 0.82) + self.offset[1] * 0.92
        ay = 0.06 + 0.58 * math.sin(t * 0.61) + self.offset[0] * 1.08
        az = t * 0.39 + 0.17
        c, d, e = np.cos([ax, ay, az])
        f, g, k = np.sin([ax, ay, az])
        rot = (
            np.float32([[1, 0, 0], [0, c, -f], [0, f, c]])
            @ np.float32([[d, 0, g], [0, 1, 0], [-g, 0, d]])
            @ np.float32([[e, -k, 0], [k, e, 0], [0, 0, 1]])
        )
        x, y, z = (self.points @ rot).T
        nx, ny, nz = (self.normals @ rot).T
        scale = min(w, h) * 0.122 * (1 + z * 0.04)
        u = ((x * scale + w / 2) / a.cw).astype(np.int32)
        v = ((y * scale + h / 2) / a.ch).astype(np.int32)
        valid = (nz > -0.08) & (v >= 0) & (v < rows) & (u >= 0) & (u < cols)
        index = (v * cols + u)[valid]
        depth = np.full(rows * cols, -100, np.float32)
        np.maximum.at(depth, index, z[valid])
        visible = z[valid] >= depth[index] - 0.04
        key = np.maximum(-0.48 * nx - 0.75 * ny + 0.41 * nz, 0)
        glint = np.maximum(-0.31 * nx - 0.47 * ny + 0.823 * nz, 0) ** 13
        rim = np.maximum(1 - nz, 0) ** 2
        glow = np.clip(
            (0.16 + 0.61 * key + 0.49 * glint + 0.47 * rim) * (0.85 + 0.13 * z), 0.04, 1
        )
        shades = np.zeros(cols * rows, np.float32)
        np.maximum.at(shades, index[visible], glow[valid][visible])
        cells = np.zeros((rows, cols, 12), np.uint8)
        flat = cells.reshape(-1, 12)
        flat[:, 0] = np.ceil(np.sqrt(shades) * (len(a.chars) - 1))
        flat[:, 2:5] = (shades[:, None] * 228 + 27).clip(0, 255)
        flat[:, 5:8] = 9
        flat[:, 8] = 255
        img = paint(
            cells,
            a.pixels,
            cols * a.cw,
            rows * a.ch,
            (0, 0, cols * a.cw, rows * a.ch),
            False,
        )
        p = QPainter(self)
        p.drawImage(0, 0, qimage(img))
        p.setPen(QPen(QColor("#555555"), 1))
        for x in (10, w - 11):
            for y in (10, h - 11):
                p.drawLine(x - 4, y, x + 4, y)
                p.drawLine(x, y - 4, x, y + 4)
        p.end()


class Landing(QWidget):
    def __init__(self, host):
        super().__init__()
        self.setObjectName("landing")
        self.setAttribute(Qt.WA_StyledBackground)
        outer = layout(self, True, 0, (32, 22, 32, 18))
        mark = label("")
        mark.setPixmap(
            QPixmap(str(ASSETS / "dither.png")).scaled(
                37, 37, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        self.recents = button(" Recent", "clock", host.recents, "Recent files")
        outer.addWidget(
            row(
                mark,
                6,
                label("DITHER", "brand"),
                None,
                self.recents,
                button("", "gear", host.settings, "Preferences  ·  Ctrl+,"),
            )
        )
        content = layout(gap=20)
        outer.addLayout(content, 1)
        content.addStretch(1)
        intro = layout(vertical=True, gap=0)
        self.word = label("DITHER")
        intro.addStretch()
        intro.addWidget(label("ASCII ART STUDIO", "kicker"))
        intro.addSpacing(4)
        intro.addWidget(self.word)
        intro.addSpacing(14)
        self.selector = Selector(host)
        intro.addWidget(self.selector)
        intro.addSpacing(9)
        self.description = label(
            "Import your media. DITHER handles the rest."
            if host.simple
            else "Fine-tune every detail of your artwork.",
            "muted",
        )
        intro.addWidget(self.description, 0, Qt.AlignHCenter)
        intro.addSpacing(22)
        for name, key, fn in [
            ("Open Image", "image", host.image),
            ("Open Video", "video", host.movie),
            ("Open Camera", "camera", host.camera),
        ]:
            b = button(
                "    " + name, key, fn, kind="start" if key == "image" else "action"
            )
            b.setIcon(icon(key, key == "image"))
            b.setIconSize(b.iconSize() * 1.15)
            b.setMinimumWidth(250)
            intro.addWidget(b)
            intro.addSpacing(9)
        intro.addSpacing(7)
        intro.addWidget(label("or drop a file anywhere", "muted"), 0, Qt.AlignHCenter)
        intro.addStretch()
        content.addLayout(intro, 5)
        content.addStretch(1)
        self.sculpture = Sculpture(host)
        content.addWidget(self.sculpture, 12)
        content.addStretch(1)
        outer.addWidget(
            row(
                label("LOCAL PROCESSING   /   1.0", "status"),
                None,
                label("FIG. 01    TREFOIL", "status"),
            )
        )

    def resizeEvent(self, e):
        size = int(np.clip(self.width() * 0.055, 46, 78))
        self.word.setStyleSheet(
            f"font:900 {size}px 'Segoe UI Black';letter-spacing:{size * 0.015}px;color:#f4f4f4"
        )


class Canvas(QWidget):
    changed = Signal()
    region = Signal(list)

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(180, 130)
        self.zoom = 0
        self.scale = 1
        self.pan = QPointF()
        self.start = None
        self.img = self.source = self.mask = None
        self.compare = self.original = self.showmask = False
        self.tool = "Pan"
        self.simple = False
        self.split = 0.5
        self.canvas = (1, 1)
        self.hint = "Select a device and start capture"
        self.pulse = QTimer(self, interval=85)
        self.pulse.timeout.connect(self.update)
        self.setMouseTracking(True)

    def clear(self):
        self.pulse.stop()
        self.img = self.source = self.mask = None
        self.fit()

    def fit(self):
        self.pan = QPointF()
        self.zoom = 0
        self.update()

    def zoomto(self, scale, origin=None):
        old = self.scale
        self.zoom = max(0.015, min(scale, 40))
        if origin:
            delta = origin - QPointF(self.rect().center())
            self.pan = delta + (self.pan - delta) * (self.zoom / old)
        self.update()

    def wheelEvent(self, e):
        if self.simple:
            return
        if self.img:
            self.zoomto(self.scale * 1.15 ** (e.angleDelta().y() / 120), e.position())

    def area(self):
        w, h = self.canvas
        margin = 0 if self.window().isFullScreen() else 44
        self.scale = self.zoom or min(
            (self.width() - margin) / w, (self.height() - margin) / h
        )
        x, y = w * self.scale, h * self.scale
        return QRectF(
            (self.width() - x) / 2 + self.pan.x(),
            (self.height() - y) / 2 + self.pan.y(),
            x,
            y,
        )

    def relative(self, pos):
        r = self.area()
        return [
            float(np.clip((pos.x() - r.x()) / r.width(), 0, 1)),
            float(np.clip((pos.y() - r.y()) / r.height(), 0, 1)),
        ]

    def mousePressEvent(self, e):
        if self.simple and not self.compare:
            return
        if not self.img:
            return
        self.start = self.current = e.position()
        self.base = self.pan
        self.move = (
            "Pan"
            if e.button() == Qt.MiddleButton
            else ("Split" if self.compare else self.tool)
        )
        if self.move == "Split":
            self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self.simple and not self.compare:
            self.setCursor(Qt.ArrowCursor)
            return
        if self.start is None:
            self.setCursor(
                Qt.SplitHCursor
                if self.compare
                else Qt.OpenHandCursor
                if self.tool == "Pan"
                else Qt.CrossCursor
            )
            return
        self.current = e.position()
        if self.move == "Split":
            self.split = self.relative(self.current)[0]
        elif self.move == "Pan":
            self.pan = self.base + self.current - self.start
        self.update()

    def mouseReleaseEvent(self, e):
        if self.start is not None and self.move not in ("Pan", "Split"):
            self.region.emit(
                [
                    *self.relative(self.start),
                    *self.relative(e.position()),
                    self.move != "Subtract",
                ]
            )
        self.start = None
        self.update()

    def mouseDoubleClickEvent(self, e):
        if self.tool == "Pan":
            self.fit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#090909"))
        if self.img is None:
            if self.pulse.isActive():
                import time

                phase = time.monotonic() * 6
                p.setRenderHint(QPainter.Antialiasing)
                p.setPen(Qt.NoPen)
                for i in range(9):
                    value = int(128 + 100 * math.cos(phase - i * 0.65))
                    p.setBrush(QColor(value, value, value))
                    x = self.width() / 2 + (i - 4) * 8
                    p.drawRoundedRect(
                        QRectF(x - 2, self.height() / 2 - 34, 4, 12), 1, 1
                    )
            p.setPen(QColor("#bcbcbc"))
            p.drawText(self.rect(), Qt.AlignCenter, self.hint)
            p.end()
            return
        area = self.area()
        p.setRenderHint(QPainter.SmoothPixmapTransform, self.scale < 1)
        p.fillRect(area, Qt.black)
        p.drawImage(area, self.source if self.original else self.img)
        if self.compare and not self.original:
            p.save()
            p.setClipRect(
                QRectF(area.x(), area.y(), area.width() * self.split, area.height())
            )
            p.drawImage(area, self.source)
            p.restore()
            x = area.x() + area.width() * self.split
            p.setPen(QPen(Qt.white, 1.5))
            p.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
            p.setBrush(QColor("#181818"))
            p.drawEllipse(QPointF(x, area.center().y()), 12, 12)
            p.drawText(
                QRectF(x - 11, area.center().y() - 11, 22, 22), Qt.AlignCenter, "‹ ›"
            )
        if self.showmask and not self.original:
            p.setOpacity(0.55)
            p.drawImage(area, self.mask)
            p.setOpacity(1)
        if self.start is not None and self.move not in ("Pan", "Split"):
            p.setPen(QPen(Qt.white, 1, Qt.DashLine))
            p.drawRect(QRectF(self.start, self.current).normalized())
        p.end()
        self.changed.emit()
