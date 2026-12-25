"""Збір статистики для екрана очікування (без Streamlit)."""
import io
import os
import re
import shutil
import time
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

from poster import BASE, DONE, QUEUE, list_queue
from scheduler import get_error, get_schedule
import frame

try:
    import tg_schedule
except Exception:
    tg_schedule = None

# 2026-12-01_09-30[-15]_001  (час із назви папки в done/)
NAME_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})_(\d{2})-(\d{2})(?:-(\d{2}))?_")


def _read_tags(source):
    """(назва, виконавець) із тегів mp3; порожні рядки, якщо тегів немає."""
    try:
        import names

        if isinstance(source, str):  # файл на диску — з пам'яті, якщо він не змінився
            import songinfo

            i = songinfo.get(source)
            return (names.fix_text((i["t"] or "").strip()), names.fix_text((i["a"] or "").strip()))
        from mutagen.easyid3 import EasyID3

        tags = EasyID3(source)
        return (names.fix_text(tags.get("title", [""])[0].strip()), names.fix_text(tags.get("artist", [""])[0].strip()))
    except Exception:
        return "", ""


@lru_cache(maxsize=2048)
def song_tags(path_str):
    return _read_tags(path_str)


def song_title(path_str):
    title, artist = song_tags(path_str)
    if title and artist:
        return f"{artist} — {title}"
    return title or os.path.splitext(os.path.basename(path_str))[0]


def get_song_tags(path):
    title, artist = song_tags(str(path))
    return {"title": title, "artist": artist}


def set_song_tags(path, title, artist):
    """Записує назву й виконавця в mp3 (створює теги, якщо їх не було)."""
    import mutagen

    audio = mutagen.File(str(path), easy=True)
    if audio is None:
        raise RuntimeError("не вдалося відкрити mp3")
    if audio.tags is None:
        audio.add_tags()
    audio["title"] = [title.strip()]
    audio["artist"] = [artist.strip()]
    audio.save()
    clear_caches()
    import archive

    archive.touched(os.path.dirname(os.path.abspath(str(path))))


def song_key(artist, title):
    norm = lambda x: re.sub(r"\s+", " ", x.strip().lower())
    return f"{norm(artist)}|{norm(title)}"


def describe(folder):
    songs = [song_title(str(s)) for s in frame.glob(folder, "*.mp3")]
    has = frame.has(folder, "video.mp4")
    return {"video": (folder / "video.mp4").exists() if has is None else has, "songs": songs}


@lru_cache(maxsize=4096)
def _summary_cached(path_str, mtime_ns):
    d = describe(Path(path_str))
    parts = []
    if d["video"]:
        parts.append("🎬 відео")
    parts += [f"🎵 {t}" for t in d["songs"]]
    return " · ".join(parts) if parts else "порожній пост"


def summary(folder):
    """Короткий опис вмісту поста одним рядком (з кешем)."""
    try:
        mtime = folder.stat().st_mtime_ns
    except OSError:
        mtime = 0
    return _summary_cached(str(folder), mtime)


def clear_caches():
    song_tags.cache_clear()
    _summary_cached.cache_clear()
    _SIZE_CACHE.clear()
    _POSTS_CACHE.clear()
    _KNOWN_CACHE.clear()


_POSTS_CACHE = {}


def published_posts():
    """Усі пости з done/, від найновіших до найстаріших (з кешем: список
    перечитується лише коли в done/ щось додалось або зникло)."""
    try:
        key = DONE.stat().st_mtime_ns
    except OSError:
        return []
    cached = _POSTS_CACHE.get("posts")
    if cached and cached[0] == key:
        return cached[1]
    posts = _scan_published()
    _POSTS_CACHE["posts"] = (key, posts)
    return posts


def _scan_published():
    import archive

    posts = []
    for name, mtime in archive.listing():
        f = DONE / name
        m = NAME_RE.match(name)
        if m:
            y, mo, d, h, mi, s = m.groups()
            dt = datetime(int(y), int(mo), int(d), int(h), int(mi), int(s or 0))
            has_seconds = s is not None
        else:  # старі папки без дати в назві
            dt = datetime.fromtimestamp(mtime / 1e9)
            has_seconds = True
        via = "Telegram" if archive.get(f, mtime, deep=False)["tg"] else "бот"
        posts.append({"dt": dt, "via": via, "folder": f, "seconds": has_seconds and via == "бот"})
    posts.sort(key=lambda p: p["dt"], reverse=True)
    return posts


