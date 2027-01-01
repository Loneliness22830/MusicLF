"""Чат з ботом: власник пише боту в Telegram і отримує інформацію про панель,
канал і чергу, а також може керувати публікацією.

Як підключитись: Налаштування -> Чат з ботом -> код прив'язки, далі в Telegram
відправ боту «/start КОД». Після цього бот слухає лише тебе (і тих, чиї ID
додано в налаштуваннях). Усім іншим він відповідає, що бот приватний.

Файл складається з двох частин:
  * логіка команд (respond / respond_callback): не залежить від aiogram;
  * тонкий адаптер aiogram (_session) і фоновий потік (start_background).
"""
import asyncio
import html
import os
import random
import re
import secrets
import shutil
import threading
import time
from collections import deque
from datetime import date, datetime, timedelta
from pathlib import Path

import appsettings as A
import botconfig
from applog import get_logger, tail
from poster import BASE, DONE, QUEUE, list_queue
from queueutil import find_by_uid, post_uid

log = get_logger()

THREAD_NAME = "mlf-chatbot"
STARTED = datetime.now()
MAX_TEXT = 3800  # ліміт Telegram 4096, лишаємо запас
SUBS_KEEP = 400  # скільки днів історії підписників зберігати

# для сторінки налаштувань: що зараз робить чат
STATUS = {"state": "off", "detail": "", "username": ""}

# ---------- команди, які Telegram показує в меню бота ----------
COMMAND_MENU = [
    ("menu", "Головне меню"),
    ("status", "Стан панелі"),
    ("next", "Що вийде наступним"),
    ("health", "Перевірка готовності до публікацій"),
    ("calendar", "План на конкретний день: /calendar 2027-01-05"),
    ("tomorrow", "План на завтра"),
    ("overdue", "Прострочені пости"),
    ("unscheduled", "Пости без часу"),
    ("cloud", "Пости, відкладені безпосередньо в Telegram"),
    ("recent", "Останні публікації"),
    ("schedule", "Призначити час: /schedule 3 2027-01-05 18:30"),
    ("queue", "Черга постів"),
    ("today", "План на сьогодні"),
    ("stats", "Статистика публікацій"),
    ("last", "Останній опублікований пост"),
    ("channel", "Канал і підписники"),
    ("errors", "Пости з помилками"),
    ("disk", "Місце на диску"),
    ("settings", "Головні налаштування"),
    ("log", "Журнал подій"),
    ("pause", "Поставити публікацію на паузу"),
    ("pauseday", "Пауза до кінця сьогоднішнього дня"),
    ("resume", "Відновити публікацію"),
    ("caption", "Підпис для наступного поста: /caption текст або /caption 3 текст"),
    ("send", "Опублікувати наступний пост зараз"),
    ("delay", "Відкласти наступний пост"),
    ("week", "Розклад на 7 днів"),
    ("find", "Пошук пісні: /find назва"),
    ("post", "Картка поста з кнопками: /post 3"),
    ("shift", "Зсунути всі пости: /shift 30 або /shift -15"),
    ("ads", "Реклама: заплановані й опубліковані"),
    ("files", "Файли в папках video і music + пропозиції постів"),
    ("plan", "Усе на тиждень: пости з папок на 7 днів одним натиском"),
    ("top", "Топ тижня за переглядами"),
    ("undo", "Скасувати останню дію з бота (30 хв)"),
    ("question", "Питання, над яким хочеться подумати"),
    ("uptime", "Час роботи"),
    ("time", "Час на комп'ютері"),
    ("dice", "Кинути кубик"),
    ("coin", "Підкинути монету"),
    ("pick", "Вибрати з варіантів: /pick а, б, в"),
    ("id", "Мій Telegram ID"),
    ("help", "Усі команди"),
]

# слова замість команд: можна писати «черга» без слеша
ALIASES = {
    "меню": "menu", "старт": "menu", "стан": "status", "статус": "status",
    "наступний": "next", "наступне": "next", "черга": "queue", "сьогодні": "today",
    "статистика": "stats", "стата": "stats", "останній": "last", "канал": "channel",
    "підписники": "channel", "помилки": "errors", "диск": "disk", "налаштування": "settings",
    "журнал": "log", "лог": "log", "пауза": "pause", "відновити": "resume",
    "паузанасьогодні": "pauseday", "паузанадень": "pauseday", "вихідний": "pauseday",
    "опублікувати": "send", "допомога": "help", "help": "help", "привіт": "menu",
    "час": "time", "кубик": "dice", "монета": "coin", "id": "id",
    "тиждень": "week", "розклад": "week", "пошук": "find", "знайти": "find",
    "реклама": "ads",
    "файли": "files", "папки": "files", "пропозиції": "files", "бібліотека": "files",
    "завтра": "tomorrow", "прострочені": "overdue", "безчасу": "unscheduled", "діагностика": "health",
    "відкладені": "cloud", "архів": "recent",
    "питання": "question", "запитання": "question", "питаннядня": "question",
}

# Telegram не дає боту завантажувати файли понад 50 МБ
UPLOAD_LIMIT = 50 * 1024 ** 2
PAGE_SIZE = 8  # постів на одній сторінці /queue


# =====================================================================
#  Доступ: власники й код прив'язки
# =====================================================================
def admin_ids(settings=None):
    s = settings or A.load()
    ids = {int(x.strip()) for x in str(s.get("chat_admins","")).split(",") if x.strip().isdigit()}
    chat = str(s["notify_chat_id"]).strip()
    if chat.isdigit():  # додатний ID = особисті повідомлення (групи мають мінус)
        ids.add(int(chat))
    return ids


def is_admin(uid, settings=None):
    return uid in admin_ids(settings)


# 62. Лише перегляд: ці люди бачать стан, чергу, статистику, але нічого не змінюють.
VIEW_ONLY_CMDS = {"menu", "help", "status", "next", "queue", "today", "stats", "last", "channel", "errors", "disk",
                  "week", "find", "top", "ads", "id", "subs", "start", "post",
                  "calendar", "tomorrow", "overdue", "unscheduled", "cloud", "recent", "health"}


def viewer_ids(settings=None):
    s = settings or A.load()
    return {int(x) for x in str(s.get("chat_viewers", "")).replace(" ", "").split(",") if x.lstrip("-").isdigit()}


def is_viewer(uid, settings=None):
    return uid in viewer_ids(settings) and not is_admin(uid, settings)


def add_admin(uid):
    s = A.load()
    ids = [x for x in s["chat_admins"].split(",") if x]
    if str(uid) not in ids:
        ids.append(str(uid))
        A.put(chat_admins=",".join(ids))


def remove_admin(uid):
    s = A.load()
    A.put(chat_admins=",".join(x for x in s["chat_admins"].split(",") if x and x != str(uid)))


_fails = deque()  # час невдалих спроб прив'язки (для захисту від підбору)
FAIL_LIMIT = 5
FAIL_WINDOW = 3600


def pair_code(new=False):
    """Одноразовий 6-значний код. Зберігається в state.json."""
    code = A.load_state().get("chat_pair")
    if new or not (isinstance(code, str) and code.isdigit() and len(code) == 6):
        code = f"{secrets.randbelow(10 ** 6):06d}"
        A.put_state(chat_pair=code)
    return code


def try_pair(uid, code, apply=True):
    """Повертає (успіх, текст). Після успіху код змінюється."""
    now = time.time()
    while _fails and now - _fails[0] > FAIL_WINDOW:
        _fails.popleft()
    if len(_fails) >= FAIL_LIMIT:
        return False, "⛔ Забагато невдалих спроб. Спробуй за годину або онови код у панелі."
    if secrets.compare_digest(str(code).strip(), pair_code()):
        if apply:
            add_admin(uid)
            pair_code(new=True)
        return True, "✅ Готово! Тепер бот слухається тебе."
    _fails.append(now)
    return False, "❌ Код не підійшов. Подивись актуальний у панелі: Налаштування -> Чат з ботом."


# =====================================================================
#  Дрібні помічники
# =====================================================================
def e(x):
    return html.escape(str(x), quote=False)


def _clip(text):
    if len(text) <= MAX_TEXT:
        return text
    cut = text[:MAX_TEXT].rsplit("\n", 1)[0]
    return cut + "\n…"


def _rel(dt, now=None):
    """'через 2 год 10 хв' / '5 хв тому'."""
    now = now or datetime.now()
    secs = int((dt - now).total_seconds())
    future = secs >= 0
    secs = abs(secs)
    d, rest = divmod(secs, 86400)
    h, rest = divmod(rest, 3600)
    m = rest // 60
    if d:
        span = f"{d} д {h} год"
    elif h:
        span = f"{h} год {m} хв"
    elif m:
        span = f"{m} хв"
    else:
        span = "менше хвилини"
    return f"через {span}" if future else f"{span} тому"


def _span(delta):
    secs = int(delta.total_seconds())
    d, rest = divmod(secs, 86400)
    h, rest = divmod(rest, 3600)
    m = rest // 60
    parts = ([f"{d} д"] if d else []) + ([f"{h} год"] if h else []) + [f"{m} хв"]
    return " ".join(parts)


def _gb(n):
    return f"{n / 1024 ** 3:.1f} ГБ"


def _dir_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def _human(n):
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{n:.0f} {unit}" if unit == "Б" else f"{n:.1f} {unit}"
        n /= 1024


def _spark(values):
    blocks = "▁▂▃▄▅▆▇█"
    top = max(values) if values else 0
    if top <= 0:
        return blocks[0] * len(values)
    return "".join(blocks[min(7, int(v / top * 7 + 0.5))] for v in values)


def _summary(folder):
    try:
        import stats

        return stats.summary(folder)
    except Exception:
        return folder.name


def _queue_items():
    from scheduler import get_error, get_schedule

    def load():
        from queueutil import QUEUE_LOCK, get_target
        with QUEUE_LOCK:
            result = []
            for f in list_queue():
                try:
                    result.append({"folder":f,"dt":get_schedule(f),"err":get_error(f),
                                   "uid":post_uid(f),"target":get_target(f)})
                except OSError:
                    continue
            return result

    try:
        sig = QUEUE.stat().st_mtime_ns
    except OSError:
        sig = 0
    return _cached(f"queue:{sig}", 2, load)


def _tg_items():
    try:
        import tg_schedule

        return [dt for _, dt, _ids in tg_schedule.list_scheduled()]
    except Exception:
        return []


def _next_item(items):
    timed = [i for i in items if i["dt"]]
    return min(timed, key=lambda i: i["dt"]) if timed else None


# =====================================================================
#  Швидкодія: короткі кеші й захист від флуду
# =====================================================================
_CACHE = {}
_VERSION = [0]  # зростає після кожної зміни черги з чату: кеш одразу стає застарілим


def _cached(name, ttl, fn):
    """Значення fn() не частіше, ніж раз на ttl секунд (доки черга не змінилась)."""
    now = time.monotonic()
    hit = _CACHE.get(name)
    if hit and hit[0] == _VERSION[0] and now - hit[1] < ttl:
        return hit[2]
    value = fn()
    if len(_CACHE) > 120:
        for old in list(_CACHE):
            if old.startswith("queue:") and old != name:
                _CACHE.pop(old,None)
    _CACHE[name] = (_VERSION[0], now, value)
    return value


def _changed():
    _VERSION[0] += 1


FLOOD_LIMIT, FLOOD_WINDOW = 12, 10  # не більше 12 повідомлень за 10 секунд
_FLOOD = {}
_LAST_CB = {}


def flood_check(uid, now=None):
    """True: обробляти; 'warn': ліміт щойно перевищено (раз попередити); False: мовчки ігнорувати."""
    now = time.monotonic() if now is None else now
    q = _FLOOD.setdefault(uid, deque())
    while q and now - q[0] > FLOOD_WINDOW:
        q.popleft()
    q.append(now)
    if len(q) <= FLOOD_LIMIT:
        return True
    return "warn" if len(q) == FLOOD_LIMIT + 1 else False


def cb_duplicate(uid, data, now=None):
    """Друге натискання тієї самої кнопки менш ніж за 0.8 с (подвійний клік) ігнорується."""
    now = time.monotonic() if now is None else now
    prev = _LAST_CB.get(uid)
    _LAST_CB[uid] = (data, now)
    return bool(prev and prev[0] == data and now - prev[1] < 0.8)


_SUMMARIES = {}


def _summary_cached(folder):
    """Опис поста з архіву: архів не змінюється, тож теги пісень читаються один раз."""
    key = str(folder)
    if key not in _SUMMARIES:
        if len(_SUMMARIES) > 3000:
            _SUMMARIES.clear()
        _SUMMARIES[key] = _summary(folder)
    return _SUMMARIES[key]


# =====================================================================
#  Підписники: історія за днями (state.json -> subs)
# =====================================================================
def record_subs(count, day=None):
    day = (day or date.today()).isoformat()
    subs = dict(A.load_state().get("subs") or {})
    subs[day] = int(count)
    keep = sorted(subs)[-SUBS_KEEP:]
    A.put_state(subs={k: subs[k] for k in keep})


def record_move(joined, day=None):
    """Хтось підписався (joined=True) чи відписався — лічильник за день (state.json -> subs_moves)."""
    day = (day or date.today()).isoformat()
    moves = dict(A.load_state().get("subs_moves") or {})
    a, b = moves.get(day) or [0, 0]
    moves[day] = [a + 1, b] if joined else [a, b + 1]
    keep = sorted(moves)[-SUBS_KEEP:]
    A.put_state(subs_moves={k: moves[k] for k in keep})


def member_move(old_status, new_status, old_member=None, new_member=None):
    """-> True (прийшов), False (пішов) або None (нічого не змінилося)."""
    def inside(st, member):
        st = str(getattr(st, "value", st) or "").lower()
        if st == "restricted":
            return bool(member)
        return st in ("member", "administrator", "creator")
    was, now = inside(old_status, old_member), inside(new_status, new_member)
    return None if was == now else now


def _is_main_channel(chat):
    ch = str(botconfig.channel() or "").strip().lower()
    if not ch:
        return False
    uname = (getattr(chat, "username", "") or "").lower()
    return ch == str(getattr(chat, "id", "")) or (uname and ch.lstrip("@") == uname)


def subs_change(count, days, today=None):
    """Різниця з останнім відомим значенням станом на «days» днів тому або None."""
    today = today or date.today()
    target = (today - timedelta(days=days)).isoformat()
    subs = A.load_state().get("subs") or {}
    older = [k for k in subs if k <= target]
    if not older:
        return None
    return count - int(subs[max(older)])


def _delta_text(d):
    if d is None:
        return "—"
    return f"{d:+d}" if d else "0"


