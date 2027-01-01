"""«Плеєр» без інтерфейсу: списки пісень (черга, Telegram, папка music, опубліковані) і дії з файлами.
Ним користуються обидві програми: стара (player_page.py) і нова (вікно — native/Player.qml)."""
import os
from datetime import datetime
from pathlib import Path

import frame

SOURCES = {"all": "✦ Усе", "queue": "☰ Черга й Telegram", "music": "♫ Папка music", "done": "↺ Опубліковані", "cut": "✂ Для монтажу"}
WD = ["пн", "вт", "ср", "чт", "пт", "сб", "нд"]
COVER_LIMIT = 400  # legacy web view; native requests only viewport covers


def _when(dt, now):
    if dt is None:
        return "без часу"
    if dt.date() == now.date():
        return f"сьогодні {dt:%H:%M}"
    return f"{WD[dt.weekday()]} {dt:%d.%m %H:%M}"


def _meta(song):
    try:
        import sender

        return sender._audio_meta(song)
    except Exception:
        return song.stem, ""


def _dur(song):
    try:
        import songinfo

        d = songinfo.get(song)["d"]
        if not d:
            import audiofix

            d = float(audiofix.duration(song) or 0)
        return round(d)
    except Exception:
        return 0


def _is8d(path):
    try:
        import library

        return library.is_8d(Path(path).name)
    except Exception:
        return "8d" in Path(path).stem.lower()


def _row(song, t, a, sub, dur, kind, n=1):
    e = _is8d(song) or _is8d(f"{t}.mp3") or _is8d(f"{a}.mp3")  # 8D видно або з назви файлу, або з тегу назви
    return {"path": Path(song), "t": t, "a": a, "s": sub, "d": dur, "e": e, "k": kind, "n": n}


def _mark_twins(rows):
    """У пості дві пісні з однаковою назвою (оригінал і 8D, яку зробила програма) — друга є 8D."""
    seen = {}
    for r in rows:
        key = (str(Path(r["path"]).parent), (r["t"] or "").strip().lower(), (r["a"] or "").strip().lower())
        if key in seen and not r["e"] and not seen[key]["e"]:
            r["e"] = True
        seen.setdefault(key, r)
    return rows


def tracks(source, now=None):
    """[{path, t (назва), a (виконавець), s (підпис), d (тривалість), e (8D?), k (звідки), n (пісень у пості)}]."""
    now = now or datetime.now()
    if source == "all":
        out, seen = [], set()
        for src in ("queue", "music", "done"):
            for r in tracks(src, now):
                key = os.path.abspath(r["path"])
                if key not in seen:
                    seen.add(key)
                    out.append(r)
        return out
    out = []
    if source == "queue":
        from poster import list_queue
        from scheduler import get_schedule

        rows = [(get_schedule(f), f, "№" + f.name, "queue") for f in list_queue()]
        try:
            import tg_schedule

            rows += [(dt, f, "Telegram", "tg") for f, dt, _ in tg_schedule.list_scheduled() if dt and dt >= now]
        except Exception:
            pass
        rows.sort(key=lambda r: (r[0] is None, r[0] or datetime.max, r[2]))
        for dt, f, tag, kind in rows:
            songs = frame.glob(f, "*.mp3")
            for song in songs:
                t, a = _meta(song)
                out.append(_row(song, t, a, f"{tag} · {_when(dt, now)}", _dur(song), kind, len(songs)))
        _mark_twins(out)
    elif source == "cut":
        import montage

        for song in montage.songs():
            out.append(_row(song, song.stem, "", "для монтажу", _dur(song), "cut"))
    elif source == "music":
        import library

        for s in sorted(library.scan()["songs"], key=lambda x: x["name"].lower())[:600]:
            r = _row(Path(s["path"]), s.get("title") or Path(s["name"]).stem, s.get("artist") or "",
                     "папка music", int(s.get("dur") or 0), "music")
            r["e"] = bool(s.get("is8d")) or r["e"]
            out.append(r)
    else:
        import stats

        for p in stats.published_posts()[:150]:
            songs = sorted(Path(p["folder"]).glob("*.mp3"))
            for song in songs:
                t, a = _meta(song)
                out.append(_row(song, t, a, f"вийшло {p['dt']:%d.%m %H:%M}", _dur(song), "done", len(songs)))
        _mark_twins(out)
    return out


# ---------------------------------------------------------------------
#  Дії з меню «⋯» (виконує локальний сервер плеєра, див. audioserve.on_action)
# ---------------------------------------------------------------------
def _in_telegram(path):
    try:
        import tg_schedule

        folders = {Path(f).resolve() for f, _, _ in tg_schedule.list_scheduled()}
    except Exception:
        return False
    return any(par in folders for par in Path(path).resolve().parents)


