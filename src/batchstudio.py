"""«Пакетно» — студія: пропозиції постів із папок video / music в одному вікні, як у програмі,
а не на веб-сторінці. Уся логіка — тут (Python), вікно (iframe) лише показує стан і надсилає дії
через локальний сервер плеєра (audioserve, POST /j/<ключ>/bs). Сторінку Streamlit при цьому не
перемальовано — правки миттєві.

Стан один на програму (панель — для однієї людини): параметри, план (пропозиції), фонове створення.
"""
import hashlib
import random
import threading
import os
import time
from datetime import date, datetime
from pathlib import Path

import appsettings as A
import library
from applog import get_logger
import frame

log = get_logger()
_LOCK = threading.RLock()
PER = {"1": "1 пісня", "2": "2 пісні", "8d": "1 + 8D"}
STATE = {"params": None, "items": [], "seed": 0, "known": [], "job": None, "msg": None, "target": "main",
         "push": False, "rev": 0}
_PROBE = {}  # (шлях, mtime) -> {"dur", "sil", "th"}
_QUEUE = {}   # insertion ordered, O(1) dedup instead of repeatedly searching a list
_PROBING = set()
_WORKER = {"t": None}


# ---------------------------------------------------------------------
#  Файли
# ---------------------------------------------------------------------
def _reg(path):
    import audioserve

    return f"/f/{audioserve.register(path)}/{Path(path).suffix.lstrip('.').lower() or 'bin'}"


def _free():
    """Що можна пропонувати: файли, яких ще немає в постах черги. Відео без звуку (і з тихою доріжкою) — ні."""
    lib = library.scan()
    dup = library.duplicates(lib)
    videos = [v for v in lib["videos"] if v["rel"] not in dup and silent(v["path"]) is not True]
    return lib, videos, [s for s in lib["songs"] if s["rel"] not in dup], dup


def _silent_known(lib):
    return [v for v in lib["videos"] if silent(v["path"]) is True]


def prefetch_sound(paths):
    """Відео, про які ще не відомо, чи є звук: перевіряє одразу (кеш на диску робить це швидким), до 3 с."""
    t0 = time.time()
    for p in paths:
        if probe(p) is not None:
            continue
        if time.time() - t0 > 3:
            _want_probe([p])
            continue
        k = _probe_key(p)
        if k is None:
            continue
        disk = _disk().get(f"{k[0]}|{k[1]}")
        if disk is not None:
            _probe_one(p)


def _probe_key(path):
    try:
        return (str(path), frame.stat(path).st_mtime_ns)
    except OSError:
        return None


def _probe_one(path):
    """One worker per file revision, even if two tabs ask simultaneously."""
    key = _probe_key(path)
    with _LOCK:
        if key is None or key in _PROBE or key in _PROBING:
            return
        _PROBING.add(key)
    try:
        _do_probe(path, key)
    finally:
        with _LOCK:
            _PROBING.discard(key)


def _do_probe(path, key):
    """Тривалість, чи є звук і кадр-мініатюра відео (у фоні)."""
    out = {"dur": 0, "sil": None, "th": ""}
    disk = _disk().get(f"{key[0]}|{key[1]}")
    if disk:  # уже перевіряли раніше (і файл не змінився) — без ffmpeg
        out.update(dur=disk.get("dur", 0), sil=disk.get("sil"), **({"quiet": True} if disk.get("quiet") else {}))
    else:
        try:
            import videosound

            got = videosound.info(path)
            if got:
                out["dur"], out["sil"] = round(got[0], 1), (not got[1])
                if got[1] and videosound.quiet_track(path):  # доріжка є, але в ній тиша — це теж «без звуку»
                    out["sil"], out["quiet"] = True, True
        except Exception:
            pass
        if out["sil"] is not None:
            _disk_put(f"{key[0]}|{key[1]}", {k: out[k] for k in ("dur", "sil") } | ({"quiet": True} if out.get("quiet") else {}))
    try:
        from poster import BASE

        tag = hashlib.md5(f"{key[0]}|{key[1]}".encode()).hexdigest()[:16]
        th = BASE / ".thumbs" / f"vf_{tag}.jpg"
        if not th.exists():
            import videotools

            th.parent.mkdir(exist_ok=True)
            at = max(0.3, (out["dur"] or 3) / 3)
            th.write_bytes(videotools.frame(path, at=at, width=360))
        out["th"] = _reg(th)
    except Exception:
        pass
    _PROBE[key] = out