# =====================================================================
#  Команди. Кожна повертає (текст HTML, кнопки або None)
# =====================================================================
# A single grouped navigation structure, shared by the home page and help.
MENU_GROUPS = {
    "queue": ("📋 Черга й публікації", [
        [("📋 Усі пости", "queue"), ("⏭ Наступний", "next")],
        [("⏰ Прострочені", "overdue"), ("📝 Без часу", "unscheduled")],
        [("❌ Помилки", "errors"), ("🕘 Останні пости", "recent")],
        [("🔎 Знайти пісню", "find"), ("🗓 Призначити час", "schedule")],
        [("⏩ Зсунути розклад", "shift"), ("🚀 Опублікувати зараз", "send")],
        [("⏳ Відкласти", "delay"), ("⏸ Пауза", "pause"), ("▶ Відновити", "resume")],
    ]),
    "calendar": ("🗓 Розклад", [
        [("📅 Сьогодні", "today"), ("🌅 Завтра", "tomorrow")],
        [("🗓 Тиждень", "week"), ("📆 Обрати дату", "calendar")],
        [("☁ Telegram", "cloud"), ("📝 Без часу", "unscheduled")],
    ]),
    "stats": ("📈 Канал і статистика", [
        [("📊 Статистика", "stats"), ("📢 Канал", "channel")],
        [("🏆 Топ тижня", "top"), ("🕘 Історія", "recent"), ("Останній", "last")],
        [("📣 Реклама", "ads")],
    ]),
    "library": ("📁 Файли та підготовка", [
        [("📁 Файли й пропозиції", "files")],
        [("🗓 Підготувати тиждень", "plan"), ("🔎 Пошук", "find")],
        [("📝 Підпис поста", "caption")],
    ]),
    "system": ("⚙️ Система", [
        [("🩺 Діагностика", "health"), ("📊 Стан", "status")],
        [("💽 Диск", "disk"), ("⚙️ Налаштування", "settings")],
        [("🧾 Журнал", "log"), ("🕒 Час роботи", "uptime")],
        [("↶ Скасувати дію", "undo"), ("🕒 Час ПК", "time")],
    ]),
    "misc": ("🎲 Інше", [
        [("💭 Питання", "question"), ("🎲 Кубик", "dice")],
        [("🪙 Монета", "coin"), ("🎯 Вибір варіанта", "pick")],
        [("🆔 Мій ID", "id")],
    ]),
}


def _allowed_menu(name, settings, readonly=False):
    return (not readonly or name in VIEW_ONLY_CMDS) and (name != "send" or settings.get("chat_allow_send"))


def _menu_rows(settings, readonly=False):
    paused = settings.get("paused", False)
    rows = [
        [("📊 Стан", "c:status"), ("⏭ Наступний", "c:next")],
        [("📋 Черга", "c:menu queue"), ("🗓 Розклад", "c:menu calendar")],
        [("📈 Статистика", "c:menu stats"), ("🩺 Система", "c:menu system")],
    ]
    if not readonly:
        rows.append([("📁 Файли", "c:menu library"), ("🎲 Інше", "c:menu misc")])
        rows.append([("▶️ Відновити", "c:resume")] if paused else
                    [("⏸ Пауза", "c:pause"), ("🌙 До завтра", "c:pauseday")])
    rows.append([("❓ Команди", "c:help"), ("🔄 Оновити", "c:menu")])
    return rows


def cmd_menu(ctx):
    settings = A.load()
    readonly = is_viewer(ctx.uid, settings)
    group = ctx.args[0] if ctx.args else ""
    if group in MENU_GROUPS:
        title, buttons = MENU_GROUPS[group]
        rows = [[(label, "c:" + name) for label, name in row if _allowed_menu(name, settings, readonly)]
                for row in buttons]
        rows = [r for r in rows if r]
        rows.append([("❓ Команди розділу", "c:help " + group), ("🏠 Меню", "c:menu")])
        return f"<b>{title}</b>\nОбери дію." + ("\n🔒 Лише перегляд." if readonly else ""), rows
    mode = "⏸ Локальна черга на паузі" if settings.get("paused") else "▶️ Локальна черга активна"
    return ("🎵 <b>Music L.F. · Керування</b>\n" + mode +
            ("\n🔒 Лише перегляд." if readonly else "") +
            "\nОбери розділ. ☁ Пости в розкладі Telegram не залежать від паузи ПК."), _menu_rows(settings, readonly)


def cmd_help(ctx):
    settings = A.load()
    readonly = is_viewer(ctx.uid, settings)
    group = ctx.args[0] if ctx.args else ""
    if group in MENU_GROUPS:
        title, buttons = MENU_GROUPS[group]
        descriptions = dict(COMMAND_MENU)
        names = list(dict.fromkeys(name for row in buttons for _, name in row))
        lines = [f"<b>{title} · Команди</b>"]
        lines += [f"/{name} — {e(descriptions[name])}" for name in names
                  if name in descriptions and _allowed_menu(name, settings, readonly)]
        return "\n".join(lines), [[("◀ До розділу", "c:menu " + group), ("🏠 Меню", "c:menu")]]
    rows = [[(title, "c:help " + key)] for key, (title, buttons) in MENU_GROUPS.items()
            if any(_allowed_menu(name, settings, readonly) for row in buttons for _, name in row)]
    rows.append([("🏠 Меню", "c:menu")])
    text = ("<b>Довідка Music L.F.</b>\n"
            "Команди поділені за розділами. Можна писати й українськими словами: «черга», «завтра», «стан».\n"
            "Наприклад: <code>/queue errors</code>, <code>/calendar 2027-01-05</code>, <code>/find назва</code>.")
    if not readonly:
        text += "\nПауза: /pause, /pauseday, /resume. Пошук команд: обери розділ."
    return text, rows


def cmd_id(ctx):
    return f"Твій Telegram ID: <code>{ctx.uid}</code>", None


def cmd_status(ctx):
    from scheduler import coverage_end, is_running

    s = A.load()
    now = datetime.now()
    items = _queue_items()
    timed = [i for i in items if i["dt"]]
    overdue = [i for i in timed if i["dt"] < now]
    errors = [i for i in items if i["err"]]
    nxt = _next_item(items)
    tg = _tg_items()
    tg_next = min(tg) if tg else None
    done_today = A.today_count()
    limit = s["daily_limit"]

    lines = ["📊 <b>Стан панелі</b>"]
    lines.append("Планувальник: " + ("працює ✅" if is_running() else "не працює ❌"))
    if not botconfig.is_configured():
        lines.append("⚠️ Токен або канал не налаштовано")
    lines.append("Публікація: " + ("⏸ на паузі" if s["paused"] else "▶️ активна"))
    lines.append(f"Сьогодні опубліковано панеллю: {done_today}" + (f" з {limit}" if limit else ""))
    lines.append(
        f"У черзі: {len(items)} (з часом: {len(timed)}, без часу: {len(items) - len(timed)})"
    )
    if overdue:
        lines.append(f"⏰ Прострочених: {len(overdue)}")
    if errors:
        lines.append(f"❌ З помилкою: {len(errors)} (/errors)")
    if nxt:
        lines.append(f"Наступний із черги: {nxt['dt']:%d.%m %H:%M} ({_rel(nxt['dt'], now)})")
    else:
        lines.append("Наступний із черги: немає запланованого")
    if tg_next:
        lines.append(f"Наступний відкладений у Telegram: {tg_next:%d.%m %H:%M} ({_rel(tg_next, now)})")
    end = coverage_end()
    lines.append(f"Запас постів до: {end:%d.%m %H:%M}" if end else "⚠️ Запасу постів немає")
    try:
        du = shutil.disk_usage(BASE)
        lines.append(f"Диск: вільно {_gb(du.free)} з {_gb(du.total)}")
    except OSError:
        pass
    lines.append(f"Панель працює: {_span(now - STARTED)}")
    return "\n".join(lines), None


def cmd_next(ctx):
    now = datetime.now()
    items = _queue_items()
    nxt = _next_item(items)
    lines = ["⏭ <b>Наступний пост</b>"]
    tg = [t for t in _tg_items() if t and t >= now]
    tg_first = min(tg) if tg else None
    if tg_first and (not nxt or tg_first < nxt["dt"]):  # першим вийде відкладений у Telegram
        lines.append(f"☁️ {tg_first:%d.%m.%Y %H:%M} ({_rel(tg_first, now)}) — відкладений у Telegram")
        lines.append("\nДалі з черги:")
    if nxt:
        lines.append(f"{nxt['dt']:%d.%m.%Y %H:%M} ({_rel(nxt['dt'], now)})")
        lines.append(f"№{nxt['folder'].name}: {e(_summary(nxt['folder']))}")
        if nxt["err"]:
            lines.append(f"❌ {e(nxt['err'])}")
    elif items:
        first = items[0]
        lines.append("Час не призначено. Перший у черзі:")
        lines.append(f"№{first['folder'].name}: {e(_summary(first['folder']))}")
    else:
        lines.append("Черга порожня.")
    if tg_first and nxt and tg_first >= nxt["dt"]:
        lines.append(f"\n☁️ Потім відкладений у Telegram: {tg_first:%d.%m %H:%M} ({_rel(tg_first, now)})")
    rows = [[("⏳ +30 хв", f"pa:p30:{nxt['uid']}"), ("⏳ +1 год", f"pa:p60:{nxt['uid']}")], [("📋 Черга", "c:queue"), ("🏠 Меню","c:menu")]] if nxt and not is_viewer(ctx.uid) else None
    return "\n".join(lines), rows


QUEUE_FILTERS = {
    "all": "Усі", "due": "Прострочені", "unscheduled": "Без часу",
    "errors": "З помилкою", "test": "Тестовий канал",
}


def _page(args, count, size=PAGE_SIZE):
    total = max(1, (count + size - 1) // size)
    try:
        page = max(1, min(total, int(args[0]))) if args else 1
    except (ValueError, TypeError):
        page = 1
    return page, total, (page - 1) * size


def _pager(command, page, total):
    return ([( "◀ Назад", f"c:{command} {page - 1}")] if page > 1 else []) + (
            [("Далі ▶", f"c:{command} {page + 1}")] if page < total else [])


def cmd_queue(ctx):
    from queueutil import get_target
    now = datetime.now()
    args = list(ctx.args)
    mode = args.pop(0) if args and args[0] in QUEUE_FILTERS else "all"
    items = _queue_items()
    filtered = [i for i in items if mode == "all" or
                mode == "due" and i["dt"] and i["dt"] < now or
                mode == "unscheduled" and not i["dt"] or
                mode == "errors" and i["err"] or
                mode == "test" and i.get("target") == "test"]
    page, pages, off = _page(args, len(filtered))
    prefix = "queue " + mode
    lines = [f"📋 <b>{QUEUE_FILTERS[mode]} · {len(filtered)} з {len(items)}</b>"]
    if pages > 1:
        lines.append(f"Сторінка {page}/{pages}")
    buttons = []
    for i in filtered[off:off + PAGE_SIZE]:
        when = f"{i['dt']:%d.%m %H:%M}" if i["dt"] else "без часу"
        mark = "❌ " if i["err"] else ("⏰ " if i["dt"] and i["dt"] < now else "")
        if i.get("target") == "test":
            mark += "🧪 "
        lines.append(f"{mark}<b>{e(i['folder'].name)}</b> · {when} · {e(_summary(i['folder'])[:180])}")
        try:
            buttons.append((f"{mark}№{i['folder'].name} · {when}", f"p:{i['uid']}"))
        except OSError:
            pass
    if not filtered:
        lines.append("Тут поки немає постів.")
    else:
        lines.append("\nНатисни номер, щоб відкрити картку.")
    rows = [buttons[k:k + 2] for k in range(0, len(buttons), 2)]
    nav = _pager(prefix, page, pages)
    if nav:
        rows.append(nav)
    rows += [[("Усі", "c:queue all"), ("⏰ Прострочені", "c:queue due")],
             [("📝 Без часу", "c:queue unscheduled"), ("❌ Помилки", "c:queue errors"), ("🧪 Тест", "c:queue test")],
             [("🔄 Оновити", f"c:{prefix} {page}"), ("🏠 Меню", "c:menu")]]
    return "\n".join(lines), rows


def cmd_overdue(ctx):
    return cmd_queue(Ctx(ctx.bot, ctx.uid, ["due", *ctx.args]))


def cmd_unscheduled(ctx):
    return cmd_queue(Ctx(ctx.bot, ctx.uid, ["unscheduled", *ctx.args]))


# ---------- картка поста і дії над ним ----------
def _post_index(uid):
    """(папка, номер у черзі від 0, усі папки) або (None, None, папки)."""
    folders = list_queue()
    for i, f in enumerate(folders):
        try:
            if post_uid(f) == uid:
                return f, i, folders
        except OSError:
            pass
    return None, None, folders


def post_card(uid, note="", readonly=False):
    from scheduler import get_error, get_schedule

    folder, i, folders = _post_index(uid)
    if folder is None:
        text = "Цього поста вже немає в черзі (його опубліковано або видалено)."
        return (f"{note}\n{text}" if note else text), [[("📋 Черга", "c:queue"), ("🏠 Меню", "c:menu")]]
    dt, err = get_schedule(folder), get_error(folder)
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".mp4", ".mp3"))
    size = 0
    for f in files:
        try:
            size += f.stat().st_size
        except OSError:
            pass
    lines = [note, ""] if note else []
    lines.append(f"🎵 <b>Пост №{e(folder.name)}</b> · {i + 1} з {len(folders)}")
    lines.append(e(_summary(folder)))
    lines.append("🕒 " + (f"{dt:%d.%m.%Y %H:%M} ({_rel(dt)})" if dt else "без часу: вийде за чергою"))
    from queueutil import get_target

    if get_target(folder) == "test":
        lines.append("🧪 Піде в тестовий канал")
    if files:
        lines.append("📎 " + ", ".join(e(f.name) for f in files) + f" · {_human(size)}")
    if err:
        lines.append(f"❌ {e(err)}")
    if readonly:
        return "\n".join(lines), [[("📋 До черги", f"c:queue {i // PAGE_SIZE + 1}"), ("🏠 Меню", "c:menu")]]
    rows = []
    move = ([("⬆ Вгору", f"pa:up:{uid}")] if i > 0 else []) + ([("⬇ Вниз", f"pa:down:{uid}")] if i < len(folders) - 1 else [])
    if move:
        rows.append(move)
    if dt:
        rows.append([("⏪ −1 год", f"pa:m60:{uid}"), ("⏩ +1 год", f"pa:p60:{uid}"), ("⏩ +1 день", f"pa:p1440:{uid}")])
    act = [("👁 Прев'ю", f"pa:prev:{uid}")]
    if A.load()["chat_allow_send"]:
        act.append(("🚀 Зараз", f"pa:now:{uid}"))
    rows.append(act)
    rows.append([("🗑 Видалити", f"pa:del:{uid}"), ("📋 До черги", f"c:queue {i // PAGE_SIZE + 1}")])
    return "\n".join(lines), rows


def cmd_post(ctx):
    if not ctx.args or not ctx.args[0].isdigit() or len(ctx.args[0]) > 8:
        return "Вкажи номер поста: <code>/post 3</code> (номери видно в /queue).", None
    folder = QUEUE / f"{int(ctx.args[0]):03d}"
    if not folder.is_dir():
        return f"Поста №{int(ctx.args[0]):03d} у черзі немає. Подивись /queue.", None
    return post_card(post_uid(folder), readonly=is_viewer(ctx.uid))


def _preview_thumb(song):
    """Мініатюра для прев'ю (файл не змінюємо: це лише перегляд)."""
    try:
        import tagger

        return tagger.thumb_file(song)
    except Exception:
        return None


