"""Opt-in UI acceptance runner. Uses local fixtures, never opens a camera."""
import json
import time
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from .panel import ExportDialog
from .config import HOME
from .stills import export_image
from .video import export_movie,Encode

def verify(app,window,folder):
    folder.mkdir(exist_ok=True,parents=True)
    results=[]
    def wait(condition=lambda:True,seconds=18):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            app.processEvents()
            if condition():
                for i in range(4):app.processEvents()
                return
            time.sleep(.012)
        raise RuntimeError("UI timeout")
    def shot(name,w=None):
        wait()
        target=w or window
        if not target.grab().save(str(folder/(name+".png"))):
            raise RuntimeError("Screenshot failed")
        results.append(name)
    def modal(name):
        def take():
            current=app.activeModalWidget()
            if current:
                current.grab().save(str(folder/(name+".png")))
                results.append(name)
                current.reject()
        QTimer.singleShot(180,take)
    window.resize(1300,705)
    window.show()
    wait()
    shot("landing")
    modal("preferences")
    window.settings()
    window.open_file(folder/"portrait.png")
    wait(lambda:not window.busy)
    assert window.source is not None
    shot("image")
    window.panel.controls["style"][1].click()
    assert window.s.style=="Classic"
    window.undo()
    assert window.s.style=="Precision"
    window.redo()
    assert window.s.style=="Classic"
    window.undo()
    wait(lambda:not window.debounce.isActive() and not window.busy)
    window.compare.click()
    shot("comparison")
    window.compare.click()
    window.full()
    shot("fullscreen")
    window.full()
    window.resize(860,550)
    shot("small")
    window.resize(1300,705)
    dlg=ExportDialog(window,False)
    dlg.show()
    shot("export",dlg)
    dlg.reject()
    modal("error")
    window.open_file(folder/"nonexistent.png")
    export_image(folder/"still.png",window.source,window.s)
    window.open_file(folder/"input.mp4")
    wait(lambda:not window.busy)
    assert window.source is not None
    window.step(1)
    wait(lambda:not window.busy)
    assert window.t>0
    shot("video")
    dlg=ExportDialog(window,True)
    dlg.show()
    shot("movie-export",dlg)
    dlg.reject()
    export_movie(folder/"converted.mp4",folder/"input.mp4",window.s,Encode(encoder="CPU"))
    window.camera()
    assert window.camera_bar.cap is None
    shot("camera")
    window.landing()
    window.close()
    (folder/"passed.json").write_text(json.dumps(results,indent=2))
    return 0