def act_trash(path):
    """Пісню — у Кошик програми (тиждень можна відновити)."""
    import library
    import trash
    from poster import BASE

    path = Path(path)
    if not path.is_file():
        return False, "файлу вже немає"
    if BASE.resolve() not in path.resolve().parents:
        return False, "файл не з папок програми"
    if _in_telegram(path):
        return False, "цей пост уже відкладено в Telegram — тут його не змінити"
    try:
        from queueutil import QUEUE_LOCK
    except Exception:
        QUEUE_LOCK = None
    if QUEUE_LOCK is not None:
        with QUEUE_LOCK:
            trash.put_file(path)
    else:
        trash.put_file(path)
    library.invalidate()
    try:
        import stats

        stats.clear_caches()
    except Exception:
        pass
    return True, f"«{path.name}» — у Кошику (тиждень можна відновити: Налаштування → Кошик)"


def act_reveal(path):
    """Показати файл у Провіднику."""
    import os
    import subprocess

    path = Path(path)
    if not path.exists():
        return False, "файлу вже немає"
    if os.name == "nt":
        subprocess.Popen(["explorer", "/select,", str(path)])  # noqa: S603,S607 — свій файл
        return True, "відкрито в Провіднику"
    import library

    return (True, "папку відкрито") if library.open_folder(path.parent) else (False, str(path.parent))


# ---------------------------------------------------------------------
#  Для вікна нової програми
# ---------------------------------------------------------------------
@frame.whole
def state(source):
    import batchstudio as bs

    import montage

    out, chan = [], montage._channel().lower()
    for i, r in enumerate(tracks(source)):
        path = r["path"]
        cut = r["k"] == "cut"
        old = path.stem if cut else montage.old_name(path)
        out.append({"p": str(path), "u": bs._reg(path), "c": bs._cover(path) if not frame.LAZY["covers"] and i < COVER_LIMIT else "", "t": r["t"], "a": r["a"], "s": r["s"],
                    "d": r["d"], "e8": bool(r["e"]), "k": r["k"], "n": r["n"], "fn": Path(path).name,
                    "o": old if old != r["t"] and (not r["a"] or r["a"].lower() == chan) else "",  # стара назва, якщо з тегів її не видно
                    "m": cut or montage.has(path)})
    return {"ok": True, "src": source, "items": out, "cut": len(montage.songs())}


@frame.whole
def covers(paths):
    """A bounded batch for visible rows (or the current track). No full-list
    refresh while one thumbnail is being generated."""
    import batchstudio as bs
    from poster import BASE
    out, pending = {}, []
    base = BASE.resolve()
    for name in dict.fromkeys(str(x) for x in (paths or [])[:32]):
        try:
            path = Path(name).resolve()
            if not path.is_file() or path.suffix.lower() not in (".mp3", ".wav", ".m4a", ".ogg", ".flac") or base not in path.parents:
                out[name] = ""
                continue
            ok, url = bs.cover(path, priority=True)
            if ok:
                out[name] = url
            else:
                pending.append(name)
        except OSError:
            out[name] = ""
    return {"ok": True, "covers": out, "pending": pending}


def handle(data):
    from poster import BASE

    op, src = data.get("op"), data.get("src") if data.get("src") in SOURCES else "queue"
    if op == "state":
        return state(src)
    if op == "covers":
        return covers(data.get("paths"))
    if op == "cut_open":
        import library
        import montage

        return {"ok": True} if library.open_folder(montage.folder(create=True)) else {"ok": False, "msg": "папку відкрити не вдалося"}
    if op in ("cut_all", "uncut_all"):
        import montage

        ps = [Path(str(x)).resolve() for x in (data.get("ps") or [])[:1000]]
        ps = [x for x in ps if BASE.resolve() in x.parents and x.suffix.lower() == ".mp3"]
        if op == "uncut_all":  # лише копії з папки «Для монтажу»
            import trash
            import undo

            home = montage.folder()
            slots = [trash.put_file(home / x.name) for x in ps if x.parent == home.resolve() and x.is_file()]
            return dict(state(src), undo=undo.offer(f"Прибрано копій: {len(slots)}.", slots=slots))
        r = montage.add(ps)
        return dict(state(src), note=montage.words(r), note_kind="warn" if r["bad"] else "")
    path = Path(str(data.get("p", ""))).resolve()
    if BASE.resolve() not in path.parents or path.suffix.lower() != ".mp3":
        return {"ok": False, "msg": "файл не з папок програми"}
    if op == "cut":
        import montage

        r = montage.add([path])
        if r["bad"]:
            return {"ok": False, "msg": montage.words(r)}
        return dict(state(src), note=montage.words(r))
    if op == "uncut":  # прибрати копію: у Кошик, із «Скасувати»
        import montage
        import trash
        import undo

        c = path if path.parent == montage.folder().resolve() else montage.copy_of(path)
        if c is None:
            return {"ok": False, "msg": "копії цієї пісні в папці вже немає"}
        slot = trash.put_file(montage.folder() / c.name)
        return dict(state(src), undo=undo.offer(f"Копію «{c.stem}» прибрано.", slots=[slot]))
    if op == "reveal":
        ok, msg = act_reveal(path)
        return {"ok": ok, "msg": msg}
    if op == "trash":
        ok, msg = act_trash(path)
        if not ok:
            return {"ok": False, "msg": msg}
        return dict(state(src), note=msg)
    return {"ok": False, "msg": "невідома дія"}
