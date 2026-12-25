"""Команди боту звичайними словами: «постав пост на завтра на дев'яту», «пост 3 у п'ятницю о 18:30»."""
import re
from datetime import datetime, time, timedelta

WEEKDAYS = {
    "понеділ": 0, "вівтор": 1, "серед": 2, "четвер": 3, "п'ятниц": 4, "пятниц": 4, "субот": 5, "неділ": 6,
}
HOUR_WORDS = {
    "першій": 1, "другій": 2, "третій": 3, "четвертій": 4, "п'ятій": 5, "пятій": 5, "шостій": 6, "сьомій": 7,
    "восьмій": 8, "дев'ятій": 9, "девятій": 9, "десятій": 10, "одинадцятій": 11, "дванадцятій": 12,
    "опівдні": 12, "опівночі": 0,
    # «на дев'яту», «на шосту»
    "першу": 1, "другу": 2, "третю": 3, "четверту": 4, "п'яту": 5, "пяту": 5, "шосту": 6, "сьому": 7, "восьму": 8,
    "дев'яту": 9, "деву": 9, "десяту": 10, "одинадцяту": 11, "дванадцяту": 12,
}
TRIGGER = re.compile(r"\b(пост\w*|постав\w*|запланую?\w*|опублікуй\w*|перенеси\w*)\b")


def _norm(text):
    return re.sub(r"\s+", " ", (text or "").lower().replace("’", "'").replace("ʼ", "'").replace("`", "'")).strip()


def parse_when(text, now=None):
    """Дата й час зі звичайних слів або None. Без дня: сьогодні (якщо час ще не минув), інакше завтра."""
    t = _norm(text)
    now = now or datetime.now()
    day = None
    if "післязавтра" in t:
        day = now.date() + timedelta(days=2)
    elif "завтра" in t:
        day = now.date() + timedelta(days=1)
    elif "сьогодні" in t:
        day = now.date()
    else:
        for stem, wd in WEEKDAYS.items():
            if re.search(r"\b" + stem, t):
                ahead = (wd - now.weekday()) % 7
                day = now.date() + timedelta(days=ahead)
                break
        m = re.search(r"\b(\d{1,2})\.(\d{1,2})(?:\.(\d{2,4}))?\b", t)
        if day is None and m:
            d, mo = int(m.group(1)), int(m.group(2))
            y = int(m.group(3)) if m.group(3) else now.year
            y = y + 2000 if y < 100 else y
            try:
                day = datetime(y, mo, d).date()
                if not m.group(3) and day < now.date():
                    day = datetime(y + 1, mo, d).date()
            except ValueError:
                return None
    hh = mm = None
    m = re.search(r"\b(?:о|об|на|в|у)\s*(\d{1,2})(?:[:.](\d{2}))?\b(?!\.\d)", t)
    if m:
        hh, mm = int(m.group(1)), int(m.group(2) or 0)
    else:
        m = re.search(r"\b(\d{1,2}):(\d{2})\b", t)
        if m:
            hh, mm = int(m.group(1)), int(m.group(2))
        else:
            for word, h in HOUR_WORDS.items():
                if re.search(r"\b" + re.escape(word), t):
                    hh, mm = h, 0
                    if re.search(r"\bпів на\b", t):  # «пів на десяту» = 9:30
                        hh, mm = (h - 1) % 24, 30
                    break
    if hh is None:
        return None
    if re.search(r"\bвечора\b|\bввечері\b|\bдня\b", t) and hh < 12:
        hh += 12 if not (re.search(r"\bдня\b", t) and hh > 6) else 0
    if re.search(r"\bночі\b", t) and hh == 12:
        hh = 0
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        return None
    if day is None:
        day = now.date()
        if datetime.combine(day, time(hh, mm)) <= now:
            day += timedelta(days=1)
    when = datetime.combine(day, time(hh, mm))
    return when if when > now else None


def parse(text, now=None):
    """-> {"post": номер або None, "when": datetime} або None, якщо це не команда розкладу."""
    t = _norm(text)
    if not TRIGGER.search(t):
        return None
    when = parse_when(t, now)
    if when is None:
        return None
    m = re.search(r"\bпост\w*\s*(?:№|#|номер)?\s*(\d{1,3})\b(?![:.]\d)", t)
    num = int(m.group(1)) if m else None
    return {"post": num, "when": when}
