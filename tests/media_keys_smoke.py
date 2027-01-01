"""Native key registration and actual QML player on an isolated profile."""
import ctypes
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
import time
import wave

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QUrl
from PySide6.QtQml import QQmlApplicationEngine, QQmlExpression
from PySide6.QtWidgets import QApplication

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path[:0] = [str(SRC / "native"), str(SRC)]


class MockUser32:
    def __init__(self):
        self.bound = {}
        self.fail = {0xB2}

    def RegisterHotKey(self, hwnd, uid, mod, vk):
        assert hwnd is None and mod == 0x4000
        if vk in self.fail:
            return False
        assert uid not in self.bound
        self.bound[uid] = vk
        return True

    def UnregisterHotKey(self, hwnd, uid):
        del self.bound[uid]
        return True


def run(folder):
    os.environ["MLF_ACCOUNT_DIR"] = str(folder)
    import poster
    import tgbot_lite
    poster.BASE, poster.QUEUE, poster.DONE = folder, folder / "queue", folder / "done"
    tgbot_lite.install()
    import bridge
    import mediakeys

    app = QApplication([])
    original = bridge.info
    bridge.info = lambda: dict(original(), setup=False, news=[], pin=False, start="today", memory=False, upd=None)
    bridge.rail = lambda: {"ok": False}
    br = bridge.Bridge()
    mocked = MockUser32()
    br._media_keys.close()
    br._media_keys = mediakeys.MediaKeys(br.mediaKey.emit, mocked)
    bridge.PLAY = folder / "play"
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", br)
    engine.addImportPath(str(SRC / "native"))
    engine.load(QUrl.fromLocalFile(str(SRC / "native/Main.qml")))
    win = engine.rootObjects()[0]
    win.show()

    def js(code):
        exp = QQmlExpression(engine.contextForObject(win), win, code)
        value, undef = exp.evaluate()
        assert not exp.hasError(), exp.error().toString()
        return value

    def until(check):
        deadline = time.monotonic() + 6
        while not check():
            assert time.monotonic() < deadline
            app.processEvents()
            time.sleep(.02)

    def key(uid, action):
        msg = mediakeys.wintypes.MSG()
        msg.message, msg.wParam = mediakeys.WM_HOTKEY, uid
        assert br._media_keys.nativeEventFilter(b"windows_dispatcher_MSG", ctypes.addressof(msg)) == (True, 0)
        app.processEvents()

    for k in (1, 2):
        with wave.open(str(folder / f"{k}.wav"), "wb") as f:
            f.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            f.writeframes(b"".join(struct.pack("<h", int(300*math.sin(2*math.pi*440*i/8000))) for i in range(80000)))
    assert not mocked.bound
    import json
    tracks = [{"u":QUrl.fromLocalFile(str(folder / f"{k}.wav")).toString(),"d":10,"name":str(k),"title":str(k),"artist":"Test","cover":""} for k in (1,2)]
    js(f"App.playList({json.dumps(tracks)}, 0, 'test')")
    until(lambda: win.property("mediaActive"))
    assert set(br.registeredMediaKeys) == {"toggle", "next", "prev"}
    br.setMediaKeysActive(True)   # registered keys not registered twice
    assert len(mocked.bound) == 3
    win.hide()
    br.set_shown(False)
    key(0x4102, "next")
    assert js("App.deck.at") == 1
    key(0x4103, "prev")
    assert js("App.deck.at") == 0
    key(0x4101, "toggle")
    until(lambda: not js("App.deck.playing"))
    key(0x4101, "toggle")
    until(lambda: js("App.deck.playing"))
    js("mediaCommand('stop')")
    until(lambda: not js("App.deck.playing"))
    js("App.deck.close()")
    until(lambda: not mocked.bound)
    assert not win.property("mediaActive")
    # Unregistered multimedia keys and unrelated messages are not swallowed.
    msg = mediakeys.wintypes.MSG()
    msg.message, msg.wParam = mediakeys.WM_HOTKEY, 0x4104
    assert br._media_keys.nativeEventFilter(b"windows_dispatcher_MSG", ctypes.addressof(msg)) == (False, 0)
    br._media_keys.close()
    br._pool.waitForDone()
    import memo
    memo.flush()
    app.processEvents()
    print("Media keys: mock Windows registration, hidden Qt deck navigation, pause/play and release passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-media-test-", ignore_cleanup_errors=True) as td:
        run(Path(td))