async def _send_preview(ctx, folder):
    """Надсилає власнику відео й пісні поста (не в канал!). Повертає примітку."""
    from aiogram.types import FSInputFile
    from sender import _audio_meta, extra_caption

    sent, skipped = 0, []
    try:
        caption = (extra_caption(folder) or "")[:1000] or None
    except Exception:
        caption = None
    try:
        video = folder / "video.mp4"
        if video.exists():
            if video.stat().st_size > UPLOAD_LIMIT:
                skipped.append(f"відео ({_human(video.stat().st_size)})")
            else:
                await ctx.bot.send_video(ctx.uid, FSInputFile(video), caption=caption, parse_mode="HTML")
                sent += 1
        for song in sorted(folder.glob("*.mp3")):
            if song.stat().st_size > UPLOAD_LIMIT:
                skipped.append(song.name)
                continue
            title, artist = await asyncio.to_thread(_audio_meta, song)
            thumb = await asyncio.to_thread(_preview_thumb, song)
            await ctx.bot.send_audio(ctx.uid, FSInputFile(song), title=title, performer=artist,
                                     thumbnail=FSInputFile(thumb) if thumb else None)
            sent += 1
    except Exception as err:
        return f"⚠️ Прев'ю надіслано не повністю ({sent} файл.): {e(err)}"
    note = f"👁 Прев'ю нижче: файлів {sent}. У канал нічого не пішло."
    if skipped:
        note += f"\nЗавеликі для бота (понад 50 МБ): {e(', '.join(skipped))}."
    return note


async def post_action(ctx, act, uid, approved=False):
    """Кнопки картки поста. Повертає (текст, кнопки)."""
    from scheduler import delete_post, get_schedule, set_schedule, swap_posts

    folder, i, folders = _post_index(uid)
    if folder is None:
        return post_card(uid)
    if act == "prev" and approved:
        return post_card(uid, await _send_preview(ctx, folder))
    if act in ("up","down","prev") or act[:1] in ("p","m") and act[1:].isdigit():
        return request_post_action(ctx,act,uid)
    if act == "now":
        if not A.load()["chat_allow_send"]:
            return post_card(uid, "Публікацію з чату вимкнено в налаштуваннях.")
        from queueutil import QUEUE_LOCK,get_target
        with QUEUE_LOCK:
            folder = find_by_uid(uid)
            if folder is None:
                return post_card(uid)
            dest = get_target(folder)
            title = _summary(folder)
            name = folder.name
        return (f"🚀 <b>Опублікувати пост №{e(name)} зараз?</b>\n{e(title)}\nКанал: "
                + ("🧪 тестовий" if dest == "test" else "📢 основний"),
                _confirm_rows(ctx,"send",{"uid":uid,"target":dest},"✅ Опублікувати"))
    if act == "del":
        return (
            f"🗑 <b>Видалити пост №{e(folder.name)}?</b>\n{e(_summary(folder))}\nПост потрапить у кошик на 7 днів. Відновити можна в програмі.",
            _confirm_rows(ctx,"delete",uid,"🗑 Видалити"),
        )
    if act == "delok":
        return post_card(uid,"Стара кнопка. Підтвердь видалення повторно.")
    return post_card(uid)


# ---------- розклад на тиждень, пошук, зсув ----------
_WD = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"]


def cmd_week(ctx):
    now = datetime.now()
    items = _queue_items()
    posts = [(i["dt"], "") for i in items if i["dt"]] + [(dt, "☁") for dt in _tg_items()]
    by_day = {}
    for dt, src in posts:
        by_day.setdefault(dt.date(), []).append((dt, src))
    lines = ["🗓 <b>Розклад на 7 днів</b>"]
    total = empty = 0
    for k in range(7):
        d = now.date() + timedelta(days=k)
        day = sorted(by_day.get(d, []))
        total += len(day)
        label = "Сьогодні" if k == 0 else ("Завтра" if k == 1 else f"{_WD[d.weekday()]} {d:%d.%m}")
        if day:
            times = ", ".join(
                ("⏰" if dt < now else "") + f"{dt:%H:%M}{src}" for dt, src in day[:8]
            ) + (f" …+{len(day) - 8}" if len(day) > 8 else "")
            lines.append(f"<b>{label}</b> {'▰' * min(len(day), 6)} {len(day)}\n   {times}")
        else:
            empty += 1
            lines.append(f"<b>{label}</b> ▱ порожньо")
    no_time = sum(1 for i in items if not i["dt"])
    lines.append(f"\nЗа тиждень: {total}" + (f" · ще {no_time} без часу" if no_time else ""))
    if empty:
        lines.append(f"⚠️ Днів без постів: {empty}")
    lines.append("☁ відкладено в Telegram, ⏰ уже мав вийти")
    return "\n".join(lines), None


def search(query, limit=10):
    """Пошук у черзі (назви файлів і пісень) та в архіві опублікованих."""
    q = query.casefold().strip()
    if len(q) < 2:
        return []
    found = []
    for f in list_queue():
        hay = " ".join([f.name, _summary(f)] + [p.stem for p in f.glob("*.mp3")]).casefold()
        if q in hay:
            found.append(("queue", f))
    if DONE.exists():
        try:
            done = sorted((p for p in DONE.iterdir() if p.is_dir()), key=lambda p: p.name, reverse=True)[:500]
        except OSError:
            done = []
        for f in done:
            if len(found) >= limit:
                break
            names = " ".join(p.stem for p in f.glob("*.mp3")).casefold()
            if q in names or q in _summary_cached(f).casefold():
                found.append(("done", f))
    return found[:limit]


def _found_text(query, found):
    lines = [f"🔎 <b>«{e(query)}»</b>: знайдено {len(found)}" + (" (показано перші)" if len(found) >= 10 else "")]
    rows = []
    for where, f in found:
        if where == "queue":
            lines.append(f"📋 У черзі №{e(f.name)} · {e(_summary(f))}")
            try:
                rows.append([(f"📋 Відкрити №{f.name}", f"p:{post_uid(f)}")])
            except OSError:
                pass
        else:
            m = re.match(r"(\d{4})-(\d{2})-(\d{2})_(\d{2})-(\d{2})", f.name)
            when = f"{m.group(3)}.{m.group(2)}.{m.group(1)} {m.group(4)}:{m.group(5)}" if m else f.name
            lines.append(f"✅ Опубліковано {when} · {e(_summary_cached(f))}")
    rows.append([("🏠 Меню", "c:menu")])
    return "\n".join(lines), rows[:9]


def cmd_find(ctx):
    query = " ".join(ctx.args).strip()
    if not query:
        return (
            "🔎 Напиши, що шукати: <code>/find назва</code>\n"
            "Або просто надішли мені назву пісні чи виконавця.",
            [[("🏠 Меню", "c:menu")]],
        )
    found = search(query)
    if not found:
        return f"🔎 За запитом «{e(query)}» нічого не знайшов ні в черзі, ні в архіві.", [[("🏠 Меню", "c:menu")]]
    return _found_text(query, found)


def cmd_shift(ctx):
    try:
        minutes = int(ctx.args[0]) if ctx.args else 0
    except ValueError:
        minutes = 0
    if not minutes or abs(minutes) > 7 * 24 * 60:
        return (
            "Вкажи, на скільки хвилин зсунути всі заплановані пости черги:\n"
            "<code>/shift 30</code> (пізніше) або <code>/shift -15</code> (раніше), до 7 діб."
        ), None
    from queueutil import QUEUE_LOCK
    with QUEUE_LOCK:
        snapshot = _times_of(list_queue())
    timed = sorted(datetime.fromisoformat(dt) for _, dt in snapshot if dt)
    if not timed:
        return "У черзі немає постів із часом.", None
    first = timed[0]
    way = "пізніше" if minutes > 0 else "раніше"
    text = (
        f"⏩ <b>Зсунути {len(timed)} пост. на {abs(minutes)} хв {way}?</b>\n"
        f"Перший: {first:%d.%m %H:%M} → {first + timedelta(minutes=minutes):%d.%m %H:%M}\n"
        "Пости, які опинились би в минулому, лишаться як є."
    )
    return text, _confirm_rows(ctx,"shift",{"minutes":str(minutes),"times":snapshot},"✅ Зсунути")


async def do_shift(minutes_text, expected=None):
    from scheduler import shift_schedules

    try:
        minutes = int(minutes_text)
    except ValueError:
        return "Ця кнопка застаріла. Відкрий /menu", None
    if not minutes or abs(minutes) > 7 * 24 * 60:
        return "Ця кнопка застаріла. Відкрий /menu", None
    from poster import list_queue

    from queueutil import QUEUE_LOCK
    def apply_shift():
        with QUEUE_LOCK:
            old = _times_of(list_queue())
            if expected is not None and old != expected:
                return None
            moved, skipped = shift_schedules(minutes)
            return old,moved,skipped
    result = await asyncio.to_thread(apply_shift)
    if result is None:
        return "Черга змінилася після підтвердження. Повтори /shift.", None
    old,moved,skipped = result
    remember_undo(f"зсув розкладу на {minutes} хв", "times", old)
    _changed()
    log.info("Розклад черги зсунуто з чату на %s хв (%s постів)", minutes, moved)
    text = f"✅ Зсунуто постів: {moved}."
    if skipped:
        text += f" Не чіпав {skipped}: вони опинились би в минулому."
    return text, [[("🗓 Тиждень", "c:week"), ("🏠 Меню", "c:menu")]]


def cmd_today(ctx):
    from scheduler import build_digest

    s = A.load()
    text = e(build_digest())
    done = A.today_count()
    limit = s["daily_limit"]
    text += f"\nОпубліковано панеллю сьогодні: {done}" + (f" з {limit}" if limit else "")
    return text, None


def _collect():
    import stats

    return _cached("stats", 20, stats.collect)


def cmd_stats(ctx):
    try:
        d = _collect()
    except Exception as err:
        return f"Статистика недоступна: {e(err)}", None
    lines = ["📈 <b>Статистика публікацій</b>"]
    lines.append(f"Усього: {d['total']} (через бота {d['via_bot']}, через Telegram {d['via_tg']})")
    lines.append(f"Сьогодні: {d['today']} · за 7 днів: {d['week']} · за 30 днів: {d['month']}")
    lines.append(f"У середньому за 14 днів: {d['avg14']:.1f} на день")
    per_day = d.get("per_day") or []
    if per_day:
        vals = [n for _, n in per_day]
        lines.append(f"14 днів: <code>{_spark(vals)}</code>")
    if d.get("first"):
        lines.append(f"Перша публікація: {d['first']:%d.%m.%Y}")
    lines.append(f"У черзі: {d['queue_count']} · відкладено в Telegram: {d['tg_count']}")
    return "\n".join(lines), None


def cmd_last(ctx):
    try:
        d = _collect()
    except Exception as err:
        return f"Недоступно: {e(err)}", None
    last = d.get("last")
    if not last:
        return "Опублікованих постів ще немає.", None
    return (
        "🕘 <b>Останній пост</b>\n"
        f"{last['dt']:%d.%m.%Y %H:%M} ({_rel(last['dt'])}) · {e(last['via'])}\n"
        f"{e(_summary(last['folder']))}"
    ), None


def cmd_errors(ctx):
    bad = [i for i in _queue_items() if i["err"]]
    if not bad:
        return "✅ Постів з помилками немає.", None
    lines = [f"❌ <b>З помилкою: {len(bad)}</b>"]
    for i in bad[:10]:
        lines.append(f"<b>{e(i['folder'].name)}</b>: {e(i['err'])}")
    return "\n".join(lines), [[("📋 Відкрити проблемні пости","c:queue errors"),("🏠 Меню","c:menu")]]


def cmd_disk(ctx):
    try:
        du = shutil.disk_usage(BASE)
    except OSError as err:
        return f"Диск недоступний: {e(err)}", None
    s = A.load()
    lines = ["💽 <b>Диск</b>", f"Вільно {_gb(du.free)} з {_gb(du.total)}"]
    for label, path in (("Черга", QUEUE), ("Архів (done)", DONE)):
        if path.exists():
            lines.append(f"{label}: {_human(_dir_size(path))}")
    if s["disk_warn_gb"] and du.free < s["disk_warn_gb"] * 1024 ** 3:
        lines.append(f"⚠️ Менше порогу {s['disk_warn_gb']} ГБ")
    return "\n".join(lines), None


def cmd_settings(ctx):
    s = A.load()
    yes = lambda v: "так" if v else "ні"
    sig = s["sig_text"] or "—"
    lines = [
        "⚙️ <b>Головні налаштування</b>",
        f"Пауза: {yes(s['paused'])}",
        f"Час за замовчуванням: {', '.join(s['default_times'])}",
        f"Денний ліміт: {s['daily_limit'] or 'без обмеження'}",
        f"Пауза між постами: {s['pause_between']} с · повтор після помилки: {s['retry_minutes']} хв",
        f"Підпис: {e(sig)}" + (f" → {e(s['sig_url'])}" if s["sig_url"] else ""),
        f"Автотеги: {yes(s['tag_auto'])} (виконавець «{e(s['tag_artist'])}», обкладинка: {s['tag_cover_mode']})",
        f"Автостиснення відео: {yes(s['auto_compress'])}",
        f"Сповіщення: {yes(s['notify'])} · дайджест: {yes(s['digest_enabled'])} о {s['digest_time']}",
    ]
    if s["quiet_enabled"]:
        lines.append(f"Тихі години: {s['quiet_from']}–{s['quiet_to']}")
    return "\n".join(lines), None


def cmd_log(ctx):
    text = tail(15).strip()
    if not text:
        return "Журнал порожній.", None
    text = text[-3000:]
    return f"🧾 <b>Журнал</b>\n<pre>{e(text)}</pre>", None


def cmd_uptime(ctx):
    now = datetime.now()
    return (
        f"⏱ Панель працює: {_span(now - STARTED)} (з {STARTED:%d.%m %H:%M})."
    ), None


def cmd_time(ctx):
    now = datetime.now()
    return f"🕒 На комп'ютері зараз {now:%d.%m.%Y %H:%M:%S}.", None


def _undo_pause(text):
    s = A.load()
    remember_undo(text, "pause", {"paused": s["paused"], "paused_until": s.get("paused_until", "")})


def cmd_pause(ctx):
    _undo_pause("пауза")
    A.put(paused=True, paused_until="")
    return "⏸ Локальну чергу призупинено. Відкладені безпосередньо в Telegram пости й незалежна реклама можуть виходити далі.", _menu_rows(A.load())


def cmd_pauseday(ctx):
    from scheduler import pause_today

    _undo_pause("пауза на сьогодні")
    pause_today()
    return ("🌙 Локальна черга на паузі до завтра; заплановане в Telegram не зупиняється. Завтра черга ввімкнеться сама "
            "(або раніше — кнопкою «Відновити»)."), _menu_rows(A.load())


def _caption_target(args):
    """(пост, решта слів): /caption 3 текст -> пост №003; /caption текст -> найближчий запланований."""
    from scheduler import get_schedule

    if args and args[0].isdigit():
        folder = QUEUE / f"{int(args[0]):03d}"
        return (folder if folder.is_dir() else None), args[1:]
    posts = [(get_schedule(f), f) for f in list_queue()]
    timed = sorted((dt, f) for dt, f in posts if dt)
    if timed:
        return timed[0][1], args
    return (posts[0][1] if posts else None), args