_DISK = {"d": None, "dirty": False, "t": 0.0}
_DISK_LOCK = threading.RLock()


def _disk_file():
    from poster import BASE

    return BASE / ".thumbs" / "video_sound.json"


def _disk():
    """Persistent, bounded video metadata cache."""
    with _DISK_LOCK:
        if _DISK["d"] is None:
            try:
                import json
                value = json.loads(_disk_file().read_text(encoding="utf-8"))
                _DISK["d"] = value if isinstance(value, dict) else {}
            except (OSError, ValueError):
                _DISK["d"] = {}
        return _DISK["d"]


def _disk_put(k, v):
    with _DISK_LOCK:
        d = _disk()
        d[k] = v
        _DISK["dirty"] = True
        if time.monotonic() - _DISK["t"] > 5:
            _disk_save()


def _disk_save():
    with _DISK_LOCK:
        if not _DISK["dirty"]:
            return
        try:
            import json
            from fsutil import atomic_write_text
            f = _disk_file()
            f.parent.mkdir(exist_ok=True)
            d = _disk()
            # Repeatedly scanning thousands of paths to prune cache cost more
            # than bounded eviction; current entries are re-populated on demand.
            if len(d) > 6000:
                for k in list(d)[:len(d)-6000]:
                    d.pop(k, None)
            atomic_write_text(f, json.dumps(d, ensure_ascii=False, separators=(",", ":")))
            _DISK["dirty"], _DISK["t"] = False, time.monotonic()
        except OSError:
            pass


def _worker():
    while True:
        with _LOCK:
            if not _QUEUE:
                _WORKER["t"] = None
                path = None
            else:
                path = next(iter(_QUEUE)); _QUEUE.pop(path, None)
        if path is None:
            _disk_save()
            return
        frame.VISUAL_ACTIVE.wait()  # strictly speculative UI metadata/thumbnail work
        _probe_one(path)
        with _LOCK:
            STATE["rev"] += 1


def _want_probe(paths):
    with _LOCK:
        for p in paths:
            p = Path(p)
            k = _probe_key(p)
            if k and k not in _PROBE and k not in _PROBING:
                _QUEUE.setdefault(p, None)
        if _QUEUE and _WORKER["t"] is None:
            _WORKER["t"] = threading.Thread(target=_worker, name="mlf-bs-probe", daemon=True)
            _WORKER["t"].start()


def probe(path):
    k = _probe_key(path)
    return _PROBE.get(k) if k else None


def silent(path):
    """True / False / None (ще невідомо) — без чекання."""
    got = probe(path)
    return None if got is None else got["sil"]


# ---------------------------------------------------------------------
#  План
# ---------------------------------------------------------------------
def _defaults(S):
    per = A.batch_per(S)
    return {"per": str(per), "mode": "smart", "count": 0, "start": date.today().isoformat(),
            "times": list(S.get("default_times") or []) or ["09:00"]}


def _per(params):
    p = params.get("per", "1")
    return "8d" if p == "8d" else (2 if str(p) == "2" else 1)


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M") if dt else None


def _dt(v):
    try:
        return datetime.strptime(v, "%Y-%m-%dT%H:%M") if v else None
    except (TypeError, ValueError):
        return None


def _taken():
    try:
        from scheduler import scheduled_times

        return scheduled_times()
    except Exception:
        return []


def rebuild(S=None):
    """Скласти пропозиції заново з поточних параметрів."""
    S = S or A.load()
    lib, videos, songs, _ = _free()
    with _LOCK:
        p = STATE["params"] = STATE["params"] or _defaults(S)
        per = _per(p)
        n_songs = sum(1 for x in songs if not x.get("is8d")) if per == "8d" else len(songs)
        top = max(1, library.max_posts(len(videos), n_songs, 1 if per == "8d" else per))
        count = int(p.get("count") or 0)
        p["count"] = top if count <= 0 or count > top else count
        p["max"] = top
        try:
            start = max(date.fromisoformat(p.get("start") or ""), date.today())
        except ValueError:
            start = date.today()
        p["start"] = start.isoformat()
        items = library.suggest(videos, songs, per, p["count"], p.get("mode", "smart"), STATE["seed"])
        times = [t for t in p.get("times") or [] if len(t) == 5]
        slots = library.week_slots(S, len(items), start, _taken(), times=times) if times else []
        old = {it.get("video"): it.get("snd") for it in STATE["items"] if it.get("snd")}
        STATE["items"] = [{"on": True, "video": it.get("video", ""), "songs": list(it.get("songs", [])),
                           "d8": it.get("d8") if per == "8d" else None,
                           "dt": _iso(slots[i]) if i < len(slots) else None, "why": it.get("why", []),
                           "snd": old.get(it.get("video"))} for i, it in enumerate(items)]
        STATE["known"] = sorted(i["rel"] for i in lib["videos"] + lib["songs"])
        STATE["rev"] += 1


