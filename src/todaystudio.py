"""«Сьогодні» без інтерфейсу: наступний пост, що потребує уваги, свята, доба, запас, стан системи, тиждень, відпустка.
Ним користуються обидві програми: стара (today_page.py) і нова (вікно — native/Today.qml)."""
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import appsettings as A
import jobs
import queue_extras
from poster import BASE, list_queue
from queueutil import QUEUE_LOCK, find_by_uid, get_target, post_uid
from scheduler import get_error, get_schedule, set_schedule
import frame

RUN = jobs.Runner("Сьогодні")
DAYS_FULL = ["Понеділок", "Вівторок", "Середа", "Четвер", "П'ятниця", "Субота", "Неділя"]
MONTHS = ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня"]


# ---------------------------------------------------------------------
#  Дані (спільні зі старою програмою)
# ---------------------------------------------------------------------
def tg_items():
    try:
        import tg_schedule

        return tg_schedule.list_scheduled()
    except Exception:
        return []


def next_post(now=None):
    """Найближчий пост: ("queue", папка, час) / ("tg", папка, час) / None. Прострочені в черзі — теж «найближчі»."""
    now = now or datetime.now()
    cands = [("queue", f, dt) for f in list_queue() for dt in [get_schedule(f)] if dt and dt >= now - timedelta(hours=6)]
    cands += [("tg", f, dt) for f, dt, _ in tg_items() if dt and dt >= now]
    return min(cands, key=lambda c: c[2]) if cands else None


def stock_days(settings, now=None):
    """-> (днів запланованих, днів, які ще можна скласти з файлів у папках). Скільки постів на день — за розкладом."""
    import library
    import scheduler

    now = now or datetime.now()
    end = scheduler.coverage_end()
    planned = max(0.0, (end - now).total_seconds() / 86400) if end else 0.0
    per_day = max(1, len(settings.get("default_times") or []) or 1)
    try:
        lib = library.scan()
        dup = library.duplicates(lib)
        vids = [v for v in lib["videos"] if v["rel"] not in dup]
        songs = [s for s in lib["songs"] if s["rel"] not in dup]
        per = A.batch_per(settings)
        if per == "8d":
            n_songs, need = sum(1 for s in songs if not s.get("is8d")), 1
        else:
            n_songs, need = len(songs), per
        possible = library.max_posts(len(vids), n_songs, need) if (vids or n_songs) else 0
    except Exception:
        possible = 0
    return planned, possible / per_day


def when_text(dt, now=None):
    import ui

    return ui.when_text(dt, now)


def skip(uid):
    """«На наступний вільний час»: пост пропускає свій час. -> (вид, текст) або None."""
    import library
    from scheduler import scheduled_times

    folder = find_by_uid(uid)
    dt = get_schedule(folder) if folder else None
    if not dt:
        return None
    taken = set(scheduled_times()) - {dt}
    slots = library.week_slots(A.load(), 1, dt.date(), taken, now=max(dt, datetime.now()))
    if not slots:
        return None
    with QUEUE_LOCK:
        set_schedule(folder, slots[0])
    return "ok", f"Пост {folder.name} перенесено: {when_text(slots[0])}."


def fill_days():
    """Пости без часу — у порожні дні. -> (вид, текст)."""
    from scheduler import scheduled_times

    folders = list_queue()
    sched = {f: get_schedule(f) for f in folders}
    taken = {dt for _, dt, _ in tg_items()} | set(scheduled_times())
    plan = queue_extras.fill_plan(folders, sched, A.load(), datetime.now(), days=14, taken=taken)
    with QUEUE_LOCK:
        for f, dt in plan:
            set_schedule(f, dt)
    return "ok", f"Розставлено в порожні дні: {len(plan)}." if plan else "Порожніх днів немає."


def holidays_todo(S, now):
    """Свята найближчих днів, на які ще немає поста."""
    if not S.get("holidays_on", True):
        return []
    import holidays

    skipped = set(A.load_state().get("holiday_skip") or [])
    folders = list_queue()
    sched = {f: get_schedule(f) for f in folders}
    return [h for h in holidays.upcoming(now.date(), S.get("holiday_days", 10), skipped)
            if not holidays.covered(h, folders, sched.get)]


def holiday_skip(h):
    import holidays

    old = list(A.load_state().get("holiday_skip") or [])
    A.put_state(holiday_skip=(old + [holidays.hid(h)])[-40:])