def cmd_caption(ctx):
    raw = getattr(ctx, "raw", "") or ""
    body = re.sub(r"^\s*/\S+\s*", "", raw) if raw else " ".join(ctx.args)
    head = body.split(maxsplit=1)
    args = [head[0]] if head and head[0].isdigit() else []
    text = body[len(head[0]):].strip() if args else body.strip()
    from queueutil import QUEUE_LOCK
    with QUEUE_LOCK:
        folder, _ = _caption_target(args)
        if folder is None:
            return "У черзі немає такого поста. Подивись /queue.", None
        cap = folder / "caption.txt"
        if not text:
            try:
                cur = cap.read_text(encoding="utf-8").strip()
            except OSError:
                cur = ""
            return (f"Пост №{folder.name}: " + (f"зараз підпис —\n<i>{e(cur)}</i>" if cur else "свого підпису немає (буде стандартний).")
                    + "\n\nЩоб змінити: <code>/caption текст</code>, прибрати: <code>/caption -</code>.\n"
                    "Можна змінні: {привітання} {виконавець} {назва} {свято}…"), None
    return request_caption(ctx)



def cmd_resume(ctx):
    _undo_pause("відновлення публікації")
    A.put(paused=False, paused_until="")
    return "▶️ Публікацію відновлено.", _menu_rows(A.load())


def cmd_delay(ctx):
    return request_delay(ctx)


def cmd_send(ctx):
    s = A.load()
    if not s["chat_allow_send"]:
        return "Публікацію з чату вимкнено (Налаштування -> Чат з ботом).", None
    from scheduler import get_schedule
    from queueutil import QUEUE_LOCK,get_target
    with QUEUE_LOCK:
        items = [{"folder":f,"dt":get_schedule(f)} for f in list_queue()]
        if not items:
            return "Черга порожня, публікувати нічого.", None
        folder = (_next_item(items) or items[0])["folder"]
        uid = post_uid(folder)
        dest = get_target(folder)
        title = _summary(folder)
        name = folder.name
    text = ("🚀 <b>Опублікувати зараз?</b>\n"
            f"№{e(name)}: {e(title)}\nКанал: " + ("🧪 тестовий" if dest == "test" else "📢 основний"))
    return text, _confirm_rows(ctx,"send",{"uid":uid,"target":dest},"✅ Опублікувати")


async def do_send(uid_text, expected_target=None):
    """Підтверджена публікація (кнопка «Так»). Повертає (текст, кнопки)."""
    from scheduler import SendError, send_folder

    if not A.load()["chat_allow_send"]:
        return "Публікацію з чату вимкнено.", None
    folder = find_by_uid(uid_text)
    if folder is None:
        return "Цей пост уже змінився або опублікований. Запроси /send ще раз.", None
    name = folder.name
    try:
        await asyncio.to_thread(send_folder, folder, expected_uid=uid_text, expected_target=expected_target)
    except SendError as err:
        return f"❌ Не вдалося опублікувати: {e(err)}", None
    finally:
        _changed()
    log.info("Пост %s опубліковано командою з чату", name)
    return f"✅ Пост №{e(name)} опубліковано!", [[("🏠 Меню", "c:menu")]]


async def cmd_channel(ctx):
    if not botconfig.is_configured():
        return "Канал ще не налаштовано (Налаштування -> Бот і канал).", None
    channel = botconfig.channel()
    hit = _CACHE.get("channel")
    if hit and hit[0] == channel and time.monotonic() - hit[1] < 60:
        chat, count = hit[2]  # Telegram не питаємо частіше, ніж раз на хвилину
    else:
        try:
            chat = await ctx.bot.get_chat(channel)
            count = await ctx.bot.get_chat_member_count(channel)
        except Exception as err:
            return f"Не вдалося запитати Telegram: {e(err)}", None
        _CACHE["channel"] = (channel, time.monotonic(), (chat, count))
        record_subs(count)
    title = getattr(chat, "title", None) or str(channel)
    username = getattr(chat, "username", None)
    lines = [f"📢 <b>{e(title)}</b>" + (f" · @{e(username)}" if username else "")]
    lines.append(f"Підписників: <b>{count}</b>")
    lines.append(
        f"За добу: {_delta_text(subs_change(count, 1))} · "
        f"за тиждень: {_delta_text(subs_change(count, 7))} · "
        f"за місяць: {_delta_text(subs_change(count, 30))}"
    )
    desc = getattr(chat, "description", None)
    if desc:
        lines.append(f"\n{e(desc[:300])}")
    return "\n".join(lines), None


def cmd_dice(ctx):
    return f"🎲 Випало: <b>{random.randint(1, 6)}</b>", [[("🎲 Ще раз", "c:dice")]]


def cmd_coin(ctx):
    return "🪙 " + random.choice(["Орел", "Решка"]), [[("🪙 Ще раз", "c:coin")]]


def cmd_pick(ctx):
    options = [x.strip() for x in " ".join(ctx.args).split(",") if x.strip()]
    if len(options) < 2:
        return "Напиши варіанти через кому: <code>/pick піца, суші, борщ</code>", None
    return f"🎯 Вибираю: <b>{e(random.choice(options))}</b>", None


