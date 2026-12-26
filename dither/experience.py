"""Experience preferences, reversible editor state and the Simple workspace."""

import time
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QProgressBar,
    QRadioButton,
    QSizePolicy,
    QWidget,
)

from .ui import button, icon, label, layout, row
from .video import Encode


class Segment(QRadioButton):
    def keyPressEvent(self, e):
        if e.key() in (
            Qt.Key_Left,
            Qt.Key_Right,
            Qt.Key_Up,
            Qt.Key_Down,
            Qt.Key_Home,
            Qt.Key_End,
        ):
            idx = 0 if e.key() in (Qt.Key_Left, Qt.Key_Up, Qt.Key_Home) else 1
            target = self.group().button(idx)
            target.setFocus(Qt.TabFocusReason)
            target.click()
            return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.click()
            return
        super().keyPressEvent(e)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self.parentWidget().update()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.parentWidget().update()


class Selector(QWidget):
    """Two real, mutually exclusive radio controls over a moving selection."""

    def __init__(self, host):
        super().__init__()
        self.host = host
        self.setFixedHeight(40)
        self.group = QButtonGroup(self)
        strip = layout(self, margin=3, gap=0)
        self.pos = 0.0 if host.simple else 1.0
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(165)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self.animate)
        for i, name in enumerate(("SIMPLE", "ADVANCED")):
            b = Segment(name)
            self.group.addButton(b, i)
            b.setChecked(i == self.pos)
            b.setCursor(Qt.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            b.setAccessibleName(name.title() + " mode")
            b.setStyleSheet(
                "QRadioButton {color:transparent;background:transparent;border:none;} QRadioButton::indicator {width:0px;height:0px}"
            )
            b.clicked.connect(lambda checked=False, n=i: host.change_mode(n == 0))
            strip.addWidget(b, 1)
        self.setMinimumWidth(265)

    def animate(self, value):
        self.pos = value
        self.update()

    def select(self, simple):
        i = 0 if simple else 1
        self.group.button(i).setChecked(True)
        self.anim.stop()
        if self.host.store.data["motion"] and self.isVisible():
            self.anim.setStartValue(self.pos)
            self.anim.setEndValue(float(i))
            self.anim.start()
        else:
            self.animate(float(i))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#383838"), 1))
        p.setBrush(QColor("#171717"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#eeeeee"))
        width = (self.width() - 6) / 2
        p.drawRoundedRect(QRectF(3 + width * self.pos, 3, width, 34), 4, 4)
        font = p.font()
        font.setPixelSize(11)
        font.setBold(True)
        font.setLetterSpacing(font.SpacingType.AbsoluteSpacing, 1.3)
        p.setFont(font)
        for i in (0, 1):
            b = self.group.button(i)
            r = QRectF(3 + i * width, 3, width, 34)
            p.setPen(QColor("#090909" if abs(i - self.pos) < 0.5 else "#cccccc"))
            p.drawText(r, Qt.AlignCenter, b.text())
            if b.hasFocus() and b.focusPolicy() != Qt.NoFocus:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor("#848484"), 1, Qt.DotLine))
                p.drawRoundedRect(r.adjusted(2, 2, -2, -2), 4, 4)
        p.end()


class SimpleHeader(QWidget):
    def __init__(self, host):
        super().__init__()
        self.setObjectName("top")
        self.setAttribute(Qt.WA_StyledBackground)
        self.host = host
        bar = layout(self, gap=9, margin=(15, 11, 17, 11))
        home = button("  Home", slot=host.landing, tip="Return Home   /   Ctrl+H")
        home.setIcon(host.windowIcon())
        home.setIconSize(home.iconSize() * 1.44)
        self.another = button("Open Another Image", "open", self.pick)
        self.title = label("", "muted")
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.title.setMinimumWidth(0)
        self.advanced = button(
            " Advanced", "gear", lambda: host.change_mode(False), "Switch to Advanced"
        )
        self.save = button(" Save Image", "export", host.export, kind="primary")
        self.save.setMinimumHeight(30)
        for widget in [home, self.another, self.title, self.advanced, self.save]:
            bar.addWidget(widget, 1 if widget == self.title else 0)

    def pick(self):
        if self.host.mode == "Image":
            self.host.image()
        else:
            self.host.movie()

    def sync(self):
        h = self.host
        live = h.mode == "Camera"
        self.another.setVisible(not live)
        self.another.setText(" Open Another " + h.mode)
        self.title.setText(h.path.name if h.path else "Camera")
        self.title.setToolTip(self.title.text())
        self.save.setText(" Save " + h.mode)
        self.save.setVisible(not live)
        self.save.setAccessibleName(self.save.text().strip())
        self.another.setAccessibleName(self.another.text().strip())
        self.save.setEnabled(
            h.source is not None
            and not h.jobs.exporting
            and (
                (h.mode == "Image" and not h.busy and h.rendered == h.s)
                or (h.mode == "Video" and h.finished_movie())
            )
        )
        self.advanced.setEnabled(not h.jobs.exporting)


class Experiences:
    """Coordinator mixed into Studio. Only one renderer and decoder owner exist."""

    def setup_mode(self):
        self.simple = self.store.data.get("experience", "Simple") != "Advanced"
        self.rendered = None
        self.manual = None
        self.automatic = None
        self.panel_wanted = True
        self.loading = False
        self.reviewing = False
        self.jobs.converting.connect(self.converting)
        self.jobs.converted.connect(self.converted)

    def simple_widgets(self, outer, work):
        self.lightbar = SimpleHeader(self)
        outer.insertWidget(0, self.lightbar)
        self.simple_mode = button(
            " Simple",
            "spark",
            lambda: self.change_mode(True),
            "Switch to Simple without discarding adjustments",
        )
        self.top.layout().insertWidget(self.top.layout().count() - 1, self.simple_mode)
        self.split_btn = button(
            " Compare Original", "compare", self.view, toggle=True, kind="flat"
        )
        self.simple_full = button(
            " Fullscreen", "full", self.full, "Fullscreen   /   F11"
        )
        self.quick_note = label("", "muted")
        self.quick_note.setAlignment(Qt.AlignCenter)
        self.flip_cam = button(" Switch Camera", "camera", self.camera_bar.switch)
        self.live_buttons = row(
            self.flip_cam,
            button(" Snapshot", "image", self.export, "Capture snapshot as PNG", "box"),
            button(" Record", "record", self.camera_bar.record_toggle),
            button(" Start Virtual Camera", "video", self.camera_bar.virtual_toggle),
        )
        self.shot_btn, self.rec_btn, self.vcam_btn = [
            self.live_buttons.layout().itemAt(i).widget() for i in (1, 2, 3)
        ]
        self.quick_tools = row(
            None, self.split_btn, self.live_buttons, self.simple_full, None, gap=12
        )
        self.quick_tools.setMinimumHeight(46)
        work.addWidget(self.quick_tools)
        work.addWidget(self.quick_note)
        self.quick_note.hide()
        self.note_timer = QTimer(self, singleShot=True, interval=3400)
        self.note_timer.timeout.connect(self.quick_note.hide)
        self.prepare_row = QWidget()
        self.prepare_row.setObjectName("bottom")
        self.prepare_row.setAttribute(Qt.WA_StyledBackground)
        bar = layout(self.prepare_row, gap=15, margin=(20, 11, 20, 11))
        self.prepare_text = label("Analyzing video…")
        self.convert_bar = QProgressBar()
        self.convert_bar.setTextVisible(False)
        self.cancel_movie = button(
            " Cancel", "close", self.cancel_conversion, kind="box"
        )
        self.retry_movie = button(" Retry", "reset", self.ensure_movie, kind="box")
        self.retry_movie.hide()
        for b in (
            self.prepare_text,
            self.convert_bar,
            self.cancel_movie,
            self.retry_movie,
        ):
            bar.addWidget(b)
        outer.addWidget(self.prepare_row)
        self.prepare_row.hide()
        self.quick_tools.hide()
        self.lightbar.hide()

    def note(self, message):
        self.quick_note.setText(message)
        self.quick_note.setVisible(self.simple)
        self.note_timer.start()

    def finished_movie(self):
        return bool(
            self.jobs.draft
            and self.jobs.draft.ready
            and not self.jobs.draft.cancel.is_set()
        )

    def layout_mode(self):
        full = self.isFullScreen()
        simple = self.simple
        live = self.mode == "Camera"
        movie = self.mode == "Video"
        for w in (self.top, self.bottom, self.tools):
            w.setVisible(not simple and not full)
        self.panel.setVisible(not simple and not full and self.panel_wanted)
        self.camera_bar.setVisible(not full and not simple and live)
        self.transport.setVisible(
            not full and movie and (not simple or self.finished_movie())
        )
        self.transport.layout().itemAt(0).widget().setVisible(not simple)
        self.transport.layout().itemAt(2).widget().setVisible(not simple)
        self.lightbar.setVisible(simple and not full)
        self.lightbar.sync()
        self.quick_tools.setVisible(simple and not full)
        self.split_btn.setVisible(self.mode == "Image")
        self.split_btn.setEnabled(self.source is not None)
        self.live_buttons.setVisible(live)
        self.live_badge.setVisible(live and (simple or full))
        if not simple or full:
            self.quick_note.hide()
        if live:
            self.live_controls()
        self.view()

    def live_controls(self):
        b = self.camera_bar
        on = bool(b.cap and self.pixels is not None)
        self.flip_cam.setVisible(b.inputs.count() > 1 or not b.cap)
        self.flip_cam.setText(" Switch Camera" if b.cap else " Start Camera")
        self.flip_cam.setEnabled(not b.rec and not b.virtual)
        self.shot_btn.setEnabled(on and not self.jobs.exporting)
        self.rec_btn.setEnabled(on)
        self.vcam_btn.setEnabled(on)
        self.rec_btn.setText(" Stop Recording" if b.rec else " Record")
        self.vcam_btn.setText(
            " Stop Virtual Camera" if b.virtual else " Start Virtual Camera"
        )
        self.rec_btn.setIcon(icon("stop" if b.rec else "record"))
        self.vcam_btn.setIcon(icon("stop" if b.virtual else "video"))
        for control in (self.flip_cam, self.rec_btn, self.vcam_btn):
            control.setAccessibleName(control.text().strip())

    def change_mode(self, simple):
        if self.jobs.exporting:
            return
        self.home.selector.select(simple)
        self.home.description.setText(
            "Import your media. DITHER handles the rest."
            if simple
            else "Fine-tune every detail of your artwork."
        )
        if self.simple == simple:
            return
        self.simple = simple
        self.store.data["experience"] = "Simple" if simple else "Advanced"
        self.store.save()
        if self.stack.currentWidget() != self.editor:
            return
        self.stop_play()
        self.debounce.stop()
        self.detail_timer.stop()
        self.change_key = ""
        self.canvas.fit()
        self.split_btn.setChecked(False)
        prev = self.s
        if self.loading:
            self.layout_mode()
            self.refresh()
            if self.mode == "Video":
                self.analysis_progress()
            return
        if simple:
            self.manual = (self.s, self.back, self.forward)
            self.back, self.forward = [], []
            self.s = self.automatic or self.defaults()
        elif self.manual:
            self.s, self.back, self.forward = self.manual
        else:
            self.back, self.forward = [], []
        if self.mode == "Camera" and self.automatic is None and simple:
            self.fresh = True
        self.layout_mode()
        self.refresh()
        if self.source is None:
            return
        if self.mode == "Video":
            if simple:
                self.ensure_movie()
                if not self.finished_movie():
                    self.draw("seek", seek=self.t)
            elif self.reviewing or self.s != prev or self.busy:
                self.draw("seek", seek=self.t)
        elif self.mode == "Camera":
            if simple and self.automatic is None:
                self.draw("auto")
        elif (
            self.rendered != self.s
            or self.busy
            or self.canvas.canvas != self.dimensions()
        ):
            self.canvas.fit()
            self.draw("redraw")
        self.save_timer.start()

    def analysis_progress(self):
        self.prepare_row.setVisible(self.simple)
        self.convert_bar.show()
        self.convert_bar.setRange(0, 0)
        self.cancel_movie.show()
        self.cancel_movie.setEnabled(True)
        self.retry_movie.hide()
        self.prepare_text.setText("Analyzing video…")

    def ensure_movie(self):
        if self.mode != "Video" or self.source is None or self.automatic is None:
            return
        if self.finished_movie():
            if self.simple:
                self.review(self.t)
            return
        self.prepare_row.show()
        self.retry_movie.hide()
        self.cancel_movie.show()
        self.cancel_movie.setEnabled(True)
        self.convert_bar.show()
        self.convert_bar.setRange(0, 0)
        self.prepare_text.setText("Preparing video…")
        draft = self.jobs.convert(self.path, self.automatic)
        if draft.fraction:
            self.converting(draft, draft.fraction)
        self.export_btn.setEnabled(False)
        self.layout_mode()

    def converting(self, draft, value):
        if draft is not self.jobs.draft or draft.cancel.is_set():
            return
        self.convert_bar.setRange(0, 1000)
        self.convert_bar.setValue(round(value * 1000))
        left = (time.monotonic() - draft.started) * (1 - value) / max(value, 0.0001)
        suffix = (
            f"  ·  {int(left // 60)}m {int(left % 60):02}s left"
            if value > 0.005
            else ""
        )
        self.prepare_text.setText(f"Converting video    {value:.0%}" + suffix)

    def cancel_conversion(self):
        if self.loading:
            self.landing()
            return
        draft = self.jobs.draft
        if draft and not draft.ready:
            draft.cancel.set()
            self.cancel_movie.setEnabled(False)
            self.prepare_text.setText("Cancelling…")

    def converted(self, draft):
        if draft is not self.jobs.draft:
            return
        if draft.ready:
            self.prepare_row.hide()
            if self.simple:
                self.review(self.t)
        else:
            self.convert_bar.hide()
            self.cancel_movie.hide()
            self.retry_movie.show()
            self.prepare_text.setText(
                "Conversion failed" if draft.error else "Conversion cancelled"
            )
            if draft.error:
                self.error(draft.error)
        self.layout_mode()
        self.refresh()

    def review(self, seek=None):
        if not self.simple or not self.finished_movie():
            return
        self.reviewing = True
        self.busy = True
        self.jobs.submit("Video", self.jobs.draft, self.automatic, "review", seek)

    def simple_save(self):
        video = self.mode == "Video"
        if self.mode == "Image" and (self.busy or self.rendered != self.s):
            return
        if self.source is None or (video and not self.finished_movie()):
            return
        self.stop_play()
        suffix = "mp4" if video else "png"
        name = self.path.stem if self.path else "Snapshot"
        frame = self.pixels
        original = self.source
        s = self.s
        exact = not self.proxy
        target = QFileDialog.getSaveFileName(
            self,
            "Save Video" if video else "Save Image",
            f"{name} - Dither.{suffix}",
            f"{suffix.upper()} (*.{suffix})",
        )[0]
        if not target:
            return
        dest = Path(target)
        if not dest.suffix:
            dest = dest.with_suffix("." + suffix)
        if dest.suffix.lower() != "." + suffix:
            self.error("Use the ." + suffix + " file extension.")
            return
        if self.path and dest.resolve() == self.path.resolve():
            self.error("Choose a different filename to keep your original.")
            return
        if video:
            src, kind = self.jobs.draft.path, "copy"
        elif exact:
            src, kind = frame, "png"
        else:
            src, kind = original, False
        self.started = time.monotonic()
        self.pause.hide()
        self.manage.show()
        self.gauge.setRange(0, 1000 if video else 0)
        self.gauge.setValue(0)
        self.remaining.setText("Saving…")
        self.jobs.save(dest, src, s, Encode(quality=48), kind)
        self.layout_mode()
