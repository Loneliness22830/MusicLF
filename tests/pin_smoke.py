"""Перевірка входу через справжнє вікно Qt на тимчасовому профілі."""
import os
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt, QUrl
from PySide6.QtGui import QFontDatabase, QWindow
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def run(folder):
    src = Path(__file__).resolve().parents[1] / "src"
    native = src / "native"
    sys.path[:0] = [str(native), str(src)]
    os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software", MLF_ACCOUNT_DIR=str(folder))
    import poster
    import tgbot_lite

    poster.BASE, poster.QUEUE, poster.DONE = folder, folder / "queue", folder / "done"
    tgbot_lite.install()
    import appsettings
    import bridge
    import looks
    import secretbox

    app = QApplication([])
    for font in (native / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(font))
    appsettings.put(pin_hash=secretbox.pin_hash("0428"), mode_follow=False, auto_mode=False, look="pulse")
    original = bridge.info
    bridge.info = lambda: dict(original(), setup=False, news=[], start="settings", memory=False, upd=None)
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
    other=QWindow();other.resize(200,160)

    def until(condition):
        deadline = time.monotonic() + 8
        while not condition():
            assert time.monotonic() < deadline, warnings
            app.processEvents()
            time.sleep(.01)

    def children(item):
        for child in item.childItems():
            yield child
            yield from children(child)

    def key(text):
        for c in text:
            QTest.keyClick(win, getattr(Qt, "Key_" + c))

    def click(label):
        button = next(x for x in children(screen) if x.objectName() == "pinKey_" + label)
        point = button.mapToScene(QPointF(button.width()/2, button.height()/2)).toPoint()
        QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, point)

    try:
        screen = win.findChild(QQuickItem, "pinScreen")
        field = win.findChild(QQuickItem, "pinInput")
        until(field.hasActiveFocus)
        assert win.property("locked")
        art=win.findChild(QQuickItem,"lockArtwork")
        until(lambda:art.property("spinning"))
        other.show();other.requestActivate()
        until(lambda:not win.property("animationActive") and not art.property("spinning"))
        assert win.property("locked")
        win.requestActivate();until(lambda:art.property("spinning"))
        other.hide()
        for style in looks.LOOKS:
            for mode in ("light", "dark"):
                appsettings.put(look=style, mode=mode, lite_mode=mode == "light")
                backend.relook()
                app.processEvents()
                assert screen.property("moving") == (mode == "dark")
                assert not win.grabWindow().isNull()
        appsettings.put(look="pulse", ui_motion=False)
        backend.relook()
        assert not screen.property("moving")
        key("1A2")
        QTest.keyClick(win, Qt.Key_Return)
        assert screen.property("n") == 2 and not screen.property("ready")
        key("3456789012345")
        assert screen.property("n") == 12
        click("erase")
        assert screen.property("n") == 11
        QTest.keyClick(win, Qt.Key_Escape)
        assert screen.property("n") == 0
        appsettings.put(ui_motion=True)
        backend.relook()
        for i in range(5):
            key("0000")
            QTest.keyClick(win, Qt.Key_Return)
            until(lambda: not screen.property("busy"))
            assert screen.property("n") == 0 and win.property("locked")
            assert not win.findChild(QQuickItem, "nativeSettings")
        assert screen.property("wait") == 60
        click("0")
        key("0428")
        assert screen.property("n") == 0 and not field.isEnabled()
        until(lambda: screen.property("wait") < 60)
        # Прискорюємо лише час тестового профілю після перевірки відліку.
        bridge._PIN["wait"] = time.time() - 1
        screen.setProperty("wait", 1)
        until(field.hasActiveFocus)
        key("04")
        click("2")
        click("8")
        assert screen.property("ready")
        click("enter")
        until(lambda: not win.property("locked"))
        until(lambda: win.findChild(QQuickItem, "nativeSettings"))
        assert not warnings, warnings
        print("OK", len(looks.LOOKS), "styles, dark/light, reduced motion, keyboard, keypad, timeout, unlock")
    finally:
        other.close();other.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        backend._pool.waitForDone(4000)
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