def cmd_ads(ctx):
    import ads

    now = datetime.now()
    up, bad, done = ads.upcoming(), ads.attention(), ads.sent(5)
    if not (up or bad or done):
        return "📣 Реклами ще немає. Склади її в панелі: сторінка «Реклама».", None
    lines = ["📣 <b>Реклама</b>"]
    if bad:
        lines.append(f"\n⚠ <b>Не вийшла: {len(bad)}</b>")
        for a in bad[:5]:
            lines.append(f"• {e(ads.title(a, 40))} — {e(a['error'] or ads.STATUS[a['status']])}")
    if up:
        lines.append(f"\n🗓 <b>Заплановано: {len(up)}</b>")
        for a in up[:8]:
            w = ads.when(a)
            left = ""
            if w:
                mins = int((w - now).total_seconds() // 60)
                left = f" (через {mins // 60} год {mins % 60} хв)" if mins >= 60 else f" (через {max(mins, 0)} хв)"
            extra = " 📌" if a["pin"] else ""
            lines.append(f"• <b>{w:%d.%m %H:%M}</b>{left} — {e(ads.title(a, 40))}{extra}" if w else f"• {e(ads.title(a, 40))}")
    if done:
        lines.append("\n✓ <b>Останні опубліковані</b>")
        for a in done:
            t = ads.parse_dt(a["sent_at"])
            link = ads.message_link(a["chat"], a["message_id"])
            name = e(ads.title(a, 40))
            if link and not a["deleted_at"]:
                name = f'<a href="{e(link)}">{name}</a>'
            gone = " (прибрано)" if a["deleted_at"] else ""
            lines.append(f"• {t:%d.%m %H:%M} — {name}{gone}" if t else f"• {name}{gone}")
    return "\n".join(lines), None


# =====================================================================
#  Файли на ПК (папки video і music): прийом від власника і пропозиції постів
# =====================================================================
BOT_DOWNLOAD_LIMIT = 20 * 1024 ** 2  # більші файли бот завантажити не може (обмеження Telegram)
PENDING_FILES = {}  # токен -> файл, що чекає відповіді «так/ні»
PENDING_PLANS = {}  # токен -> план постів, який показав /files
PLAN_SHOW = 10  # скільки пропозицій показувати в чаті


def _remember(store, value):
    token = secrets.token_hex(4)
    store[token] = dict(value, ts=time.time())
    for old in sorted(store, key=lambda k: store[k]["ts"])[:-30]:
        store.pop(old, None)
    return token


def media_info(message):
    """Відео чи пісня з повідомлення -> {kind, file_id, name, size} або None (якщо файлу нема)."""
    caption = (getattr(message, "caption", None) or "").strip()
    # короткий підпис — це назва файлу; довгий (переслане з каналу) — підпис, який можна взяти для поста
    short = caption if caption and len(caption) <= 60 and "\n" not in caption else ""
    photo = getattr(message, "photo", None)
    if photo:
        big = photo[-1]
        return {"kind": "photo", "file_id": big.file_id, "size": getattr(big, "file_size", 0) or 0, "name": ""}
    v = getattr(message, "video", None)
    if v is not None:
        return {"kind": "video", "file_id": v.file_id, "size": v.file_size or 0,
                "name": short or getattr(v, "file_name", None) or "", "caption": caption}
    a = getattr(message, "audio", None)
    if a is not None:
        name = getattr(a, "file_name", None) or " - ".join(
            x for x in (getattr(a, "performer", None), getattr(a, "title", None)) if x)
        return {"kind": "audio", "file_id": a.file_id, "size": a.file_size or 0, "name": name or caption}
    d = getattr(message, "document", None)
    if d is not None:
        name = getattr(d, "file_name", None) or ""
        mime = (getattr(d, "mime_type", None) or "").lower()
        if name.lower().endswith(".mp4") or mime == "video/mp4":
            return {"kind": "video", "file_id": d.file_id, "size": d.file_size or 0, "name": short or name,
                    "caption": caption}
        if name.lower().endswith(".mp3") or mime in ("audio/mpeg", "audio/mp3"):
            return {"kind": "audio", "file_id": d.file_id, "size": d.file_size or 0, "name": name or caption}
        if mime.startswith(("video/", "audio/")):
            return {"kind": "bad", "name": name}
    if getattr(message, "video_note", None) is not None or getattr(message, "animation", None) is not None:
        return {"kind": "bad", "name": ""}
    return None


def _telethon_ready():
    try:
        import tg_schedule

        return bool(tg_schedule.status()[0])
    except Exception:
        return False


async def respond_media(bot, uid, info):
    """Власник надіслав відео чи пісню: питаємо, чи покласти у папку на ПК."""
    s = A.load()
    if not is_admin(uid, s):
        return WELCOME_PRIVATE.format(uid=uid), None
    if info["kind"] == "bad":
        return ("Я приймаю відео <b>mp4</b> (для папки video) і пісні <b>mp3</b> (для папки music). "
                "Кружечки й GIF не підходять."), None
    if info["kind"] == "photo":
        if info["size"] > BOT_DOWNLOAD_LIMIT:
            return "Фото завелике (понад 20 МБ).", None
        from queueutil import QUEUE_LOCK
        with QUEUE_LOCK:
            folder, _ = _caption_target([])
            token = _remember(PENDING_FILES,dict(info,uid=uid,target_uid=post_uid(folder) if folder is not None else None))
            nxt = f" (№{folder.name})" if folder is not None else ""
        rows = ([[(f"🖼 Для наступного поста{nxt}", f"cv:n:{token}")]] if folder is not None else []) + [
            [("🎨 Загальна обкладинка", f"cv:a:{token}"), ("✕ Ні", f"cv:x:{token}")]]
        return ("🖼 Отримав картинку. Що з нею зробити?\n"
                "• <b>для наступного поста</b> — стане обкладинкою його пісень (лише цього поста);\n"
                "• <b>загальна обкладинка</b> — для всіх пісень (Налаштування → Пісні)."), rows
    import library

    kind = "video" if info["kind"] == "video" else "song"
    dest, exists = await asyncio.to_thread(library.target_path, kind, info["name"], info["size"])
    folder = dest.parent.name
    if exists:
        return f"✅ Такий файл уже лежить у папці <b>{e(folder)}</b>: «{e(dest.name)}».", [[("📁 Файли й пропозиції", "c:files")]]
    icon, what = ("🎬", "відео") if kind == "video" else ("🎵", "пісню")
    text = (f"{icon} Отримав {what} «{e(dest.name)}» ({_human(info['size'])}).\n"
            f"Закинути в папку <b>{e(folder)}</b> на ПК? Звідти я складаю пропозиції постів "
            "(Пакетно → Пропозиції з папок або /files).")
    if info["size"] > BOT_DOWNLOAD_LIMIT:
        if not _telethon_ready():
            return text + ("\n\n⚠ Файл більший за 20 МБ: бот не може його завантажити (обмеження Telegram). "
                           "Підключи свій Telegram-акаунт у панелі (сторінка «Telegram») — тоді завантажу через "
                           "нього. Або скопіюй файл у папку вручну."), None
        text += "\nФайл великий, тому завантажу його через твій Telegram-акаунт."
    if kind == "video" and not info["name"]:
        text += "\n💡 Порада: підпис до відео стане назвою файлу."
    token = _remember(PENDING_FILES, dict(info, kind=kind, name=dest.name, uid=uid))
    rows = [[(f"✅ Так, у {folder}", f"lf:y:{token}"), ("✕ Ні", f"lf:n:{token}")]]
    if kind == "video" and info.get("caption") and info["caption"] != info["name"]:
        text += "\n\n📝 У відео є підпис — можу зберегти його, і він стане підписом поста з цим відео."
        rows.insert(0, [("✅ Так, разом із підписом", f"lf:c:{token}")])
    return text, rows


RECENT_SAVES = []  # [(час, uid, kind, rel)] — щоб запропонувати пост із щойно надісланих відео й пісні
PENDING_MAKE = {}  # токен -> {"video", "songs"}
RECENT_WINDOW = 15 * 60


def _offer_post(uid, now=None):
    """Якщо за останні хвилини власник надіслав і відео, і пісню — кнопки «зробити з них пост»."""
    import library

    now = now or time.time()
    fresh = [(t, k, rel) for t, u, k, rel in RECENT_SAVES if u == uid and now - t <= RECENT_WINDOW
             and (library.BASE / rel).exists()]
    vids = [rel for _, k, rel in fresh if k == "video"]
    songs = [rel for _, k, rel in fresh if k == "song"]
    if not vids or not songs:
        return None
    s = A.load()
    import media

    d8 = A.batch_per(s) == "8d" and len(songs) == 1 and bool(media.ffmpeg_path())
    token = _remember(PENDING_MAKE, {"video": vids[-1], "songs": songs[-2:], "uid": uid, "d8": d8})
    names = ", ".join(Path(r).stem for r in [vids[-1]] + songs[-2:]) + (" + 🌀 8D (зробить програма)" if d8 else "")
    from scheduler import scheduled_times

    slots = library.week_slots(s, 3, date.today(), scheduled_times())
    rows = [[(f"🗓 {_short_when(dt)}", f"mk:{n}:{token}") for n, dt in enumerate(slots)]] if slots else []
    rows.append([("📝 Без часу", f"mk:n:{token}")] + ([("🎵 Без 8D", f"mk:p:{token}")] if d8 else []))
    PENDING_MAKE[token]["slots"] = [dt.isoformat() for dt in slots]
    return names, rows


def _short_when(dt):
    d = (dt.date() - date.today()).days
    return f"{({0: 'сьогодні', 1: 'завтра'}.get(d) or dt.strftime('%d.%m'))} {dt:%H:%M}"


async def make_post(token, mode):
    import library
    from scheduler import scheduled_times

    plan = PENDING_MAKE.pop(token, None)
    if not plan:
        return "Цей запит уже застарів. Відкрий /files.", None
    when = None
    if mode == "p":  # без 8D — повернути кнопки з часом, але вже без 8D
        plan["d8"] = False
        token = _remember(PENDING_MAKE, plan)
        rows = [[(f"🗓 {_short_when(datetime.fromisoformat(x))}", f"mk:{n}:{token}") for n, x in enumerate(plan.get("slots") or [])],
                [("📝 Без часу", f"mk:n:{token}")]]
        return "Добре, без 8D. Коли поставити?", [r for r in rows if r]
    if mode.isdigit() and len(mode) <= 3 and int(mode) < len(plan.get("slots") or []):
        when = datetime.fromisoformat(plan["slots"][int(mode)])
        if when <= datetime.now() or when in set(scheduled_times()):
            return "Цей час минув або зайнятий. Відкрий /files і обери новий.", [[("📁 Файли","c:files")]]
    elif mode == "s":
        slots = library.week_slots(A.load(), 1, date.today(), scheduled_times())
        when = slots[0] if slots else None
    elif mode != "n":
        return "Ця кнопка вже недоступна. Відкрий /files.", None
    note = ""
    try:
        folder = await asyncio.to_thread(library.create_post, plan["video"], plan["songs"], when,
                                         True, "main", "" if plan.get("d8") else None, None, "з телефону")
    except Exception as err:
        if not (plan.get("d8") and "8D" in str(err)):
            return f"❌ Пост не створено: {e(str(err))}", None
        try:  # 8D не вийшло — пост однаково робимо, з однією піснею
            folder = await asyncio.to_thread(library.create_post, plan["video"], plan["songs"], when,
                                             True, "main", None, None, "з телефону")
            plan["d8"] = False
            note = "\n⚠ 8D зробити не вдалося — пост з однією піснею."
        except Exception as err2:
            return f"❌ Пост не створено: {e(str(err2))}", None
    for item in list(RECENT_SAVES):
        if item[3] in [plan["video"], *plan["songs"]]:
            RECENT_SAVES.remove(item)
    when_t = f"на {when:%d.%m %H:%M}" if when else "без часу (час можна поставити в панелі)"
    remember_undo(f"створення поста №{folder.name}", "post", post_uid(folder))
    return (f"✅ Пост №{folder.name} створено {when_t}" + (" з 8D" if plan.get("d8") else "") + ". Скасувати — /undo" + note,
            [[("👁 Картка поста", f"p:{post_uid(folder)}")]])


async def set_cover(bot, token, scope, expected_uid=None):
    info = PENDING_FILES.pop(token, None)
    if scope == "x":
        return "Добре, картинку не беру.", None
    if not info:
        return "Цей запит уже застарів. Надішли картинку ще раз.", None
    import tempfile

    import tagger

    tmp = Path(tempfile.gettempdir()) / f"mlf_cover_{token}.jpg"
    try:
        await bot.download(info["file_id"], destination=str(tmp), timeout=120)
        data = tmp.read_bytes()
    except Exception as err:
        return f"❌ Не вдалося завантажити картинку: {e(str(err))}", None
    finally:
        tmp.unlink(missing_ok=True)
    if scope == "a":
        ok_, msg = await asyncio.to_thread(tagger.save_cover, data)
        if not ok_:
            return f"❌ {e(msg)}", None
        note = ("" if A.load()["tag_cover_mode"] == "replace" else
                "\n⚠ Щоб вона ставилась у пісні, у Налаштування → Пісні обери «Обкладинка: замінювати на мою».")
        return f"🎨 Загальна обкладинка: {e(msg)}.{note}", None
    if scope != "n" or not expected_uid:
        return "Початковий пост не визначено. Надішли фото повторно.",None
    if tagger._kind(data) is None:
        return "❌ Це не схоже на JPG чи PNG.", None
    from fsutil import atomic_write_bytes
    from queueutil import QUEUE_LOCK
    with QUEUE_LOCK:
        folder=find_by_uid(expected_uid)
        if folder is None:
            return "Початковий пост уже недоступний.",None
        ext=".png" if data[:4]==b"\x89PNG" else ".jpg"
        new_name=f"cover{ext}"
        atomic_write_bytes(folder/new_name,data)
        for old in tagger.POST_COVERS:
            if old != new_name:
                (folder/old).unlink(missing_ok=True)
        _changed()
    return f"🖼 Обкладинку поставлено для поста №{folder.name}.", [[("👁 Картка поста",f"p:{expected_uid}")]]



async def save_file(bot, token, with_caption=False):
    import library

    info = PENDING_FILES.pop(token, None)
    if not info:
        return "Цей запит уже застарів. Надішли файл ще раз.", None
    dest, exists = await asyncio.to_thread(library.target_path, info["kind"], info["name"], info["size"])
    if exists:
        return f"✅ Такий файл уже є в папці {e(dest.parent.name)}: «{e(dest.name)}».", None
    if dest.name != info["name"]:
        return "Ім’я файлу вже зайняте. Надішли файл ще раз, щоб підтвердити нову назву.",None
    tmp = dest.with_name(dest.name + ".part")  # поки качається, панель його не бачить
    try:
        if info["size"] <= BOT_DOWNLOAD_LIMIT:
            await bot.download(info["file_id"], destination=str(tmp), timeout=600)
        else:
            import tg_schedule

            await asyncio.to_thread(tg_schedule.download_from_bot, STATUS.get("username", ""), info["size"], tmp)
        if not tmp.exists() or tmp.stat().st_size == 0:
            raise RuntimeError("файл не завантажився")
        os.replace(tmp, dest)
        library.FROM_BOT.add(dest.relative_to(library.BASE).as_posix())
        library.invalidate()
    except Exception as err:
        try:
            tmp.unlink()
        except OSError:
            pass
        log.warning("Не вдалося зберегти файл від бота: %s", err)
        return f"❌ Не вдалося зберегти: {e(str(err) or type(err).__name__)}", None
    log.info("Файл від бота збережено: %s", dest)
    note = ""
    if with_caption and info.get("caption"):
        from fsutil import atomic_write_text

        atomic_write_text(library.caption_sidecar(dest), info["caption"][:1000])
        note = "\n📝 Підпис збережено — він стане підписом поста з цим відео."
    rel = dest.relative_to(library.BASE).as_posix()
    RECENT_SAVES.append((time.time(), info.get("uid"), info["kind"], rel))
    del RECENT_SAVES[:-20]
    lib = await asyncio.to_thread(library.scan, time.time() + 60)
    rows = [[("🤖 Пропозиції постів", "c:files")]]
    offer = _offer_post(info.get("uid"))
    if offer:
        note += f"\n\n🎬+🎵 Щойно надіслані відео й пісня ({e(offer[0])}) — зробити з них пост?"
        rows = offer[1] + rows
    return (f"✅ Збережено в папку <b>{e(dest.parent.name)}</b>: «{e(dest.name)}».{note}\n"
            f"У папках зараз: {library.summary_text(lib)}"), rows


def _plan_line(n, item, by_rel):
    parts = []
    if item["video"]:
        parts.append("🎬 " + e(by_rel[item["video"]]["name"]))
    for rel in item["songs"]:
        s_ = by_rel[rel]
        parts.append("🎵 " + e(f"{s_['artist']} — {s_['title']}" if s_["artist"] else s_["title"]))
    if item.get("d8") is not None:
        parts.append("🌀 8D" + ("" if item["d8"] else " (зробить програма)"))
    when = item["dt"].strftime("%d.%m %H:%M") if item.get("dt") else "без часу"
    return f"{n}. <b>{when}</b> — " + " + ".join(parts)


def cmd_files(ctx):
    import library
    from scheduler import scheduled_times

    s = A.load()
    lib = library.scan()
    dup = library.duplicates(lib)
    videos = [v for v in lib["videos"] if v["rel"] not in dup]
    songs = [x for x in lib["songs"] if x["rel"] not in dup]
    lines = ["📁 <b>Файли на ПК</b>", library.summary_text(lib)]
    if lib["busy"]:
        lines.append(f"⏳ ще копіюються: {len(lib['busy'])}")
    if dup:
        lines.append(f"♻ уже в майбутніх постах: {len(dup)} (прибрати можна в панелі: Пакетно → З папок)")
    if not (videos or songs):
        lines.append("\nПоки нема з чого складати пости. Надішли мені відео (mp4) чи пісню (mp3) — "
                     "я запитаю, чи покласти їх у папку.")
        return "\n".join(lines), [[("🏠 Меню", "c:menu")]]
    per = A.batch_per(s)
    seed = random.randint(1, 10 ** 6) if ctx.args and ctx.args[0] in ("more", "інші") else 0
    n_songs = sum(1 for x in songs if not library.is_8d(x)) if per == "8d" else len(songs)
    total = library.max_posts(len(videos), n_songs, 1 if per == "8d" else per)
    plan = library.suggest(videos, songs, per, min(total, PLAN_SHOW), "smart", seed)
    if per == "8d":
        import media

        if not media.ffmpeg_path():  # 8D робити нічим — лише пости, де 8D-файл уже є в папці
            plan = [it for it in plan if it.get("d8")]
    slots = library.week_slots(s, len(plan), date.today(), scheduled_times())
    for i, item in enumerate(plan):
        item["dt"] = slots[i] if i < len(slots) else None
    by_rel = {i["rel"]: i for i in lib["videos"] + lib["songs"]}
    lines.append(f"\n🤖 <b>Пропоную {len(plan)} пост(ів)</b>" + (f" із {total} можливих" if total > len(plan) else "") + ":")
    lines += [_plan_line(n, it, by_rel) for n, it in enumerate(plan, 1)]
    lines.append("\nЗмінити будь-який пост можна в панелі: <b>Пакетно → Пропозиції з папок</b>.")
    token = _remember(PENDING_PLANS, {"items": plan, "uid":ctx.uid})
    return "\n".join(lines), [
        [(f"✅ Створити ці пости ({len(plan)})", f"lb:ask:{token}")],
        [("🎲 Інші варіанти", "c:files more"), ("🏠 Меню", "c:menu")],
    ]


async def plan_action(ctx, action, token):
    import library

    plan = PENDING_PLANS.get(token)
    if not plan or plan.get("uid") != ctx.uid or time.time()-plan["ts"] > 30*60:
        text, rows = await asyncio.to_thread(cmd_files, ctx)
        return "Ці пропозиції застаріли. Ось свіжі:\n\n" + text, rows
    items = plan["items"]
    if action == "ask":
        return request_pending(ctx,"lb","ask",token)
    if action != "go":
        return "Ця кнопка застаріла. Відкрий /files.", None
    PENDING_PLANS.pop(token, None)
    lib = await asyncio.to_thread(library.scan, None, True)
    errors = library.check_plan(items, lib)
    if errors:
        text, rows = await asyncio.to_thread(cmd_files, ctx)
        return "⚠ Файли в папках змінились: " + e(errors[0]) + "\n\n" + text, rows
    created, bad = await asyncio.to_thread(library.create_posts, items)
    names = [f.name for f, _ in created]
    text = f"✅ Створено постів: {len(created)}" + (f" ({names[0]}–{names[-1]})" if len(names) > 1 else (f" ({names[0]})" if names else ""))
    dts = [it["dt"] for _, it in created if it.get("dt")]
    if dts:
        text += f".\nПерший вийде {min(dts):%d.%m о %H:%M}."
    if bad:
        text += "\n❌ Не вдалося: " + e("; ".join(bad[:3]))
    return text, [[("📋 Черга", "c:queue"), ("📁 Файли", "c:files")]]


# ---------- 61: «скасувати останню дію» ----------
UNDO = {}  # остання дія з бота: {"text", "kind", "data", "at"}
UNDO_MIN = 30


def remember_undo(text, kind, data):
    UNDO.clear()
    UNDO.update(text=text, kind=kind, data=data, at=time.time())


def cmd_undo(ctx):
    """/undo — повернути останню дію з бота (зсув, перенесення, пауза, створений пост) протягом 30 хв."""
    from queueutil import QUEUE_LOCK, find_by_uid
    from scheduler import clear_schedule, delete_post, set_schedule

    if not UNDO or time.time() - UNDO["at"] > UNDO_MIN * 60:
        return "Нема чого скасовувати (або минуло понад 30 хв).", None
    u = dict(UNDO)
    UNDO.clear()
    skipped = 0
    if u["kind"] == "times":
        with QUEUE_LOCK:
            for uid, old in u["data"]:
                f = find_by_uid(uid)
                if f is None:
                    skipped += 1
                    continue
                if old:
                    when = datetime.fromisoformat(old)
                    if when > datetime.now():
                        set_schedule(f, when)
                    else:
                        skipped += 1  # не запускати пост одразу через застарілий час
                else:
                    clear_schedule(f)
    elif u["kind"] == "pause":
        A.put(**u["data"])
    elif u["kind"] == "post":
        with QUEUE_LOCK:
            f = find_by_uid(u["data"])
            if f is not None:
                if not delete_post(f,fallback_forever=False):
                    skipped += 1
            else:
                skipped += 1
    _changed()
    return f"↶ Скасовано: {e(u['text'])}" + (f". Пропущено {skipped}: пост відсутній або попередній час уже минув." if skipped else ""), None


def _times_of(folders):
    from scheduler import get_schedule

    return [(post_uid(f), (get_schedule(f).isoformat() if get_schedule(f) else None)) for f in folders]


def error_action(action, uid):
    """59. Кнопки з повідомлення про помилку: «Спробувати зараз» / «На завтра»."""
    import library
    from queueutil import QUEUE_LOCK, find_by_uid
    from scheduler import get_schedule, scheduled_times, set_schedule

    if action not in ("now","tmr","tomorrow"):
        return "Ця кнопка недоступна.", None
    folder = find_by_uid(uid)
    if folder is None:
        return "Цього поста вже немає в черзі (можливо, він вийшов).", None
    old = _times_of([folder])
    if action == "now":
        if not A.load().get("chat_allow_send"):
            return "Публікацію з чату вимкнено.", None
        when = datetime.now().replace(second=0, microsecond=0)
        text = f"🔁 Пробую опублікувати пост №{folder.name} зараз."
    else:
        cur = get_schedule(folder)
        taken = set(scheduled_times()) - ({cur} if cur else set())
        slots = library.week_slots(A.load(), 1, date.today() + timedelta(days=1), taken)
        if not slots:
            return "Не знайшов вільного часу завтра.", None
        when = slots[0]
        text = f"🗓 Пост №{folder.name} перенесено на {when:%d.%m о %H:%M}."
    with QUEUE_LOCK:
        folder = find_by_uid(uid)
        if not folder:
            return "Пост уже відсутній.", None
        old = _times_of([folder])
        if not set_schedule(folder, when):
            return "Пост уже відсутній.", None
    _changed()
    remember_undo(text, "times", old)
    return text + " Скасувати — /undo", [[("👁 Картка поста", f"p:{uid}")]]


def cmd_top(ctx):
    """53. Топ тижня за переглядами."""
    import insights
    import stats

    rows = insights.top(stats.published_posts(), days=7, n=5)
    if not rows:
        return ("Переглядів поки немає. Їх видно для постів, опублікованих після оновлення, і лише з "
                "налаштованим Telegram-акаунтом (вкладка «Telegram»)."), [[("🏠 Меню", "c:menu")]]
    lines = ["🏆 <b>Топ тижня</b>", ""]
    for n, (p, v) in enumerate(rows, 1):
        lines.append(f"{n}. {p['dt']:%d.%m %H:%M} — {e(stats.summary(p['folder']))} · 👁 {v}")
    best = insights.best_hours(stats.published_posts())
    if best:
        lines += ["", f"⏰ Найкраще заходять пости о {best[0][0]:02d}:00 (у середньому {best[0][1]:.0f})."]
    return "\n".join(lines), [[("🏠 Меню", "c:menu")]]


def cmd_plan(ctx):
    """43. «Усе на тиждень» з телефону: план на 7 днів у звичні години (рубрики й вільні години — як у панелі)."""
    import library

    plan = library.week_plan(A.load(), days=7)
    if not plan:
        return ("На тиждень уперед усі години вже зайняті або в папках немає вільних файлів.",
                [[("📁 Файли", "c:files"), ("🏠 Меню", "c:menu")]])
    lines = [f"🗓 <b>Усе на тиждень</b>: {len(plan)} пост(ів), {plan[0]['dt']:%d.%m} – {plan[-1]['dt']:%d.%m}", ""]
    for it in plan[:12]:
        song = Path((it.get("songs") or ["—"])[0]).stem
        import queue_extras

        wd = queue_extras.WEEK_DAYS[it["dt"].weekday()]
        lines.append(f"{wd} {it['dt']:%d.%m %H:%M} — {e(song)}" + (" 🌀" if it.get("d8") is not None else ""))
    if len(plan) > 12:
        lines.append(f"… і ще {len(plan) - 12}")
    token = _remember(PENDING_PLANS, {"items": plan, "uid":ctx.uid})
    return "\n".join(lines), [[(f"✅ Створити ці пости ({len(plan)})", f"lb:ask:{token}")], [("✕ Не зараз", "c:menu")]]


async def cmd_question(ctx):
    import questions

    s = A.load()
    genre, text = questions.random_question(s["q_genres"])
    msg = questions.format_message(genre, text)
    rows = [[("🎲 Ще одне", "c:question"), ("🏠 Меню", "c:menu")]]
    if not s.get("q_image") or ctx.bot is None:
        return msg, rows
    png = await asyncio.to_thread(questions.card_png, genre, text, s)
    if not png:
        why = html.escape(questions.CARD_ERROR.get("text") or "невідома причина")
        return f"{html.escape(msg)}\n\n⚠ <i>Картинку не вдалося намалювати: {why}</i>", rows
    try:
        from aiogram.types import BufferedInputFile

        await ctx.bot.send_photo(ctx.uid, BufferedInputFile(png, filename="question.png"))
    except Exception as e:
        return f"{html.escape(msg)}\n\n⚠ <i>Картинку не надіслано: {html.escape(str(e)[:200])}</i>", rows
    return "🎲 Ще одне?", rows


# ---------- Додаткові сторінки панелі в Telegram ----------
def _remote_posts():
    """Локальний облік переданих у Telegram постів, без нового мережевого запиту."""
    try:
        import tg_schedule
        return tg_schedule.list_scheduled()
    except Exception:
        return []


def cmd_calendar(ctx):
    args = list(ctx.args)
    today = date.today()
    try:
        day = date.fromisoformat(args[0]) if args and args[0] not in ("today", "tomorrow") else (
            today + timedelta(days=1) if args and args[0] == "tomorrow" else today)
    except ValueError:
        return "Вкажи дату: <code>/calendar 2027-01-05</code> або /tomorrow.", [[("🏠 Меню", "c:menu calendar")]]
    if not date(2000,1,2) <= day <= date(2100,12,30):
        return "Дата поза підтримуваним діапазоном 2000–2100.", None
    local = [(i["dt"], "local", i["folder"], i["err"], i["uid"]) for i in _queue_items()
             if i["dt"] and i["dt"].date() == day]
    remote = [(dt, "cloud", folder, None, None) for folder, dt, _ in _remote_posts() if dt.date() == day]
    items = sorted(local + remote, key=lambda i: i[0])
    page, total, off = _page(args[1:], len(items))
    prefix = f"calendar {day.isoformat()}"
    lines = [f"📆 <b>{day:%d.%m.%Y} · {_WD[day.weekday()]}</b>",
             f"Локально: {len(local)} · Telegram: {len(remote)}"]
    buttons = []
    for dt, kind, folder, err, uid in items[off:off+PAGE_SIZE]:
        mark = "☁" if kind == "cloud" else ("❌" if err else "⏰" if dt < datetime.now() else "📋")
        summary = _summary(folder) if kind == "local" else _summary_cached(folder)
        lines.append(f"{mark} {dt:%H:%M} · {e(summary[:180])}")
        if kind == "local":
            try:
                buttons.append((f"№{folder.name} · {dt:%H:%M}", f"p:{uid}"))
            except OSError:
                pass
    if not items:
        lines.append("На цей день немає запланованих постів.")
    rows = [buttons[i:i+2] for i in range(0,len(buttons),2)]
    if total > 1:
        lines.append(f"Сторінка {page}/{total}")
        rows.append(_pager(prefix,page,total))
    rows += [[("◀ День", f"c:calendar {(day-timedelta(days=1)).isoformat()}"),
              ("День ▶", f"c:calendar {(day+timedelta(days=1)).isoformat()}")],
             [("Сьогодні", "c:calendar today"), ("Завтра", "c:tomorrow")],
             [("🔄 Оновити", f"c:{prefix} {page}"), ("🗓 Розклад", "c:menu calendar")]]
    return "\n".join(lines), rows


def cmd_tomorrow(ctx):
    return cmd_calendar(Ctx(ctx.bot,ctx.uid,["tomorrow",*ctx.args]))


def cmd_cloud(ctx):
    now = datetime.now()
    posts = [(folder, dt) for folder, dt, _ in _remote_posts() if dt >= now]
    page, total, off = _page(ctx.args,len(posts))
    lines = [f"☁ <b>Передано в Telegram · {len(posts)}</b>",
             "За локальним обліком. Ці публікації Telegram виконає незалежно від роботи ноутбука."]
    for folder, dt in posts[off:off+PAGE_SIZE]:
        lines.append(f"· {dt:%d.%m %H:%M} — {e(_summary_cached(folder)[:180])}")
    if not posts:
        lines.append("Майбутніх постів у локальному обліку Telegram немає.")
    rows = []
    if total > 1:
        lines.append(f"Сторінка {page}/{total}")
        rows.append(_pager("cloud",page,total))
    rows.append([("🔄 Оновити",f"c:cloud {page}"),("🗓 Розклад","c:menu calendar")])
    return "\n".join(lines), rows


def cmd_recent(ctx):
    import stats
    posts = stats.published_posts()
    page,total,off = _page(ctx.args,len(posts))
    lines = [f"🕘 <b>Архів публікацій · {len(posts)}</b>"]
    for post in posts[off:off+PAGE_SIZE]:
        dt = post["dt"]
        lines.append(f"· {dt:%d.%m %H:%M} · {e(post.get('via',''))} — {e(_summary_cached(post['folder'])[:180])}")
    if not posts:
        lines.append("Архів поки порожній.")
    rows = []
    if total > 1:
        lines.append(f"Сторінка {page}/{total}")
        rows.append(_pager("recent",page,total))
    rows.append([("🔄 Оновити",f"c:recent {page}"),("📈 Статистика","c:menu stats")])
    return "\n".join(lines), rows


def cmd_health(ctx):
    from scheduler import is_running, _HEART
    s = A.load()
    now = datetime.now()
    items = _queue_items()
    overdue = sum(bool(i["dt"] and i["dt"] < now) for i in items)
    no_time = sum(not i["dt"] for i in items)
    errors = sum(bool(i["err"]) for i in items)
    remote = sum(dt >= now for _,dt,_ in _remote_posts())
    age = max(0,int(time.time()-_HEART.get("t",time.time())))
    running = is_running()
    lines = ["🩺 <b>Діагностика Music L.F.</b>",
             "Планувальник: " + ("✅ запущений" if running else "❌ не запущений"),
             f"Останній цикл: {age//60} хв {age%60} с тому" if running else "Цикл недоступний",
             "Локальна черга: " + ("⏸ пауза" if s.get("paused") else "▶ активна"),
             "Бот і канал: " + ("✅ налаштовано" if botconfig.is_configured() else "⚠ перевір налаштування"),
             "Захист від сну: " + ("✅ увімкнений" if s.get("keep_awake") else "⚠ вимкнений"),
             f"Пости: {len(items)} · прострочені {overdue} · без часу {no_time} · помилки {errors}",
             f"☁ Відкладено в Telegram (майбутні): {remote}"]
    try:
        du = shutil.disk_usage(BASE)
        warn = float(s.get("disk_warn_gb") or 0) * 1024**3
        lines.append(("⚠ " if warn and du.free < warn else "✅ ") + f"Диск: вільно {_gb(du.free)}")
    except OSError:
        lines.append("⚠ Не вдалося перевірити диск")
    if running and age >= 45*60:
        lines.append("⚠ Давно не було циклу. Причиною також може бути сон ПК; це не доказ збою.")
    rows = [[("❌ Помилки","c:queue errors"),("⏰ Прострочені","c:queue due")],
            [("☁ Telegram","c:cloud"),("🔄 Оновити","c:health")],
            [("🏠 Меню","c:menu")]]
    return "\n".join(lines),rows


# Sensitive callbacks are one-time, user-bound, and expire.
_CONFIRM_LOCK = threading.Lock()
_CONFIRM = {}
_CONFIRM_TTL = 5 * 60


def _ask(ctx, kind, value):
    with _CONFIRM_LOCK:
        now = time.monotonic()
        for token, item in list(_CONFIRM.items()):
            if now - item["at"] > _CONFIRM_TTL:
                _CONFIRM.pop(token,None)
        while len(_CONFIRM) >= 100:
            _CONFIRM.pop(next(iter(_CONFIRM)))
        token = secrets.token_hex(8)
        _CONFIRM[token] = dict(uid=ctx.uid, kind=kind, value=value, at=now)
    return f"ok:{token}"


def _take_confirmation(uid, token):
    with _CONFIRM_LOCK:
        item = _CONFIRM.get(token)
        if not item or item["uid"] != uid:
            return None
        _CONFIRM.pop(token)
        return item if time.monotonic() - item["at"] <= _CONFIRM_TTL else None


def _confirm_rows(ctx, kind, value, label="✅ Підтвердити"):
    answer = _ask(ctx,kind,value)
    return [[(label,answer),("✕ Скасувати","no:"+answer[3:])]]


def _prompt(ctx, kind, value, text, label="✅ Підтвердити"):
    return "🔐 <b>Підтвердження дії</b>\n" + text + "\n\nБез підтвердження нічого не зміниться.", _confirm_rows(ctx,kind,value,label)


def _pause_state():
    s = A.load()
    return (bool(s.get("paused")),s.get("paused_until",""))


def request_pause(ctx, action):
    labels = {"pause":"Призупинити локальну чергу безстроково?",
              "pauseday":"Призупинити локальну чергу до кінця сьогоднішнього дня?",
              "resume":"Відновити локальну чергу? Прострочені пости можуть почати виходити."}
    return _prompt(ctx,"pause",{"action":action,"old":_pause_state(),"day":date.today()},
                   labels[action] + "\nВідкладені безпосередньо в Telegram та окрема реклама не зміняться.")


def request_undo(ctx):
    if not UNDO or time.time()-UNDO.get("at",0)>UNDO_MIN*60:
        return "Немає дії для скасування.",None
    # The particular operation cannot change between the prompt and approval.
    import copy
    return _prompt(ctx,"undo",copy.deepcopy(UNDO),f"Скасувати останню дію: <b>{e(UNDO['text'])}</b>?")


def _caption_snapshot(folder):
    try:
        return (folder/"caption.txt").read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def request_caption(ctx):
    raw=getattr(ctx,"raw","") or ""
    body=re.sub(r"^\s*/\S+\s*","",raw) if raw else " ".join(ctx.args)
    head=body.split(maxsplit=1)
    args=[head[0]] if head and head[0].isdigit() else []
    text=body[len(head[0]):].strip() if args else body.strip()
    if not text:
        return cmd_caption(ctx)  # read-only
    if args and len(args[0])>8:
        return "Некоректний номер поста.",None
    from queueutil import QUEUE_LOCK
    with QUEUE_LOCK:
        folder,_=_caption_target(args)
        if folder is None:
            return "Такого поста немає в черзі.",None
        key=post_uid(folder)
        old=_caption_snapshot(folder)
        new=None if text in ("-","—") else text[:1000]
        title=f"Пост №{e(folder.name)} · {e(_summary(folder)[:140])}"
    return _prompt(ctx,"caption",{"uid":key,"old":old,"new":new},
                   f"{title}\n" + ("Прибрати власний підпис?" if new is None else f"Змінити підпис на:\n<i>{e(new)}</i>"))


def _caption_confirm(value):
    from queueutil import QUEUE_LOCK
    from fsutil import atomic_write_text
    with QUEUE_LOCK:
        folder=find_by_uid(value["uid"])
        if folder is None or _caption_snapshot(folder)!=value["old"]:
            return "Пост або його підпис змінилися. Повтори дію.",None
        p=folder/"caption.txt"
        if value["new"] is None:
            p.unlink(missing_ok=True)
        else:
            atomic_write_text(p,value["new"])
        _changed()
    return post_card(value["uid"],"✅ Підпис оновлено.")


def _time_prompt(ctx, folder, old, when, title="Призначити час"):
    uid=post_uid(folder)
    return _prompt(ctx,"schedule",{"post":uid,"old":old,"when":when},
                   f"{e(title)} посту №{e(folder.name)} · {e(_summary(folder)[:180])}\n"
                   f"Було: {old.strftime('%d.%m %H:%M') if old else 'без часу'}\n"
                   f"Стане: {when:%d.%m.%Y %H:%M} (час ПК).")


def request_delay(ctx):
    from scheduler import get_schedule
    from queueutil import QUEUE_LOCK
    try:
        minutes=int(ctx.args[0]) if ctx.args else 60
    except ValueError:
        return "Вкажи число хвилин: <code>/delay 30</code>",None
    if not 1<=minutes<=7*24*60:
        return "Можна відкласти від 1 хвилини до 7 діб.",None
    with QUEUE_LOCK:
        nxt=_next_item([{"folder":f,"dt":get_schedule(f)} for f in list_queue()])
        if not nxt:
            return "Немає запланованого поста.",None
        old=nxt["dt"]
        when=max(old,datetime.now().replace(second=0,microsecond=0))+timedelta(minutes=minutes)
        return _time_prompt(ctx,nxt["folder"],old,when,"Відкласти")


def request_post_action(ctx,action,uid):
    from scheduler import get_schedule
    from queueutil import QUEUE_LOCK
    if action in ("now","del","delok"):
        # These existing routes generate a prompt; never perform the action.
        return None
    with QUEUE_LOCK:
        folder,i,folders=_post_index(uid)
        if folder is None:
            return post_card(uid)
        name=folder.name
        label=e(_summary(folder)[:160])
        old=get_schedule(folder)
        if action in ("up","down"):
            j=i-1 if action=="up" else i+1
            if not 0<=j<len(folders):
                return post_card(uid,"Пост уже крайній у черзі.")
            other=folders[j]
            value={"uid":uid,"other":post_uid(other),"action":action,"old":old,"other_old":get_schedule(other)}
            return _prompt(ctx,"swap",value,f"Поміняти місцями пост №{e(name)} ({label}) та №{e(other.name)} ({e(_summary(other)[:160])})? Часи слотів перейдуть до сусідніх постів.")
        if action in ("prev",):
            return _prompt(ctx,"preview",{"uid":uid},f"Надіслати відео й пісні поста №{e(name)} ({label}) у цей приватний чат? У канал нічого не піде.")
        if action[:1] in ("p","m") and action[1:].isdigit() and len(action[1:])<=5:
            n=int(action[1:])
            if not old or not 1<=n<=7*24*60:
                return post_card(uid,"Некоректний зсув часу або час не призначено.")
            when=old+timedelta(minutes=n*(1 if action[0]=="p" else -1))
            if when<=datetime.now():
                return post_card(uid,"Не можна поставити пост у минуле.")
            return _time_prompt(ctx,folder,old,when,"Змінити час")
    return "Ця кнопка застаріла.",None


def _swap_confirm(value):
    from scheduler import get_schedule,swap_posts
    from queueutil import QUEUE_LOCK
    uid=value["uid"]
    with QUEUE_LOCK:
        folder,i,folders=_post_index(uid)
        if folder is None:
            return "Пост уже недоступний.",None
        j=i-1 if value["action"]=="up" else i+1
        if not 0<=j<len(folders):
            return "Черга змінилась. Повтори дію.",None
        other=folders[j]
        if post_uid(other)!=value["other"] or get_schedule(folder)!=value["old"] or get_schedule(other)!=value["other_old"]:
            return "Черга змінилась. Повтори дію.",None
        # Moving into a past slot could immediately publish an unintended post.
        if any(t and t<=datetime.now() for t in (value["old"],value["other_old"])):
            return "Один із часів уже минув. Спочатку признач майбутній час.",None
        ok=swap_posts(folder,other)
        _changed()
    return post_card(uid,"✅ Переміщено." if ok else "Черга змінилась.")


def request_notification(ctx,kind,action,uid):
    from scheduler import get_schedule,get_error,scheduled_times
    from queueutil import QUEUE_LOCK,get_target
    with QUEUE_LOCK:
        folder=find_by_uid(uid)
        if folder is None:
            return "Пост уже відсутній.",None
        old=get_schedule(folder)
        value={"uid":uid,"action":action,"old":old,"err":get_error(folder),"target":get_target(folder)}
        if kind=="error":
            if action not in ("now","tmr","tomorrow"):
                return "Застаріла кнопка.",None
            if action=="now":
                if not A.load().get("chat_allow_send"):
                    return "Публікацію з чату вимкнено.",None
                label="Повторити публікацію зараз? Якщо черга активна, пост може одразу вийти в канал."
            else:
                import library
                slots=library.week_slots(A.load(),1,date.today()+timedelta(days=1),set(scheduled_times())-({old} if old else set()))
                if not slots:
                    return "Вільного часу завтра немає.",None
                return _time_prompt(ctx,folder,old,slots[0],"Перенести")
        else:
            if action not in ("ok","later","skip"):
                return "Застаріла кнопка.",None
            if old is None or old<=datetime.now():
                return "Час поста вже змінився або минув.",None
            if action=="later":
                return _time_prompt(ctx,folder,old,old+timedelta(hours=1),"Перенести на годину")
            if action=="ok":
                label="Підтвердити, що пост вийде за поточним розкладом? Ручної публікації зараз не буде."
            else:
                label="Прибрати запланований час? Пост залишиться у черзі без часу."
        return _prompt(ctx,kind,value,f"Пост №{e(folder.name)} · {e(_summary(folder)[:150])}\nКанал: "+("🧪 тестовий" if value["target"]=="test" else "📢 основний")+f"\n{label}")


def _notice_confirm(kind,value):
    from queueutil import QUEUE_LOCK,get_target
    from scheduler import get_schedule,get_error,clear_schedule
    with QUEUE_LOCK:
        folder=find_by_uid(value["uid"])
        if folder is None or get_schedule(folder)!=value["old"] or get_error(folder)!=value["err"] or get_target(folder)!=value["target"]:
            return "Стан поста змінився. Повтори дію з картки.",None
        if kind=="error":
            return error_action(value["action"],value["uid"])
        if value["old"] is None or value["old"]<=datetime.now():
            return "Час поста вже минув.",None
        if value["action"]=="ok":
            return post_card(value["uid"],"✅ Пост вийде за розкладом.")
        if value["action"]=="skip":
            old=_times_of([folder]);clear_schedule(folder)
            import confirm
            (folder/confirm.FLAG).unlink(missing_ok=True)
            remember_undo("знято час поста","times",old)
            _changed()
            return post_card(value["uid"],"✅ Запланований час прибрано. Пост лишився в черзі.")
    return "Застаріла кнопка.",None


def _pending(store, token, uid):
    item=store.get(token)
    return item if item and item.get("uid")==uid and time.time()-item.get("ts",0)<=30*60 else None


def request_pending(ctx,prefix,action,token):
    store={"lf":PENDING_FILES,"cv":PENDING_FILES,"mk":PENDING_MAKE,"lb":PENDING_PLANS}[prefix]
    item=_pending(store,token,ctx.uid)
    if item is None:
        return "Запит застарів. Відкрий /files або надішли файл ще раз.",None
    value={"prefix":prefix,"action":action,"token":token,"stamp":item["ts"]}
    if prefix=="lf":
        if action not in ("y","c") or item.get("kind") not in ("video","song"):
            return "Застаріла кнопка.",None
        label=f"Зберегти файл «{e(item['name'])}» на ПК у папку {'video' if item['kind']=='video' else 'music'}?" + (" Разом із підписом." if action=="c" else "")
    elif prefix=="cv":
        if action not in ("a","n") or item.get("kind")!="photo":
            return "Застаріла кнопка.",None
        if action=="n":
            uid=item.get("target_uid")
            folder=find_by_uid(uid) if uid else None
            if folder is None:
                return "Початкового поста вже немає. Надішли картинку ще раз.",None
            value["target_uid"]=uid
            label=f"Замінити обкладинку пісень поста №{e(folder.name)} ({e(_summary(folder)[:120])})?"
        else:
            label="Замінити загальну обкладинку пісень?"
    elif prefix=="mk":
        if action not in ("n",) and not (action.isdigit() and len(action)<=3 and int(action)<len(item.get("slots",[]))):
            return "Обери точний час ще раз із /files.",None
        when=datetime.fromisoformat(item["slots"][int(action)]) if action.isdigit() else None
        if when and when<=datetime.now():
            return "Час уже минув. Обери новий.",None
        label="Створити пост із файлів: "+e(", ".join([item["video"],*item["songs"]]))+"?\n"
        label+="Час: "+(when.strftime("%d.%m %H:%M") if when else "без часу")+". Файли переїдуть у чергу."
    else:
        if action not in ("ask","go"):
            return "Застаріла кнопка.",None
        items=item["items"]
        if not items:
            return "Немає постів для створення.",None
        times=[x["dt"] for x in items if x.get("dt")]
        label=f"Створити {len(items)} пост(ів) у черзі? Файли переїдуть із video і music."
        if times:
            label+=f"\nПерший заплановано {min(times):%d.%m %H:%M}; останній {max(times):%d.%m %H:%M}."
    return _prompt(ctx,"pending",value,label)


async def _pending_confirm(ctx,value):
    prefix,action,token=value["prefix"],value["action"],value["token"]
    store={"lf":PENDING_FILES,"cv":PENDING_FILES,"mk":PENDING_MAKE,"lb":PENDING_PLANS}[prefix]
    item=_pending(store,token,ctx.uid)
    if not item or item["ts"]!=value["stamp"]:
        return "Підтвердження застаріло. Повтори дію.",None
    if prefix=="lf":
        return await save_file(ctx.bot,token,with_caption=action=="c")
    if prefix=="cv":
        return await set_cover(ctx.bot,token,action,expected_uid=value.get("target_uid"))
    if prefix=="mk":
        return await make_post(token,action)
    # Never build a plan whose dates have expired while waiting for confirmation.
    from scheduler import scheduled_times
    times=[x["dt"] for x in item["items"] if x.get("dt")]
    occupied=set(scheduled_times())
    if any(t<=datetime.now() or t in occupied for t in times) or len(set(times))!=len(times):
        return "Час минув або зайнятий. Онови пропозиції.",[[("📁 Файли","c:files")]]
    return await plan_action(ctx,"go",token)


def cmd_schedule(ctx):
    from scheduler import get_schedule
    if len(ctx.args) != 3 or not ctx.args[0].isdigit() or len(ctx.args[0]) > 8:
        return "Вкажи номер поста та майбутній час на ПК: <code>/schedule 3 2027-01-05 18:30</code>.", [[("📋 Черга","c:queue")]]
    try:
        when = datetime.strptime(" ".join(ctx.args[1:]),"%Y-%m-%d %H:%M")
    except ValueError:
        return "Не вдалося прочитати дату. Формат: РРРР-ММ-ДД ГГ:ХХ.", None
    if when <= datetime.now():
        return "Час має бути в майбутньому.", None
    from queueutil import QUEUE_LOCK
    with QUEUE_LOCK:
        folder = QUEUE / f"{int(ctx.args[0]):03d}"
        if not folder.is_dir():
            return "Такого поста вже немає в черзі.", None
        uid = post_uid(folder)
        old = get_schedule(folder)
        label = _summary(folder)[:180]
    return _prompt(ctx,"schedule",{"post":uid,"old":old,"when":when},
                   f"📅 Призначити час посту №{e(folder.name)}?\n{e(label)}\n"
                   f"Було: {old.strftime('%d.%m %H:%M') if old else 'без часу'}\n"
                   f"Стане: {when:%d.%m.%Y %H:%M} (час ПК).")


def _schedule_confirm(value):
    from scheduler import get_schedule,set_schedule,scheduled_times
    from queueutil import QUEUE_LOCK
    uid, old, when = value["post"],value["old"],value["when"]
    with QUEUE_LOCK:
        folder = find_by_uid(uid)
        if not folder or get_schedule(folder) != old:
            return "Черга змінилась. Признач час повторно.", [[("📋 Черга","c:queue")]]
        if when <= datetime.now():
            return "Обраний час уже минув. Признач новий.", None
        if when != old and when in scheduled_times():
            return "Цей час уже зайнятий іншим постом. Обери інший.", [[("🗓 Розклад","c:week")]]
        if not set_schedule(folder,when):
            return "Пост уже недоступний.", None
        remember_undo(f"час поста №{folder.name}","times",[(uid,old.isoformat() if old else None)])
        _changed()
    return post_card(uid,f"✅ Час призначено: {when:%d.%m %H:%M}. /undo — скасувати.")


_ACTION_LOCK=threading.RLock()


def _apply_setting_action(ctx,kind,value):
    with _ACTION_LOCK:
        if kind=="pause":
            if _pause_state()!=tuple(value["old"]) or value["action"]=="pauseday" and date.today()!=value["day"]:
                return "Стан паузи змінився. Повтори дію.",None
            return {"pause":cmd_pause,"pauseday":cmd_pauseday,"resume":cmd_resume}[value["action"]](ctx)
        if kind=="undo":
            if UNDO!=value:
                return "Остання дія змінилася. Повтори /undo.",None
            return cmd_undo(ctx)
    return "Невідома дія.",None


async def _confirm_action(ctx, token):
    item = _take_confirmation(ctx.uid,token)
    if not item:
        return "Підтвердження застаріло або вже використане. Повтори дію.", [[("🏠 Меню","c:menu")]]
    kind,value=item["kind"],item["value"]
    if kind=="pair":
        if is_admin(ctx.uid):
            return cmd_menu(ctx)
        ok,msg=try_pair(ctx.uid,value,apply=True)
        return cmd_menu(ctx) if ok else (msg,None)
    if not is_admin(ctx.uid):
        return "🔒 Доступ більше не дозволено.",None
    if kind=="send":
        return await do_send(value["uid"],value["target"])
    if kind=="shift":
        return await do_shift(value["minutes"],expected=value["times"])
    if kind=="schedule":
        return await asyncio.to_thread(_schedule_confirm,value)
    if kind=="delete":
        return await asyncio.to_thread(_delete_confirm,ctx,value)
    if kind in ("pause","undo"):
        return await asyncio.to_thread(_apply_setting_action,ctx,kind,value)
    if kind=="caption":
        return await asyncio.to_thread(_caption_confirm,value)
    if kind=="swap":
        return await asyncio.to_thread(_swap_confirm,value)
    if kind=="preview":
        return await post_action(ctx,"prev",value["uid"],approved=True)
    if kind in ("error","notice"):
        return await asyncio.to_thread(_notice_confirm,kind,value)
    if kind=="pending":
        return await _pending_confirm(ctx,value)
    if kind=="question":
        return await cmd_question(ctx)
    return "Ця дія недоступна.",None


def _delete_confirm(ctx, uid):
    from queueutil import QUEUE_LOCK
    from scheduler import delete_post
    with QUEUE_LOCK:
        folder = find_by_uid(uid)
        if folder is None:
            return "Пост уже відсутній.", [[("📋 Черга","c:queue")]]
        name = folder.name
        ok = delete_post(folder, fallback_forever=False)
    _changed()
    text,rows = cmd_queue(ctx)
    return (f"🗑 Пост №{e(name)} у кошику (7 днів).\n\n" if ok else "Не вдалося перенести в кошик. Файли не видалено.\n\n") + text,rows


COMMANDS = {
    "menu": cmd_menu, "start": cmd_menu, "help": cmd_help, "id": cmd_id,
    "status": cmd_status, "next": cmd_next, "queue": cmd_queue, "today": cmd_today,
    "stats": cmd_stats, "last": cmd_last, "errors": cmd_errors, "disk": cmd_disk,
    "settings": cmd_settings, "log": cmd_log, "uptime": cmd_uptime, "time": cmd_time,
    "pause": lambda ctx: request_pause(ctx,"pause"), "resume": lambda ctx: request_pause(ctx,"resume"), "delay": request_delay, "send": cmd_send,
    "channel": cmd_channel, "subs": cmd_channel, "dice": cmd_dice, "coin": cmd_coin,
    "pick": cmd_pick, "week": cmd_week, "find": cmd_find, "post": cmd_post, "shift": cmd_shift,
    "ads": cmd_ads, "files": cmd_files, "question": lambda ctx: _prompt(ctx,"question",None,"Надіслати питання в цей приватний чат?"), "plan": cmd_plan, "top": cmd_top, "undo": request_undo,
    "pauseday": lambda ctx: request_pause(ctx,"pauseday"), "caption": request_caption,
    "overdue": cmd_overdue, "unscheduled": cmd_unscheduled,
    "calendar": cmd_calendar, "tomorrow": cmd_tomorrow, "cloud": cmd_cloud,
    "recent": cmd_recent, "health": cmd_health, "schedule": cmd_schedule,
}
CONFIRM_COMMANDS = {"pause","pauseday","resume","delay","send","shift","schedule","caption","undo","question"}
READ_COMMANDS = set(VIEW_ONLY_CMDS) | {"settings","log","uptime","time","dice","coin","pick","files","plan"}
# після цих команд додаємо рядок «Оновити / Меню»
NO_FOOTER = {"menu", "start", "pause", "pauseday", "caption", "resume", "send", "delay", "dice", "coin", "pick", "id", "help",
             "find", "post", "shift", "files", "question", "schedule"}
# команди, перед якими варто показати «друкує…» (вони читають диск або питають Telegram)
SLOW = {"stats", "last", "channel", "subs", "disk", "find", "week", "status", "today", "files", "plan", "top", "health", "calendar", "tomorrow", "cloud", "recent", "overdue", "unscheduled", "queue"}


class Ctx:
    def __init__(self, bot, uid, args=None, raw=""):
        self.bot = bot
        self.uid = uid
        self.args = args or []
        self.raw = raw  # увесь текст повідомлення (для /caption: з переносами рядків)


def parse(text):
    """'/Status@MyBot  1 2' -> ('status', ['1','2']); 'черга' -> ('queue', []);
    інше -> (None, [])."""
    text = (text or "").strip()
    if not text:
        return None, []
    if text.startswith("/"):
        head, *args = text.split()
        name = head[1:].split("@", 1)[0].lower()
        return name, args
    word = re.sub(r"[^\w]+", "", text.lower())
    return ALIASES.get(word), []


async def _run(name, ctx):
    if name not in CONFIRM_COMMANDS | READ_COMMANDS:
        return "Ця команда недоступна.",None
    fn = COMMANDS[name]
    if asyncio.iscoroutinefunction(fn):
        text, rows = await fn(ctx)
    else:
        text, rows = await asyncio.to_thread(fn, ctx)
    if rows is None and name not in NO_FOOTER:
        base = "channel" if name == "subs" else name
        rows = [[("🔄 Оновити", f"c:{base}"), ("🏠 Меню", "c:menu")]]
    if rows and is_viewer(ctx.uid):
        rows = [[(label,data) for label,data in row
                 if data.startswith("p:") or (data.startswith("c:") and data[2:].split()
                     and data[2:].split()[0] in VIEW_ONLY_CMDS)] for row in rows]
        rows = [row for row in rows if row]
        if not rows:
            rows = [[("🏠 Меню","c:menu")]]
    return _clip(text), rows


WELCOME_PRIVATE = (
    "🔒 Це приватний бот.\n"
    "Щоб керувати ним, прив'яжи свій акаунт: у панелі відкрий "
    "<b>Налаштування → Чат з ботом</b>, скопіюй код і відправ мені <code>/start КОД</code>.\n"
    "Твій ID: <code>{uid}</code>"
)


def _nl_plan(raw):
    try:
        import nlcmd

        return nlcmd.parse(raw)
    except Exception:
        return None


def _nl_request(ctx, plan):
    """Розпізнана фраза показує конкретний пост і час перед підтвердженням."""
    from scheduler import QUEUE_LOCK, get_schedule
    when = plan["when"]
    with QUEUE_LOCK:
        queue = list_queue()
        if plan["post"] is not None:
            folder = QUEUE / f"{plan['post']:03d}"
            if not folder.is_dir():
                return f"Поста №{plan['post']:03d} у черзі немає. Подивись /queue.", None
        else:
            folder = next((f for f in queue if get_schedule(f) is None),None)
            if folder is None:
                return ("Усі пости в черзі вже мають час. Скажи, який саме: «пост 3 на завтра о 9» "
                        "(номер — у /queue)."), None
        return cmd_schedule(Ctx(ctx.bot,ctx.uid,[folder.name,when.strftime("%Y-%m-%d"),when.strftime("%H:%M")]))


async def respond(bot, uid, text):
    """Обробляє текстове повідомлення. Повертає (текст HTML, кнопки або None)."""
    s = A.load()
    name, args = parse(text)

    if is_viewer(uid, s):  # лише перегляд
        if name == "id":
            return f"Твій Telegram ID: <code>{uid}</code>", None
        if name in VIEW_ONLY_CMDS and name in COMMANDS:
            return await _run(name, Ctx(bot, uid, args, raw=text or ""))
        return "🔒 У тебе доступ лише для перегляду. Доступні команди — /help.", None
    if not is_admin(uid, s):
        if name == "id":
            return f"Твій Telegram ID: <code>{uid}</code>", None
        if name == "start" and args:
            ok, msg = try_pair(uid,args[0],apply=False)
            if ok:
                return _prompt(Ctx(bot,uid),"pair",args[0],"Надати цьому Telegram-акаунту права власника MusicLF?")
            return msg, None
        return WELCOME_PRIVATE.format(uid=uid), None

    if name is None:
        raw = (text or "").strip()
        if raw.startswith("/"):
            return "Такої команди немає. Список: /help", _menu_rows(s)
        plan = _nl_plan(raw)
        if plan is not None:  # «постав пост на завтра на дев'яту»
            return await asyncio.to_thread(_nl_request, Ctx(bot,uid),plan)
        if len(raw) >= 3:  # звичайний текст: шукаємо пісню
            found = await asyncio.to_thread(search, raw[:80])
            if found:
                text_, rows = _found_text(raw[:80], found)
                return _clip(text_), rows
            return f"Не зрозумів 🙂 і пісні «{e(raw[:80])}» не знайшов. Напиши /help або обери в меню.", _menu_rows(s)
        return "Не зрозумів 🙂 Напиши /help або обери в меню.", _menu_rows(s)
    if name == "start" and args:  # уже власник, але вводить код: просто показуємо меню
        name = "menu"
    if name not in COMMANDS:
        return "Такої команди немає. Список: /help", _menu_rows(s)
    return await _run(name, Ctx(bot, uid, args, raw=text or ""))


async def _say(send, text, rows, markup):
    """Надсилає відповідь (HTML, не довшу за ліміт). Якщо Telegram не прийняв розмітку
    («can't parse entities»), повторює звичайним текстом — відповідь не губиться."""
    text = _clip(text or "…")
    try:
        return await send(text, reply_markup=markup(rows), parse_mode="HTML")
    except Exception as err:
        low = str(err).lower()
        if "parse" not in low and "entit" not in low:
            raise
        plain = html.unescape(re.sub(r"<[^>]+>", "", text))
        return await send(plain, reply_markup=markup(rows))


async def respond_callback(bot, uid, data):
    """Обробляє натискання кнопки. Повертає (текст, кнопки) або None, якщо ігнорувати."""
    s = A.load()
    data = data or ""
    if is_viewer(uid, s):  # лише перегляд: тільки сторінки, які нічого не змінюють
        parts = data[2:].split() if data.startswith("c:") else []
        if parts and parts[0] in VIEW_ONLY_CMDS and parts[0] in COMMANDS:
            return await _run(parts[0], Ctx(bot, uid, parts[1:]))
        if data.startswith("p:"):
            text, rows = await asyncio.to_thread(post_card, data[2:], readonly=True)
            return _clip(text), rows
        return "🔒 Доступ лише для перегляду.", None
    admin=is_admin(uid,s)
    if data.startswith("no:"):
        item=_take_confirmation(uid,data[3:])
        if item:
            if admin:
                return "✕ Дію скасовано. Нічого не змінено.",_menu_rows(s)
            return "✕ Дію скасовано.",None
        return "Це підтвердження вже не діє.",None
    if data.startswith("ok:"):
        # Only the same user and unexpired token can execute; pairing is the sole
        # action that can be approved before the account is an administrator.
        return await _confirm_action(Ctx(bot,uid),data[3:])
    if not admin:
        return None
    ctx=Ctx(bot,uid)
    if data.startswith("c:"):
        parts=data[2:].split()
        if parts and parts[0] in COMMANDS:
            return await _run(parts[0],Ctx(bot,uid,parts[1:]))
    elif data.startswith(("er:","cf:")):
        parts=data.split(":",2)
        if len(parts)==3:
            return await asyncio.to_thread(request_notification,ctx,"error" if parts[0]=="er" else "notice",parts[1],parts[2])
    elif data.startswith(("x:send:","x:shift:")):
        return "Це старе підтвердження. Повтори команду з меню.", [[("🏠 Меню","c:menu")]]
    elif data.startswith(("lf:","cv:","lb:","mk:")):
        parts=data.split(":",2)
        if len(parts)!=3:
            return "Ця кнопка застаріла.",None
        prefix,action,token=parts
        # Reject or choose a variant without modifying any files.
        if (prefix,action) in (("lf","n"),("cv","x")):
            if _pending(PENDING_FILES,token,uid):
                PENDING_FILES.pop(token,None)
            return "Добре, файл не зберігаю.",None
        if prefix=="mk" and action=="p":
            if _pending(PENDING_MAKE,token,uid):
                return await make_post(token,action)
            return "Запит застарів.",None
        return await asyncio.to_thread(request_pending,ctx,prefix,action,token)
    elif data.startswith("p:"):
        text,rows=await asyncio.to_thread(post_card,data[2:])
        return _clip(text),rows
    elif data.startswith("pa:"):
        parts=data.split(":",2)
        if len(parts)==3:
            if parts[1] in ("now","del","delok"):
                # Existing handlers already produce a one-time approval prompt.
                text,rows=await post_action(ctx,parts[1],parts[2])
            else:
                text,rows=await asyncio.to_thread(request_post_action,ctx,parts[1],parts[2])
            return _clip(text),rows
    return "Ця кнопка застаріла. Відкрий /menu", None


# =====================================================================
#  Адаптер aiogram і фоновий потік
# =====================================================================
def _config_key():
    s = A.load()
    token = botconfig.token()
    return (token if botconfig.valid_token(token) else "", bool(s["chat_enabled"]))


async def _record_channel(bot):
    if not botconfig.is_configured():
        return
    try:
        record_subs(await bot.get_chat_member_count(botconfig.channel()))
    except Exception as err:
        log.info("Не вдалося оновити кількість підписників: %s", err)


async def _session(token):
    """Одна сесія опитування Telegram. Завершується, коли змінились токен або
    перемикач у налаштуваннях; при помилці кидає виняток."""
    from aiogram import Bot, Dispatcher
    from aiogram.types import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup

    bot = Bot(token)
    dp = Dispatcher()
    key = _config_key()

    def markup(rows):
        if not rows:
            return None
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=label, callback_data=data) for label, data in row]
            for row in rows
        ])

    @dp.chat_member()
    async def on_member(upd):  # хто прийшов / пішов з каналу (бот має бути адміністратором каналу)
        try:
            if not _is_main_channel(upd.chat):
                return
            o, n = upd.old_chat_member, upd.new_chat_member
            move = member_move(o.status, n.status, getattr(o, "is_member", None), getattr(n, "is_member", None))
            if move is not None:
                record_move(move)
        except Exception as err:
            log.info("Підписники: не вдалося врахувати зміну: %s", err)

    @dp.message()
    async def on_message(message):
        try:
            if message.chat.type != "private" or message.from_user is None:
                return
            uid = message.from_user.id
            verdict = flood_check(uid)
            if verdict is not True:
                if verdict == "warn":
                    await message.answer("🐢 Забагато повідомлень підряд. Зачекай кілька секунд.")
                return
            if getattr(message, "voice", None) is not None and is_admin(uid, A.load()):
                await message.answer("🎙 Голосові поки не розумію — напиши те саме текстом, наприклад: "
                                     "«постав пост на завтра на дев'яту» або «пост 3 у п'ятницю о 18:30».")
                return
            media = media_info(message)
            if media is not None:
                text, rows = await respond_media(bot, uid, media)
                await _say(message.answer, text, rows, markup)
                return
            raw = message.text or message.caption or ""
            name, _ = parse(raw)
            if name in SLOW or (name is None and len(raw.strip()) >= 3):
                try:  # «друкує…», поки бот читає диск або питає Telegram
                    await bot.send_chat_action(message.chat.id, "typing")
                except Exception:
                    pass
            text, rows = await respond(bot, uid, raw)
            await _say(message.answer, text, rows, markup)
        except Exception as err:
            log.exception("Помилка обробки повідомлення в чаті: %s", err)
            try:  # хай власник знає, що бот не «завис», а щось пішло не так
                if is_admin(message.from_user.id, A.load()):
                    await message.answer(f"⚠ Не вийшло: {str(err)[:200] or type(err).__name__}. "
                                         "Деталі — в журналі панелі (Налаштування → Система → Журнал).")
            except Exception:
                pass

    @dp.callback_query()
    async def on_callback(cb):
        try:
            try:
                await cb.answer()  # одразу прибираємо «годинник» на кнопці
            except Exception:
                pass
            if cb.message is None or cb.message.chat.type != "private" or cb.from_user is None:
                return
            if cb_duplicate(cb.from_user.id, cb.data) or flood_check(cb.from_user.id) is not True:
                return
            result = await respond_callback(bot, cb.from_user.id, cb.data)
            if result is None or cb.message is None:
                return
            text, rows = result
            try:
                await _say(cb.message.edit_text, text, rows, markup)
            except Exception as err:
                if "not modified" not in str(err).lower():
                    await _say(cb.message.answer, text, rows, markup)
        except Exception as err:
            log.exception("Помилка обробки кнопки в чаті: %s", err)

    task = None
    try:
        me = await bot.get_me()
        STATUS.update(state="running", detail="", username=getattr(me, "username", "") or "")
        try:
            await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in COMMAND_MENU])
        except Exception as err:
            log.info("Не вдалося встановити меню команд: %s", err)
        log.info("Чат з ботом запущено (@%s)", STATUS["username"])
        task = asyncio.create_task(
            dp.start_polling(bot, handle_signals=False, allowed_updates=["message", "callback_query", "chat_member"])
        )
        last_record = 0.0
        while not task.done():
            await asyncio.sleep(2)
            if _config_key() != key:
                break
            if time.time() - last_record > 3600:
                last_record = time.time()
                await _record_channel(bot)
    finally:
        if task is not None and not task.done():
            try:
                await dp.stop_polling()
            except Exception:
                pass
            try:
                await asyncio.wait_for(task, 15)
            except Exception:
                task.cancel()
        try:
            await bot.session.close()
        except Exception:
            pass
    if task is not None and task.done() and not task.cancelled() and task.exception():
        raise task.exception()


