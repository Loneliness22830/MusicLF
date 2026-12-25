"""Файли, перетягнуті в «Чергу», стають постами: одне відео і до двох пісень — один пост; кілька відео — кілька постів.

Спершу plan() показує, що з чого вийде, і лише після згоди make() створює. Чернетку «Нового поста» не чіпаємо.
"""
import re
import shutil
import time
from datetime import date
from pathlib import Path

import appsettings as A
import library
from applog import get_logger
from poster import BASE, QUEUE

log = get_logger()
MOST = 40


def _natural(p):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.stem.lower())]


def _files(paths):
    out = []
    for raw in paths or []:
        p = Path(str(raw))
        if p.is_dir():
            out += sorted((x for x in p.iterdir() if x.is_file()), key=_natural)
        elif p.is_file():
            out.append(p)
    return list(dict.fromkeys(out))


def split(paths):
    """-> ([(відео або None, [пісні])], пояснення, чому не вийшло, скільки файлів зайвих)."""
    files = _files(paths)
    vids = sorted((f for f in files if f.suffix.lower() == ".mp4"), key=_natural)
    songs = sorted((f for f in files if f.suffix.lower() == ".mp3"), key=lambda f: (_natural(Path(f.stem.replace("(8D)", "").strip() + ".x")), library.is_8d(f.name)))
    other = len(files) - len(vids) - len(songs)
    v, s = len(vids), len(songs)
    if not v and not s:
        return [], "Потрібні mp4 (відео) або mp3 (пісні).", other
    if v <= 1 and s <= 2:
        return [(vids[0] if v else None, sorted(songs, key=lambda f: library.is_8d(f.name)))], "", other
    if v > MOST:
        return [], f"За раз — не більше {MOST} відео.", other
    if v > 1 and s in (0, v, 2 * v):
        k = s // v
        return [(vid, songs[i * k:(i + 1) * k]) for i, vid in enumerate(vids)], "", other
    if v <= 1:
        return [], "В одному пості — одне відео і до двох пісень. Прибери зайві файли або склади пости в «Пакетно».", other
    return [], f"Відео {v}, пісень {s}: незрозуміло, що до чого. Потрібно порівну або по дві пісні на кожне відео. Або склади пости в «Пакетно».", other


def _slot(S):
    from scheduler import scheduled_times

    return next(iter(library.week_slots(S, 1, date.today(), scheduled_times())), None)


def plan(paths):
    import media
    import ui

    posts, why, other = split(paths)
    if why:
        return {"ok": False, "msg": why}
    S = A.load()
    slot = _slot(S)
    return {"ok": True, "posts": [{"v": v.name if v else "", "s": [x.name for x in s]} for v, s in posts], "other": other,
            "slot": ui.when_text(slot) if slot else "", "one": any(len(s) == 1 and not library.is_8d(s[0].name) for _, s in posts),
            "eight": A.batch_per(S) == "8d" and bool(media.ffmpeg_path()), "ffmpeg": bool(media.ffmpeg_path()),
            "own": sum(bool(_own(f)) for v, s in posts for f in [v, *s] if f)}


def _own(path):
    """Файл із папок програми video / music (після створення поста його там не лишаємо — інакше запропонується вдруге)."""
    p = path.resolve()
    return any(d.resolve() in p.parents for d in (library.video_dir(), library.music_dir()))


def make(paths, auto, add8, step):
    """Створює пости. -> (вид, текст, {"id": перший пост})."""
    import media
    import newstudio
    from queueutil import post_uid

    posts, why, _ = split(paths)
    if why:
        return "error", why
    made, bad, notes = [], [], []
    for i, (vid, songs) in enumerate(posts, 1):
        head = f"Пост {i} із {len(posts)}: " if len(posts) > 1 else ""
        tmp = BASE / "temp_8d" / f"post_{time.time_ns()}"
        try:
            S = A.load()
            tmp.mkdir(parents=True)
            names = {}
            for src, name in [(vid, "video.mp4")] * bool(vid) + [(s, f"song{k}.mp3") for k, s in enumerate(songs, 1)]:
                step(head + f"копіюю «{src.name}»")
                media.need_space(tmp, src.stat().st_size, factor=1.0)
                shutil.copyfile(src, tmp / name)
                names[name] = src.name
            eight = add8 and len(songs) == 1 and not library.is_8d(songs[0].name)
            done = newstudio.create(S, False, "main", _slot(S) if auto else None, eight, step=lambda t, h=head: step(h + t[:1].lower() + t[1:] if h else t),
                                    src=tmp, info={"names": names}, origin="перетягнуто в «Чергу»")
            made.append(done["name"])
            if done["kind"] != "ok":
                notes.append(done["text"].split(". ", 1)[-1])
            for src in filter(None, [vid, *songs]):
                if _own(src):
                    src.unlink(missing_ok=True)
                    library.invalidate()
        except Exception as e:
            log.exception("Пост із перетягнутих файлів")
            bad.append(f"«{(vid or songs[0]).name}»: {e}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    if len(made) == 1 and not bad:
        text = done["text"]
    else:
        text = f"Створено постів: {len(made)}." + (" Не вийшло: " + "; ".join(bad[:3]) if bad else "") + (" " + notes[0] if notes else "")
    first = QUEUE / made[0] if made else None
    return ("error" if not made else "warn" if bad or notes else "ok"), text, {"id": post_uid(first) if first is not None and first.is_dir() else ""}
