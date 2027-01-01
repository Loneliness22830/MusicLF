"""Windows media keys, only while the MusicLF deck owns a track.

Register only transport keys, not F-keys or system volume. If another
application owns a key, the normal focused-window shortcut is retained.
"""
import ctypes
import sys
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
KEYS = {
    0x4101: (0xB3, "toggle"),  # VK_MEDIA_PLAY_PAUSE
    0x4102: (0xB0, "next"),    # VK_MEDIA_NEXT_TRACK
    0x4103: (0xB1, "prev"),    # VK_MEDIA_PREV_TRACK
    0x4104: (0xB2, "stop"),    # VK_MEDIA_STOP
}


class MediaKeys(QAbstractNativeEventFilter):
    def __init__(self, callback, user32=None):
        super().__init__()
        self.callback = callback
        self.app = QCoreApplication.instance()
        self.user32 = user32
        self.registered = {}
        if user32 is None and sys.platform == "win32":
            try:
                self.user32 = ctypes.WinDLL("user32", use_last_error=True)
                self.user32.RegisterHotKey.argtypes = (
                    wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
                self.user32.RegisterHotKey.restype = wintypes.BOOL
                self.user32.UnregisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int)
                self.user32.UnregisterHotKey.restype = wintypes.BOOL
            except (AttributeError, OSError):
                self.user32 = None
        if self.app is not None and self.user32 is not None:
            self.app.installNativeEventFilter(self)
            self.app.aboutToQuit.connect(self.close)

    def set_active(self, active):
        if self.user32 is None:
            return []
        if active:
            for uid, (vk, action) in KEYS.items():
                if uid not in self.registered and self.user32.RegisterHotKey(None, uid, MOD_NOREPEAT, vk):
                    self.registered[uid] = action
        else:
            for uid in tuple(self.registered):
                self.user32.UnregisterHotKey(None, uid)
            self.registered.clear()
        return list(self.registered.values())

    def close(self):
        self.set_active(False)
        if self.app is not None and self.user32 is not None:
            self.app.removeNativeEventFilter(self)

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) not in (b"windows_dispatcher_MSG", b"windows_generic_MSG"):
            return False, 0
        msg = wintypes.MSG.from_address(int(message))
        action = self.registered.get(int(msg.wParam)) if msg.message == WM_HOTKEY else None
        if action is None:
            return False, 0
        self.callback(action)
        return True, 0
