"""Notes storage and main-window workflow on an isolated profile."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt, QUrl
from PySide6.QtGui import QFontDatabase
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def run(folder):
    src = Path(__file__).resolve().parents[1] / "src"
    native = src / "native"
    sys.path[:0] = [str(src), str(native)]
    os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                      MLF_ACCOUNT_DIR=str(folder))
    import poster
    poster.BASE, poster.QUEUE, poster.DONE = folder, folder / "queue", folder / "done"
    import tgbot_lite
    tgbot_lite.install()
    import appsettings
    import bridge
    import notes
    import backup
    import updater
    assert "notes.json" in updater.PROTECTED
    assert "notes" in appsettings._order(["today", "settings"], appsettings.PAGE_KEYS)
    initial = notes.handle({"op": "state"})
    assert initial["ok"] and len(initial["items"]) == 5
    assert initial["items"][0]["url"] == "https://telegra.ph/Music-LF--Pravila-kanalu-01-01"
    assert not notes.handle({"op": "save", "title": "Invalid", "url": "javascript:alert(1)"})["ok"]
    assert not notes.handle({"op": "save", "title": "Invalid", "url": "https://edit.telegra.ph/auth/test"})["ok"]
    assert not notes.handle({"op": "delete", "id": "rules"})["ok"]
    app = QApplication([])
    for font in (native / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(font))
    appsettings.put(start_page="notes", ui_motion=False, pin_hash="", mode_follow=False, auto_mode=False)
    info = bridge.info()
    assert any(x["key"] == "notes" for x in info["pages"])
    bridge.info = lambda: dict(info, setup=False, news=[], start="notes", memory=False, upd=None)
    bridge.rail = lambda: {"ok": False}
    backend = bridge.Bridge()
    engine = QQmlApplicationEngine()
    warnings = []
    engine.warnings.connect(lambda messages: warnings.extend(m.toString() for m in messages))
    engine.rootContext().setContextProperty("backend", backend)
    engine.addImportPath(str(native))
    engine.load(QUrl.fromLocalFile(str(native / "Main.qml")))
    win = engine.rootObjects()[0]
    win.resize(980, 640)
    win.show()
    win.requestActivate()

    def until(condition):
        deadline = time.monotonic() + 12
        while not condition():
            assert time.monotonic() < deadline, warnings
            app.processEvents()
            time.sleep(.01)

    def find(name):
        return win.findChild(QQuickItem, name)

    def click(name):
        button = find(name)
        assert button and button.isVisible() and button.isEnabled(), name
        point = button.mapToScene(QPointF(button.width()/2, button.height()/2)).toPoint()
        QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, point)
        app.processEvents()

    try:
        until(lambda: find("notesPage") and not find("notesPage").property("busy"))
        page = find("notesPage")
        assert page.property("sel") == "rules"
        click("notesAdd")
        assert page.property("editing")
        find("notesTitle").setProperty("text", "Тестовий запис")
        find("notesBody").setProperty("text", "Моя нотатка")
        find("notesUrl").setProperty("text", "https://example.com")
        app.processEvents()
        click("notesSave")
        until(lambda: not page.property("editing") and not page.property("busy"))
        ident = page.property("sel")
        assert ident != "rules" and len(notes.handle({"op": "state"})["items"]) == 6
        click("notesEdit")
        find("notesTitle").setProperty("text", "Оновлений запис")
        app.processEvents()
        click("notesSave")
        until(lambda: not page.property("editing") and not page.property("busy"))
        assert next(x for x in notes.handle({"op": "state"})["items"] if x["id"] == ident)["title"] == "Оновлений запис"
        click("notesPin")
        until(lambda: not page.property("busy"))
        assert next(x for x in notes.handle({"op": "state"})["items"] if x["id"] == ident)["pinned"]
        click("notesDelete")
        assert page.property("askDelete") and len(notes.handle({"op": "state"})["items"]) == 6
        click("notesConfirmDelete")
        until(lambda: not page.property("busy") and not page.property("askDelete"))
        assert len(notes.handle({"op": "state"})["items"]) == 5
        assert not win.grabWindow().isNull()
        import io, zipfile
        assert "notes.json" in zipfile.ZipFile(io.BytesIO(backup.build()[0])).namelist()
        for item in notes.handle({"op": "state"})["items"]:
            assert notes.handle({"op": "delete", "id": item["id"], "confirmed": True})["ok"]
        assert notes.handle({"op": "state"})["items"] == []
        notes.FILE.write_text("bad", encoding="utf-8")
        assert not notes.handle({"op": "save", "title": "New"})["ok"]
        assert notes.FILE.read_text() == "bad"
        assert not warnings, warnings
        print("OK: notes tab, create, edit, pin, confirmation, backup, persistence, unsafe links")
    finally:
        backend._pool.waitForDone(4000)
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-notes-") as folder:
        run(Path(folder))
