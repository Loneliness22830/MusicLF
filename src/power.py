"""Живлення ноутбука: чи працює від батареї (тоді важкі фонові задачі відкладаються)."""
import os
import time

_CACHE = {"t": 0.0, "v": False}


def on_battery():
    """True — ноутбук від батареї (зарядка не підключена). Деінде / без даних — False."""
    if os.name != "nt":
        return False
    now = time.monotonic()
    if now - _CACHE["t"] < 60:
        return _CACHE["v"]
    value = False
    try:
        import ctypes

        class _SPS(ctypes.Structure):
            _fields_ = [("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte),
                        ("BatteryLifePercent", ctypes.c_byte), ("SystemStatusFlag", ctypes.c_byte),
                        ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]

        sps = _SPS()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(sps)):
            value = sps.ACLineStatus == 0  # 0 — від батареї, 1 — від мережі, 255 — невідомо
    except Exception:
        value = False
    _CACHE.update(t=now, v=value)
    return value


_BUSY = {"t": 0.0, "v": ""}


def _fullscreen():
    """Гра чи презентація на весь екран (Windows). -> пояснення або ""."""
    try:
        import ctypes

        state = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) != 0:
            return ""
        return {2: "відкрита програма на весь екран", 3: "запущена гра", 4: "режим презентації"}.get(state.value, "")
    except Exception:
        return ""


def _cpu_load(sample=0.5):
    """Завантаження процесора, % (Windows), або None."""
    try:
        import ctypes
        from ctypes import wintypes

        def times():
            i, k, u = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
            ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
            v = lambda ft: (ft.dwHighDateTime << 32) | ft.dwLowDateTime  # noqa: E731
            return v(i), v(k), v(u)

        i1, k1, u1 = times()
        time.sleep(sample)
        i2, k2, u2 = times()
        total = (k2 - k1) + (u2 - u1)  # kernel уже містить idle
        return 100.0 * (total - (i2 - i1)) / total if total else None
    except Exception:
        return None


def busy(limit=85):
    """100. Чи ПК зараз зайнятий (гра, повноекранна програма, процесор понад limit %). -> пояснення або "".
    Важкі фонові задачі (стиснення, перетворення відео, перевірка пісень наперед) тоді чекають."""
    if os.name != "nt":
        return ""
    now = time.monotonic()
    if now - _BUSY["t"] < 60:
        return _BUSY["v"]
    reason = _fullscreen()
    if not reason:
        load = _cpu_load()
        if load is not None and load >= limit:
            reason = f"процесор зайнятий на {load:.0f}%"
    _BUSY.update(t=now, v=reason)
    return reason


def polite_wait():
    """Чи треба відкласти важку фонову роботу: від батареї або ПК зайнятий (якщо це ввімкнено)."""
    if on_battery():
        return "від батареї"
    try:
        import appsettings as A

        if not A.load().get("polite_busy", True):
            return ""
    except Exception:
        pass
    return busy()
