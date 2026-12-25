"""Вікно програми й трей: що показувати в меню трею, сповіщення Windows, пам'ять розміру й положення
вікна, гаряча клавіша Ctrl+Alt+M. Тут нічого не залежить від Streamlit — працює в процесі вікна."""
import json
import sys
import threading
from datetime import datetime, timedelta
from pathlib import Path

GEOM_FILE = "window.json"
SCHEDULE_FILE = "schedule.txt"
FMT = "%Y-%m-%d %H:%M"


# ---------------------------------------------------------------------
#  85. Меню трею з живою інформацією
# ---------------------------------------------------------------------
def next_post(base, now=None):
    """-> (час, назва) найближчого поста черги (прострочені до 6 год — теж) або None. Лише читає файли."""
    now = now or datetime.now()
    best = None
    queue = Path(base) / "queue"
    if not queue.is_dir():
        return None
    for folder in queue.iterdir():
        if not folder.is_dir() or not folder.name[:1].isdigit():
            continue
        try:
            dt = datetime.strptime((folder / SCHEDULE_FILE).read_text(encoding="utf-8").strip(), FMT)
        except (OSError, ValueError):
            continue
        if dt < now - timedelta(hours=6):
            continue
        if best is None or dt < best[0]:
            best = (dt, folder)
    if not best:
        return None
    dt, folder = best
    songs = sorted(p.stem for p in folder.glob("song*.mp3"))
    try:
        import stats

        title = stats.song_title(str(folder / "song1.mp3")) if (folder / "song1.mp3").exists() else ""
    except Exception:
        title = ""
    return dt, (title or (songs[0] if songs else f"пост {folder.name}"))


def next_post_text(base, now=None):
    now = now or datetime.now()
    nxt = next_post(base, now)
    if not nxt:
        return "Наступний пост: немає запланованих"
    dt, title = nxt
    day = {0: "", 1: "завтра "}.get((dt.date() - now.date()).days, dt.strftime("%d.%m "))
    return f"Наступний: {day}{dt:%H:%M} · {title}"[:64]


def paused():
    try:
        import appsettings as A

        return bool(A.load().get("paused"))
    except Exception:
        return False


def toggle_pause():
    """Пауза на сьогодні або зняти паузу (як кнопки в боковій панелі)."""
    import appsettings as A

    if A.load().get("paused"):
        A.put(paused=False, paused_until="")
    else:
        A.put(paused=True, paused_until=datetime.now().strftime("%Y-%m-%d"))


# ---------------------------------------------------------------------
#  86. Сповіщення Windows про події з журналу
# ---------------------------------------------------------------------
class EventWatcher:
    """Нові події з журналу (пост вийшов, помилка) з моменту запуску — для сповіщень Windows."""

    def __init__(self):
        self.seen = set(self._events())

    @staticmethod
    def _events():
        try:
            import applog

            return [(t, tone, text) for t, tone, text in applog.today_events(limit=50) if tone in ("ok", "bad")]
        except Exception:
            return []

    def new(self):
        out = [e for e in reversed(self._events()) if e not in self.seen]
        self.seen.update(out)
        return out


def notify_text(events):
    """Одне сповіщення на кілька подій (не засипати екран)."""
    if not events:
        return None
    bad = [e for e in events if e[1] == "bad"]
    title = "Music L.F. — помилка" if bad else "Music L.F."
    lines = [f"{t} {('⚠ ' if tone == 'bad' else '✓ ')}{text[:90]}" for t, tone, text in events[-3:]]
    if len(events) > 3:
        lines.insert(0, f"Подій: {len(events)}")
    return title, "\n".join(lines)


def notify_enabled():
    try:
        import appsettings as A

        return bool(A.load().get("win_notify", True))
    except Exception:
        return True


# ---------------------------------------------------------------------
#  87. Розмір і положення вікна
# ---------------------------------------------------------------------
def load_geometry(base, screens=None):
    """-> dict(width, height, [x, y]) з минулого разу. Якщо вікно опинилось би поза екранами
    (від'єднали монітор) — лише розмір, без положення."""
    try:
        g = json.loads((Path(base) / GEOM_FILE).read_text(encoding="utf-8"))
        w, h = int(g["width"]), int(g["height"])
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    out = {"width": max(960, min(w, 4000)), "height": max(640, min(h, 3000))}
    try:
        x, y = int(g["x"]), int(g["y"])
    except (KeyError, TypeError, ValueError):
        return out
    if screens:
        visible = any(s_x - 50 <= x <= s_x + s_w - 200 and s_y - 20 <= y <= s_y + s_h - 120
                      for s_x, s_y, s_w, s_h in screens)
        if not visible:
            return out
    out.update(x=x, y=y)
    return out


def save_geometry(base, **kw):
    path = Path(base) / GEOM_FILE
    try:
        cur = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cur = {}
    cur.update({k: int(v) for k, v in kw.items() if v is not None})
    try:
        path.write_text(json.dumps(cur), encoding="utf-8")
    except OSError:
        pass


def screens_of(webview):
    """[(x, y, ширина, висота)] моніторів (pywebview 4+), або [] — тоді положення не перевіряємо."""
    try:
        return [(int(getattr(s, "x", 0)), int(getattr(s, "y", 0)), int(s.width), int(s.height)) for s in webview.screens]
    except Exception:
        return []


# ---------------------------------------------------------------------
#  90. Ctrl+Alt+M — показати/сховати вікно з будь-якої програми (Windows)
# ---------------------------------------------------------------------
def global_hotkey(callback, key="M"):
    """Реєструє Ctrl+Alt+<key> у Windows. -> True, якщо вдалося. Без сторонніх бібліотек (ctypes)."""
    if sys.platform != "win32":
        return False
    ready = threading.Event()
    result = {"ok": False}

    def loop():
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        MOD_ALT, MOD_CONTROL, MOD_NOREPEAT, WM_HOTKEY = 0x0001, 0x0002, 0x4000, 0x0312
        result["ok"] = bool(user32.RegisterHotKey(None, 1, MOD_ALT | MOD_CONTROL | MOD_NOREPEAT, ord(key)))
        ready.set()
        if not result["ok"]:
            return
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            if msg.message == WM_HOTKEY:
                try:
                    callback()
                except Exception:
                    pass

    threading.Thread(target=loop, daemon=True, name="mlf-hotkey").start()
    ready.wait(2)
    return result["ok"]
