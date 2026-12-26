"""Opt-in UI acceptance runner. Uses local fixtures, never opens a camera."""

import json
import time

from PySide6.QtCore import QTimer

from .panel import ExportDialog
from .stills import export_image
from .video import Encode, export_movie


def verify(app, window, folder):
    folder.mkdir(exist_ok=True, parents=True)
    results = []
    window.sound.enabled = False

    def wait(condition=lambda: True, seconds=18):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            app.processEvents()
            if condition():
                for i in range(4):
                    app.processEvents()
                return
            time.sleep(0.012)
        raise RuntimeError("UI timeout")

    def shot(name, w=None):
        wait()
        target = w or window
        if not target.grab().save(str(folder / (name + ".png"))):
            raise RuntimeError("Screenshot failed")
        results.append(name)

    def modal(name):
        def take():
            current = app.activeModalWidget()
            if current:
                current.grab().save(str(folder / (name + ".png")))
                results.append(name)
                current.reject()

        QTimer.singleShot(180, take)

    window.resize(1300, 705)
    window.show()
    wait()
    window.change_mode(True)
    wait(lambda: abs(window.home.selector.pos) < 0.001)
    shot("landing")
    window.home.selector.group.button(1).click()
    wait(lambda: abs(window.home.selector.pos - 1) < 0.001)
    shot("landing-advanced")
    window.resize(800, 540)
    shot("landing-small")
    window.resize(1300, 705)
    window.home.selector.group.button(0).click()
    first_open = time.perf_counter()
    window.open_file(folder / "portrait.png")
    shot("simple-loading")
    wait(lambda: window.source is not None)
    (folder / "first-preview.json").write_text(
        json.dumps(
            {
                "seconds": round(time.perf_counter() - first_open, 3),
                "device": window.device.text(),
            }
        )
    )
    wait(
        lambda: (
            window.source is not None
            and not window.busy
            and window.canvas.graphicsEffect() is None
        )
    )
    assert window.simple and window.panel.isHidden() and window.bottom.isHidden()
    shot("simple-image")
    window.split_btn.click()
    shot("simple-compare")
    window.split_btn.click()
    window.full()
    shot("simple-fullscreen")
    window.full()
    window.resize(832, 546)
    shot("simple-small")
    window.resize(1300, 705)
    window.lightbar.advanced.click()
    original = window.source
    window.panel.controls["brightness"][1].setValue(18)
    wait(lambda: not window.debounce.isActive() and not window.busy)
    window.simple_mode.click()
    wait(lambda: not window.busy)
    window.lightbar.advanced.click()
    wait(lambda: not window.busy)
    assert window.s.brightness == 18 and window.source is original
    window.landing()
    window.change_mode(True)
    window.open_file(folder / "input.mp4")
    wait(
        lambda: (
            window.jobs.draft is not None
            and window.jobs.draft.fraction >= 0.10
            and window.canvas.graphicsEffect() is None
        ),
        60,
    )
    shot("simple-converting")
    wait(lambda: window.finished_movie() and not window.busy and window.reviewing, 60)
    shot("simple-video")
    window.play()
    wait(lambda: window.t > 0.18)
    window.stop_play()
    window.landing()
    # Explicit fixture injection. A verification run cannot acquire a camera.
    from . import live_ui
    from .stills import read_image

    previous = live_ui.devices, live_ui.Capture

    class Fixture:
        error = None

        def __init__(self, *args):
            self.img = read_image(folder / "portrait.png")

        def latest(self):
            return self.img

        def close(self):
            self.img = None

    try:
        live_ui.devices = lambda: [(0, "Fixture A"), (1, "Fixture B")]
        live_ui.Capture = Fixture
        window.camera()
        wait(lambda: window.pixels is not None)
        assert not window.camera_bar.rec and not window.camera_bar.virtual
        shot("simple-camera-simulated")
        window.resize(812, 540)
        shot("simple-live-small")
        window.change_mode(False)
        wait(lambda: window.camera_bar.frames > 1)
        shot("advanced-live-small")
        window.resize(1300, 705)
        window.change_mode(True)
        window.landing()
    finally:
        live_ui.devices, live_ui.Capture = previous
    window.change_mode(False)
    modal("preferences")
    window.settings()
    window.open_file(folder / "portrait.png")
    wait(lambda: not window.busy)
    assert window.source is not None
    if hasattr(window, "fade"):
        wait(lambda: window.canvas.graphicsEffect() is None)
    shot("image")
    window.panel.controls["style"][1].click()
    assert window.s.style == "Classic"
    window.undo()
    assert window.s.style == "Precision"
    window.redo()
    assert window.s.style == "Classic"
    window.undo()
    wait(lambda: not window.debounce.isActive() and not window.busy)
    window.compare.click()
    shot("comparison")
    window.compare.click()
    window.panel.sizes.setCurrentText("1080 × 1920")
    wait(lambda: not window.debounce.isActive() and not window.busy)
    assert window.dimensions() == (1080, 1920)
    shot("mobile")
    window.undo()
    wait(lambda: not window.debounce.isActive() and not window.busy)
    window.full()
    shot("fullscreen")
    window.full()
    window.resize(860, 550)
    shot("small")
    window.resize(1300, 705)
    dlg = ExportDialog(window, False)
    dlg.show()
    shot("export", dlg)
    dlg.reject()
    modal("error")
    window.open_file(folder / "nonexistent.png")
    export_image(folder / "still.png", window.source, window.s)
    window.open_file(folder / "input.mp4")
    wait(lambda: not window.busy)
    assert window.source is not None
    window.step(1)
    wait(lambda: not window.busy)
    assert window.t > 0
    if hasattr(window, "fade"):
        wait(lambda: window.canvas.graphicsEffect() is None)
    shot("video")
    window.play()
    wait(lambda: window.t > 0.3)
    window.stop_play()
    window.step(-1)
    wait(lambda: not window.busy)
    dlg = ExportDialog(window, True)
    dlg.show()
    shot("movie-export", dlg)
    dlg.reject()
    export_movie(
        folder / "converted.mp4", folder / "input.mp4", window.s, Encode(encoder="CPU")
    )
    window.camera()
    assert window.camera_bar.cap is None
    shot("camera")
    window.resize(826, 545)
    shot("camera-small")
    window.landing()
    window.close()
    (folder / "passed.json").write_text(json.dumps(results, indent=2))
    return 0
