"""Змінні в підписі до відео: {виконавець}, {назва}, {пісні}, {день}, {дата}, {привітання}, {хештеги}, {свято}.

Пишеш у підписі, наприклад: «{привітання} Сьогодні у нас {виконавець} — {назва} 🎧 {хештеги}»,
і в каналі вийде: «Доброго вечора 🌙 Сьогодні у нас Imagine Dragons — Believer 🎧 #imaginedragons».
Невідома змінна лишається як є; дужки без змінних не чіпаються.
"""
import re
from datetime import datetime
from pathlib import Path

DAYS = ["понеділок", "вівторок", "середа", "четвер", "п'ятниця", "субота", "неділя"]
HELP = [
    ("{виконавець}", "виконавець першої пісні"),
    ("{назва}", "назва першої пісні"),
    ("{пісні}", "усі пісні поста: «Виконавець — Назва», через кому"),
    ("{день}", "день тижня публікації (субота)"),
    ("{дата}", "дата публікації (12.12)"),
    ("{привітання}", "«Доброго ранку ☀️», «Гарного дня 🌤», «Доброго вечора 🌙» або «Доброї ночі ✨»"),
    ("{хештеги}", "#виконавець для кожної пісні"),
    ("{жанр}", "#жанр із тегів пісень (напр. #pop #rock); якщо жанр не вказано — порожньо"),
    ("{свято}", "привітання зі святом у день публікації («З Днем музики 🎶»); в інші дні — порожньо"),
]

# Свята з фіксованою датою (місяць, день) -> привітання.
HOLIDAYS = {
    (1, 1): "З Новим роком 🎄",
    (1, 22): "З Днем Соборності України 💙💛",
    (2, 14): "З Днем закоханих ❤️",
    (3, 8): "З 8 Березня 🌷",
    (4, 1): "З Днем сміху 😄",
    (6, 1): "З Днем захисту дітей 🧸",
    (6, 21): "З Днем музики 🎶",
    (6, 28): "З Днем Конституції України 💙💛",
    (7, 15): "З Днем Української Державності 💙💛",
    (8, 23): "З Днем Державного Прапора 💙💛",
    (8, 24): "З Днем Незалежності України 💙💛",
    (9, 1): "З Днем знань 📚",
    (10, 1): "З Днем захисників і захисниць 💙💛 і Міжнародним днем музики 🎶",
    (10, 31): "Моторошного Гелловіну 🎃",
    (11, 9): "З Днем української писемності та мови ✍️",
    (12, 6): "З Днем Збройних Сил України 💙💛",
    (12, 24): "Затишного Святвечора ✨",
    (12, 25): "З Різдвом Христовим 🎄",
    (12, 31): "З наступаючим Новим роком 🥂",
}


def holiday(dt):
    """Привітання зі святом у цей день або порожній рядок."""
    return HOLIDAYS.get((dt.month, dt.day), "")


def greeting(dt):
    h = dt.hour
    if 5 <= h < 12:
        return "Доброго ранку ☀️"
    if 12 <= h < 18:
        return "Гарного дня 🌤"
    if 18 <= h < 23:
        return "Доброго вечора 🌙"
    return "Доброї ночі ✨"


def _songs(folder):
    out = []
    import spotify

    for p in sorted(Path(folder).glob("*.mp3")) if folder else []:
        artist, title = spotify._tags(p)
        if not title:
            stem = p.stem
            artist, title = (stem.split(" - ", 1) + [""])[:2] if " - " in stem else ("", stem)
        out.append((artist, title))
    return out


def _hashtag(text):
    tag = re.sub(r"[^\w]", "", text.lower().replace(" ", ""))
    return f"#{tag}" if tag and not tag.isdigit() else ""


GENRE_MAP = {  # часті англійські жанри -> як писати хештегом
    "hip-hop": "hiphop", "hip hop": "hiphop", "r&b": "rnb", "rnb": "rnb", "drum & bass": "dnb",
    "drum and bass": "dnb", "electronic": "electronic", "dance": "dance",
}


