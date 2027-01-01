"""Без вікна, справжнього каналу й даних користувача. Запуск: python tests/settings_smoke.py."""
import json
import logging
import os
import sys
import tempfile
import time
import threading
from collections import Counter
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QUrl
from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine, QQmlExpression, QJSValue
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def check(folder):
    src = Path(__file__).resolve().parents[1] / "src"
    native = src / "native"
    sys.path[:0] = [str(src), str(native)]
    os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software", MLF_ACCOUNT_DIR=str(folder))
    import poster
    import tgbot_lite

    # Перед імпортом модулів, які запам'ятовують шляхи до settings.json, журналу й черги.
    poster.BASE, poster.QUEUE, poster.DONE = folder, folder / "queue", folder / "done"
    tgbot_lite.install()
    import appsettings
    import bridge
    import settingsstudio

    # Відповідь «записано» приходить пізніше, ніж «скинуто». Відтворюємо без випадкових затримок.
    first_saved, release = threading.Event(), threading.Event()
    handle = settingsstudio.handle

    def delayed(data):
        result = handle(data)
        if data.get("op") == "set" and data.get("key") == "quiet_enabled":
            first_saved.set()
            release.wait(15)
        return result

    settingsstudio.handle = delayed

    app = QApplication([])
    info = bridge.info()
    bridge.info = lambda: dict(info, setup=False, news=[], start="settings", upd=None)
    bridge.rail = lambda: {"ok": False}
    backend = bridge.Bridge()
    engine = QQmlApplicationEngine()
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
            if time.monotonic() > deadline:
                raise TimeoutError("Немає очікуваної відповіді від Qt")
            app.processEvents()
            time.sleep(.01)

    def read(code):
        expr = QQmlExpression(QQmlEngine.contextForObject(page), page, code)
        value, _ = expr.evaluate()
        assert not expr.hasError(), expr.error()
        return value.toVariant() if isinstance(value, QJSValue) else value

    try:
        until(lambda: win.findChild(QQuickItem, "nativeSettings"))
        page = win.findChild(QQuickItem, "nativeSettings")
        until(lambda: read("rows.length"))
        before = [c for s in read("schema") for c in s["cards"]]
        tabs = [p for g in read("layout.nav") for p in g["tabs"]]
        after = [c for p in tabs for c in p["cards"]]
        assert {s["id"] for s in read("schema")} <= {p["id"] for p in tabs}
        assert Counter(c["custom"] for c in before) == Counter(c["custom"] for c in after)
        keys = Counter(f["key"] for c in before for f in c["fields"])
        assert keys == Counter(f["key"] for c in after for f in c["fields"])
        assert Counter(read("rows.filter(r => !!r.field).map(r => r.field.key)")) == Counter(keys.keys())

        for tab in tabs:
            read(f'open({json.dumps(tab["id"])})')
            app.processEvents()
            assert read("cur.id") == tab["id"]
        read('openStatus(["warn", "PIN", "", "system"])')
        assert read("cur.id") == "security"
        for term, dest in [("резервні копії", "backup"), ("тихі години", "notify")]:
            QTest.keyClick(win, Qt.Key_F, Qt.ControlModifier)
            app.clipboard().setText(term)
            QTest.keyClick(win, Qt.Key_V, Qt.ControlModifier)
            until(lambda: read("find") == term)
            QTest.keyClick(win, Qt.Key_Return)
            until(lambda: read("cur.id") == dest and not read("listing"))

        assert read('requirement({show: "quiet_enabled"})') == "quiet_enabled"
        read('set("quiet_enabled", true)')
        until(first_saved.is_set)
        assert appsettings.load()["quiet_enabled"]
        read("showChanges()")
        assert read('hits.some(r => r.field && r.field.key === "quiet_enabled")')
        read('reset(["quiet_enabled"])')
        until(lambda: not appsettings.load()["quiet_enabled"] and read("pendingWrites") == 1)
        release.set()
        until(lambda: not read("pendingWrites") and not read("changed.length"))
        assert not read("vals.quiet_enabled")
        print(f"OK: {len(tabs)} сторінок, {len(after)} карток, {len(keys)} параметрів, пошук, запис і скидання")
    finally:
        release.set()
        backend._pool.waitForDone(5000)
        engine.deleteLater()
        app.sendPostedEvents(None, QEvent.DeferredDelete)
        logging.shutdown()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
