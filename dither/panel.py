"""Shared editing model. All actions go through the same history and render path."""

import re
from dataclasses import replace
from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QLineEdit,
    QScrollArea,
    QSizePolicy,
    QWidget,
)

from .config import CUSTOM, PROFILES, SIZES, STYLES, Settings
from .ui import Combo, Number, Slide, button, icon, label, layout, row
from .video import Encode


class Panel(QScrollArea):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.setObjectName("panel")
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content.setStyleSheet("QWidget#inner { background:#151515; }")
        content.setObjectName("inner")
        self.setWidget(content)
        self.v = layout(content, True, 10, (16, 12, 16, 14))
        self.controls = {}
        self.lines = {}
        self.loading = False
        self.groups = {}
        self.default = Settings()
        self.presets = Combo(["Presets"])
        self.presets.activated.connect(host.preset)
        self.v.addWidget(
            row(
                self.presets,
                button(
                    "", "save", host.save_preset, "Save current settings as a preset"
                ),
                button("", "reset", host.reset, "Reset all adjustments"),
            )
        )
        self.v.addWidget(
            button(
                "  Auto Optimize",
                "spark",
                host.optimize,
                "Analyze this source and adjust tone, detail and density",
                "box",
            )
        )
        self.group("Rendering", True)
        self.chips("style", STYLES)
        self.choice("mode", "Mode", ["Pure ASCII", "Hybrid"])
        self.slider("hybrid", "Hybrid blend", 1, 60)
        self.choice("profile", "Quality", PROFILES)
        self.choice("custom_choice", "Library", ["Your text", *CUSTOM.keys()])
        self.text("custom", "Glyphs")
        self.group("Characters", True)
        self.choice("density", "Density", ["Medium", "Fine", "Ultra-fine", "Manual"])
        self.slider("columns", "Columns", 12, 1600)
        self.slider("size", "Font px", 0, 200)
        self.controls["size"][1].setSpecialValueText("Auto")
        self.choice("font", "Typeface", ["JetBrains Mono", "IBM Plex Mono"])
        self.slider("weight", "Weight", 100, 800)
        self.choice("typography", "Typography", ["Modern", "Terminal"])
        self.slider("tracking", "Letter gap", -20, 80)
        self.slider("leading", "Line gap", -20, 80)
        self.group("Colour & tone")
        self.choice(
            "color", "Colour", ["Original", "Grayscale", "Monochrome", "Custom"]
        )
        self.text("foreground", "Ink hex")
        self.slider("brightness", "Brightness", -80, 80)
        self.slider("contrast", "Contrast", 30, 180)
        self.slider("gamma", "Gamma", 45, 220)
        self.slider("saturation", "Saturation", 0, 180)
        self.slider("sharpness", "Sharpness", 0, 100)
        self.tick("invert", "Invert tones")
        self.group("Subject & detail")
        self.tick("models", "Local face and person models")
        self.slider("emphasis", "Emphasis", 0, 100)
        self.slider("edge", "Edges", 0, 100)
        self.slider("detail", "Detail", 0, 100)
        self.slider("denoise", "Denoise", 0, 100)
        self.slider("stability", "Stability", 0, 100)
        self.tick("isolate", "Isolate subject")
        self.tool = Combo(["Pan", "Select", "Add", "Subtract"])
        self.tool.currentTextChanged.connect(host.select_tool)
        self.section.addWidget(
            row(
                self.tool,
                button(
                    "Clear", "reset", host.clear_mask, "Return to automatic detection"
                ),
            )
        )
        helptext = label(
            "Click a colour or drag a rectangle. Use Add or Subtract to refine the mask.",
            "muted",
        )
        helptext.setWordWrap(True)
        self.section.addWidget(helptext)
        self.fields.extend(["regions", "corrections"])
        self.group("Background")
        self.choice("background", "Fill", ["Black", "Adaptive", "Source", "Custom"])
        self.text("backdrop", "Fill hex")
        self.slider("intensity", "Intensity", 0, 100)
        self.slider("simplify", "Simplify", 0, 100)
        self.tick("transparent", "Transparent character gaps")
        self.group("Canvas & wallpaper")
        self.sizes = Combo(["Source", *[f"{a} × {b}" for a, b in SIZES], "Custom"])
        self.sizes.currentIndexChanged.connect(self.resolution)
        self.section.addWidget(self.sizes)
        self.w = Number(1, 2147483647)
        self.h = Number(1, 2147483647)
        for number in (self.w, self.h):
            number.setFixedWidth(81)
            number.editingFinished.connect(partial(self.resize_canvas, number))
        self.lock = QCheckBox("Lock")
        self.lock.setToolTip("Keep the current canvas aspect ratio")
        self.section.addWidget(
            row(self.w, label("×", "muted"), self.h, None, self.lock)
        )
        self.fields += ["width", "height"]
        self.choice("fit", "Framing", ["Fit", "Fill", "Original ratio"])
        self.slider("padding", "Padding %", 0, 40)
        self.slider("x", "Horizontal", 0, 100)
        self.slider("y", "Vertical", 0, 100)
        self.v.addStretch()

    def group(self, title, opened=False):
        head = QWidget()
        head.setObjectName("section")
        h = layout(head, margin=(0, 5, 0, 0))
        group = QWidget()
        self.groups[title] = group
        self.section = layout(group, True, 7, (0, 0, 0, 4))
        self.fields = []
        toggle = button(
            title.replace("&", "&&"), "down" if opened else "right", kind="group"
        )

        def collapse():
            show = group.isHidden()
            group.setVisible(show)
            toggle.setIcon(icon("down" if show else "right"))

        toggle.clicked.connect(collapse)
        h.addWidget(toggle, 1)
        h.addWidget(
            button(
                "",
                "reset",
                partial(self.reset_section, self.fields),
                "Reset " + title.lower(),
            )
        )
        self.v.addWidget(head)
        self.v.addWidget(group)
        group.setVisible(opened)

    def reset_section(self, fields):
        self.host.apply(
            replace(
                self.host.s,
                **{
                    k: getattr(self.default, k)
                    for k in fields
                    if hasattr(self.default, k)
                },
            )
        )

    def add(self, key, line, *controls):
        self.section.addWidget(line)
        self.controls[key] = controls
        self.lines[key] = line
        self.fields.append(key)
        for c in controls:
            c.setAccessibleName(key)

    def choice(self, key, name, choices):
        box = Combo(choices)
        box.setMinimumWidth(137)
        box.currentTextChanged.connect(partial(self.change, key))
        self.add(key, row(label(name, "muted"), None, box), box)

    def text(self, key, name):
        edit = QLineEdit()
        edit.editingFinished.connect(lambda: self.change(key, edit.text()))
        self.add(key, row(label(name, "muted"), edit), edit)

    def tick(self, key, name):
        cb = QCheckBox(name)
        cb.toggled.connect(partial(self.change, key))
        self.add(key, cb, cb)

    def chips(self, key, choices):
        buttons = QButtonGroup(self)
        box = QWidget()
        h = layout(box, gap=1)
        for name in choices:
            b = button(
                name, slot=partial(self.change, key, name), kind="chip", toggle=True
            )
            b.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
            h.addWidget(b)
            buttons.addButton(b)
        self.add(key, box, *buttons.buttons())

    def slider(self, key, name, low, high):
        val = getattr(self.default, key)
        slider = Slide(low, high, val)
        n = Number(low, high, val)
        n.setFixedWidth(48)
        slider.valueChanged.connect(n.setValue)
        n.valueChanged.connect(slider.setValue)
        n.valueChanged.connect(partial(self.change, key))
        tag = label(name, "muted")
        tag.setFixedWidth(74)
        slider.setToolTip(f"{name}   /   Double-click to reset")
        self.add(key, row(tag, slider, n, gap=8), slider, n)

    def resolution(self, index):
        if self.loading:
            return
        selected = [(0, 0), *SIZES, self.host.dimensions()][index]
        self.host.apply(replace(self.host.s, width=selected[0], height=selected[1]))

    def resize_canvas(self, number):
        w, h = self.w.value(), self.h.value()
        if self.lock.isChecked():
            a, b = self.host.dimensions()
            if number == self.w:
                h = max(1, round(w * b / a))
            else:
                w = max(1, round(h * a / b))
        self.host.apply(replace(self.host.s, width=w, height=h))

    def change(self, key, value):
        if self.loading:
            return
        s = self.host.s
        if key == "custom_choice":
            if value not in CUSTOM:
                return
            key, value = "custom", CUSTOM[value]
        if key in ("backdrop", "foreground") and not re.fullmatch(
            "#[a-fA-F0-9]{6}", value
        ):
            self.host.error("Enter a colour as six hexadecimal digits after #.")
            self.sync()
            return
        data = {key: value}
        if key == "density" and value != "Manual":
            data.update(
                columns={"Medium": 112, "Fine": 192, "Ultra-fine": 320}[value], size=0
            )
        if key == "columns":
            data.update(density="Manual", size=0)
        if key == "size":
            data.update(density="Manual")
        if key == "background" and value == "Custom":
            data["intensity"] = 100
        self.host.apply(replace(s, **data), key)

    def sync(self):
        self.loading = True
        s = self.host.s
        for key, controls in self.controls.items():
            val = getattr(s, key, None)
            a = controls[0]
            if isinstance(a, Combo):
                if key == "custom_choice":
                    val = next(
                        (n for n, v in CUSTOM.items() if v == s.custom), "Your text"
                    )
                a.setCurrentText(val)
            elif isinstance(a, QLineEdit):
                a.setText(val)
            elif isinstance(a, QCheckBox):
                a.setChecked(val)
            elif isinstance(a, Slide):
                a.setValue(val)
                controls[1].setValue(val)
            else:
                for b in controls:
                    b.setChecked(b.text() == val)
        for k, visible in dict(
            custom=s.style == "Custom",
            custom_choice=s.style == "Custom",
            hybrid=s.mode == "Hybrid",
            weight=s.font == "JetBrains Mono" and s.style != "Braille",
            foreground=s.color == "Custom",
            font=s.style != "Braille",
            backdrop=s.background == "Custom",
            intensity=s.background != "Black",
            stability=self.host.mode != "Image",
            denoise=s.profile != "Performance",
            transparent=self.host.mode == "Image",
            columns=s.size == 0,
            saturation=s.color == "Original",
        ).items():
            self.lines[k].setVisible(visible)
        w, h = self.host.dimensions()
        self.w.setValue(w)
        self.h.setValue(h)
        self.h.setEnabled(s.fit != "Original ratio")
        self.sizes.setCurrentIndex(
            0
            if not s.width
            else SIZES.index((w, h)) + 1
            if (w, h) in SIZES
            else len(SIZES) + 1
        )
        self.presets.clear()
        self.presets.addItems(["Presets", *self.host.store.data["presets"]])
        self.loading = False