_SIZE_CACHE = {}
SIZE_TTL = 120  # секунд: підрахунок розміру тек не потрібен частіше


def dir_size(path, use_cache=True):
    key = str(path)
    now = time.time()
    if use_cache:
        hit = _SIZE_CACHE.get(key)
        if hit and now - hit[0] < SIZE_TTL:
            return hit[1]
    total, todo = 0, [str(path)]
    while todo:  # scandir: на Windows розмір приходить разом зі списком файлів
        try:
            with os.scandir(todo.pop()) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            todo.append(e.path)
                        else:
                            total += e.stat().st_size
                    except OSError:
                        continue
        except OSError:
            continue
    _SIZE_CACHE[key] = (now, total)
    return total


# ---------- бібліотека пісень: захист від дублів ----------
_KNOWN_CACHE = {}
KNOWN_TTL = 30


def known_songs():
    """{ключ пісні: (як показати, коли/де)} для опублікованих, черги й Telegram."""
    now = time.time()
    hit = _KNOWN_CACHE.get("known")
    if hit and now - hit[0] < KNOWN_TTL:
        return hit[1]
    known = {}

    def add(folder, when, where):
        for song in folder.glob("*.mp3"):
            title, artist = song_tags(str(song))
            if title:
                known.setdefault(song_key(artist, title), (song_title(str(song)), when, where))

    import archive

    for p in published_posts():
        d = archive.of(p)
        for name, (title, artist) in zip(d["songs"], d["tags"]):
            if title:
                known.setdefault(song_key(artist, title), (f"{artist} — {title}" if artist else title, p["dt"], "опубліковано"))
    for f in list_queue():
        add(f, get_schedule(f), "у черзі")
    if tg_schedule:
        for f, dt, _ in tg_schedule.list_scheduled():
            add(f, dt, "відкладено в Telegram")
    _KNOWN_CACHE["known"] = (now, known)
    return known


def check_uploads(videos, songs):
    """Перевіряє завантажені файли. Повертає список попереджень (markdown)."""
    warnings = []
    known = known_songs()

    seen, dupes, notags, repeated = set(), [], [], []
    for f in songs:
        title, artist = _read_tags(io.BytesIO(f.getvalue()))
        if not title:
            notags.append(f.name)
            continue
        key = song_key(artist, title)
        shown = f"{artist} — {title}" if artist else title
        if key in seen:
            repeated.append(shown)
        seen.add(key)
        if key in known:
            _, when, where = known[key]
            when_txt = f", {when:%d.%m.%Y}" if when else ""
            dupes.append(f"{shown} ({where}{when_txt})")
    if dupes:
        warnings.append("🔁 **Такі пісні вже були:**\n" + "\n".join(f"- {d}" for d in dupes))
    if repeated:
        warnings.append("👯 **Повторюються серед завантажених:** " + ", ".join(repeated))
    if notags:
        warnings.append(
            "🏷 **Немає тегів (у Telegram буде назва файлу):** " + ", ".join(notags)
            + ". Теги можна дописати в черзі після створення постів."
        )

    big = [v.name for v in videos if v.size > 49 * 1024 * 1024]
    if big:
        ready = bool(tg_schedule and tg_schedule.status()[0])
        warnings.append(
            "📦 **Відео більше 50 МБ:** " + ", ".join(big) + ". "
            + (
                "Такі файли підуть через Telegram-акаунт."
                if ready
                else "Бот їх не надішле: налаштуй Telegram (вкладка «В Telegram») або стисни відео в черзі."
            )
        )
    return warnings