# ---------------------------------------------------------------------
#  Стан для вікна
# ---------------------------------------------------------------------
_TITLES = {}


def _title(folder):
    """Назва першої пісні; виконавець — лише якщо це не сам канал. Теги читаються раз, поки папка не змінилась."""
    try:
        key = (str(folder), frame.stat(folder).st_mtime_ns)
    except OSError:
        return ""
    if key not in _TITLES:
        if len(_TITLES) > 800:
            _TITLES.clear()
        try:
            names = queue_extras.song_names(folder)
        except Exception:
            names = []
        own = f"{A.load()['tag_artist'].strip()} - "
        _TITLES[key] = names[0].removesuffix(".mp3").removeprefix(own) if names else "Лише відео" if any(Path(folder).glob("video*.mp4")) else ""
    return _TITLES[key]


def _next(now):
    import queuestudio

    got = next_post(now)
    if not got:
        return None
    kind, folder, dt = got
    p = queuestudio._post(folder, kind, dt, now)
    return dict(p, ts=int(dt.timestamp() * 1000), when=when_text(dt, now))


# текст «що зробити» пише queue_extras.todo; тут — значок і сторінка, де це виправляється
_WHERE = {"⚠": ("alert", "queue"), "⏰": ("clock", "queue"), "◌": ("files", "queue"), "🗓": ("calendar", "queue"), "🧪": ("alert", "queue"),
          "🛟": ("send", "settings"), "⇄": ("clock", "queue"), "♫": ("note", "queue"), "🚦": ("calendar", "queue"), "📭": ("batch", "batch"),
          "📁": ("files", "batch"), "⏱": ("clock", ""), "🛠": ("settings", ""), "📣": ("ads", "ads")}


def _attention(S, now):
    import botconfig

    out = []
    if not botconfig.is_configured():
        out.append({"icon": "bot", "text": "Підключи бота й канал, без них пости не виходять.", "tone": "bad", "page": "setup"})
    for icon, text, tone in queue_extras.todo(S, now, with_holidays=False):
        if tone in ("bad", "warn"):
            name, page = _WHERE.get(icon, ("alert", ""))
            out.append({"icon": name, "text": text, "tone": tone, "page": page})
    return sorted(out, key=lambda x: x["tone"] != "bad")


def _holidays(S, now):
    import holidays
    import library

    todo = holidays_todo(S, now)[:2]
    if not todo:
        return []
    songs = [s for s in library.scan()["songs"] if not library.is_8d(s)]
    out = []
    for h in todo:
        left = (h[0] - now.date()).days
        hits = holidays.match_songs(h, songs, 2)
        out.append({"id": holidays.hid(h), "icon": h[3], "name": h[2], "caption": h[4],
                    "when": f"{h[0]:%d.%m} · " + ("сьогодні" if left == 0 else "завтра" if left == 1 else f"через {left} дн."),
                    "pick": "Пісні під свято: " + ", ".join(f"«{s.get('title') or s['name']}»" for _, s in hits) if hits
                    else "Пісень зі святковими словами немає — візьму найстарішу з папки."})
    return out


def _marks(S, now):
    """Доба: що вже вийшло й що ще буде — сьогодні й завтра. m — хвилини від півночі."""
    import ads
    import stats

    all_ = []
    for f in list_queue():
        dt = get_schedule(f)
        if dt:
            all_.append((dt, f"№{f.name}", "bad" if get_error(f) else "test" if get_target(f) == "test" else "queue", _title(f)))
    all_ += [(dt, "Telegram", "tg", _title(f)) for f, dt, _ in tg_items() if dt]
    for a in ads.upcoming():
        dt = ads.parse_dt(a.get("when"))
        if dt:
            all_.append((dt, "Реклама", "ad", ""))
    if S.get("q_enabled"):
        for day in (now.date(), now.date() + timedelta(days=1)):
            for t in S.get("q_times") or []:
                try:
                    h, m = map(int, t.split(":"))
                    all_.append((datetime(day.year, day.month, day.day, h, m), "Питання дня", "ask", ""))
                except ValueError:
                    pass
    for p in stats.published_posts():
        if p["dt"].date() < now.date():
            break
        all_.append((p["dt"], "вийшов", "done", _title(p["folder"])))
    out = []
    for k, name in enumerate(("Сьогодні", "Завтра")):
        day = now.date() + timedelta(days=k)
        out.append({"name": name, "now": now.hour * 60 + now.minute if k == 0 else -1,
                    "marks": [{"m": dt.hour * 60 + dt.minute, "t": f"{dt:%H:%M}", "label": label, "k": kind, "tip": tip}
                              for dt, label, kind, tip in sorted(all_, key=lambda x: x[0]) if dt.date() == day]})
    return out


