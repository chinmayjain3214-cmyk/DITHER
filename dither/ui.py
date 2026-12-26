"""Monochrome Qt primitives, vector icons and keyboard accessible controls."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QProxyStyle,
    QPushButton,
    QSlider,
    QSpinBox,
    QStyle,
    QVBoxLayout,
    QWidget,
)

PATHS = {
    "open": "M3 19V5h7l2 3h9v11Z M3 12h18",
    "image": "M3 4h18v16H3Z M3 17l6-6 5 5 2-2 5 5 M16 8a1 1 0 1 0 0 .1",
    "video": "M3 4h18v16H3Z M3 9h18 M9 4l-3 5 M16 4l-3 5 M21 5l-2 4",
    "camera": "M3 6h12v12H3Z M15 10l6-4v12l-6-4",
    "gear": "M4 6h16 M4 12h16 M4 18h16 M9 4v4 M15 10v4 M8 16v4",
    "clock": "M4 5v5h5 M4 10a8.5 8.5 0 1 1 1 7 M12 7v5l3 2",
    "undo": "M4 10h10q6 0 6 6v2 M9 5l-5 5 5 5",
    "redo": "M20 10H10q-6 0-6 6v2 M15 5l5 5-5 5",
    "export": "M12 15V3 M7 8l5-5 5 5 M4 14v6h16v-6",
    "fit": "M8 4H4v4 M16 4h4v4 M8 20H4v-4 M20 16v4h-4 M8 9h8v6H8Z",
    "full": "M9 4H4v5 M15 4h5v5 M4 15v5h5 M15 20h5v-5",
    "compare": "M12 3v18 M8 6H3v12h5 M16 6h5v12h-5",
    "reset": "M4 5v5h5 M4 10a8 8 0 1 1 .7 6",
    "spark": "M10 3Q10 12 2 13Q10 14 10 22Q11 14 19 13Q11 12 10 3Z M18 2v6 M15 5h6",
    "plus": "M5 12h14 M12 5v14",
    "minus": "M5 12h14",
    "right": "M5 12h14 M13 6l6 6-6 6",
    "down": "M6 9l6 6 6-6",
    "play": "M6 4l13 8-13 8Z",
    "pause": "M8 5v14 M16 5v14",
    "next": "M5 5l10 7-10 7Z M18 5v14",
    "prev": "M19 5L9 12l10 7Z M6 5v14",
    "mask": "M12 3a9 9 0 1 1-.01 0 M12 3v18 M12 8l4-4 M12 13l7-7 M12 18l9-9 M15 20l5-5",
    "panel": "M3 4h18v16H3Z M14 4v16",
    "save": "M5 3h14v18l-7-5-7 5Z",
    "close": "M6 6l12 12 M6 18L18 6",
    "eye": "M2 12Q12-2 22 12Q12 26 2 12Z M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "mouse": "M6 3l13 11h-6l3 6-3 1-3-6-4 4Z",
    "stop": "M6 6h12v12H6Z",
    "record": "M12 4a8 8 0 1 1-.01 0",
    "check": "M4 12l5 5 11-11",
    "cross": "M12 2v20 M2 12h20",
}


def icon(key, dark=False):
    svg = f'<svg width="24" height="24" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="{PATHS[key]}" stroke="{"#121212" if dark else "#dedede"}" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>'
    pm = QPixmap(48, 48)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pm.setDevicePixelRatio(2)
    return QIcon(pm)


def qimage(arr):
    return QImage(
        arr.data, arr.shape[1], arr.shape[0], arr.strides[0], QImage.Format_RGBA8888
    ).copy()


def layout(parent=None, vertical=False, gap=8, margin=0):
    box_layout = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    box_layout.setContentsMargins(
        *([margin] * 4 if isinstance(margin, int) else margin)
    )
    box_layout.setSpacing(gap)
    return box_layout


def row(*items, gap=6):
    w = QWidget()
    box_layout = layout(w, gap=gap)
    for a in items:
        if a is None:
            box_layout.addStretch()
        elif type(a) is int:
            box_layout.addSpacing(a)
        else:
            box_layout.addWidget(a)
    return w


def label(text, name=""):
    a = QLabel(text)
    a.setObjectName(name)
    a.setTextFormat(Qt.PlainText)
    return a


def button(text="", key="", slot=None, tip="", kind="flat", toggle=False):
    b = QPushButton(text)
    b.setObjectName(kind)
    b.setCheckable(toggle)
    b.setCursor(Qt.PointingHandCursor)
    if key:
        b.setIcon(icon(key, kind == "primary"))
        b.setIconSize(QSize(17, 17))
    if not text:
        b.setFixedSize(30, 30)
    if slot:
        b.clicked.connect(lambda checked=False: slot())
    if tip:
        b.setToolTip(tip)
    b.setAccessibleName(tip or text or key)
    return b


class Combo(QComboBox):
    def __init__(self, choices=()):
        super().__init__()
        self.addItems(choices)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(3)
        self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, e):
        e.ignore()

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setPen(QPen(QColor("#aaaaaa"), 1.3))
        x, y = self.width() - 14, self.height() // 2
        p.drawLine(x - 3, y - 1, x, y + 2)
        p.drawLine(x, y + 2, x + 3, y - 1)
        p.end()


class Number(QSpinBox):
    def __init__(self, low, high, value=0):
        super().__init__()
        self.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.setRange(low, high)
        self.setValue(value)
        self.setAlignment(Qt.AlignCenter)
        self.setKeyboardTracking(False)
        self.setFixedWidth(56)

    def wheelEvent(self, e):
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()


class Slide(QSlider):
    def __init__(self, low, high, default):
        super().__init__(Qt.Horizontal)
        self.setRange(low, high)
        self.default = default

    def mouseDoubleClickEvent(self, e):
        self.setValue(self.default)

    def wheelEvent(self, e):
        e.ignore()


class Style(QProxyStyle):
    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.SH_Slider_AbsoluteSetButtons:
            return Qt.LeftButton.value
        return super().styleHint(hint, option, widget, returnData)


QSS = """
* {font-family:"Segoe UI";font-size:13px;color:#e1e1e1;outline:0;selection-color:#080808;selection-background-color:#e0e0e0;}
QMainWindow,QDialog,QMessageBox,QMenu,QInputDialog {background:#101010;}
QWidget#studio,QWidget#landing {background:#090909}
QWidget#top {background:#121212;border-bottom:1px solid #2a2a2a;}
QWidget#bottom {background:#121212;border-top:1px solid #292929;}
QWidget#panel {background:#151515;border-left:1px solid #292929;}
QWidget#section {border-top:1px solid #303030;}
QLabel#muted,QCheckBox {color:#b9b9b9;font-size:12px}
QLabel#tech,QLabel#status,QLabel#kicker {font:11px "JetBrains Mono";color:#a8a8a8;}
QLabel#kicker {letter-spacing:1.8px;color:#c5c5c5}
QLabel#brand {font-weight:800;font-size:16px;letter-spacing:2px;color:#fafafa;}
QLabel#title {font-size:21px;font-weight:600;color:#f8f8f8}
QLabel#body {font-size:15px;color:#acacac}
QLabel#heading {font-weight:600;}
QPushButton {background:transparent;border:1px solid transparent;border-radius:5px;min-height:26px;padding:1px 7px;font-weight:500;}
QPushButton:hover,QToolButton:hover {background:#262626;color:white}
QPushButton:pressed {background:#363636}
QPushButton:checked {background:#303030;border-color:#484848;color:white}
QPushButton#box {background:#202020;border-color:#363636;padding:2px 9px}
QPushButton#box:hover {background:#2c2c2c;border-color:#555}
QPushButton#primary {background:#f3f3f3;color:#101010;font-weight:600;padding:2px 13px}
QPushButton#primary:hover {background:#d8d8d8;}
QPushButton#action,QPushButton#start {text-align:left;border-color:#303030;background:#161616;padding:9px 16px;font-size:14px;font-weight:600}
QPushButton#action:hover {background:#212121;border-color:#535353}
QPushButton#start {background:#f2f2f2;color:#0a0a0a}
QPushButton#start:hover {background:#dadada}
QPushButton#group {text-align:left;font-weight:600;padding:3px 1px}
QPushButton#chip {font-size:12px;padding:1px 5px;color:#b9b9b9}
QPushButton#chip:checked {background:#e1e1e1;color:#151515}
QPushButton#primary:disabled {background:#333;color:#aaa;}
QPushButton:disabled,QLabel:disabled,QCheckBox:disabled,QComboBox:disabled {color:#747474}
QComboBox,QSpinBox,QLineEdit {background:#202020;border:1px solid #353535;border-radius:4px;min-height:25px;padding:1px 6px;}
QComboBox {padding-right:18px;}
QComboBox::drop-down {width:0;border:none}
QComboBox QAbstractItemView,QMenu {background:#1e1e1e;border:1px solid #414141;selection-background-color:#404040;selection-color:white;padding:4px;}
QMenu::item {padding:6px 16px;}
QMenu::item:selected {background:#363636}
QSpinBox {font:12px "JetBrains Mono";padding:0;}
QSlider::groove:horizontal {height:3px;background:#3c3c3c;border-radius:1px}
QSlider::sub-page:horizontal {background:#c7c7c7;}
QSlider::handle:horizontal {width:11px;margin:-4px 0;background:#eeeeee;border-radius:5px}
QSlider::handle:horizontal:hover {background:#fff}
QCheckBox {spacing:8px;min-height:24px}
QCheckBox::indicator {width:12px;height:12px;border:1px solid #606060;border-radius:3px;background:#171717}
QCheckBox::indicator:checked {background:#eee;border:3px solid #444;width:8px;height:8px}
QScrollArea {background:transparent;border:none}
QScrollBar:vertical {background:transparent;width:6px;}
QScrollBar::handle:vertical {background:#484848;min-height:34px;border-radius:3px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
QPushButton:focus,QComboBox:focus,QSpinBox:focus,QLineEdit:focus,QCheckBox:focus,QSlider:focus {border:1px solid #bebebe}
QProgressBar {height:5px;max-height:5px;border:0;background:#333;}
QProgressBar::chunk {background:#ededed}
QToolTip {color:#eee;background:#222;border:1px solid #555;padding:4px;}
"""