_GENRES = {}


def _song_genres(song):
    """Жанри з тегів пісні (кеш за розміром і часом зміни файлу: підпис рахується часто)."""
    try:
        st_ = song.stat()
    except OSError:
        return []
    key = (str(song), st_.st_size, st_.st_mtime_ns)
    if key not in _GENRES:
        try:
            from mutagen.easyid3 import EasyID3

            _GENRES[key] = list(EasyID3(str(song)).get("genre", []))
        except Exception:
            _GENRES[key] = []
        if len(_GENRES) > 2000:
            _GENRES.clear()
    return _GENRES[key]


# 49. Групи жанрів для «свого підпису під жанр»
GENRE_GROUPS = {
    "pop": ("🎤 Поп", ("pop", "dance pop", "k-pop", "europop", "поп")),
    "rock": ("🎸 Рок", ("rock", "alternative", "indie", "metal", "punk", "grunge", "рок")),
    "rap": ("🎧 Реп / хіп-хоп", ("hip-hop", "hip hop", "rap", "trap", "drill", "реп")),
    "electro": ("🎛 Електроніка", ("electronic", "edm", "house", "techno", "trance", "dubstep", "drum", "dance",
                                  "electro", "phonk")),
    "chill": ("🌙 Спокійне / lo-fi", ("lofi", "lo-fi", "chill", "ambient", "acoustic", "piano", "jazz", "classical")),
    "rnb": ("💜 R&B / соул", ("r&b", "rnb", "soul", "funk")),
}


def genre_group(folder):
    """Група жанру поста за тегами пісень (перша, що збіглася) або ""."""
    for song in sorted(Path(folder).glob("*.mp3")):
        for g in _song_genres(song):
            low = g.lower()
            for key, (_, words) in GENRE_GROUPS.items():
                if any(w in low for w in words):
                    return key
    return ""


def _genre_tags(folder):
    """#жанр для кожного жанру з тегів mp3 поста (без повторів)."""
    if folder is None:
        return []
    out = []
    for song in sorted(Path(folder).glob("*.mp3")):
        genres = _song_genres(song)
        for g in genres:
            for part in re.split(r"[/;,]", g):
                part = part.strip().lower()
                if not part or part.isdigit():
                    continue
                t = "#" + re.sub(r"[^\w]+", "", GENRE_MAP.get(part, part), flags=re.U)
                if len(t) > 1 and t not in out:
                    out.append(t)
    return out[:4]


def render(text, folder=None, when=None, songs=None):
    """Підставляє змінні. when — час публікації (за замовчуванням — з розкладу поста або зараз);
    songs — [(виконавець, назва)], якщо в самих файлах тегів ще немає (перегляд чернетки)."""
    if when is None and folder is not None:
        try:
            from scheduler import get_schedule

            when = get_schedule(Path(folder))
        except Exception:
            when = None
    when = when or datetime.now()
    songs = _songs(folder) if songs is None else songs
    first = songs[0] if songs else ("", "")
    tags = []
    for artist, _ in songs:
        t = _hashtag(artist)
        if t and t not in tags:
            tags.append(t)
    values = {
        "виконавець": first[0],
        "назва": first[1],
        "пісні": ", ".join(f"{a} — {t}" if a else t for a, t in songs),
        "день": DAYS[when.weekday()],
        "дата": when.strftime("%d.%m"),
        "привітання": greeting(when),
        "хештеги": " ".join(tags),
        "свято": holiday(when),
        "жанр": " ".join(_genre_tags(folder)),
    }
    out = re.sub(r"\{([^{}\s]+)\}", lambda m: values.get(m.group(1).lower(), m.group(0)), text)
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r"\n[ \t]*(?:\n[ \t]*)+\n", "\n\n", out)  # порожня змінна в окремому рядку  # змінна виявилась порожньою — без подвійних пробілів
    return out.strip()
