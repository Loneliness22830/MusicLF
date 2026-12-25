"""50, 93. Свята: нагадування заздалегідь і готовий пост (відео з папки + пісня, що пасує, + святковий підпис).

Дати — за календарем України (з 2023 року нерухомі свята — за новим стилем). Великдень рахується
за юліанською пасхалією (як і раніше), День матері — друга неділя травня.
"""
from datetime import date, datetime, timedelta

# ключ: (місяць, день або None для рухомих), назва, значок, підпис, слова для підбору пісні
FIXED = [
    ("newyear", (1, 1), "Новий рік", "🎄", "З Новим роком! 🎄 Нехай цей рік звучить так, як ти мрієш ✨",
     ["new year", "новий рік", "winter", "зима", "snow", "сніг", "celebrat", "party", "happy"]),
    ("valentine", (2, 14), "День закоханих", "❤️", "З Днем закоханих ❤️ Для тих, кого хочеться обійняти просто зараз",
     ["love", "кохан", "любов", "heart", "серц", "kiss", "baby", "romant", "you"]),
    ("women", (3, 8), "8 Березня", "🌷", "З 8 Березня 🌷 Для найкращих — найкраща музика",
     ["woman", "girl", "lady", "queen", "beautiful", "весна", "spring", "flower"]),
    ("music", (6, 21), "День музики", "🎶", "Сьогодні Всесвітній день музики 🎶 Вмикай голосніше",
     ["music", "музик", "song", "dance", "sound"]),
    ("constitution", (6, 28), "День Конституції", "🇺🇦", "З Днем Конституції України 🇺🇦",
     ["україн", "ukrain", "free", "вільн"]),
    ("statehood", (7, 15), "День Української Державності", "🇺🇦", "З Днем Української Державності 🇺🇦",
     ["україн", "ukrain", "home", "дім"]),
    ("flag", (8, 23), "День Прапора", "💙💛", "З Днем Державного Прапора 💙💛",
     ["україн", "ukrain", "sky", "небо", "sun", "сонц"]),
    ("independence", (8, 24), "День Незалежності", "🇺🇦", "З Днем Незалежності, Україно 🇺🇦 Ми вдома",
     ["україн", "ukrain", "free", "вільн", "home", "дім", "freedom"]),
    ("school", (9, 1), "1 Вересня", "📚", "Перше вересня 📚 Плейлист у навушники — і вперед",
     ["school", "школ", "autumn", "осін", "young", "summer"]),
    ("defenders", (10, 1), "День захисників і захисниць", "🛡", "З Днем захисників і захисниць 🛡 Дякуємо",
     ["hero", "геро", "strong", "brave", "warrior", "україн"]),
    ("halloween", (10, 31), "Гелловін", "🎃", "Гелловін 🎃 Трохи моторошного настрою",
     ["dark", "night", "ніч", "ghost", "monster", "fear", "devil", "witch"]),
    ("zsu", (12, 6), "День ЗСУ", "🇺🇦", "З Днем Збройних Сил України 🇺🇦 Дякуємо за кожен день",
     ["hero", "геро", "україн", "strong", "brave"]),
    ("christmas", (12, 25), "Різдво", "🎄", "З Різдвом Христовим! 🎄 Тепла й світла вашим домівкам",
     ["christmas", "різдв", "winter", "зима", "snow", "сніг", "home", "dream"]),
    ("nye", (12, 31), "Новорічна ніч", "🥂", "Остання ніч року 🥂 Що слухаємо, поки б'ють куранти?",
     ["night", "ніч", "party", "celebrat", "dance", "new year"]),
]
MOVABLE = [
    ("easter", "easter", "Великдень", "🌸", "Христос Воскрес! 🌸 Світлого й тихого свята",
     ["spring", "весн", "light", "світл", "sun", "сонц", "hope"]),
    ("mother", "mother", "День матері", "💐", "З Днем матері 💐 Подзвони мамі",
     ["mother", "mom", "mama", "мам", "home", "дім", "love"]),
]