def collect(now=None, sizes=True):
    """sizes=False — без підрахунку розміру папок (обхід усього архіву): екрану очікування він не потрібен."""
    now = now or datetime.now()
    posts = published_posts()
    today = now.date()

    data = {
        "now": now,
        "total": len(posts),
        "via_bot": sum(1 for p in posts if p["via"] == "бот"),
        "today": sum(1 for p in posts if p["dt"].date() == today),
        "week": sum(1 for p in posts if p["dt"] >= now - timedelta(days=7)),
        "month": sum(1 for p in posts if p["dt"] >= now - timedelta(days=30)),
        "first": posts[-1]["dt"] if posts else None,
        "last": posts[0] if posts else None,
        "recent": posts[:8],
    }
    data["via_tg"] = data["total"] - data["via_bot"]

    # публікації по днях за останні 14 днів
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    counts = {d: 0 for d in days}
    for p in posts:
        if p["dt"].date() in counts:
            counts[p["dt"].date()] += 1
    data["per_day"] = [(d, counts[d]) for d in days]
    data["avg14"] = sum(counts.values()) / 14

    # черга та плани
    queue = list_queue()
    upcoming, no_time, errors = [], 0, []
    for f in queue:
        dt = get_schedule(f)
        if dt:
            upcoming.append({"dt": dt, "via": "бот", "folder": f})
        else:
            no_time += 1
        err = get_error(f)
        if err:
            errors.append((f.name, err))

    tg_items = tg_schedule.list_scheduled() if tg_schedule else []
    tg_msgs = 0
    for f, dt, ids in tg_items:
        tg_msgs += len(ids)
        upcoming.append({"dt": dt, "via": "Telegram", "folder": f})
    upcoming.sort(key=lambda x: x["dt"])

    data.update(
        queue_count=len(queue),
        no_time=no_time,
        upcoming=upcoming,
        errors=errors,
        tg_count=len(tg_items),
        tg_msgs=tg_msgs,
        overdue=sum(
            1 for u in upcoming if u["via"] == "бот" and u["dt"] < now - timedelta(minutes=5)
        ),
    )

    if not sizes:
        return data
    # диск
    usage = shutil.disk_usage(BASE)
    data.update(
        disk_free=usage.free,
        disk_total=usage.total,
        size_queue=dir_size(QUEUE),
        size_tg=dir_size(BASE / "scheduled"),
        size_done=dir_size(DONE),
    )
    return data


# ---------------------------------------------------------------------
#  Повтори: пісня вже була, той самий виконавець надто часто
# ---------------------------------------------------------------------
_NOISE = {"8d", "audio", "official", "video", "music", "lyrics", "lyric", "remix", "hd", "hq", "feat", "ft", "the"}


def _words(text):
    return set(re.findall(r"[^\W_]+", (text or "").lower())) - _NOISE


def loose_key(artist, title, channel_artist=""):
    """Відбиток пісні, що не залежить від того, як записані теги: «Imagine Dragons — Believer»
    і назва «Imagine Dragons - Believer» з виконавцем-каналом дають той самий ключ."""
    words = (_words(artist) | _words(title)) - _words(channel_artist)
    return " ".join(sorted(words))


def real_artist(path, channel_artist=""):
    """Справжній виконавець пісні: з тегу, а якщо там назва каналу — з назви («Виконавець - Назва»)."""
    title, artist = song_tags(str(path))
    return _artist_of(title, artist, Path(str(path)).stem, channel_artist)


def _artist_of(title, artist, stem, channel_artist=""):
    if artist and artist.strip().lower() != (channel_artist or "").strip().lower():
        return artist.strip()
    for sep in (" — ", " – ", " - "):
        if sep in (title or ""):
            return title.split(sep, 1)[0].strip()
    for sep in (" — ", " – ", " - "):
        if sep in stem:
            return stem.split(sep, 1)[0].strip()
    return ""


def published_index(channel_artist=""):
    """-> ({відбиток пісні: коли вийшла востаннє}, {виконавець: коли востаннє}) за опублікованими постами."""
    key = ("pubidx", channel_artist)
    try:
        sig = DONE.stat().st_mtime_ns
    except OSError:
        return {}, {}
    hit = _KNOWN_CACHE.get(key)
    if hit and hit[0] == sig:
        return hit[1]
    import archive

    songs, artists, posts = {}, {}, published_posts()
    facts, full = archive.several(posts, 0.8 if frame.active() else 3600)
    for p, d in zip(posts, facts):  # від найновіших: перший запис — найсвіжіший
        for name, (title, artist) in zip(d["songs"], d["tags"]):
            k = loose_key(artist, title or name[:-4], channel_artist)
            if k:
                songs.setdefault(k, p["dt"])
            a = _artist_of(title, artist, name[:-4], channel_artist).lower()
            if a:
                artists.setdefault(a, p["dt"])
    if full:
        _KNOWN_CACHE[key] = (sig, (songs, artists))
    else:  # архів читається вперше — вікно допитає за мить
        frame.mark("cw")
    return songs, artists