def _used(skip=None):
    out = set()
    for i, it in enumerate(STATE["items"]):
        if i == skip or not it.get("on"):
            continue
        out.update(x for x in [it.get("video")] + list(it.get("songs", [])) + [it.get("d8")] if x)
    return out


def add_one(S=None):
    S = S or A.load()
    _, videos, songs, _ = _free()
    with _LOCK:
        p = STATE["params"] or _defaults(S)
        per = _per(p)
        extra = library.suggest(videos, songs, per, 1, p.get("mode", "smart"), random.randint(1, 10 ** 6),
                                exclude=_used())
        if not extra:
            return "Вільних файлів більше немає: усе вже в пропозиціях."
        it = extra[0]
        last = max((d for d in (_dt(x.get("dt")) for x in STATE["items"]) if d), default=None)
        times = p.get("times") or []
        dt = None
        if times:
            taken = set(_taken()) | ({last} if last else set())
            start = max(date.fromisoformat(p["start"]), last.date()) if last else date.fromisoformat(p["start"])
            slots = [s for s in library.week_slots(S, len(STATE["items"]) + 3, start, taken, times=times)
                     if not last or s > last]
            dt = slots[0] if slots else None
        STATE["items"].append({"on": True, "video": it.get("video", ""), "songs": list(it.get("songs", [])),
                               "d8": it.get("d8") if per == "8d" else None, "dt": _iso(dt),
                               "why": it.get("why", []), "snd": None})
        STATE["rev"] += 1
    return ""


def reroll(i):
    _, _, songs, _ = _free()
    with _LOCK:
        it = STATE["items"][i]
        per = _per(STATE["params"])
        used = _used(skip=i)
        pool = [s["rel"] for s in songs if s["rel"] not in used and s["rel"] not in it["songs"]
                and not (per == "8d" and s.get("is8d"))]
        if not pool:
            return "Інших вільних пісень немає."
        random.shuffle(pool)
        n = 1 if per == "8d" else per
        it["songs"] = pool[:n]
        if per == "8d":
            _rematch(it, songs, used)
        STATE["rev"] += 1
    return ""


def _rematch(it, songs, used):
    song = next((s for s in songs if it["songs"] and s["rel"] == it["songs"][0]), None)
    twin = library.find_8d(song, songs, exclude=used) if song else None
    it["d8"] = twin["rel"] if twin else ""


def set_item(i, data):
    """Правка однієї пропозиції (лише відомі поля й лише файли з папок)."""
    lib, videos, songs, _ = _free()
    vids, snds = {v["rel"] for v in videos}, {s["rel"] for s in songs}
    with _LOCK:
        it = STATE["items"][i]
        if "on" in data:
            it["on"] = bool(data["on"])
        if "video" in data and (data["video"] in vids or data["video"] == ""):
            it["video"] = data["video"]
        if "song" in data:
            j, rel = int(data.get("j", 0)), data["song"]
            if rel == "" or rel in snds:
                songs_ = list(it["songs"])
                while len(songs_) <= j:
                    songs_.append("")
                songs_[j] = rel
                it["songs"] = [x for x in songs_ if x]
                if _per(STATE["params"]) == "8d":
                    _rematch(it, songs, _used(skip=i))
        if "d8" in data and it.get("d8") is not None and (data["d8"] == "" or data["d8"] in snds):
            it["d8"] = data["d8"]
        if "dt" in data:
            it["dt"] = _iso(_dt(data["dt"])) if data["dt"] else None
        if "snd" in data:
            snd = data["snd"]
            if not snd:
                it["snd"] = None
            else:
                raw = str(snd.get("key") or snd.get("path") or "")
                path = (library.BASE / raw[7:] if raw.startswith("@music/") else Path(raw)).resolve()
                roots = [library.sounds_dir().resolve(), library.music_dir().resolve()]
                if path.is_file() and any(r in path.parents for r in roots):
                    meta = library._song_meta(path, (str(path), path.stat().st_size, path.stat().st_mtime_ns)) \
                        if path.suffix.lower() == ".mp3" else {}
                    it["snd"] = {"path": str(path), "key": raw, "mode": "start" if snd.get("mode") == "start" else "chorus",
                                 "t": meta.get("title") or path.stem, "a": meta.get("artist", ""),
                                 "d": int(meta.get("dur") or 0), "u": _reg(path), "c": _cover(path)}
        STATE["rev"] += 1