def _stock(S, now):
    planned, folders = stock_days(S, now)
    total = planned + folders
    until = now + timedelta(days=total)
    w1 = min(1.0, planned / 14)
    return {"total": round(total), "planned": round(planned, 1), "folders": round(folders, 1), "w1": w1, "w2": min(1 - w1, folders / 14),
            "until": f"{queue_extras.WEEK_DAYS[until.weekday()].lower()} {until:%d.%m}", "tone": "bad" if total < 3 else "warn" if total < 7 else "good"}


def _system(S):
    import botconfig
    import media
    import scheduler
    import tg_schedule

    free = shutil.disk_usage(BASE).free / 1024 ** 3
    ok, run = botconfig.is_configured(), scheduler.is_running()
    ff = bool(media.ffmpeg_path())
    if S["paused"]:
        plan = ("warn", "пауза до кінця дня" if S["paused_until"] else "на паузі")
    elif run:
        plan = ("good", "працює")
    elif scheduler.other_instance():
        plan = ("warn", "публікує інша копія")
    else:
        plan = ("bad", "не запущено")
    try:
        tg_ok = bool(tg_schedule.status()[0])
    except Exception:
        tg_ok = False
    return [["Бот і канал", "good" if ok else "bad", "налаштовано" if ok else "немає токена або каналу"], ["Публікація", *plan],
            ["Telegram-акаунт", "good" if tg_ok else "", "підключено" if tg_ok else "не підключено"],
            ["ffmpeg", "good" if ff else "warn", "є" if ff else "немає: без 8D і стиснення"],
            ["Диск", "good" if free >= 5 else "warn" if free >= 1 else "bad", f"вільно {free:.0f} ГБ"]]


def _channel(now):
    import insights
    import stats

    subs = insights.subs_series(A.load_state())[-60:]
    week = [v for d, v in subs if d <= (now.date() - timedelta(days=7)).isoformat()]
    return {"subs": subs[-1][1] if subs else None, "delta": subs[-1][1] - week[-1] if week else None, "pts": [v for _, v in subs[-30:]],
            "posts": sum(1 for p in stats.published_posts() if p["dt"] >= now - timedelta(days=7))}


def _week(now):
    import stats

    folders = list_queue()
    sched = {f: get_schedule(f) for f in folders}
    tg = [(f, dt) for f, dt, _ in tg_items() if dt]
    done = sum(1 for p in stats.published_posts() if p["dt"].date() == now.date())
    days = []
    for k in range(7):
        d = now.date() + timedelta(days=k)
        posts = [{"t": f"{dt:%H:%M}", "n": f.name, "title": _title(f), "id": post_uid(f), "e8": queue_extras.has_8d(f),
                  "k": "bad" if get_error(f) else "late" if dt < now else "test" if get_target(f) == "test" else "queue"}
                 for f, dt in sched.items() if dt and dt.date() == d]
        posts += [{"t": f"{dt:%H:%M}", "n": "", "title": _title(f), "id": "tg:" + f.name, "e8": queue_extras.has_8d(f), "k": "tg"}
                  for f, dt in tg if dt.date() == d and dt >= now]
        days.append({"name": "Сьогодні" if k == 0 else "Завтра" if k == 1 else queue_extras.WEEK_DAYS[d.weekday()], "date": f"{d:%d.%m}",
                     "off": d.weekday() >= 5, "done": done if k == 0 else 0, "posts": sorted(posts, key=lambda x: x["t"])})
    times = {d.date() for d in sched.values() if d} | {d.date() for _, d in tg}
    return {"days": days, "empty": sum(1 for k in range(7) if (now + timedelta(days=k)).date() not in times),
            "no_time": sum(1 for d in sched.values() if not d)}