def easter(year):
    """Великдень за юліанською пасхалією, у новому стилі (1900–2099)."""
    a, b, c = year % 4, year % 7, year % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month = (d + e + 114) // 31
    day = (d + e + 114) % 31 + 1
    return date(year, month, day) + timedelta(days=13)


def _mother(year):
    first = date(year, 5, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7 + 7)


def all_for(year):
    """[(дата, ключ, назва, значок, підпис, слова)] на рік."""
    out = [(date(year, m, d), k, t, ic, cap, w) for k, (m, d), t, ic, cap, w in FIXED]
    for k, rule, t, ic, cap, w in MOVABLE:
        out.append(((easter(year) if rule == "easter" else _mother(year)), k, t, ic, cap, w))
    return sorted(out)


def upcoming(today=None, days=14, skip=()):
    """Свята в найближчі `days` днів (не сьогоднішні вже минулі). skip — {"РРРР-ММ-ДД:ключ"}, які прибрали."""
    today = today or date.today()
    out = []
    for y in (today.year, today.year + 1):
        for h in all_for(y):
            if today <= h[0] <= today + timedelta(days=days) and f"{h[0]}:{h[1]}" not in skip:
                out.append(h)
    return out


def hid(h):
    return f"{h[0]}:{h[1]}"


def covered(h, folders, get_schedule):
    """Чи вже є пост на цей день із цим святом у підписі (або позначка свята)."""
    for f in folders:
        dt = get_schedule(f)
        if not dt or dt.date() != h[0]:
            continue
        if (f / "holiday.txt").exists():
            return True
        try:
            if h[2].lower() in (f / "caption.txt").read_text(encoding="utf-8").lower():
                return True
        except OSError:
            pass
    return False


def match_songs(h, songs, n=3):
    """Пісні з папки music, що пасують до свята за словами в назві/тегах. [(бали, пісня)]"""
    words = h[5]
    scored = []
    for s in songs:
        text = f"{s.get('artist', '')} {s.get('title', '')} {s.get('name', '')}".lower()
        score = sum(1 for w in words if w in text)
        if score:
            scored.append((score, s))
    scored.sort(key=lambda x: -x[0])
    return scored[:n]


def make_post(h, settings, now=None):
    """Пост на свято: найстаріше вільне відео + пісня, що найбільше пасує (або найстаріша), 8D — за форматом
    каналу, час — перша година розкладу того дня, підпис — святковий. -> (папка, пояснення)."""
    import appsettings as A
    import library
    from scheduler import scheduled_times

    now = now or datetime.now()
    lib = library.scan()
    dup = library.duplicates(lib)
    videos = [v for v in lib["videos"] if v["rel"] not in dup]
    songs = [s for s in lib["songs"] if s["rel"] not in dup and not library.is_8d(s)]
    if not videos or not songs:
        raise ValueError("у папках бракує відео або пісень — закинь файли й спробуй ще раз")
    videos.sort(key=lambda v: v["mtime"])
    hits = match_songs(h, songs, 1)
    song = hits[0][1] if hits else sorted(songs, key=lambda s: s["mtime"])[0]
    why = "пісня пасує до свята" if hits else "пісні під свято не знайшлось — узято найстарішу"
    day = h[0]
    slots = library.week_slots(settings, 1, day, set(scheduled_times()),
                               now=max(now, datetime.combine(day, datetime.min.time())))
    when = slots[0] if slots and slots[0].date() == day else None
    d8 = None
    if A.batch_per(settings) == "8d":
        twin = library.find_8d(song, [s for s in lib["songs"] if library.is_8d(s)])
        d8 = twin["rel"] if twin else ""
    try:
        folder = library.create_post(videos[0]["rel"], [song["rel"]], when, d8=d8, how=f"на свято «{h[2]}»")
    except Exception:
        if d8 != "":
            raise
        folder = library.create_post(videos[0]["rel"], [song["rel"]], when, how=f"на свято «{h[2]}»")
    from fsutil import atomic_write_text

    atomic_write_text(folder / "caption.txt", h[4])
    atomic_write_text(folder / "holiday.txt", h[1])
    return folder, why + ("" if when else "; вільної години того дня немає — час признач сам")