def set_params(data, S=None):
    with _LOCK:
        p = STATE["params"] = STATE["params"] or _defaults(S or A.load())
        for k in ("per", "mode", "start"):
            if k in data:
                p[k] = str(data[k])
        if "count" in data:
            p["count"] = max(1, int(data["count"] or 1))
        if "times" in data:
            p["times"] = sorted({t for t in data["times"] if isinstance(t, str) and len(t) == 5})
        if "per" in data:
            A.put(batch_per=p["per"] if p["per"] in ("1", "2") else "8d")
    rebuild(S)


def entries():
    """План -> пункти для library.create_posts (лише ввімкнені)."""
    out = []
    for it in STATE["items"]:
        if not it.get("on"):
            continue
        e = {"video": it.get("video") or "", "songs": [s for s in it.get("songs", []) if s], "dt": _dt(it.get("dt")),
             "target": STATE["target"]}
        if it.get("d8") is not None:
            e["d8"] = it["d8"]
        if it.get("snd") and it.get("video"):
            e["snd"] = it["snd"]
        out.append(e)
    return out


# ---------------------------------------------------------------------
#  Створення (у фоні: вікно показує, що робиться)
# ---------------------------------------------------------------------
def apply_sounds(created):
    """Накласти обрані пісні на відео без звуку. -> (скільки, помилки)."""
    import videosound

    n, bad = 0, []
    for folder, e in created:
        ch = e.get("snd")
        if not ch:
            continue
        try:
            if videosound.add(folder, ch.get("mode", "chorus"), force=True, song=ch["path"]):
                n += 1
        except Exception as err:
            bad.append(f"{Path(folder).name}: {err}")
    return n, bad


def _job(items, push, label):
    from queueutil import find_by_uid, post_uid, renumber_queue

    def step(text):
        with _LOCK:
            STATE["job"]["step"] = str(text)
            STATE["job"]["n"] += 1
            STATE["rev"] += 1

    note, kind = "", "ok"
    temps = []
    try:
        # звук із папки music: та сама пісня може переїхати в інший пост — беремо копію заздалегідь
        import shutil

        from poster import BASE

        mdir = library.music_dir().resolve()
        for e in items:
            snd = e.get("snd")
            if snd and mdir in Path(snd["path"]).resolve().parents and Path(snd["path"]).is_file():
                tmp = BASE / ".thumbs" / f"snd_{hashlib.md5(snd['path'].encode()).hexdigest()[:12]}{Path(snd['path']).suffix}"
                tmp.parent.mkdir(exist_ok=True)
                if not tmp.exists():
                    shutil.copy2(snd["path"], tmp)
                    temps.append(tmp)
                e["snd"] = dict(snd, path=str(tmp))
        created, bad = library.create_posts(items, on_step=step)
        if any(e.get("snd") for _, e in created):
            step("🎵 Накладаю обрані пісні на відео без звуку")
            n_snd, bad_snd = apply_sounds(created)
            bad += bad_snd
            if n_snd:
                note += f" Звук додано до відео: {n_snd}."
        if push and created:
            import tg_schedule

            sent, fails = 0, []
            for uid, e in [(post_uid(f), e) for f, e in created]:
                folder = find_by_uid(uid)
                if folder is None or not e.get("dt"):
                    continue
                step(f"☁ Передаю в Telegram пост {folder.name}")
                try:
                    tg_schedule.push_post(folder, e["dt"], renumber=False)
                    sent += 1
                except Exception as err:
                    fails.append(f"{folder.name}: {err}")
            renumber_queue()
            note += f" У Telegram передано: {sent}." + (" Не передано: " + "; ".join(fails[:3]) if fails else "")
        if created:
            kind = "ok" if not bad else "warn"
            text = f"{label}: {len(created)}." + note + (" Не вдалося: " + "; ".join(bad[:3]) if bad else "")
        else:
            kind, text = "error", "Пости не створено: " + "; ".join(bad[:3])
    except Exception as err:
        log.exception("Пакетно: створення постів")
        kind, text = "error", f"Не вдалося створити пости: {err}"
    for tmp in temps:
        try:
            tmp.unlink()
        except OSError:
            pass
    with _LOCK:
        STATE["job"] = None
        STATE["msg"] = {"kind": kind, "text": text, "t": time.time(), "big": kind != "error" and len(items) >= 5}
    library.invalidate()
    rebuild()