@frame.whole
def state():
    S, now = A.load(), datetime.now()
    out = {"ok": True, "now": int(now.timestamp() * 1000), "day": f"{DAYS_FULL[now.weekday()]}, {now.day} {MONTHS[now.month - 1]}",
           "paused": bool(S["paused"]), "vac_days": S["vacation_days"], **RUN.state()}
    parts = {"next": lambda: _next(now), "todo": lambda: _attention(S, now), "holidays": lambda: _holidays(S, now), "marks": lambda: _marks(S, now),
             "system": lambda: _system(S), "stock": lambda: _stock(S, now), "channel": lambda: _channel(now), "week": lambda: _week(now)}
    empty = {"next": None, "stock": None, "channel": None, "week": None}
    for k, fn in parts.items():  # один збій (файл саме переміщують) не ховає всю сторінку
        try:
            out[k] = fn()
        except Exception as e:
            jobs.log.warning("Сьогодні: блок «%s» — %s", k, e)
            out[k] = empty.get(k, [])
    out["done"] = out["week"]["days"][0]["done"] if out["week"] else 0
    return out


# ---------------------------------------------------------------------
#  Дії
# ---------------------------------------------------------------------
def _publish(uid):
    folder = find_by_uid(uid)
    if folder is None:
        return "Цей пост уже вийшов або його перемістили."

    def go(step):
        from scheduler import SendError, send_folder

        try:
            send_folder(folder, on_step=step)
            return "ok", f"Пост №{folder.name} опубліковано!"
        except SendError as e:
            import humanize

            return "error", "Не вдалося опублікувати. " + " ".join(humanize.explain(e))

    return RUN.start(f"Публікую пост №{folder.name}", go)


def _holiday(hid, make):
    h = next((x for x in holidays_todo(A.load(), datetime.now()) if f"{x[0]}:{x[1]}" == hid), None)
    if h is None:
        return "Це свято вже має пост."
    if not make:
        holiday_skip(h)
        return f"«{h[2]}» — добре, більше не нагадую."

    def go(step):
        import holidays

        step("Добираю відео й пісню…")
        folder, why = holidays.make_post(h, A.load())
        return "ok", f"Пост на свято «{h[2]}» — у черзі як №{folder.name} ({why}).", {"name": folder.name}

    return RUN.start(f"Роблю пост: {h[2]}", go)


def _days(v):
    return int(v) if v in (7, 14, 21) else 14


def _vacation_plan(days):
    import vacation

    plan, queued, tg_ok = vacation.preview(A.load(), days)
    return {"ok": True, "days": days, "make": len(plan), "from": f"{plan[0]['dt']:%d.%m}" if plan else "", "to": f"{plan[-1]['dt']:%d.%m}" if plan else "",
            "queued": queued, "tg": tg_ok}


def _vacation(days):
    def go(step):
        import vacation

        A.put(vacation_days=days)
        text = vacation.prepare(A.load(), days, push_tg=True, on_step=step)
        return ("warn" if "не вдалося" in text else "ok"), f"Відпустка на {days} днів: {text}."

    return RUN.start(f"Готую пости на {days} днів", go)


def handle(data):
    op, note = data.get("op"), ""
    if op == "progress":
        return {"ok": True, **RUN.state()}
    if op == "next_preview":
        # Poll only the media card while its probe is being prepared.
        with frame.shot():
            now = datetime.now()
            return {"ok": True, "next": _next(now)}
    if op == "vac_plan":
        return _vacation_plan(_days(data.get("days")))
    if op == "seen":
        RUN.msg = None
    if op == "now":
        note = _publish(data.get("id"))
    elif op == "skip":
        got = _undoable(lambda: skip(data.get("id")))
        note = got[1] if got else "Не вийшло перенести: пост уже не в черзі або в розкладі немає годин."
    elif op == "fill":
        note = _undoable(fill_days)[1]
    elif op in ("holiday", "holiday_skip"):
        note = _holiday(str(data.get("id")), op == "holiday")
    elif op == "vacation":
        note = _vacation(_days(data.get("days")))
    out = state()
    if note:
        out["note"] = note
    if _BACK:
        out["undo"] = _BACK.pop()
    return out


_BACK = []


def _undoable(fn):
    """Дія, що міняє час постів: якщо щось змінилось — вікно запропонує «Скасувати»."""
    import undo

    before = undo.snap()
    got = fn()
    _BACK.clear()
    if got and undo.snap()["times"] != before["times"]:
        _BACK.append(undo.offer(got[1], before))
    return got
