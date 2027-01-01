"""Пам'ять між запусками для дорогих перевірок файлів (теги пісень, ffprobe): ключ — шлях, розмір
і час зміни файлу, тож змінений файл перечитується сам. Файл cache.json біля програми; якщо він
зіпсується — просто починаємо з порожньої пам'яті."""
import atexit
from collections import OrderedDict
import json
import os
import threading
import time

from poster import BASE

FILE = BASE / "cache.json"
MAX_ITEMS = 20000
SAVE_EVERY = 10  # с: на диск — не частіше

_LOCK = threading.RLock()
_IO_LOCK = threading.Lock()
_DATA = None
_DIRTY = {"since": 0.0}


def _load():
    global _DATA
    if _DATA is None:
        try:
            data = json.loads(FILE.read_text(encoding="utf-8"))
            _DATA = OrderedDict(data) if isinstance(data, dict) else OrderedDict()
        except (OSError, ValueError):
            _DATA = OrderedDict()
    return _DATA


def key(kind, path):
    """Ключ для файлу: зміниться, щойно файл змінять (розмір чи час)."""
    import frame

    try:
        st = frame.stat(path)
    except OSError:
        return None
    return key_of(kind, path, st.st_size, st.st_mtime_ns)


def key_of(kind, path, size, mtime_ns):
    """Той самий ключ, коли розмір і час уже відомі."""
    return f"{kind}|{os.path.abspath(path)}|{size}|{mtime_ns}"


def raw(k):
    """Значення за готовим ключем (коли файл уже перевірено)."""
    with _LOCK:
        return _load().get(k)


def raw_put(k, value):
    with _LOCK:
        _store(k, value)


def get(kind, path):
    k = key(kind, path)
    if k is None:
        return None
    with _LOCK:
        return _load().get(k)


def put(kind, path, value):
    k = key(kind, path)
    if k is None:
        return
    with _LOCK:
        _store(k, value)


def _store(k, value):
    data = _load()
    data[k] = value
    # Constants in production; tolerate tests or extensions supplying a dict.
    if not isinstance(data, OrderedDict):
        global _DATA
        data = _DATA = OrderedDict(data)
    while len(data) > MAX_ITEMS:
        data.popitem(last=False)
    if not _DIRTY["since"]:
        _DIRTY["since"] = time.monotonic()
    # Never make an interactive request serialize and write the entire cache.
    _schedule_flush()


_TIMER = {"t": None}


def _schedule_flush():
    if _TIMER["t"] is None or not _TIMER["t"].is_alive():
        t = threading.Timer(SAVE_EVERY, _timer_flush)
        t.daemon = True
        _TIMER["t"] = t
        t.start()


def _timer_flush():
    with _LOCK:
        _TIMER["t"] = None
    flush()


def flush():
    # Serialize writes, not readers. If new entries arrive during I/O they set
    # the dirty flag again and get their own scheduled flush.
    with _IO_LOCK:
        with _LOCK:
            if _DATA is None or not _DIRTY["since"]:
                return
            snapshot = _DATA.copy()
            _DIRTY["since"] = 0.0
        try:
            from fsutil import atomic_write_text
            atomic_write_text(FILE, json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")))
        except Exception:
            with _LOCK:
                if not _DIRTY["since"]:
                    _DIRTY["since"] = time.monotonic()
                _schedule_flush()


def cached(kind, path, compute):
    """Значення з пам'яті або compute() (і запам'ятати)."""
    hit = get(kind, path)
    if hit is not None:
        return hit
    value = compute()
    if value is not None:
        put(kind, path, value)
    return value


atexit.register(flush)  # при закритті програми — дописати те, що ще не встигли зберегти
