import time
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QEvent, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QGraphicsOpacityEffect,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QSizePolicy,
    QStackedWidget,
    QWidget,
)

from .audio import AudioPreview
from .canvas import Canvas, Landing
from .config import ASSETS, Settings, Store
from .experience import Experiences
from .jobs import Jobs
from .live_ui import CameraBar
from .panel import ExportDialog, Panel
from .ui import Slide, button, icon, label, layout, row

MOVIES = "mp4 mov mkv avi webm m4v gif wmv mpg mpeg ts".split()


def clock(sec):
    sec = max(0, sec)
    return f"{int(sec // 60):02}:{sec % 60:05.2f}"


class Studio(Experiences, QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DITHER   /   ASCII Art Studio")
        self.setWindowIcon(QIcon(str(ASSETS / "dither.ico")))
        self.setAcceptDrops(True)
        self.store = Store()
        self.jobs = Jobs()
        self.sound = AudioPreview()
        self.interval = 1 / 30
        self.jobs.preview.connect(self.show_preview)
        self.jobs.progress.connect(self.progress)
        self.jobs.written.connect(self.written)
        self.s = self.defaults()
        self.back = []
        self.forward = []
        self.proxy = False
        self.detail_timer = QTimer(self, singleShot=True, interval=180)
        self.detail_timer.timeout.connect(self.detail_preview)
        self.change_key = ""
        self.change_time = 0
        self.source = self.pixels = self.path = None
        self.mode = "Image"
        self.busy = self.playing = False
        self.fresh = True
        self.t = self.duration = 0
        self.fps = 30
        self.setup_mode()
        self.play_timer = QTimer(self, singleShot=True)
        self.play_timer.setTimerType(Qt.PreciseTimer)
        self.play_timer.timeout.connect(self.advance)
        self.debounce = QTimer(self, singleShot=True, interval=85)
        self.debounce.timeout.connect(self.redraw)
        self.save_timer = QTimer(self, singleShot=True, interval=360)
        self.save_timer.timeout.connect(self.persist)
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.home = Landing(self)
        self.stack.addWidget(self.home)
        self.editor = QWidget()
        self.editor.setObjectName("studio")
        self.stack.addWidget(self.editor)
        self.build_editor()
        self.setMinimumSize(794, 538)
        geo = self.screen().availableGeometry()
        self.resize(min(1400, geo.width() - 42), min(876, geo.height() - 64))
        self.shortcuts()
        self.stack.setCurrentWidget(self.home)
        if self.store.data.get("recover"):
            QTimer.singleShot(250, self.recover)

    def defaults(self):
        return Settings(
            gpu=self.store.data["gpu"], models=self.store.data.get("models", True)
        )

    def build_editor(self):
        v = layout(self.editor, True, 0)
        self.top = QWidget()
        self.top.setObjectName("top")
        bar = layout(self.top, margin=(14, 10, 14, 10), gap=4)
        self.brand = button(" DITHER", slot=self.landing, tip="Home   /   Ctrl+H")
        self.brand.setIcon(self.windowIcon())
        self.brand.setIconSize(self.brand.iconSize() * 1.43)
        self.brand.setStyleSheet("font-weight:800;letter-spacing:1.3px;font-size:14px")
        bar.addWidget(self.brand)
        bar.addSpacing(12)
        self.tabs = {}
        for name, key, fn in [
            ("Image", "image", self.image),
            ("Video", "video", self.movie),
            ("Camera", "camera", self.camera),
        ]:
            tab = button(name, key, fn, "Open " + name.lower(), toggle=True)
            bar.addWidget(tab)
            self.tabs[name] = tab
        bar.addStretch()
        self.info = label("", "muted")
        self.info.setMinimumWidth(0)
        self.info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.info.setAlignment(Qt.AlignCenter)
        bar.addWidget(self.info, 3)
        bar.addStretch()
        self.undo_btn = button("", "undo", self.undo, "Undo   /   Ctrl+Z")
        self.redo_btn = button("", "redo", self.redo, "Redo   /   Ctrl+Y")
        self.export_btn = button(
            " Export", "export", self.export, "Export   /   Ctrl+E", "primary"
        )
        for b in [
            self.undo_btn,
            self.redo_btn,
            button("", "gear", self.settings, "Preferences   /   Ctrl+,"),
            button("", "panel", self.toggle_panel, "Toggle adjustments   /   Ctrl+\\"),
            self.export_btn,
        ]:
            bar.addWidget(b)
        v.addWidget(self.top)
        center = layout(gap=0)
        v.addLayout(center, 1)
        work = layout(vertical=True, gap=0)
        center.addLayout(work, 1)
        self.canvas = Canvas()
        self.canvas.changed.connect(self.zoom_label)
        self.canvas.region.connect(self.region)
        work.addWidget(self.canvas, 1)
        self.seek = Slide(0, 10000, 0)
        self.seek.sliderPressed.connect(self.stop_play)
        self.seek.sliderReleased.connect(self.scrub)
        self.seek.actionTriggered.connect(self.seek_action)
        self.seek.setMinimumWidth(60)
        self.timecode = label("", "tech")
        self.play_btn = button("", "play", self.play, "Play or pause   /   Space")
        self.transport = row(
            button("", "prev", lambda: self.step(-1), "Previous frame"),
            self.play_btn,
            button("", "next", lambda: self.step(1), "Next frame"),
            self.seek,
            self.timecode,
            10,
        )
        work.addWidget(self.transport)
        self.camera_bar = CameraBar(self)
        work.addWidget(self.camera_bar)
        self.zoom = button(
            "100%",
            slot=lambda: None if self.simple else self.canvas.zoomto(1),
            tip="Actual size   /   1",
        )
        self.orig = button(
            "Original", "eye", self.view, "Hold O for original", toggle=True
        )
        self.compare = button(
            "Compare", "compare", self.view, "Drag the dividing line", toggle=True
        )
        self.mask = button(
            "Mask", "mask", self.view, "Show the subject mask", toggle=True
        )
        self.tools = row(
            7,
            button("", "fit", self.canvas.fit, "Fit to window   /   0"),
            button(
                "",
                "minus",
                lambda: self.canvas.zoomto(self.canvas.scale / 1.25),
                "Zoom out",
            ),
            self.zoom,
            button(
                "",
                "plus",
                lambda: self.canvas.zoomto(self.canvas.scale * 1.25),
                "Zoom in",
            ),
            None,
            self.orig,
            self.compare,
            self.mask,
            None,
            button("", "full", self.full, "Fullscreen   /   F11"),
            7,
            gap=2,
        )
        self.tools.setMinimumHeight(43)
        work.addWidget(self.tools)
        self.panel = Panel(self)
        self.panel.setFixedWidth(304)
        center.addWidget(self.panel)
        self.source_label = label("", "status")
        self.grid = label("", "status")
        self.state = label("", "status")
        self.device = label("", "status")
        self.state.setMinimumWidth(0)
        self.state.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.state.setAlignment(Qt.AlignCenter)
        self.bottom = QWidget()
        self.bottom.setObjectName("bottom")
        footer = layout(self.bottom, gap=18, margin=(15, 7, 15, 7))
        footer.addWidget(self.source_label)
        footer.addWidget(self.grid)
        footer.addWidget(self.state, 1)
        footer.addWidget(self.device)
        v.addWidget(self.bottom)
        self.manage = QWidget()
        progress = layout(self.manage, margin=(14, 6, 14, 6))
        self.remaining = label("", "tech")
        self.gauge = QProgressBar()
        self.gauge.setTextVisible(False)
        self.pause = button("Pause", "pause", self.pause_export)
        for b in [
            self.remaining,
            self.gauge,
            self.pause,
            button("Cancel", "close", self.jobs.abort.set),
        ]:
            progress.addWidget(b)
        self.manage.hide()
        v.addWidget(self.manage)
        self.live_badge = label("", "status")
        self.live_badge.setAlignment(Qt.AlignCenter)
        self.live_badge.hide()
        v.addWidget(self.live_badge)
        self.simple_widgets(v, work)

    def shortcuts(self):
        for name, fn in [
            ("Ctrl+O", self.open_any),
            ("Ctrl+E", self.export),
            ("Ctrl+,", self.settings),
            ("Ctrl+H", self.landing),
            ("Ctrl+Z", self.undo),
            ("Ctrl+Y", self.redo),
            ("Ctrl+Shift+Z", self.redo),
            ("F11", self.full),
            ("Ctrl+0", self.canvas.fit),
            ("Ctrl+1", lambda: None if self.simple else self.canvas.zoomto(1)),
            ("Ctrl+\\", self.toggle_panel),
        ]:
            QShortcut(QKeySequence(name), self, activated=fn)

    def keyPressEvent(self, e):
        if (
            e.key() == Qt.Key_Space
            and self.mode == "Video"
            and not isinstance(QApplication.focusWidget(), QLineEdit)
        ):
            self.play()
        elif e.key() == Qt.Key_Escape and self.isFullScreen():
            self.full()
        elif (
            not isinstance(QApplication.focusWidget(), QLineEdit)
            and (not self.simple or self.mode == "Image")
            and e.key() == Qt.Key_O
            and not e.modifiers()
        ):
            self.canvas.original = True
            self.canvas.update()
        elif e.key() == Qt.Key_0:
            self.canvas.fit()
        elif e.key() == Qt.Key_1 and not self.simple:
            self.canvas.zoomto(1)
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key_O and not e.isAutoRepeat():
            self.view()
        else:
            super().keyReleaseEvent(e)

    def toggle_panel(self):
        if not self.simple and not self.isFullScreen():
            self.panel_wanted = self.panel.isHidden()
            self.panel.setVisible(self.panel_wanted)

    def full(self):
        if self.stack.currentWidget() != self.editor:
            return
        on = not self.isFullScreen()
        if on:
            self.previous_size = self.isMaximized()
            self.showFullScreen()
        elif self.previous_size:
            self.showMaximized()
        else:
            self.showNormal()
        self.layout_mode()
        self.canvas.fit()

    def view(self):
        self.canvas.simple = self.simple
        self.canvas.original = not self.simple and self.orig.isChecked()
        self.canvas.compare = (
            self.split_btn.isChecked() if self.simple else self.compare.isChecked()
        )
        self.canvas.showmask = not self.simple and self.mask.isChecked()
        self.canvas.tool = "Pan" if self.simple else self.panel.tool.currentText()
        self.canvas.update()

    def detail_preview(self):
        if (
            self.proxy
            and self.mode == "Image"
            and not self.busy
            and self.canvas.scale >= 1
            and self.source is not None
        ):
            self.draw("redraw", limit=max(self.dimensions()))

    def zoom_label(self):
        if (
            self.proxy
            and self.canvas.scale >= 1
            and not self.busy
            and self.mode == "Image"
        ):
            self.detail_timer.start()
        self.zoom.setText(f"{self.canvas.scale * 100:.0f}%")

    def select_tool(self, name):
        self.canvas.tool = name
        if name != "Pan":
            self.compare.setChecked(False)
            self.mask.setChecked(True)
            self.orig.setChecked(False)
            self.view()

    def region(self, box):
        self.stop_play()
        active = self.s.at_time(self.t) if self.mode == "Video" else self.s
        regions = [] if self.canvas.tool == "Select" else active.regions
        if not regions and not box[-1]:
            regions = [[0, 0, 1, 1, True]]
        if self.mode == "Video":
            corrections = [
                entry for entry in self.s.corrections if abs(entry[0] - self.t) > 0.0001
            ]
            corrections.append([self.t, regions + [box]])
            self.apply(replace(self.s, corrections=sorted(corrections)))
        else:
            self.apply(replace(self.s, regions=regions + [box]))

    def clear_mask(self):
        self.panel.tool.setCurrentIndex(0)
        self.mask.setChecked(False)
        self.view()
        self.apply(replace(self.s, regions=[], corrections=[]))

    def message(self, text):
        self.state.setText(text)
        self.state.setToolTip(text)
        self.live_badge.setText(text)

    def error(self, text):
        self.message("CHECK SETTINGS")
        dialog = QMessageBox(self)
        dialog.setWindowTitle("DITHER")
        dialog.setTextFormat(Qt.PlainText)
        dialog.setText("Couldn’t finish that operation")
        dialog.setInformativeText(text[:500])
        dialog.exec()

    def pick(self, title, filters):
        self.sync_tabs()
        path = QFileDialog.getOpenFileName(self, title, "", filters)[0]
        if path:
            self.open_file(path)

    def image(self):
        self.pick(
            "Open image",
            "Images (*.png *.jpg *.jpeg *.webp *.tif *.tiff *.bmp *.avif);;All files (*)",
        )

    def movie(self):
        self.pick(
            "Open video",
            "Videos (" + " ".join("*." + e for e in MOVIES) + ");;All files (*)",
        )

    def open_any(self):
        self.pick("Open image or video", "Media files (*)")

    def dragEnterEvent(self, e):
        if any(u.isLocalFile() for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        for url in e.mimeData().urls():
            if url.isLocalFile():
                self.open_file(url.toLocalFile())
                break

    def sync_tabs(self):
        for name, b in self.tabs.items():
            b.setChecked(self.mode == name)

    def leave(self):
        if self.isFullScreen():
            self.full()
        self.stop_play()
        self.proxy = False
        self.detail_timer.stop()
        self.debounce.stop()
        self.save_timer.stop()
        self.camera_bar.stop()
        self.automatic = self.manual = self.rendered = None
        self.panel.setEnabled(True)
        self.reviewing = self.loading = False
        self.prepare_row.hide()
        self.quick_note.hide()
        self.split_btn.setChecked(False)
        self.t = self.duration = 0
        self.seek.setValue(0)
        self.timecode.clear()
        self.canvas.clear()
        self.store.data.pop("recover", None)
        self.store.save()

    def landing(self):
        if self.jobs.exporting:
            self.note("Finish or cancel the save first")
            self.message("Finish or cancel export first")
            return
        self.leave()
        self.path = None
        self.stack.setCurrentWidget(self.home)

    def prepare(self, mode, path=None):
        self.leave()
        self.mode = mode
        self.path = path
        self.s = self.defaults()
        self.fresh = True
        self.source_label.setText("")
        self.grid.setText("")
        self.device.setText("")
        self.sync_tabs()
        self.stack.setCurrentWidget(self.editor)
        self.info.setText(path.name if path else "Camera")
        self.info.setToolTip(path.name if path else "")
        self.transport.setVisible(mode == "Video")
        self.camera_bar.setVisible(mode == "Camera")
        self.panel.tool.setCurrentIndex(0)
        self.change_key = ""
        for b in (self.compare, self.orig, self.mask):
            b.setChecked(False)
        self.view()
        self.back.clear()
        self.forward.clear()
        self.layout_mode()
        self.refresh()

    def camera(self):
        if self.jobs.exporting:
            return self.error("Finish or cancel the save before switching media.")
        if self.mode == "Camera" and self.camera_bar.cap:
            self.sync_tabs()
            return
        self.prepare("Camera")
        self.s.profile = "Performance"
        self.refresh()
        self.camera_bar.scan()
        self.canvas.hint = "Choose your camera below, then start capture."
        self.message("CAMERA OFF")
        self.live_controls()
        if self.simple:
            self.camera_bar.start_simple()

    def open_file(self, path, recovered=None):
        if self.jobs.exporting:
            return self.error("Finish or cancel the save before switching media.")
        path = Path(path)
        if not path.is_file():
            self.error("This file could not be found. Open it from its current folder.")
            return
        self.prepare("Video" if path.suffix[1:].lower() in MOVIES else "Image", path)
        self.restore = recovered
        self.canvas.hint = (
            "Preparing your artwork…" if self.simple else "Decoding and analyzing…"
        )
        if self.store.data["motion"]:
            self.canvas.pulse.start()
        self.loading = True
        self.panel.setEnabled(False)
        if self.simple and self.mode == "Video":
            self.prepare_row.show()
            self.convert_bar.show()
            self.convert_bar.setRange(0, 0)
            self.cancel_movie.show()
            self.cancel_movie.setEnabled(True)
            self.retry_movie.hide()
            self.prepare_text.setText("Analyzing video…")
        self.draw("load", path)

    def dimensions(self):
        return (
            self.s.target(*self.source.shape[:2][::-1])
            if self.source is not None
            else (1920, 1080)
        )

    def refresh(self):
        self.panel.sync()
        self.undo_btn.setEnabled(bool(self.back))
        self.redo_btn.setEnabled(bool(self.forward))
        d = self.jobs.draft
        running = d and not (d.ready or d.cancel.is_set() or d.error)
        self.export_btn.setEnabled(
            self.source is not None and not self.jobs.exporting and not running
        )
        self.simple_mode.setEnabled(not self.jobs.exporting)
        self.lightbar.sync()
        self.split_btn.setEnabled(self.source is not None)

    def apply(self, settings, key=None):
        if settings == self.s:
            return
        now = time.monotonic()
        if not key or key != self.change_key or now - self.change_time > 0.45:
            self.back = (self.back + [self.s])[-80:]
        self.change_key = key
        self.change_time = now
        self.s = settings
        self.forward.clear()
        self.update_settings()

    def update_settings(self):
        self.refresh()
        self.fresh = False
        self.debounce.start()
        self.save_timer.start()

    def undo(self):
        if not self.simple and self.back:
            self.forward.append(self.s)
            self.s = self.back.pop()
            self.change_key = ""
            self.update_settings()

    def redo(self):
        if not self.simple and self.forward:
            self.back.append(self.s)
            self.s = self.forward.pop()
            self.update_settings()

    def reset(self):
        self.apply(self.defaults())

    def optimize(self):
        if self.source is not None:
            self.stop_play()
            self.draw("auto")

    def redraw(self):
        if self.source is not None and self.mode != "Camera":
            self.draw("redraw")

    def draw(self, action, source=None, seek=None, limit=1800):
        if (
            action in ("step", "seek")
            and self.mode == "Video"
            and self.simple
            and self.finished_movie()
        ):
            self.review(seek)
            return
        self.reviewing = False
        if source is None and self.source is None:
            return
        self.busy = True
        if self.mode != "Camera" and not self.playing:
            self.message("RENDERING")
            self.lightbar.sync()
            if self.mode == "Image" and self.canvas.zoom >= 1 and action == "redraw":
                limit = max(self.dimensions())
        self.jobs.submit(
            self.mode,
            self.source if source is None else source,
            self.s,
            action,
            seek,
            limit,
        )

    def show_preview(self, data):
        if data["key"] != self.jobs.generation:
            return
        self.busy = False
        if data.get("action") == "load":
            self.loading = False
            self.canvas.pulse.stop()
            self.panel.setEnabled(True)
        if "error" in data:
            if self.mode == "Camera":
                self.camera_bar.stop()
            self.stop_play()
            self.error(data["error"])
            if data["action"] == "load":
                self.landing()
            return
        if data.get("end"):
            self.stop_play()
            self.t = self.duration
            self.seek.setValue(10000)
            return
        action = data["action"]
        if action == "review":
            self.canvas.img = data["image"]
            self.canvas.canvas = (data["image"].width(), data["image"].height())
            self.canvas.update()
            self.show_time(*data["movie"])
            return
        self.rendered = data["settings"]
        self.source = data["src"]
        self.pixels = data["pixels"]
        self.proxy = data["proxy"]
        self.canvas.img = data["image"]
        if action == "load" and self.store.data["motion"]:
            effect = QGraphicsOpacityEffect(self.canvas)
            self.canvas.setGraphicsEffect(effect)
            self.fade = QPropertyAnimation(effect, b"opacity", self)
            self.fade.setDuration(155)
            self.fade.setStartValue(0.35)
            self.fade.setEndValue(1.0)
            self.fade.finished.connect(lambda: self.canvas.setGraphicsEffect(None))
            self.fade.start()
        self.canvas.source = data["original"]
        self.canvas.mask = data["mask"]
        self.canvas.canvas = data["wh"]
        self.canvas.update()
        if action in ("load", "auto"):
            if action == "load" or (
                self.mode == "Camera" and (not self.automatic or self.simple)
            ):
                self.automatic = data["settings"]
            if action == "auto" and self.mode != "Camera":
                self.back.append(self.s)
                self.forward.clear()
            self.s = data["settings"]
            self.fresh = False
            if self.path and self.store.data["remember"]:
                self.store.data["recent"] = list(
                    dict.fromkeys([str(self.path), *self.store.data["recent"]])
                )[:8]
            self.refresh()
            if action == "load" and self.restore:
                if self.simple:
                    self.manual = (self.restore, [], [])
                else:
                    self.s = self.restore
                    self.update_settings()
                self.restore = None
            self.save_timer.start()
        w, h = self.source.shape[:2][::-1]
        a, b = data["wh"]
        self.source_label.setText(f"{w}×{h}   →   {a}×{b}")
        x, y = data["grid"]
        self.grid.setText(f"{x}×{y} cells" + ("  ·  proxy" if data["proxy"] else ""))
        self.device.setText(
            data["device"]
            .replace("NVIDIA GeForce ", "GPU  ·  ")
            .replace("Intel(R) ", "")[:26]
        )
        self.message(
            f"{data['ms']:.0f} ms"
            if not data["missing"]
            else "Skipped unavailable glyphs"
        )
        if self.mode == "Camera":
            self.camera_bar.deliver(data)
            self.export_btn.setEnabled(not self.jobs.exporting)
        if data["movie"]:
            self.show_time(*data["movie"])
            if action == "load" and self.simple:
                self.ensure_movie()
        if self.simple and self.mode == "Image":
            self.lightbar.sync()

    def show_time(self, t, duration, fps, interval):
        self.interval = interval
        self.t, self.duration, self.fps = t, duration, fps
        if self.simple:
            self.timecode.setText(f"{clock(t)} / {clock(duration)}")
        else:
            self.timecode.setText(
                f"{clock(self.t)} / {clock(self.duration)}   {self.fps:.2f} fps"
            )
        if not self.seek.isSliderDown():
            self.seek.setValue(int(self.t / max(0.01, self.duration) * 10000))
        if self.playing:
            self.play_timer.start(
                max(
                    0,
                    int(
                        1000
                        * (self.t - self.play_origin + self.interval - time.monotonic())
                    ),
                )
            )

    def play(self):
        if self.simple and not self.finished_movie():
            return
        if self.mode != "Video" or self.source is None:
            return
        if self.playing:
            self.stop_play()
            return
        self.playing = True
        self.play_btn.setIcon(icon("pause"))
        ended = self.t >= self.duration - 0.001
        start = 0 if ended else self.t
        when = time.monotonic()
        self.play_origin = start - when
        self.sound.play(self.jobs.draft.path if self.simple else self.path, start, when)
        if ended:
            self.draw("seek", seek=0)
        else:
            self.play_timer.start(max(1, round(1000 * self.interval)))

    def advance(self):
        if self.playing:
            at = self.play_origin + time.monotonic()
            self.draw(
                "step", seek=None if self.simple or self.s.corrections else at - 0.03
            )

    def stop_play(self):
        self.play_timer.stop()
        self.sound.stop()
        self.playing = False
        self.play_btn.setIcon(icon("play"))

    def scrub(self):
        self.stop_play()
        self.draw("seek", seek=self.duration * self.seek.sliderPosition() / 10000)

    def seek_action(self, action):
        if (
            not self.seek.isSliderDown()
            and self.source is not None
            and self.mode == "Video"
        ):
            self.scrub()

    def step(self, direction):
        self.stop_play()
        if direction > 0:
            self.draw("step")
        else:
            self.draw("seek", seek="previous")

    def export(self):
        if self.source is None or self.jobs.exporting:
            return
        if self.simple:
            return self.simple_save()
        if not self.export_btn.isEnabled():
            return
        self.stop_play()
        movie = self.mode == "Video"
        source = self.path if movie else self.source
        s = self.s
        dlg = ExportDialog(self, movie)
        if not dlg.exec():
            return
        ext = dlg.format.currentText().lower()
        stem = self.path.stem if self.path else "Camera"
        dst = QFileDialog.getSaveFileName(
            self, "Save artwork", f"{stem} - Dither.{ext}", f"{ext.upper()} (*.{ext})"
        )[0]
        if not dst:
            return
        path = Path(dst)
        if path.suffix.lower() != "." + ext:
            self.error(f"Choose a filename ending in .{ext}.")
            return
        if self.path and path.resolve() == self.path.resolve():
            self.error("Choose an output file different from your source.")
            return
        self.export_btn.setEnabled(False)
        self.manage.show()
        self.gauge.setRange(0, 1000 if movie else 0)
        self.gauge.setValue(0)
        self.remaining.setText("Preparing export…")
        self.pause.setVisible(movie)
        self.pause.setText("Pause")
        self.started = time.monotonic()
        self.jobs.save(path, source, s, dlg.options(), movie)
        self.refresh()

    def pause_export(self):
        if self.jobs.paused.is_set():
            self.jobs.paused.clear()
            self.pause.setText("Pause")
            self.started += time.monotonic() - self.halted
        else:
            self.jobs.paused.set()
            self.pause.setText("Resume")
            self.halted = time.monotonic()

    def progress(self, p):
        self.gauge.setValue(round(p * 1000))
        left = (time.monotonic() - self.started) * (1 - p) / max(p, 0.001)
        self.remaining.setText(f"{p * 100:.1f}%    {clock(left)} left")

    def written(self, result):
        self.jobs.exporting = False
        self.manage.hide()
        self.refresh()
        self.layout_mode()
        status, path, detail = result
        if status == "error":
            self.error(detail)
        elif status == "ok":
            self.message(f"Saved {path.name}   /   {detail}")
            if self.simple:
                self.note("Saved " + path.name)
        else:
            self.message("Export cancelled")

    def save_preset(self):
        name, ok = QInputDialog.getText(self, "Save preset", "Preset name")
        name = name.strip()
        if not ok or not name:
            return
        self.store.data["presets"][name] = replace(
            self.s, regions=[], corrections=[]
        ).data()
        self.store.save()
        self.refresh()

    def preset(self, index):
        if index:
            data = self.store.data["presets"][self.panel.presets.itemText(index)]
            self.apply(
                replace(
                    Settings.load(data),
                    regions=self.s.regions,
                    corrections=self.s.corrections,
                    gpu=self.s.gpu,
                    transparent=self.mode == "Image" and data.get("transparent", False),
                )
            )

    def recents(self):
        m = QMenu(self)
        for path in self.store.data["recent"]:
            m.addAction(
                Path(path).name, lambda checked=False, p=path: self.open_file(p)
            )
        if not m.actions():
            m.addAction(
                "Enable recent files in Preferences"
                if not self.store.data["remember"]
                else "No recent files"
            ).setEnabled(False)
        m.addSeparator()
        m.addAction("Preferences…", self.settings)
        m.exec(self.home.recents.mapToGlobal(self.home.recents.rect().bottomLeft()))

    def persist(self):
        if (
            self.path
            and self.source is not None
            and self.store.data.get("recovery", True)
        ):
            saved = self.manual[0] if self.simple and self.manual else self.s
            self.store.data["recover"] = [str(self.path), saved.data()]
        self.store.save()

    def recover(self):
        data = self.store.data.pop("recover", None)
        if (
            data
            and QMessageBox.question(
                self,
                "Restore session",
                "Reopen the unfinished edit from the last session?",
            )
            == QMessageBox.Yes
        ):
            self.open_file(data[0], Settings.load(data[1]))
        self.store.save()

    def settings(self):
        if self.simple and self.stack.currentWidget() == self.editor:
            return
        d = QDialog(self)
        d.setWindowTitle("Preferences")
        d.setMinimumWidth(415)
        v = layout(d, True, 12, 24)
        v.addWidget(label("Preferences", "title"))
        checks = {}
        for key, name in [
            ("gpu", "Use OpenCL when available"),
            ("models", "Use local people models by default"),
            ("motion", "Animate the landing artwork"),
            ("remember", "Keep up to eight recent file paths"),
            ("recovery", "Keep a recovery path and settings until clean exit"),
        ]:
            cb = QCheckBox(name)
            cb.setChecked(self.store.data.get(key, True))
            checks[key] = cb
            v.addWidget(cb)

        def clear():
            self.store.data["recent"] = []
            self.store.save()
            wipe.setText("Cleared")

        wipe = button("Clear recent files", slot=clear, kind="box")

        def remove():
            keys = list(self.store.data["presets"])
            if keys:
                name, ok = QInputDialog.getItem(
                    d, "Remove preset", "Preset", keys, 0, False
                )
                if ok:
                    self.store.data["presets"].pop(name, None)
                    self.store.save()
                    self.panel.sync()

        v.addWidget(row(wipe, button("Remove preset", slot=remove, kind="box"), None))
        v.addWidget(
            label(
                "Ctrl+O   Open     Ctrl+E   Export     O   Hold original\nF11   Fullscreen     0   Fit     1   Actual size",
                "tech",
            )
        )
        v.addWidget(
            row(
                None,
                button("Cancel", slot=d.reject),
                button("Apply", slot=d.accept, kind="primary"),
            )
        )
        if d.exec():
            data = self.store.data
            data.update({key: cb.isChecked() for key, cb in checks.items()})
            if not data["remember"]:
                data["recent"] = []
            if not data["recovery"]:
                data.pop("recover", None)
            self.store.save()
            self.home.sculpture.resume()
            self.apply(replace(self.s, gpu=data["gpu"], models=data["models"]))

    def changeEvent(self, e):
        if e.type() == QEvent.WindowStateChange and hasattr(self, "home"):
            self.home.sculpture.resume()
        super().changeEvent(e)

    def closeEvent(self, e):
        if (
            self.jobs.exporting
            and QMessageBox.question(
                self, "Cancel export", "Cancel the current export and exit?"
            )
            != QMessageBox.Yes
        ):
            e.ignore()
            return
        self.leave()
        self.sound.close()
        self.jobs.shutdown()
        e.accept()
