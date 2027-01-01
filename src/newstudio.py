"""«Новий пост» без інтерфейсу: чернетка на диску (файли, підпис), перегляд «як у каналі», перевірка й створення поста.
Ним користуються обидві програми: стара (new_page.py) і нова (вікно — native/New.qml)."""
import json
import os
import re
import shutil
import threading
import time
from datetime import date, datetime
from pathlib import Path

import appsettings as A
import jobs
import library
import queue_extras
from poster import BASE
from queueutil import QUEUE_LOCK, next_free_name, rename_retry, set_target
from scheduler import SendError, scheduled_times, send_folder, set_schedule
import frame

DRAFT = BASE / "draft"  # чернетка нового поста: файли, підпис, з якого файлу взято відео
INFO = "draft.json"
FORMATS = {"8d": "1 пісня + 8D", "one": "1 пісня", "two": "2 пісні", "video": "Лише відео"}
VARS = ["{пісні}", "{виконавець}", "{назва}", "{привітання}", "{день}", "{дата}", "{хештеги}", "{свято}"]
RUN = jobs.Runner("Новий пост")
_LOCK = threading.RLock()


# ---------------------------------------------------------------------
#  Чернетка (на диску — тож не губиться, якщо піти зі сторінки чи закрити програму)
# ---------------------------------------------------------------------
def read_info():
    try:
        return json.loads((DRAFT / INFO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"names": {}, "seen": [], "video_from": ""}


def save_info(info):
    DRAFT.mkdir(exist_ok=True)
    (DRAFT / INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")


def draft_files(src=None):
    """-> (відео або None, [пісні])."""
    src = src or DRAFT
    v = src / "video.mp4"
    return (v if v.exists() else None), sorted(src.glob("song?.mp3"))


def _unlink(path):
    """Windows не дає прибрати файл, поки його щойно закриває програвач, — кілька спроб."""
    for n in range(12):
        try:
            return path.unlink(missing_ok=True)
        except PermissionError:
            if n == 11:
                raise
            time.sleep(0.1)


def _back(name, rel):
    """Файл, взятий із папок video / music, — назад на своє місце."""
    src, dest = DRAFT / name, BASE / rel
    if not src.exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest = dest.with_name(f"{dest.stem} ({int(time.time())}){dest.suffix}")
    shutil.move(str(src), str(dest))
    library.invalidate()


def return_video(info):
    """Відео, взяте з папки video (з «Добору відео» тощо), — назад у папку, а не в нікуди."""
    rel = info.get("video_from")
    v = DRAFT / "video.mp4"
    if rel and v.exists():
        dest = BASE / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            shutil.move(str(v), str(dest))
            library.invalidate()
    info["video_from"] = ""


def remove_file(name):
    """Прибирає файл із чернетки (друга пісня стає першою)."""
    with _LOCK:
        info = read_info()
        own = info.setdefault("from", {})  # пісні, взяті з папки music
        if name == "video.mp4":
            return_video(info)
        elif own.get(name):
            _back(name, own.pop(name))
        _unlink(DRAFT / name)
        if name == "song1.mp3" and (DRAFT / "song2.mp3").exists():
            rename_retry(DRAFT / "song2.mp3", DRAFT / "song1.mp3")
            info["names"]["song1.mp3"] = info["names"].pop("song2.mp3", "song1.mp3")
            if own.get("song2.mp3"):
                own["song1.mp3"] = own.pop("song2.mp3")
        else:
            info["names"].pop(name, None)
        info["seen"] = []  # поле завантаження (стара програма) теж очищаємо — інакше файл одразу повернувся б
        save_info(info)


def clear():
    with _LOCK:
        info = read_info()
        return_video(info)
        for name, rel in (info.get("from") or {}).items():
            _back(name, rel)
        shutil.rmtree(DRAFT, ignore_errors=True)


def save_caption(text):
    text = (text or "").strip()
    with _LOCK:
        if text:
            DRAFT.mkdir(exist_ok=True)
            (DRAFT / "caption.txt").write_text(text, encoding="utf-8")
        else:
            (DRAFT / "caption.txt").unlink(missing_ok=True)


def read_caption():
    try:
        return (DRAFT / "caption.txt").read_text(encoding="utf-8")
    except OSError:
        return ""


def _library_rel(path):
    """Шлях від папки програми, якщо файл лежить у video / music (інакше порожньо)."""
    p = path.resolve()
    if any(d.resolve() in p.parents for d in (library.video_dir(), library.music_dir())):
        return p.relative_to(BASE.resolve()).as_posix()
    return ""


def take_paths(paths):
    """Обрані чи перетягнуті файли — КОПІЇ в чернетку: mp4 стає відео, mp3 — піснями (до двох). Оригінали не чіпаємо.
    Лише файли з папок програми video / music переїжджають у пост (інакше вони пропонувались би вдруге), а якщо їх
    прибрати з чернетки — повертаються на місце. -> [зауваження]."""
    import media

    msgs = []
    with _LOCK:
        info = read_info()
        for raw in paths or []:
            src = Path(str(raw))
            ext = src.suffix.lower()
            if not src.is_file() or ext not in (".mp4", ".mp3"):
                msgs.append(f"«{src.name}»: потрібні mp4 (відео) або mp3 (пісні).")
                continue
            if DRAFT.resolve() in src.resolve().parents:
                continue
            songs = draft_files()[1]
            rel = _library_rel(src)
            if ext == ".mp3" and len(songs) >= 2:
                msgs.append(f"«{src.name}» не додано: у пості вже 2 пісні.")
                continue
            DRAFT.mkdir(exist_ok=True)
            if not rel:
                media.need_space(DRAFT, src.stat().st_size, factor=1.0)
            name = "video.mp4" if ext == ".mp4" else next(n for n in ("song1.mp3", "song2.mp3") if not (DRAFT / n).exists())
            part = DRAFT / (name + ".part")
            try:
                if name == "video.mp4":
                    return_video(info)
                if rel:
                    shutil.move(str(src), str(part))
                else:
                    shutil.copyfile(src, part)
                _unlink(DRAFT / name)
                os.replace(part, DRAFT / name)
                if rel:
                    library.invalidate()
                    if name == "video.mp4":
                        info["video_from"] = rel
                    else:
                        info.setdefault("from", {})[name] = rel
                    msgs.append(f"«{src.name}» переїде з папки в цей пост. Прибереш — повернеться на місце.")
            finally:
                part.unlink(missing_ok=True)
            info["names"][name] = src.name
        if DRAFT.exists():
            save_info(info)
    return msgs


# ---------------------------------------------------------------------
#  Створення
# ---------------------------------------------------------------------
def create(S, now_publish, target, when, add_8d, style=None, step=None, src=None, info=None, origin="вручну («Новий пост»)"):
    """Чернетка стає постом (у чергу або одразу в канал). -> {name, text, kind, queue}. step(текст) — що робиться зараз.
    src, info — інша папка з файлами поста замість чернетки (перетягнуте в «Чергу»)."""
    import tagger
    import videosound

    step = step or (lambda text: None)
    src, info = src or DRAFT, info or read_info()
    video, songs = draft_files(src)
    if not (video or songs):
        raise ValueError("спершу додай відео або пісню")
    note_8d = ""
    if add_8d and len(songs) == 1:  # друга пісня — 8D-версія першої (поза блокуванням черги: це довго)
        import media

        try:
            opts = (media.opts_8d(S, **dict(zip(("speed", "depth", "space", "bass"), media.PRESETS_8D[style][1:])))
                    if style in media.PRESETS_8D else media.opts_8d(S))
            step("Роблю 8D-версію пісні…")
            media.make_8d(songs[0], src / "song2.mp3", opts)
            info["names"]["song2.mp3"] = f"{Path(info['names'].get('song1.mp3', 'song')).stem} (8D).mp3"
        except Exception as e:  # пост не губимо: він буде з однією піснею, а причину скажемо
            (src / "song2.mp3").unlink(missing_ok=True)
            note_8d = f" 8D не вдалося зробити ({str(e)[:120]}) — пост з однією піснею."
    with _LOCK, QUEUE_LOCK:
        (src / INFO).unlink(missing_ok=True)
        folder = next_free_name()
        folder.parent.mkdir(exist_ok=True)
        try:
            rename_retry(src, folder)
        except OSError:  # черга на іншому диску
            shutil.move(str(src), str(folder))
        try:
            import passport

            passport.created(folder, origin, info["names"].get("video.mp4", "video.mp4") if video else "",
                             [info["names"].get(s.name, s.name) for s in songs])
        except Exception:
            pass
        if when and not now_publish:
            set_schedule(folder, when)
        set_target(folder, target)
    errors = []
    step("Готую пісні…")
    for song in sorted(folder.glob("song*.mp3")):
        _, err = tagger.process(song, info["names"].get(song.name, song.name))
        if err:
            errors.append(err)
    if video and songs and not now_publish:
        try:
            step("Перевіряю звук у відео…")
            videosound.ensure(folder, S)
        except Exception:
            pass
    if now_publish:
        import botconfig

        name = botconfig.target_name(target)
        try:
            send_folder(folder, on_step=step)
            done = {"name": folder.name, "text": f"Опубліковано в {name}!", "kind": "ok", "queue": False}
        except SendError as e:
            import humanize

            done = {"name": folder.name, "text": "Не вдалося опублікувати. " + " ".join(humanize.explain(e)) + " Пост лишився в черзі.",
                    "kind": "error", "queue": True}
    else:
        import ui

        where = " у тестовий канал" if target == "test" else ""
        when_t = f", вийде {ui.when_text(when)}" if when else " без часу"
        done = {"name": folder.name, "text": f"Пост №{folder.name} у черзі{where}{when_t}.", "kind": "ok", "queue": True}
    if errors:
        done["text"] += " Не вдалося обробити пісню (додано як є): " + "; ".join(errors[:2])
    if note_8d:
        done["text"] += note_8d
        done["kind"] = "warn" if done["kind"] == "ok" else done["kind"]
    return done


def short_when(dt):
    d = (dt.date() - date.today()).days
    day = {0: "Сьогодні", 1: "Завтра"}.get(d) or (queue_extras.WEEK_DAYS[dt.weekday()] + (f" {dt:%d.%m}" if d > 6 else ""))
    return f"{day} {dt:%H:%M}"


# ---------------------------------------------------------------------
#  Стан для вікна
# ---------------------------------------------------------------------
def _when(v):
    try:
        return datetime.fromisoformat(str(v)[:16]) if v else None
    except ValueError:
        return None


def _song(path, orig, S):
    """Пісня такою, якою її побачать у каналі: з твоїм виконавцем, обкладинкою й назвою з імені файлу, якщо тегів немає."""
    import batchstudio as bs
    import queuestudio
    import sender
    import tagger

    t, a = sender._audio_meta(path)
    if S["tag_auto"]:
        if t == path.stem:
            t = tagger._title_from_name(orig) or t
        if S["tag_artist_on"] and S["tag_artist"].strip():
            a = S["tag_artist"].strip()
    return {"n": path.name, "name": orig, "t": t, "a": a, "c": bs._cover(path), "u": bs._reg(path), "d": queuestudio._dur(path),
            "mb": round(path.stat().st_size / 1024 ** 2, 1), "e8": library.is_8d(orig) or library.is_8d(f"{t}.mp3")}


def _plain(text):
    """«🌙 М'яке» -> «М'яке»."""
    return re.sub(r"^[^\w«]+", "", text)


@frame.whole
def state(when=None, target="main", add_8d=False):
    import batchstudio as bs
    import botconfig
    import captions
    import media
    import sender
    import tagger

    S = A.load()
    with _LOCK:
        video, songs = draft_files()
        info = read_info()
        names = info["names"]
        v = None
        if video:
            bs._want_probe([video])
            v = {"name": names.get("video.mp4", "відео"), "mb": round(video.stat().st_size / 1024 ** 2, 1), "vpath": str(video), "probe": bs.probe(video)}
        rows = [_song(s, names.get(s.name, s.name), S) for s in songs]
        checks = queue_extras.preflight(DRAFT, S) if video or songs else []
        if S.get("tag_auto"):  # назву в тегах програма запише сама під час створення — не лякаємо зайвим
            checks = [c for c in checks if "немає назви в тегах" not in c[1]]
        for s in songs:
            own = f"«{names.get(s.name, s.name)}»"
            checks = [(lvl, t.replace(s.name, own).replace(f"«{s.stem}»", own)) for lvl, t in checks]
        cap = read_caption()
        tags = [(r["a"], r["t"]) for r in rows]
        if add_8d and len(tags) == 1:
            tags.append((tags[0][0], f"{tags[0][1]} (8D)"))
        shown = sender.extra_caption(DRAFT, when, tags) if video else ""
    btns = botconfig.link_buttons(S, DRAFT)
    help_ = dict(captions.HELP)
    slots = library.week_slots(S, 3, date.today(), scheduled_times())
    test = botconfig.test_channel() is not None
    per = A.batch_per(S)
    preset = S.get("d8_preset") if S.get("d8_preset") in media.PRESETS_8D else next(iter(media.PRESETS_8D))
    return {
        "ok": True, "video": v, "songs": rows, "caption": cap, "shown": shown, "limit": queue_extras.CAPTION_LIMIT,
        "sig": botconfig.build_signature(S, DRAFT, for_buttons=True) if btns else botconfig.signature(DRAFT), "btns": [t for t, _ in btns],
        "checks": [{"k": k, "t": t} for k, t in checks], "tags": tagger.describe(S) if songs else "",
        "slots": [{"v": s.strftime("%Y-%m-%dT%H:%M"), "t": short_when(s)} for s in slots],
        "vars": [{"k": x, "t": help_.get(x, "")} for x in VARS], "formats": [{"k": k, "t": t} for k, t in FORMATS.items()],
        "fmt": {"8d": "8d", 1: "one", 2: "two"}.get(per, "8d"), "presets": [{"k": k, "t": _plain(p[0])} for k, p in media.PRESETS_8D.items()],
        "preset": preset, "ffmpeg": bool(media.ffmpeg_path()), "test": test,
        "names": {"main": botconfig.target_name("main"), "test": botconfig.target_name("test") if test else ""}, **RUN.state(),
    }


def handle(data):
    op = data.get("op")
    if op == "progress":
        return {"ok": True, **RUN.state()}
    when, target = _when(data.get("when")), "test" if data.get("target") == "test" else "main"
    note, kind = "", ""
    if op == "seen":
        RUN.msg = None
    elif RUN.job and op != "state":
        note = "Зачекай, поки закінчу з цим постом."
    elif op == "add":
        msgs = take_paths(data.get("paths"))
        note, kind = " ".join(msgs[:3]), "" if all("переїде" in m for m in msgs) else "warn"
    elif op == "remove":
        name = str(data.get("n"))
        if re.fullmatch(r"video\.mp4|song[12]\.mp3", name):
            remove_file(name)
    elif op == "clear":
        clear()
    elif op == "caption":
        save_caption(data.get("text"))
    elif op == "create":
        import botconfig

        if target == "test" and botconfig.test_channel() is None:
            target = "main"
        now = bool(data.get("now"))
        save_caption(data.get("text"))
        title = f"Публікую в {botconfig.target_name(target)}" if now else "Створюю пост"

        def go(step):
            done = create(A.load(), now, target, when, bool(data.get("add8")), data.get("style"), step)
            return done["kind"], done["text"], {"name": done["name"], "queue": done["queue"]}

        note = RUN.start(title, go)
    out = state(when, target, bool(data.get("add8")))
    if note:
        out["note"], out["note_kind"] = note, kind
    return out
