import ctypes
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtGui import QColor, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from dither.config import ASSETS, HOME
from dither.studio import Studio
from dither.ui import QSS, Style


def run():
    HOME.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        handlers=[
            RotatingFileHandler(
                HOME / "diagnostics.log", maxBytes=250000, backupCount=2
            )
        ],
        format="%(asctime)s %(levelname)s %(message)s",
        level=logging.INFO,
    )
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
        "Dither.Studio.Desktop"
    )
    app = QApplication(sys.argv)
    app.setApplicationName("DITHER")
    app.setStyle(Style("Fusion"))
    q = app.palette()
    for role, value in [
        (QPalette.Window, "#111111"),
        (QPalette.Base, "#191919"),
        (QPalette.Button, "#202020"),
        (QPalette.Text, "#eeeeee"),
        (QPalette.WindowText, "#eeeeee"),
        (QPalette.ButtonText, "#eeeeee"),
        (QPalette.Highlight, "#eeeeee"),
        (QPalette.HighlightedText, "#111111"),
        (QPalette.Accent, "#cccccc"),
    ]:
        q.setColor(role, QColor(value))
    app.setPalette(q)
    QFontDatabase.addApplicationFont(str(ASSETS / "JetBrains.ttf"))
    app.setStyleSheet(QSS)
    window = Studio()
    if "--verify" in sys.argv:
        from dither.verify import verify

        return verify(app, window, Path(sys.argv[sys.argv.index("--verify") + 1]))
    window.show()
    if len(sys.argv) > 1 and Path(sys.argv[1]).is_file():
        window.open_file(sys.argv[1])
    return app.exec()


if __name__ == "__main__":
    sys.exit(run())
