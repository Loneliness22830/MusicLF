"""«Скасувати» після дії в новій програмі: 10 секунд можна повернути видалене, час, порядок і підписи постів.

Перед дією — знімок (snap), після — offer(): вікно показує смужку з кнопкою. Пам'ятаємо лише останню дію.
"""
import threading
import time
from pathlib import Path

from applog import get_logger

log = get_logger()
SEC = 10
LAST = {}
_LOCK = threading.Lock()
_N = [0]


def _caption(folder):
    try:
        return (Path(folder) / "caption.txt").read_text(encoding="utf-8")
    except OSError:
        return None


def snap(folders=None):
    """Стан черги до дії: порядок усіх постів, а час і підписи — лише тих, яких дія стосується."""
    from poster import list_queue
    from queueutil import post_uid
    from scheduler import get_schedule

    q = list_queue()
    mine = q if folders is None else folders
    return {"order": [post_uid(f) for f in q], "times": [(post_uid(f), get_schedule(f)) for f in mine], "caps": [(post_uid(f), _caption(f)) for f in mine]}


def offer(text, before=None, slots=()):
    """Запам'ятати, що повертати. before — знімок snap(), slots — місця в кошику. -> дані для вікна."""
    with _LOCK:
        _N[0] += 1
        LAST.clear()
        LAST.update(id=_N[0], text=text, before=before or {}, slots=[str(s) for s in slots if isinstance(s, (str, Path))], until=time.time() + SEC + 4)
        return {"id": _N[0], "text": text, "sec": SEC}


def _back(u):
    from poster import list_queue
    from queueutil import QUEUE_LOCK, post_uid, renumber_queue
    from scheduler import clear_schedule, get_schedule, set_schedule

    import trash

    done, lost = [], 0
    with QUEUE_LOCK:
        for slot in u["slots"]:
            if Path(slot).is_dir():
                done.append(trash.restore(slot))
            else:
                lost += 1
        b = u["before"]
        if b:
            now = {post_uid(f): f for f in list_queue()}
            for uid, dt in b["times"]:  # пост, який за ці секунди вийшов, уже не чіпаємо
                f = now.get(uid)
                if f is not None and get_schedule(f) != dt:
                    set_schedule(f, dt) if dt else clear_schedule(f)
            for uid, text in b["caps"]:
                f = now.get(uid)
                if f is not None and _caption(f) != text:
                    if text is None:
                        (f / "caption.txt").unlink(missing_ok=True)
                    else:
                        (f / "caption.txt").write_text(text, encoding="utf-8")
            renumber_queue(b["order"])
    if done and not u["before"]:
        import library

        library.invalidate()
    return "Повернуто, як було." + (f" Не знайшлося в кошику: {lost}." if lost else "")


def handle(data):
    with _LOCK:
        u = dict(LAST) if LAST and LAST["id"] == data.get("id") else None
        if u:
            LAST.clear()
    if not u or time.time() > u["until"]:
        return {"ok": False, "msg": "Скасувати вже не вийде: минуло 10 секунд. Видалене лежить у кошику (Налаштування → Архів і місце)."}
    try:
        return {"ok": True, "note": _back(u)}
    except Exception as e:
        log.exception("Скасувати не вдалося")
        return {"ok": False, "msg": f"Не вдалося скасувати: {e}"}
