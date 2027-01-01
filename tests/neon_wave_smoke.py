"""Перевірка вибору, збереження та зміни стилю у Qt. Запуск командою python tests/neon_wave_smoke.py."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt, QUrl
from PySide6.QtGui import QFontDatabase
from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine, QQmlExpression
from PySide6.QtQuick import QQuickWindow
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

    app = QApplication([])
    for font in (native / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(font))

    # Свіжий профіль, без Telegram та фонових завдань.
    appsettings.put(look="brut", mode="light", mode_follow=False, auto_mode=False, quiet_enabled=True)
    info = bridge.info()
    bridge.info = lambda: dict(info, setup=False, news=[], start="settings", memory=False, upd=None)
    bridge.rail = lambda: {"ok": False}
    backend = bridge.Bridge()
    engine = QQmlApplicationEngine()
    warnings = []
    engine.warnings.connect(lambda messages: warnings.extend(m.toString() for m in messages))
    engine.rootContext().setContextProperty("backend", backend)
    engine.addImportPath(str(native))
    engine.load(QUrl.fromLocalFile(str(native / "Main.qml")))
    window: QQuickWindow = engine.rootObjects()[0]
    window.resize(1350, 840)
    window.show()

    def until(condition):
        deadline = time.monotonic() + 12
        while not condition():
            assert time.monotonic() < deadline, (backend.theme["look"], warnings)
            app.processEvents()
            time.sleep(.01)

    def evaluate(code):
        expression = QQmlExpression(QQmlEngine.contextForObject(window), window, code)
        value, _ = expression.evaluate()
        assert not expression.hasError(), expression.error()
        return value

    def items(root):
        for child in root.childItems():
            if child.isVisible():
                yield child
                yield from items(child)

    def choose(name):
        def card():
            for item in items(window.contentItem()):
                if item.metaObject().className().startswith("LookCard"):
                    if item.property("m").get("k") == name:
                        return item
        until(card)
        tile = card()
        point = tile.mapToScene(QPointF(tile.width() / 2, tile.height() / 2))
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
        until(lambda: backend.theme["look"] == name and evaluate("pages.item.live.look") == name)
        assert json.loads(appsettings.SETTINGS_FILE.read_text(encoding="utf-8"))["look"] == name

    try:
        until(lambda: evaluate("pages.item && pages.item.live && !!pages.item.live.looks"))
        evaluate('pages.item.open("look")')
        choose("pulse")
        assert backend.theme["mode"] == "dark" and appsettings.load()["quiet_enabled"]
        assert not backend.picture().isNull()
        assert not evaluate("Theme.pulse")  # На сторінці налаштувань хвилі вимкнені.
        backend.openPage.emit("player")
        until(lambda: evaluate("pages.item && pages.item.loaded && Theme.pulse"))
        for mode in ("light", "dark"):
            appsettings.put(mode=mode, own_accent=mode == "light", accent="#00e4cb", lite_mode=mode == "light")
            backend.relook()
            assert evaluate("Theme.dark") == (mode == "dark")
            if mode == "light":
                assert backend.theme["own"] and backend.theme["lite"]
            window.resize(980, 640)
            app.processEvents()
            assert not window.grabWindow().isNull()
        for key in looks.LOOKS:
            appsettings.put(look=key)
            backend.relook()
            assert evaluate("Theme.look") == key
            app.processEvents()
        assert not warnings, warnings
        print("OK", len(looks.LOOKS), "styles, preview, saved choice, light/dark, custom accent and lite mode")
    finally:
        backend._pool.waitForDone(4000)
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
