"""45. Опитування за розкладом: бот публікує опитування в канал у заданий час.

Зберігаються в polls.json: [{id, question, options, when, multiple, status, error, message_id}].
Статуси: scheduled → sent / error. Готовий шаблон — «Яка пісня тижня краща?» з пісень, що вийшли за тиждень.
"""
import json
import threading
import time
from datetime import datetime, timedelta

from applog import get_logger
from poster import BASE

log = get_logger()
FILE = BASE / "polls.json"
FMT = "%Y-%m-%d %H:%M"
LOCK = threading.Lock()
LATE_LIMIT = timedelta(hours=3)  # пропущене більше ніж на 3 год (ПК був вимкнений) — не публікуємо запізно


def load():
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _save(items):
    from fsutil import atomic_write_text

    atomic_write_text(FILE, json.dumps(items, ensure_ascii=False, indent=1))


def clean_options(text_or_list):
    items = text_or_list.splitlines() if isinstance(text_or_list, str) else list(text_or_list)
    out = []
    for o in items:
        o = " ".join(str(o).split())[:100]
        if o and o not in out:
            out.append(o)
    return out[:10]


def add(question, options, when, multiple=False):
    question = " ".join(str(question).split())[:300]
    options = clean_options(options)
    if not question:
        raise ValueError("напиши питання")
    if len(options) < 2:
        raise ValueError("потрібно хоча б 2 варіанти відповіді (кожен з нового рядка)")
    if when <= datetime.now() - timedelta(minutes=1):
        raise ValueError("цей час уже минув")
    item = {"id": f"{int(time.time() * 1000)}", "question": question, "options": options,
            "when": when.strftime(FMT), "multiple": bool(multiple), "status": "scheduled"}
    with LOCK:
        items = load()
        items.append(item)
        _save(items)
    return item


def remove(poll_id):
    with LOCK:
        _save([p for p in load() if p["id"] != poll_id])


def upcoming():
    return sorted((p for p in load() if p.get("status") == "scheduled"), key=lambda p: p["when"])


def recent(n=5):
    return sorted((p for p in load() if p.get("status") != "scheduled"), key=lambda p: p["when"], reverse=True)[:n]


def week_songs_options(now=None, n=6):
    """Шаблон: пісні, що вийшли за останні 7 днів (до n), як варіанти."""
    import stats

    now = now or datetime.now()
    out = []
    for p in stats.published_posts():
        if now - p["dt"] > timedelta(days=7):
            continue
        for song in sorted(p["folder"].glob("*.mp3")):
            title = stats.song_title(str(song))
            if title and "8d" not in title.lower() and title not in out:
                out.append(title)
    return out[:n]


async def _send(item, channel):
    import tgrun

    bot = tgrun.bot()
    try:
        return await bot.send_poll(channel, item["question"], item["options"], is_anonymous=True,
                                   allows_multiple_answers=bool(item.get("multiple")))
    finally:
        await bot.session.close()


def publish(poll_id):
    """Надсилає опитування в основний канал зараз. -> (успіх, текст)."""
    import botconfig
    import tgrun

    with LOCK:
        items = load()
        item = next((p for p in items if p["id"] == poll_id), None)
        if item is None or item.get("status") == "sent":
            return False, "опитування немає або воно вже вийшло"
        item["status"] = "sending"
        _save(items)
    try:
        msg = tgrun.run(lambda: _send(item, botconfig.target_channel("main")))
        item.update(status="sent", sent_at=datetime.now().strftime(FMT),
                    message_id=getattr(msg, "message_id", None), error="")
        ok, text = True, f"опитування «{item['question'][:40]}» опубліковано"
    except Exception as e:
        item.update(status="error", error=str(e)[:300])
        ok, text = False, f"опитування не вийшло: {e}"
    with LOCK:
        items = [item if p["id"] == poll_id else p for p in load()]
        _save(items)
    log.info("Опитування: %s", text)
    return ok, text


def check(settings, now=None):
    """Для планувальника: публікує опитування, час яких настав. -> скільки."""
    now = now or datetime.now()
    n = 0
    for item in upcoming():
        try:
            when = datetime.strptime(item["when"], FMT)
        except ValueError:
            continue
        if when > now:
            break
        if now - when > LATE_LIMIT:
            with LOCK:
                items = load()
                for p in items:
                    if p["id"] == item["id"]:
                        p.update(status="error", error="пропущено: програма була вимкнена в цей час")
                _save(items)
            continue
        ok, _ = publish(item["id"])
        n += ok
    return n
