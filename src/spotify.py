"""Папка spotify: пісні, які вже вийшли в канал, копіюються сюди (для свого плейлиста).

Після публікації поста (ботом або відкладеним постом Telegram) його пісні КОПІЮЮТЬСЯ
в папку spotify у папці програми з зрозумілими назвами «Виконавець - Назва.mp3».
Копія, а не переміщення: в «Історії» пост лишається цілим (його можна повторити).
Однакові пісні не дублюються (порівнюється звук, а не назва чи теги).
Пости в тестовий канал сюди не потрапляють.

Spotify для комп'ютера: Налаштування → «Файли на цьому пристрої» → «Додати джерело» →
обрати цю папку. Пісні з'являться в «Локальні файли», звідти їх можна додати в плейлист.
"""
import os
import re
import shutil
import threading
from pathlib import Path

from applog import get_logger
from poster import BASE, DONE

log = get_logger()

NAMES = ("spotify",)
_LOCK = threading.Lock()
_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def folder(create=True):
    """Папка spotify (назва без урахування регістру: Spotify, SPOTIFY…)."""
    try:
        for child in sorted(BASE.iterdir()):
            if child.is_dir() and child.name.lower() in NAMES:
                return child
    except OSError:
        pass
    d = BASE / NAMES[0]
    if create:
        d.mkdir(exist_ok=True)
    return d


def _tags(song):
    try:
        from mutagen.easyid3 import EasyID3

        t = EasyID3(str(song))
        return (t.get("artist") or [""])[0].strip(), (t.get("title") or [""])[0].strip()
    except Exception:
        return "", ""


def nice_name(song):
    """«Виконавець - Назва.mp3» з тегів пісні (або з назви файлу)."""
    artist, title = _tags(song)
    if title and artist and not title.lower().startswith(artist.lower()):
        stem = f"{artist} - {title}"
    else:
        stem = title or Path(song).stem
    stem = re.sub(r"\s+", " ", _BAD.sub(" ", stem)).strip(" .")[:150] or "song"
    return stem + ".mp3"


def _is_8d(song):
    import library

    _, title = _tags(song)
    return library.is_8d(Path(song).name) or (title and library.is_8d(title + ".mp3"))


def export(post_folder, settings=None):
    """Копіює пісні опублікованого поста в папку spotify. -> список нових файлів.
    Ніколи не зупиняє публікацію: помилки лише пишуться в журнал."""
    import appsettings as A
    import library
    from queueutil import get_target

    s = settings or A.load()
    post_folder = Path(post_folder)
    if not s["spotify_enabled"] or get_target(post_folder) == "test":
        return []
    songs = sorted(post_folder.glob("*.mp3"))
    if not s["spotify_8d"]:
        songs = [p for p in songs if not _is_8d(p)]
    if not songs:
        return []
    out = []
    with _LOCK:
        try:
            dest_dir = folder()
            have = {library.fingerprint(p) for p in dest_dir.glob("*.mp3")}
            for song in songs:
                fp = library.fingerprint(song)
                if fp and fp in have:
                    continue  # ця пісня вже є в папці
                name = nice_name(song)
                dest = dest_dir / name
                n = 2
                while dest.exists():
                    dest = dest_dir / f"{Path(name).stem} ({n}).mp3"
                    n += 1
                tmp = dest.with_name(dest.name + ".part")
                shutil.copy2(song, tmp)
                os.replace(tmp, dest)
                have.add(fp)
                out.append(dest)
        except Exception as e:
            log.warning("Папка spotify: не вдалося скопіювати пісні поста %s: %s", post_folder.name, e)
    if out:
        log.info("У папку spotify додано: %s", ", ".join(p.name for p in out))
    return out


def export_history(on_step=None):
    """Копіює пісні з усіх уже опублікованих постів (архів done). -> скільки додано."""
    import appsettings as A

    s = dict(A.load(), spotify_enabled=True)
    added = 0
    posts = sorted(p for p in DONE.iterdir() if p.is_dir()) if DONE.is_dir() else []
    for n, post in enumerate(posts, 1):
        if on_step:
            on_step(n, len(posts))
        added += len(export(post, s))
    return added