def start_create(push=False, week=False, S=None):
    S = S or A.load()
    with _LOCK:
        if STATE["job"]:
            return "Уже створюю — зачекай."
        if week:
            items = library.week_plan(S, *_free()[1:3], days=7)
            label = "Створено постів на тиждень"
        else:
            items = entries()
            lib = library.scan()
            errors = library.check_plan(items, lib)
            if errors:
                return errors[0]
            label = "Створено постів" + (" (у тестовий канал)" if STATE["target"] == "test" else "")
        if not items:
            return "Немає що створювати."
        STATE["job"] = {"label": label, "step": "Починаю…", "n": 0, "total": len(items) * 2, "t0": time.time()}
        STATE["msg"] = None
        STATE["rev"] += 1
    threading.Thread(target=_job, args=(items, push and not week, label), name="mlf-bs-create", daemon=True).start()
    return ""


# ---------------------------------------------------------------------
#  Стан для вікна
# ---------------------------------------------------------------------
def _song_row(s):
    return {"rel": s["rel"], "t": s.get("title") or Path(s["name"]).stem, "a": s.get("artist") or "",
            "d": int(s.get("dur") or 0), "e8": bool(s.get("is8d")), "u": _reg(s["path"]), "m": s.get("mtime", 0)}


_COV = {"todo": {}, "t": None, "bad": {}}


def cover(path, priority=False):
    """-> (чи відомо остаточно, адреса обкладинки або «»). У новому вікні неготова малюється у фоні."""
    import tagger

    try:
        ok, th = tagger.thumb_ready(path)
        if not ok and frame.LAZY["covers"]:
            return not _want_cover(str(path), priority), ""
        if not ok:
            th = tagger.thumb_file(path)
        return True, _reg(th) if th else ""
    except Exception:
        return True, ""


def _cover(path):
    """Обкладинка пісні для списку. Ще неготова — «» і позначка «cw» (вікно допитає згодом)."""
    ok, url = cover(path)
    if not ok:
        frame.mark("cw")
    return url


def _want_cover(path, priority=False):
    with _LOCK:
        failed = _COV["bad"].get(path)
        if failed and time.monotonic() - failed < 60:
            return False
        _COV["bad"].pop(path, None)
        todo = _COV["todo"]
        if path in todo:
            todo[path] = todo[path] or priority
        elif len(todo) < 128:
            todo[path] = priority
        elif priority:
            # Viewport requests supersede speculative work in other tabs.
            victim = next((p for p, urgent in todo.items() if not urgent), next(iter(todo)))
            todo.pop(victim, None)
            todo[path] = True
        # A full queue is still pending, not a permanently missing image.
        if _COV["t"] is None and todo:
            _COV["t"] = threading.Thread(target=_cover_worker, name="mlf-covers", daemon=True)
            _COV["t"].start()
    return True


def _cover_worker():
    import tagger

    while True:
        with _LOCK:
            todo = _COV["todo"]
            path = next((p for p, urgent in todo.items() if urgent), next(iter(todo), None))
            if path is None:
                _COV["t"] = None
                return
        frame.VISUAL_ACTIVE.wait()  # finish current image, then pause while unfocused
        try:
            done = tagger.thumb_file(path) or tagger.thumb_ready(path)[0]
        except Exception:
            done = False
        with _LOCK:
            _COV["todo"].pop(path, None)
            if not done:  # картинка зіпсована — не питаємо щосекунди
                _COV["bad"][path] = time.monotonic()
                if len(_COV["bad"]) > 2048:
                    _COV["bad"].pop(next(iter(_COV["bad"])))
        time.sleep(0.01)  # вікно й публікація — важливіші