def _sleep_until_config_changes(seconds, key):
    for _ in range(seconds):
        time.sleep(1)
        if _config_key() != key:
            return


TRANSIENT = ("bad gateway", "gateway timeout", "service unavailable", "internal server error", "too many requests",
             "timeout", "timed out", "cannot connect", "connection", "network", "server disconnected", "temporarily")


def _transient(msg):
    """Збій на боці Telegram або мережі (минає сам) — не помилка налаштувань."""
    m = (msg or "").lower()
    return any(w in m for w in TRANSIENT)


def _thread_main():
    last_error = None
    down_since = None  # коли почався тимчасовий збій Telegram
    reported = False
    delay = 5
    while True:
        key = _config_key()
        token, enabled = key
        if not enabled:
            STATUS.update(state="off", detail="вимкнено в налаштуваннях")
            time.sleep(3)
            continue
        if not token:
            STATUS.update(state="off", detail="не вказано токен бота")
            time.sleep(3)
            continue
        STATUS.update(state="starting", detail="")
        try:
            asyncio.run(_session(token))
            last_error = None
            if reported:
                log.info("Чат з ботом знову працює: Telegram відповідає")
            down_since, reported, delay = None, False, 5
        except Exception as err:
            msg = str(err) or type(err).__name__
            if _transient(msg):
                # Telegram чи мережа тимчасово не відповідають: тихо пробуємо ще (5 с → 10 → 20 → … до 1 хв);
                # у «Події» пишемо лише раз, якщо збій триває понад 10 хвилин
                down_since = down_since or time.time()
                mins = int((time.time() - down_since) // 60)
                STATUS.update(state="error", detail=f"Telegram тимчасово не відповідає ({msg}) — пробую ще" +
                              (f", уже {mins} хв" if mins else ""))
                if mins >= 10 and not reported:
                    log.warning("Чат з ботом: Telegram не відповідає вже %s хв (%s). Програма пробує далі сама.", mins, msg)
                    reported = True
                else:
                    log.info("Чат з ботом: тимчасовий збій Telegram (%s), повтор за %s с", msg, delay)
                _sleep_until_config_changes(delay, key)
                delay = min(60, delay * 2)
                continue
            STATUS.update(state="error", detail=msg)
            if msg != last_error:  # не засмічуємо журнал однаковими помилками
                log.warning("Чат з ботом не працює: %s", msg)
                last_error = msg
            _sleep_until_config_changes(30, key)


def is_running():
    return any(t.name == THREAD_NAME and t.is_alive() for t in threading.enumerate())


def start_background():
    import moving

    if is_running() or moving.moved_to():  # перенесено в іншу папку — з ботом говорить та копія
        return
    threading.Thread(target=_thread_main, name=THREAD_NAME, daemon=True).start()