class ExportDialog(QDialog):
    def __init__(self, host, video):
        super().__init__(host)
        self.video = video
        self.host = host
        self.setWindowTitle("Export artwork")
        self.setMinimumWidth(420)
        self.v = layout(self, True, 13, 24)
        self.v.addWidget(label("Export video" if video else "Export artwork", "title"))
        w, h = host.dimensions()
        self.v.addWidget(
            label(
                f"{w} × {h}    /    {host.s.style.upper()}    /    {host.s.mode.upper()}",
                "tech",
            )
        )
        self.format = Combo(
            ["MP4", "WEBM", "GIF"] if video else ["PNG", "JPEG", "WEBP", "SVG", "TXT"]
        )
        self.v.addWidget(row(label("Format"), None, self.format))
        self.quality = Number(1, 100, 92)
        self.quality_row = row(
            label("Encoding quality" if video else "Quality / PNG compression"),
            None,
            self.quality,
        )
        self.v.addWidget(self.quality_row)
        self.audio = QCheckBox("Preserve audio")
        self.audio.setChecked(True)
        self.fps = Number(0, 240)
        self.fps.setSpecialValueText("Source")
        self.bitrate = Number(0, 1000000)
        self.bitrate.setFixedWidth(80)
        self.bitrate.setSpecialValueText("Auto")
        self.encoder = Combo(["Auto", "CPU", "Quick Sync", "NVENC"])
        self.encoder.setMinimumWidth(132)
        self.format.setMinimumWidth(132)
        self.fps.setFixedWidth(80)
        self.encrow = row(label("H.264 encoder"), None, self.encoder)
        self.rate = row(label("Bitrate · kb/s"), None, self.bitrate)
        if video:
            self.v.addWidget(self.encrow)
            self.v.addWidget(row(label("Frames per second"), None, self.fps))
            self.v.addWidget(self.rate)
            self.v.addWidget(self.audio)
        self.note = label("", "muted")
        self.note.setWordWrap(True)
        self.v.addWidget(self.note)
        self.go = button("Choose destination…", "export", self.accept, kind="primary")
        self.v.addWidget(row(None, button("Cancel", slot=self.reject), self.go))
        self.format.currentTextChanged.connect(self.sync)
        self.sync()

    def sync(self):
        ext = self.format.currentText()
        msg = {
            "TXT": "UTF-8 character grid only. Colours and spacing styles are lost.",
            "SVG": "Vector glyphs and cell fills. Dense grids can produce large files.",
            "MP4": "Source timing keeps variable frame intervals. Compatible AAC is copied. Other sound is converted to stereo AAC.",
            "GIF": "Limited palette and 10 ms timing. GIF is silent.",
            "JPEG": "Lossy compression. Requires an opaque background.",
            "PNG": "Lossless rendering. Compression affects file size and encoding time.",
            "WEBP": "Set quality to 100 for lossless WebP.",
        }.get(
            ext,
            "Source timing keeps variable frame intervals. Audio is encoded in stereo when present.",
        )
        blocked = False
        if self.host.s.mode == "Hybrid" and ext in ("TXT", "SVG"):
            msg += " Switch to Pure ASCII in Rendering first."
            blocked = True
        if self.host.s.transparent and ext == "JPEG":
            msg += " Turn off transparency in Background first."
            blocked = True
        self.note.setText(msg)
        self.go.setEnabled(not blocked)
        self.quality_row.setVisible(ext not in ("SVG", "TXT", "GIF"))
        if self.video:
            self.audio.setVisible(ext != "GIF")
            self.rate.setVisible(ext != "GIF")
            self.encrow.setVisible(ext == "MP4")

    def options(self):
        return Encode(
            self.quality.value(),
            self.audio.isChecked(),
            self.fps.value(),
            self.bitrate.value(),
            self.encoder.currentText(),
        )
