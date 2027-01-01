"""Сторінка «Провідник»: вміст папок video і music у вигляді провідника Windows —
зверху відео (великі значки з кадром, перегляд), знизу пісні (список із прослуховуванням).
Логіка — тут; вікно (iframe) працює через локальний сервер плеєра (audioserve, POST /j/<ключ>/fv).
"""
import os
import subprocess
from pathlib import Path

import library
import frame

REFRESH_KEY = "fv_refresh"


def _rel_path(rel, kinds=("video", "music")):
    """Шлях файлу лише з папок video / music (захист від «../»)."""
    p = (library.BASE / str(rel)).resolve()
    roots = {"video": library.video_dir().resolve(), "music": library.music_dir().resolve()}
    for k in kinds:
        if roots[k] in p.parents and p.is_file():
            return p
    return None


@frame.whole
def state():
    import batchstudio as bs

    lib = library.scan()
    dup = library.duplicates(lib)
    vids = [{"rel": v["rel"], "name": v["name"], "size": v["size"], "m": v.get("mtime", 0), "u": bs._reg(v["path"]),
             "dup": v["rel"] in dup} for v in lib["videos"]]
    songs = [{"rel": s["rel"], "name": s["name"], "t": s.get("title") or Path(s["name"]).stem, "a": s.get("artist") or "",
              "d": int(s.get("dur") or 0), "e8": bool(s.get("is8d")), "size": s["size"], "m": s.get("mtime", 0),
              "u": bs._reg(s["path"]), "c": bs._cover(s["path"]) if k < 300 else "", "dup": s["rel"] in dup}
             for k, s in enumerate(lib["songs"])]
    bs._want_probe([v["path"] for v in lib["videos"][:400]])
    # This eager transcode was for the legacy browser. Native Qt reads local
    # files directly and does not use these copies; on a laptop, warming 150
    # clips was wasting CPU/disk for videos that might never be opened.
    if not frame.LAZY["covers"]:
        try:
            import tgview
            tgview.warm([v["path"] for v in lib["videos"][:150]])
        except Exception:
            pass
    vdir, mdir = lib["dirs"]
    return {"ok": True, "videos": vids, "songs": songs, "busy": lib["busy"],
            "probe": {v["rel"]: bs.probe(v["path"]) for v in lib["videos"]},
            "dirs": {"video": vdir.name, "music": mdir.name, "base": library.BASE.name}}


def handle(data):
    import batchstudio as bs

    op = data.get("op")
    if op == "state":
        return state()
    if op == "probe":
        lib = library.scan()
        return {"ok": True, "probe": {v["rel"]: bs.probe(v["path"]) for v in lib["videos"]}}
    if op == "refresh":
        library.invalidate()
        return state()
    if op == "vplay":
        return bs.vplay(data.get("rel", ""))
    if op == "open":
        return bs.open_dir(data.get("which"))
    if op == "sounds":
        return sounds()
    if op == "addsound":
        return add_sound(data)
    path = _rel_path(data.get("rel", ""))
    if path is None:
        return {"ok": False, "msg": "файлу вже немає"}
    if op == "reveal":
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(path)])  # noqa: S603,S607 — свій файл
            return {"ok": True}
        return {"ok": library.open_folder(path.parent), "msg": str(path.parent)}
    if op == "trash":
        import trash
        import undo

        slot = trash.put_file(path)
        library.invalidate()
        out = state()
        out["undo"] = undo.offer(f"«{path.name}» у кошику.", slots=[slot])
        out["note"] = f"«{path.name}» — у кошику (тиждень можна відновити: Налаштування → Кошик)."
        return out
    return {"ok": False, "msg": "невідома дія"}


def sounds():
    """Що можна накласти на відео: спершу папка sounds (заготовлені звуки), потім пісні з music."""
    import batchstudio as bs

    out = []
    for f in library.sound_files():
        p = Path(f["path"])
        out.append({"id": "s:" + p.name, "src": "sounds", "t": f.get("title") or p.stem, "a": f.get("artist") or "",
                    "d": int(f.get("dur") or 0), "u": bs._reg(p), "c": bs._cover(p) if p.suffix.lower() == ".mp3" else ""})
    for s_ in library.scan()["songs"]:
        if s_.get("is8d"):
            continue  # 8D на відео звучить дивно — не пропонуємо
        out.append({"id": "m:" + s_["rel"], "src": "music", "t": s_.get("title") or Path(s_["name"]).stem, "a": s_.get("artist") or "",
                    "d": int(s_.get("dur") or 0), "u": bs._reg(s_["path"]), "c": ""})
    d = library.sounds_dir(create=False)
    return {"ok": True, "items": out, "sounds_dir": d.name if d else "sounds"}


def _sound_path(sid):
    sid = str(sid or "")
    if sid.startswith("s:"):
        d = library.sounds_dir(create=False)
        p = (d / sid[2:]).resolve() if d else None
        return p if p and p.parent == d.resolve() and p.is_file() else None
    if sid.startswith("m:"):
        return _rel_path(sid[2:], kinds=("music",))
    return None


def add_sound(data):
    """Накласти звук на відео з папки video. Якщо в відео вже був звук — оригінал іде в кошик (тиждень можна відновити)."""
    import shutil
    import tempfile

    import batchstudio as bs
    import videosound

    video = _rel_path(data.get("rel", ""), kinds=("video",))
    song = _sound_path(data.get("snd"))
    if video is None:
        return {"ok": False, "msg": "відео вже немає"}
    if song is None:
        return {"ok": False, "msg": "цього звуку вже немає"}
    got = videosound.info(video)
    had = bool(got and got[1])
    if had:  # копія оригіналу — у кошик програми, щоб можна було повернути
        try:
            import trash

            tmpd = Path(tempfile.mkdtemp(prefix="mlf_orig_"))
            keep = tmpd / video.name
            shutil.copy2(video, keep)
            trash.put_file(keep)
            shutil.rmtree(tmpd, ignore_errors=True)
        except Exception:
            pass
    mode = data.get("mode") if data.get("mode") in videosound.STARTS else "chorus"
    try:
        a, b = data.get("start"), data.get("end")
        a = float(a) if a is not None else None
        b = float(b) if b is not None else None
    except (TypeError, ValueError):
        a = b = None
    old = video.stat().st_mtime
    try:
        res = videosound.add_file(video, song, mode, force=True, start=a, end=b)
    except RuntimeError as e:
        return {"ok": False, "msg": f"Звук не додано: {e}"}
    try:  # щойно змінений файл виглядав би як «ще копіюється» і на хвилину зник би зі списку
        os.utime(video, (old + 2, old + 2))
    except OSError:
        pass
    library.invalidate()
    bs._want_probe([video])
    out = state()
    out["note"] = f"Готово: на «{video.name}» — {res[0] if res else 'звук'}." + (" Оригінал зі старим звуком — у кошику." if had else "")
    out["done"] = data.get("rel")
    return out


def register():
    import audioserve

    audioserve.on_json("fv", handle)
