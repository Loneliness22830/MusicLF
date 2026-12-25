"""Довідка про опубліковані пости: назва, перегляди, позначки — без повторного читання сотень папок.

Папка поста після публікації майже не змінюється, тож її вміст читається раз і запам'ятовується (і між запусками).
Перечитується, коли: змінився час папки (файл з'явився чи зник), програма сама щось у ній записала (touched),
а для свіжих постів — ще й раз на кілька хвилин. «Коротка» довідка — лише зі списку файлів, «повна» — ще й теги
та перегляди; поки архів читається вперше, вікно показує коротку, а решта доходить у фоні (warm)."""
import json
import os
import threading
import time
from pathlib import Path

import frame
import memo

FRESH_DAYS = 30
RECHECK = 300  # с
V = 2  # змінився склад довідки — старі записи не беремо
_MEM = {}  # назва папки -> (час папки, коли прочитано, довідка, шлях)
_LOCK = threading.RLock()
_WARM = {"t": None}


def _done():
    import stats

    return Path(stats.DONE)


def touched(folder):
    """У папці щось змінили — прочитати її заново."""
    name = Path(folder).name
    with _LOCK:
        _MEM.pop(name, None)
        if memo.raw("post|" + name):
            memo.raw_put("post|" + name, None)


def _json(path):
    try:
        got = json.loads(Path(path).read_text(encoding="utf-8"))
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _short(folder):
    try:
        with os.scandir(folder) as it:
            names = sorted(e.name for e in it)
    except OSError:
        names = []
    has = set(names)
    songs = [n for n in names if n.lower().endswith(".mp3")]
    vids = [n for n in names if n.lower().startswith("video") and n.lower().endswith(".mp4")]
    parts = (["🎬 відео"] if "video.mp4" in has else []) + ["🎵 " + n[:-4] for n in songs]
    return {"v": V, "deep": False, "title": " · ".join(parts) or "порожній пост", "tg": "tg_info.json" in has,
            "views": None, "removed": "removed.json" in has, "keep": ".keep_in_channel" in has, "best": ".pinned_best" in has,
            "test": False, "chan": "msgs.json" in has, "songs": songs, "tags": [], "video": vids[0] if vids else "",
            "f": [n for n in ("video.mp4", "views.json", "msgs.json", "target.txt") if n in has]}


def _deep(folder, d):
    import stats

    d, has = dict(d), set(d["f"])
    views = _json(folder / "views.json").get("views") if "views.json" in has else None
    d["views"] = int(views) if isinstance(views, (int, float)) else None
    d["chan"] = "msgs.json" in has and bool(_json(folder / "msgs.json").get("ids"))
    if "target.txt" in has:
        from queueutil import get_target

        d["test"] = get_target(folder) == "test"
    d["tags"] = [list(stats.song_tags(str(folder / n))) for n in d["songs"]]  # [назва, виконавець]
    parts = (["🎬 відео"] if "video.mp4" in has else []) + ["🎵 " + stats.song_title(str(folder / n)) for n in d["songs"]]
    d["title"], d["deep"] = " · ".join(parts) or "порожній пост", True
    return d


def listing():
    """[(назва папки, час зміни)] — одним зверненням до диска (на Windows час приходить разом зі списком)."""
    out = []
    try:
        with os.scandir(_done()) as it:
            for e in it:
                try:
                    if e.is_dir():
                        out.append((e.name, e.stat().st_mtime_ns))
                except OSError:
                    continue
    except OSError:
        pass
    return out


def get(folder, mtime_ns=None, fresh=False, deep=True):
    """Довідка про пост. fresh — свіжий пост: перечитувати ще й раз на RECHECK секунд. deep=False — досить короткої."""
    folder = Path(folder)
    name, path = folder.name, str(folder)
    if mtime_ns is None:
        try:
            mtime_ns = frame.stat(folder).st_mtime_ns
        except OSError:
            mtime_ns = 0
    now = time.monotonic()
    hit = _MEM.get(name)
    if hit is None:
        saved = memo.raw("post|" + name)
        if saved and saved["d"].get("v") == V:  # свіжий пост: показуємо одразу, а перевіримо за 20 с
            hit = _MEM[name] = (saved["m"], now - RECHECK + 20 if fresh else now, saved["d"], saved["p"])
    same = bool(hit) and hit[0] == mtime_ns and hit[3] == path
    if same and not deep:
        return hit[2]
    if same and hit[2]["deep"] and not (fresh and now - hit[1] >= RECHECK):
        return hit[2]
    d = hit[2] if same and not hit[2]["deep"] else _short(folder)
    if deep:
        d = _deep(folder, d)
    with _LOCK:
        if len(_MEM) > 20000:
            _MEM.clear()
        _MEM[name] = (mtime_ns, now, d, path)
        memo.raw_put("post|" + name, {"m": mtime_ns, "p": path, "d": d})
    return d


@frame.once()
def times():
    return dict(listing())


def of(post, deep=True):
    """Довідка для поста зі списку stats.published_posts()."""
    f = post["folder"]
    m = times().get(f.name) if frame.active() and f.parent == _done() else None
    return get(f, m, fresh=time.time() - post["dt"].timestamp() < FRESH_DAYS * 86400, deep=deep)


def several(posts, seconds=0.4):
    """-> ([довідка кожного поста], чи всі повні). Довше за seconds не читаємо: решта — короткі, повні доходять у фоні."""
    end, out, full = time.monotonic() + seconds, [], True
    for p in posts:
        d = of(p, deep=time.monotonic() < end)
        full = full and d["deep"]
        out.append(d)
    if not full:
        warm()
    return out, full


def warm():
    """Прочитати весь архів у фоні (раз; далі він уже в пам'яті)."""
    with _LOCK:
        if _WARM["t"] is not None and _WARM["t"].is_alive():
            return
        _WARM["t"] = threading.Thread(target=_warm, name="mlf-archive", daemon=True)
        _WARM["t"].start()


def _warm():
    import stats

    try:
        with frame.shot():
            for p in stats.published_posts():
                if not of(p, deep=False)["deep"]:
                    of(p)
                    time.sleep(0.001)
        memo.flush()
    except Exception:
        from applog import get_logger

        get_logger().exception("Архів: не вдалося прочитати у фоні")
