"""Кошик: видалені пости й файли лежать тут 7 днів, їх можна відновити.

trash/<дата_час>__<назва>/ — для поста це вся його папка; для файлу з папок
video/music — папка з одним файлом і записом, звідки він.
"""
import json
import shutil
import time
from datetime import datetime
from pathlib import Path

from applog import get_logger
from poster import BASE

log = get_logger()

TRASH = BASE / "trash"
KEEP_DAYS = 7
INFO = "_trash.json"


def _new_slot(name):
    TRASH.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    slot = TRASH / f"{stamp}__{name}"
    n = 2
    while slot.exists():
        slot = TRASH / f"{stamp}__{name}_{n}"
        n += 1
    return slot


def put_post(folder, label=""):
    """Переносить папку поста в кошик. -> шлях у кошику."""
    folder = Path(folder)
    slot = _new_slot("post_" + folder.name)
    shutil.move(str(folder), str(slot))
    (slot / INFO).write_text(json.dumps({"kind": "post", "from": folder.name, "label": label,
                                         "time": time.time()}, ensure_ascii=False), encoding="utf-8")
    log.info("Пост %s перенесено в кошик", folder.name)
    return slot


def put_file(path):
    """Переносить файл (з папок video/music) у кошик."""
    path = Path(path)
    slot = _new_slot("file")
    slot.mkdir(parents=True)
    shutil.move(str(path), str(slot / path.name))
    rel = path.relative_to(BASE).as_posix() if BASE in path.parents else str(path)
    (slot / INFO).write_text(json.dumps({"kind": "file", "from": rel, "label": path.name, "time": time.time()},
                                        ensure_ascii=False), encoding="utf-8")
    return slot


def put_ad(path, label=""):
    """95. Реклама — у кошик (тиждень можна відновити)."""
    path = Path(path)
    slot = _new_slot("ad_" + path.name)
    shutil.move(str(path), str(slot))
    rel = path.relative_to(BASE).as_posix() if BASE in path.parents else str(path)
    (slot / INFO).write_text(json.dumps({"kind": "ad", "from": rel, "label": label, "time": time.time()},
                                        ensure_ascii=False), encoding="utf-8")
    log.info("Реклама %s перенесена в кошик", path.name)
    return slot


def items():
    """Що лежить у кошику, від найновішого: [{"slot", "kind", "from", "label", "time", "days_left"}]."""
    out = []
    if not TRASH.is_dir():
        return out
    for slot in TRASH.iterdir():
        if not slot.is_dir():
            continue
        try:
            info = json.loads((slot / INFO).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            info = {"kind": "post", "from": slot.name, "label": "", "time": slot.stat().st_mtime}
        left = KEEP_DAYS - (time.time() - float(info.get("time", 0))) / 86400
        out.append(dict(info, slot=slot, days_left=max(0, int(left + 0.999))))
    out.sort(key=lambda x: x.get("time", 0), reverse=True)
    return out


def restore(slot):
    """Повертає з кошика: пост — у кінець черги, файл — туди, звідки його прибрали. -> куди."""
    from queueutil import QUEUE_LOCK, next_free_name

    slot = Path(slot)
    try:
        info = json.loads((slot / INFO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        info = {"kind": "post"}
    (slot / INFO).unlink(missing_ok=True)
    if info.get("kind") == "ad":
        dest = BASE / info.get("from", "ads/" + slot.name)
        if dest.exists():
            (slot / INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
            raise ValueError("реклама з таким номером уже є")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(slot), str(dest))
        try:
            import ads

            ads.after_restore(dest.name)
        except Exception:
            pass
        return dest
    if info.get("kind") == "file":
        files = [p for p in slot.iterdir() if p.is_file()]
        if not files:
            shutil.rmtree(slot, ignore_errors=True)
            raise ValueError("у кошику немає цього файлу")
        dest = BASE / info.get("from", files[0].name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        n = 2
        while dest.exists():
            dest = dest.with_name(f"{Path(info['from']).stem} ({n}){dest.suffix}")
            n += 1
        shutil.move(str(files[0]), str(dest))
        shutil.rmtree(slot, ignore_errors=True)
        return dest
    with QUEUE_LOCK:
        dest = next_free_name()
        shutil.move(str(slot), str(dest))
        for name in ("sent.json", "last_error.txt"):
            (dest / name).unlink(missing_ok=True)
    log.info("Пост відновлено з кошика як %s", dest.name)
    return dest


def remove_forever(slot):
    shutil.rmtree(slot, ignore_errors=True)


def purge(now=None):
    """Видаляє назавжди те, що пролежало в кошику понад KEEP_DAYS днів. -> скільки."""
    now = now or time.time()
    n = 0
    for it in items():
        if now - float(it.get("time", now)) > KEEP_DAYS * 86400:
            shutil.rmtree(it["slot"], ignore_errors=True)
            n += 1
    return n