def _drop_silent():
    """Пропозиції, де відео виявилось без звуку: підміняємо іншим вільним відео (пісні лишаються) або прибираємо."""
    lib, videos, _, _ = _free()
    with _LOCK:
        bad = [i for i, it in enumerate(STATE["items"]) if it.get("video") and silent(library.BASE / it["video"]) is True]
        if not bad:
            return
        used = {it.get("video") for it in STATE["items"]}
        spare = [v["rel"] for v in videos if v["rel"] not in used and silent(v["path"]) is False]
        for i in reversed(bad):
            if spare:
                STATE["items"][i]["video"] = spare.pop(0)
                STATE["items"][i]["snd"] = None
            else:
                STATE["items"].pop(i)
        STATE["rev"] += 1


@frame.whole
def state(S=None, full=True):
    S = S or A.load()
    _lib0 = library.scan()
    prefetch_sound([v["path"] for v in _lib0["videos"]])
    lib, videos, songs, dup = _free()
    with _LOCK:
        if STATE["params"] is None or not STATE["items"] and (videos or songs):
            rebuild(S)
        known = set(STATE["known"])
        new_files = [i["rel"] for i in videos + songs if i["rel"] not in known]
        plan_vids = [library.BASE / it["video"] for it in STATE["items"] if it.get("video")]
    _want_probe(plan_vids + [v["path"] for v in lib["videos"]])
    _drop_silent()
    out = {"ok": True, "rev": STATE["rev"], "params": STATE["params"], "items": STATE["items"], "job": STATE["job"],
           "msg": STATE["msg"], "target": STATE["target"], "push": STATE["push"], "new": len(new_files)}
    entries_ = entries()
    out["errors"] = library.check_plan(entries_, lib)[:6] if entries_ else []
    if not full:
        out["probe"] = {v["rel"]: probe(v["path"]) for v in videos}
        return out
    vdir, mdir = lib["dirs"]
    sounds = library.sound_files()
    out.update({
        "videos": [{"rel": v["rel"], "name": v["name"], "size": v["size"], "u": _reg(v["path"]), "m": v.get("mtime", 0)}
                   for v in videos],
        "songs": [dict(_song_row(s), c=_cover(s["path"]) if k < 200 else "") for k, s in enumerate(songs)],
        "sounds": [{"p": os.path.abspath(x["path"]), "t": x["title"], "a": x["artist"], "d": x["dur"], "n": x["name"],
                    "u": _reg(x["path"]), "c": _cover(x["path"]) if str(x["path"]).lower().endswith(".mp3") else ""}
                   for x in sounds],
        "probe": {v["rel"]: probe(v["path"]) for v in videos},
        "dirs": {"video": vdir.name, "music": mdir.name, "sounds": library.sounds_dir().name,
                 "inbox": library.inbox_dir().name, "sounds_path": str(library.sounds_dir())},
        "counts": {"videos": len(lib["videos"]), "songs": len(lib["songs"]), "dup": len(dup), "sounds": len(sounds),
                   "silent": len(_silent_known(lib)),
                   "inbox": len(library.inbox_pending()), "busy": len(lib["busy"])},
        "modes": library.MODES, "per_names": PER,
        "has_test": _has_test(), "tg_ok": _tg_ok(), "week": _week_info(S, videos, songs),
        "next_no": _next_no(), "ffmpeg": _ffmpeg(),
    })
    return out


def _has_test():
    try:
        import botconfig

        return botconfig.test_channel() is not None
    except Exception:
        return False


TG_OK = {"ok": False}  # сторінка записує сюди, чи підключено Telegram-акаунт


def _tg_ok():
    return bool(TG_OK.get("ok"))


def _week_info(S, videos, songs):
    try:
        items = library.week_plan(S, videos, songs, days=7)
    except Exception:
        return None
    if not items:
        return None
    return {"n": len(items), "from": items[0]["dt"].strftime("%d.%m"), "to": items[-1]["dt"].strftime("%d.%m")}


def _next_no():
    try:
        from queueutil import next_free_name

        return next_free_name().name
    except Exception:
        return ""


