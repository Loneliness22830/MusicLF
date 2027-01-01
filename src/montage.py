"""Папка «Для монтажу»: копії вибраних у «Плеєрі» пісень під їхніми старими назвами.

У постах файли звуться song1.mp3, song2.mp3, а виконавцем стоїть канал — у відеоредакторі їх не розрізнити.
Тут копія зветься так, як пісня звалась до програми («In the Name of Love - Martin Garrix.mp3»), і та сама назва
записана всередині файлу. Самі пости, черга й архів не змінюються. Сама програма сюди нічого не додає."""
import os
import re
import shutil
import threading
from pathlib import Path

import frame
from applog import get_logger
from poster import BASE

log = get_logger()
NAME = "Для монтажу"
_LOCK = threading.Lock()
_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_DULL = re.compile(r"(song|audio|track|music|voice|file|пісня|аудіо)?[ _-]*\d*", re.I)  # такі назви нічого не кажуть
_8D = re.compile(r"[\s_-]*[(\[]?\b8\s?d\b(?:\s*audio)?[)\]]?", re.I)


def folder(create=False):
    d = BASE / NAME
    if create:
        d.mkdir(exist_ok=True)
    return d


@frame.once()
def _channel():
    import appsettings as A

    return str(A.load().get("tag_artist") or "").strip()


@frame.once()
def _sources(post):
    """Початкові назви пісень поста з його паспорта (у пості з піснею й готовою 8D-версією — лише пісня)."""
    import passport

    if frame.has(post, passport.FILE) is False:
        return []
    return [Path(str(n)).stem for n in (passport.read(post).get("sources") or {}).get("songs") or []]


def _no_channel(text):
    ch = _channel()
    return re.sub(r"^\s*" + re.escape(ch) + r"\s*[-–—]\s*", "", text, flags=re.I) if ch else text


def old_name(path):
    """Стара назва пісні без розширення: з паспорта поста, а якщо його немає — з тегів чи імені файлу."""
    import library
    import songinfo

    path = Path(path)
    tag = songinfo.get(path)
    title, artist = _no_channel((tag["t"] or "").strip()), (tag["a"] or "").strip()
    is8d = library.is_8d(path.name) or library.is_8d(title + ".mp3")
    name = ""
    m = re.fullmatch(r"song(\d+)", path.stem, re.I)
    if m:
        src, i = _sources(path.parent), int(m.group(1)) - 1
        if i < len(src):
            name = src[i]
        elif i == 1 and len(src) == 1:  # друга пісня — 8D-версія першої, зроблена програмою
            name, is8d = src[0], True
    elif path.stem:
        name = path.stem
    name = _no_channel(name)
    if not name or _DULL.fullmatch(name.strip()):
        name = title or name or path.stem
        if title and artist and artist.lower() != _channel().lower() and artist.lower() not in title.lower():
            name = f"{artist} - {title}"
    if is8d:
        name = (_8D.sub("", name).strip() or name) + " (8D)"
    return re.sub(r"\s+", " ", _BAD.sub(" ", name)).strip(" .")[:150] or path.stem


@frame.once(copy=list)
def songs():
    """Копії в папці, від найновішої."""
    d = folder()
    try:
        with os.scandir(d) as it:
            got = [(e.stat().st_mtime, e.name) for e in it if e.name.lower().endswith(".mp3") and e.is_file()]
    except OSError:
        return []
    return [d / n for _, n in sorted(got, reverse=True)]


@frame.once()
def prints():
    """Відбитки звуку копій: за ними видно, що пісня вже тут (назви в різних пісень можуть збігатись)."""
    import library

    return frozenset(filter(None, map(library.fingerprint, songs())))


def has(path):
    import library

    return bool(prints()) and library.fingerprint(path) in prints()


def _retag(path, name):
    from mutagen.id3 import ID3, TIT2, ID3NoHeaderError

    try:
        tags = ID3(str(path))
    except ID3NoHeaderError:
        tags = ID3()
    tags.delall("TIT2")
    tags.add(TIT2(encoding=1, text=[name]))
    ch = _channel().lower()
    for key in ("TPE1", "TPE2"):  # виконавцем стояв канал — у монтажі це лише заважає
        if ch and any(str(t).strip().lower() == ch for fr in tags.getall(key) for t in fr.text):
            tags.delall(key)
    tags.save(str(path), v2_version=3)


def add(paths):
    """Копіює пісні. -> {"new": [назви], "had": скільки вже було, "bad": [(назва, чому)]}."""
    import audiofix
    import library

    out = {"new": [], "had": 0, "bad": []}
    with _LOCK:
        d = folder(create=True)
        have = {library.fingerprint(p) for p in songs()}
        for src in map(Path, paths):
            name = old_name(src)
            tmp = None
            try:
                fp = library.fingerprint(src)
                if fp is None:
                    raise ValueError("файлу вже немає")
                if fp in have:
                    out["had"] += 1
                    continue
                if not audiofix.duration(src):
                    raise ValueError("файл не читається, звуку в ньому немає")
                dest, n = d / f"{name}.mp3", 2
                while dest.exists():
                    dest, n = d / f"{name} ({n}).mp3", n + 1
                tmp = d / f".{os.getpid()}_{threading.get_ident()}.part"
                shutil.copyfile(src, tmp)
                try:
                    _retag(tmp, dest.stem)
                except Exception as e:  # назва файлу однаково стара — копія придатна
                    log.warning("Для монтажу: теги «%s» не змінено: %s", dest.name, e)
                os.replace(tmp, dest)
                have.add(fp)
                out["new"].append(dest.stem)
            except (OSError, ValueError) as e:
                if tmp is not None:
                    tmp.unlink(missing_ok=True)
                full = getattr(e, "errno", None) == 28
                out["bad"].append((name, "на диску немає місця" if full else str(e) if isinstance(e, ValueError) else e.strerror or "не вдалося скопіювати"))
                if full:
                    break
    if out["new"]:
        log.info("Для монтажу скопійовано: %s", ", ".join(out["new"]))
    return out


def copy_of(path):
    """Копія цієї пісні в папці (порівнюється звук) або None."""
    import library

    fp = library.fingerprint(path)
    return next((p for p in songs() if fp and library.fingerprint(p) == fp), None)


def words(r):
    """Повідомлення для вікна."""
    n = len(r["new"])
    if n == 1:
        t = f"У папці «{NAME}»: {r['new'][0]}"
    else:
        t = f"Скопійовано в «{NAME}»: {n}" if n else ""
    if r["had"]:
        t += (". " if t else "") + ("Ця пісня вже там є" if r["had"] == 1 and not n and not r["bad"] else f"Уже були там: {r['had']}")
    if r["bad"]:
        t += (". " if t else "") + "Не скопійовано: " + "; ".join(f"{a} — {b}" for a, b in r["bad"][:3]) + ("…" if len(r["bad"]) > 3 else "")
    return t
