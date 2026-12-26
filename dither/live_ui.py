"""Explicit camera controls. Device enumeration alone never opens a feed."""

import time

import cv2 as cv
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QCheckBox, QFileDialog, QWidget

from .camera import NAME, Capture, LiveOutput, devices
from .ui import Combo, button, icon, layout, row


class CameraBar(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.cap = self.rec = self.virtual = None
        self.frames = 0
        self.fps = 0
        self.adaptive_limit = 1280
        self.tick = QTimer(self, interval=10)
        self.tick.timeout.connect(self.poll)
        body = layout(self, True, 5, (9, 5, 9, 6))
        self.inputs = Combo()
        self.inputs.setMinimumWidth(105)
        self.inputs.setMaximumWidth(300)
        self.inputs.currentTextChanged.connect(self.inputs.setToolTip)
        self.size = Combo(["1280 × 720", "640 × 480", "1920 × 1080"])
        self.size.setMinimumWidth(112)
        self.rate = Combo(["30 fps", "24 fps", "15 fps", "60 fps"])
        self.rate.setMinimumWidth(82)
        self.start = button("Start camera", "camera", self.toggle, kind="box")
        self.refresh = button("", "reset", self.scan, "Refresh available devices")
        self.device_row = row(
            self.inputs, self.refresh, self.size, self.rate, self.start
        )
        body.addWidget(self.device_row)
        self.format_row = row()
        body.addWidget(self.format_row)
        self.format_row.hide()
        self.compact = False
        self.mirror = QCheckBox("Mirror")
        self.adapt = QCheckBox("Adaptive")
        self.adapt.setChecked(True)
        self.adapt.setToolTip(
            "Adjust live render resolution to match the selected frame rate"
        )
        self.record = button(
            "Record",
            "record",
            self.record_toggle,
            "Record ASCII video without microphone audio",
        )
        self.snap = button(
            "Snapshot",
            "image",
            host.export,
            "Export a full-resolution still from the latest camera frame",
        )
        self.send = button(
            "DITHER Camera",
            "video",
            self.virtual_toggle,
            "Send rendered frames to the optional virtual camera",
        )
        body.addWidget(
            row(self.mirror, self.adapt, None, self.snap, self.record, self.send)
        )
        self.controls(False)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.width() < 630
        if compact != self.compact:
            self.compact = compact
            target = self.format_row if compact else self.device_row
            for widget in (self.size, self.rate, self.start):
                target.layout().addWidget(widget)
                widget.show()
            self.format_row.setVisible(compact)

    def controls(self, on):
        for b in (self.snap, self.record, self.send):
            b.setEnabled(on)
        for b in (self.size, self.rate, self.inputs, self.refresh):
            b.setEnabled(not on and not self.cap)

    def scan(self):
        self.inputs.clear()
        try:
            for index, name in devices():
                if name != NAME:
                    self.inputs.addItem(name, index)
        except Exception as e:
            self.host.error(str(e))
        if not self.inputs.count():
            self.inputs.addItem("No device")
        self.start.setEnabled(self.inputs.currentData() is not None)
        self.inputs.setToolTip(self.inputs.currentText())
        self.size.setToolTip(
            "Capture request and output resolution. The device can negotiate another input size."
        )
        self.rate.setToolTip("Requested capture and output cadence")

    def config(self):
        return tuple(map(int, self.size.currentText().split(" × "))), int(
            self.rate.currentText().split()[0]
        )

    def start_simple(self):
        if self.inputs.currentData() is None:
            self.host.canvas.hint = (
                "No camera found. Connect one, then choose Start Camera."
            )
            self.host.canvas.update()
            self.host.live_controls()
            return
        self.adapt.setChecked(True)
        self.toggle()
        self.host.live_controls()

    def switch(self):
        if self.rec or self.virtual:
            return
        if self.cap:
            index = (self.inputs.currentIndex() + 1) % max(1, self.inputs.count())
            self.stop()
            self.inputs.setCurrentIndex(index)
        else:
            self.scan()
        self.host.fresh = True
        self.host.automatic = None
        self.start_simple()

    def toggle(self):
        if self.cap:
            self.stop()
            return
        self.host.stop_play()
        if self.inputs.currentData() is None:
            return
        self.cap = Capture(self.inputs.currentData(), *self.config())
        self.controls(False)
        self.start.setText("Stop camera")
        self.start.setIcon(icon("stop"))
        self.host.canvas.hint = "Starting camera…"
        self.host.live_controls()
        self.host.canvas.update()
        self.host.message("CAMERA ON")
        self.tic = time.monotonic()
        self.frames = 0
        self.fps = 0
        self.tick.start()

    def record_toggle(self):
        if self.rec:
            self.rec.close()
            error = self.rec.error
            self.rec = None
            self.record.setText("Record")
            self.record.setIcon(icon("record"))
            self.host.live_controls()
            if error:
                self.host.error(error)
            return
        path = QFileDialog.getSaveFileName(
            self, "Record ASCII video", "Dither recording.mp4", "MP4 (*.mp4)"
        )[0]
        if path and self.cap and self.host.pixels is not None:
            self.rec = LiveOutput(*self.config(), self.host.pixels, path)
            self.record.setText("Stop recording")
            self.record.setIcon(icon("stop"))
            self.host.live_controls()

    def virtual_toggle(self):
        if self.virtual:
            self.virtual.close()
            error = self.virtual.error
            self.virtual = None
            self.send.setText("DITHER Camera")
            self.host.live_controls()
            if error:
                self.host.error(error)
            return
        self.virtual = LiveOutput(*self.config(), self.host.pixels)
        self.send.setText("Stop virtual")
        self.host.live_controls()

    def poll(self):
        if not self.cap:
            return
        if self.cap.error:
            error = self.cap.error
            self.stop()
            self.host.error(error)
            return
        if self.rec and self.rec.error:
            self.record_toggle()
        if self.virtual and self.virtual.error:
            self.virtual_toggle()
        if (
            self.host.busy
            or not self.cap
            or self.host.isMinimized()
            and not (self.virtual or self.rec)
        ):
            return
        frame = self.cap.latest()
        if frame is not None:
            if self.mirror.isChecked():
                frame = cv.flip(frame, 1)
            action = "auto" if self.host.source is None and self.host.fresh else "live"
            self.host.draw(
                action,
                frame,
                limit=self.adaptive_limit if self.adapt.isChecked() else 100000,
            )

    def deliver(self, data):
        self.frames += 1
        elapsed = time.monotonic() - self.tic
        self.controls(True)
        if self.host.simple:
            self.host.live_controls()
        if elapsed >= 1:
            self.fps = self.frames / elapsed
            target = self.config()[1]
            if self.fps < target * 0.73:
                self.adaptive_limit = max(640, self.adaptive_limit - 160)
            elif self.fps > target * 0.94:
                self.adaptive_limit = min(1600, self.adaptive_limit + 160)
            self.tic = time.monotonic()
            self.frames = 0
        for out in (self.virtual, self.rec):
            if out:
                out.latest = data["pixels"]
        status = f"CAMERA ON   {self.fps:.1f} fps"
        if self.rec:
            status += "   REC"
        if self.virtual:
            status += "   VIRTUAL ON" if self.virtual.ready else "   VIRTUAL WAITING"
        if self.host.simple:
            status = "Camera on"
            if self.rec:
                status += "    •    Recording"
            if self.virtual:
                status += (
                    "    •    Virtual camera live"
                    if self.virtual.ready
                    else "    •    Virtual camera waiting for an app"
                )
        self.host.message(status)

    def stop(self):
        self.tick.stop()
        if self.rec:
            self.record_toggle()
        if self.virtual:
            self.virtual_toggle()
        if self.cap:
            self.cap.close()
        self.cap = None
        self.start.setText("Start camera")
        self.start.setIcon(icon("camera"))
        self.controls(False)
        self.host.jobs.reset()
        self.host.busy = False
        self.host.source = self.host.pixels = None
        self.host.canvas.hint = (
            "Choose Start Camera to reconnect."
            if self.host.simple
            else "Choose your camera below, then start capture."
        )
        self.host.canvas.clear()
        self.host.zoom.setText("Fit")
        self.host.source_label.clear()
        self.host.grid.clear()
        self.host.device.clear()
        self.host.message("CAMERA OFF")
        self.host.export_btn.setEnabled(False)
        if self.host.simple:
            self.host.live_controls()