def _ffmpeg():
    try:
        import media

        return bool(media.ffmpeg_path())
    except Exception:
        return False


def vplay(rel):
    """Адреса відео, яке точно покаже вбудований браузер (HEVC / завеликі — легка копія)."""
    path = library.BASE / rel
    if not path.is_file():
        return {"ok": False, "msg": "файлу вже немає"}
    try:
        import tgview

        play = tgview.playable(path)
    except Exception:
        play = path
    return {"ok": True, "u": _reg(play), "conv": Path(play) != path}


def open_dir(which):
    d = {"video": library.video_dir, "music": library.music_dir, "sounds": library.sounds_dir,
         "inbox": library.inbox_dir}.get(which)
    if d is None:
        return {"ok": False, "msg": "невідома папка"}
    path = d()
    return {"ok": library.open_folder(path), "msg": str(path)}


def handle(data):
    """Усі дії вікна «Пакетно» (з audioserve)."""
    op = data.get("op")
    msg = ""
    if op == "progress":
        with _LOCK:
            return {"ok": True, "job": dict(STATE["job"]) if STATE["job"] else None,
                    "msg": dict(STATE["msg"]) if STATE["msg"] else None}
    if op == "state":
        return state(full=data.get("full", True))
    if op == "params":
        set_params(data.get("set") or {})
    elif op == "again":
        with _LOCK:
            STATE["seed"] = random.randint(1, 10 ** 6)
            if (STATE["params"] or {}).get("mode") == "names":
                STATE["params"]["mode"] = "smart"
        rebuild()
    elif op == "item":
        set_item(int(data["i"]), data.get("set") or {})
    elif op == "add":
        msg = add_one()
    elif op == "reroll":
        msg = reroll(int(data["i"]))
    elif op == "all":
        with _LOCK:
            for it in STATE["items"]:
                it["on"] = bool(data.get("on"))
            STATE["rev"] += 1
    elif op == "refresh":
        library.invalidate()
    elif op == "inbox":  # «Розкласти inbox» — лише після підтвердження у вікні
        rep = library.sort_inbox() or {}
        library.invalidate()
        msg = (f"inbox: розкладено {rep.get('moved', 0)}, перетворено {rep.get('converted', 0)}"
               + (f"; не підійшли: {', '.join(rep['skipped'][:3])}" if rep.get("skipped") else "")
               + (f"; помилки: {'; '.join(rep['errors'][:2])}" if rep.get("errors") else "") + ".")
    elif op == "delsound":  # прибрати непотрібний звук із папки sounds — у кошик (тиждень можна відновити)
        path = Path(str(data.get("p", ""))).resolve()
        if path.parent != library.sounds_dir().resolve() or not path.is_file():
            return {"ok": False, "msg": "це не файл із папки sounds"}
        import trash

        trash.put_file(path)
        with _LOCK:
            for it in STATE["items"]:
                if it.get("snd") and Path(it["snd"]["path"]).resolve() == path:
                    it["snd"] = None
            STATE["rev"] += 1
        msg = f"«{path.name}» — у кошику (тиждень можна відновити)."
    elif op == "target":
        with _LOCK:
            STATE["target"] = "test" if data.get("target") == "test" and _has_test() else "main"
            STATE["push"] = bool(data.get("push"))
    elif op == "create":
        msg = start_create(push=bool(data.get("push")))
    elif op == "week":
        msg = start_create(week=True)
    elif op == "seen":
        with _LOCK:
            STATE["msg"] = None
        return {"ok": True}
    elif op == "vplay":
        return vplay(data.get("rel", ""))
    elif op == "open":
        return open_dir(data.get("which"))
    else:
        return {"ok": False, "msg": "невідома дія"}
    out = state(full=op in ("refresh", "params", "again", "add", "inbox", "delsound") or data.get("full", False))
    if msg:
        out["note"] = msg
        out["note_ok"] = op in ("inbox", "delsound")
    return out


def register():
    import audioserve

    audioserve.on_json("bs", handle)


def reset():
    """Для тестів і «почати заново»."""
    with _LOCK:
        STATE.update(params=None, items=[], seed=0, known=[], job=None, msg=None, target="main", push=False)
        STATE["rev"] += 1


def gc_probe():
    if len(_PROBE) > 3000:
        _PROBE.clear()

