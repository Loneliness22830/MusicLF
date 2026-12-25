"""Підсумок тижня картинкою: обкладинки п'яти останніх пісень тижня в одному зображенні + список."""
import html
from datetime import datetime, timedelta
from pathlib import Path

import appsettings as A
from applog import get_logger

log = get_logger()
UA_MONTHS = ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня",
             "жовтня", "листопада", "грудня"]
TARGETS = {"main": "📢 В основний канал", "test": "🧪 У тестовий канал", "chat": "💬 Мені в чат з ботом"}


def _week_key(now):
    y, w, _ = now.isocalendar()
    return f"{y}-W{w:02d}"


def due(settings, now=None):
    now = now or datetime.now()
    if not settings.get("week_sum_on") or now.weekday() != int(settings.get("week_sum_day", 6)):
        return False
    if now.strftime("%H:%M") < settings.get("week_sum_time", "20:00"):
        return False
    return A.load_state().get("week_sum_week") != _week_key(now)


def _posts(now, days_from=7, days_to=0):
    import stats
    from queueutil import get_target

    hi, lo = now - timedelta(days=days_to), now - timedelta(days=days_from)
    return [p for p in stats.published_posts() if lo <= p["dt"] < hi and get_target(p["folder"]) != "test"]


def _song_of(folder):
    """Головна пісня поста (не 8D), або None."""
    songs = sorted(Path(folder).glob("*.mp3"))
    plain = [s for s in songs if "8d" not in s.stem.lower()]
    return (plain or songs or [None])[0]


def collect(now=None, limit=5):
    """Пісні тижня (без тестових і 8D): найбільше переглядів — спершу, решта — від найновіших.
    -> (список (обкладинка, «Виконавець — Назва»), скільки постів)."""
    rows, n_posts = collect_top(now, limit)
    return [(c, label) for c, label, _ in rows], n_posts


def collect_top(now=None, limit=5):
    """-> ([(обкладинка, «Виконавець — Назва», перегляди або None)], скільки постів за тиждень)."""
    import insights
    import stats
    import tagger

    now = now or datetime.now()
    posts = _posts(now)
    viewed = {id(p): v for p, v in insights.with_views(posts)}
    ordered = sorted(posts, key=lambda p: (viewed.get(id(p)) is None, -(viewed.get(id(p)) or 0), -p["dt"].timestamp()))
    items, seen = [], set()
    for p in ordered:
        for song in sorted(Path(p["folder"]).glob("*.mp3")):
            title, artist = stats.song_tags(str(song))
            key = stats.song_key(artist, title) if title else song.name.lower()
            if key in seen or "8d" in song.stem.lower():
                continue
            seen.add(key)
            items.append((tagger.square_cover(song), stats.song_title(str(song)), viewed.get(id(p))))  # обрана рамка, квадратна
            break  # одна пісня з поста
        if len(items) >= limit:
            break
    return items, len(posts)


WD_LONG = ["понеділок", "вівторок", "середу", "четвер", "п'ятницю", "суботу", "неділю"]


def week_stats(now=None):
    """Цифри тижня: {posts, prev_posts, songs, views, prev_views, avg, subs_start, subs_end, subs_delta,
    joined, left, best (пост із найбільшими переглядами: (назва, перегляди, коли)), artist (хто найчастіше, скільки)}."""
    import insights
    import stats

    now = now or datetime.now()
    mine, prev = _posts(now), _posts(now, 14, 7)
    viewed = insights.with_views(mine)
    pviewed = insights.with_views(prev)
    out = {"posts": len(mine), "prev_posts": len(prev),
           "songs": sum(1 for p in mine for s in Path(p["folder"]).glob("*.mp3") if "8d" not in s.stem.lower()),
           "views": sum(v for _, v in viewed) if viewed else None,
           "prev_views": sum(v for _, v in pviewed) if pviewed else None}
    out["avg"] = round(out["views"] / len(viewed)) if viewed else None
    if viewed:
        p, v = max(viewed, key=lambda r: r[1])
        song = _song_of(p["folder"])
        out["best"] = (stats.song_title(str(song)) if song else f"пост №{p['folder'].name}", v, p["dt"])
    else:
        out["best"] = None
    st = A.load_state()
    series = sorted((st.get("subs") or {}).items())
    edge = (now - timedelta(days=7)).date().isoformat()
    today = now.date().isoformat()
    before = [int(v) for d, v in series if d <= edge]
    upto = [int(v) for d, v in series if d <= today]
    start = before[-1] if before else (int(series[0][1]) if series and series[0][0] <= today else None)
    out["subs_start"], out["subs_end"] = start, (upto[-1] if upto else None)
    out["subs_delta"] = (out["subs_end"] - start) if start is not None and out["subs_end"] is not None else None
    moves = [m for d, m in (st.get("subs_moves") or {}).items() if edge < d <= today]
    out["joined"] = sum(m[0] for m in moves) if moves else None
    out["left"] = sum(m[1] for m in moves) if moves else None
    from collections import Counter

    arts = Counter()
    for p in mine:
        song = _song_of(p["folder"])
        if song:
            label = stats.song_title(str(song))
            if " — " in label:
                arts[label.split(" — ", 1)[0].strip()] += 1
    top = arts.most_common(1)
    out["artist"] = top[0] if top and top[0][1] >= 2 else None
    return out


def num(n):
    """1234567 -> «1 234 567»."""
    return f"{int(n):,}".replace(",", "\u202f")


def short(n):
    n = int(n)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".rstrip("0").rstrip(".") + "M"
    if n >= 10_000:
        return f"{n / 1000:.0f}K"
    if n >= 1000:
        return f"{n / 1000:.1f}".rstrip("0").rstrip(".") + "K"
    return str(n)


def _pct(now_v, was):
    if not was:
        return ""
    d = round(100 * (now_v - was) / was)
    return f" ({'+' if d >= 0 else ''}{d}% до минулого тижня)"


def stat_lines(w, detail=True):
    """Рядки з цифрами для підпису."""
    out = [f"📮 Постів: {w['posts']}" + (f" (минулого тижня {w['prev_posts']})" if w["prev_posts"] else "")
           + (f" · пісень: {w['songs']}" if w["songs"] and w["songs"] != w["posts"] else "")]
    if not detail:
        return out
    if w["views"] is not None:
        out.append(f"👁 Переглядів: {num(w['views'])}" + _pct(w["views"], w["prev_views"])
                   + (f" · у середньому {num(w['avg'])} на пост" if w["avg"] is not None else ""))
    if w["subs_end"] is not None:
        line = f"👥 Підписників: {num(w['subs_end'])}"
        if w["subs_delta"] is not None:
            d = w["subs_delta"]
            line += f" ({'+' if d >= 0 else '−'}{num(abs(d))} за тиждень)"
        if w["joined"] is not None:
            line += f" · прийшло {num(w['joined'])}, пішло {num(w['left'])}"
        out.append(line)
    if w["best"]:
        title, v, dt = w["best"]
        out.append(f"🏆 Найкращий пост: {html.escape(title)} — {num(v)} переглядів (вийшов у {WD_LONG[dt.weekday()]} о {dt:%H:%M})")
    if w["artist"]:
        out.append(f"🎤 Найчастіше звучав: {html.escape(w['artist'][0])} ({w['artist'][1]} пости)")
    return out


def refresh_numbers():
    """Перед підсумком: свіжі перегляди постів тижня й кількість підписників."""
    try:
        import insights

        insights.refresh(days=8)
    except Exception as e:
        log.info("Підсумок тижня: перегляди не оновлено: %s", e)
    try:
        import botconfig

        if not botconfig.is_configured():
            return

        async def go():
            import chatbot
            import sender

            bot = sender._make_bot()
            try:
                chatbot.record_subs(await bot.get_chat_member_count(botconfig.channel()))
            finally:
                await bot.session.close()

        import tgrun

        tgrun.run(go)
    except Exception as e:
        log.info("Підсумок тижня: кількість підписників не оновлено: %s", e)


def build(settings, now=None):
    """-> (PNG, підпис HTML) або (None, причина)."""
    import imagecards

    now = now or datetime.now()
    items, n_posts = collect_top(now)
    if not items:
        return None, "за тиждень не вийшло жодної пісні"
    detail = settings.get("week_sum_detail", True)
    w = week_stats(now)
    start = (now - timedelta(days=6)).date()
    span = (f"{start.day}–{now.day} {UA_MONTHS[now.month - 1]}" if start.month == now.month
            else f"{start.day} {UA_MONTHS[start.month - 1]} – {now.day} {UA_MONTHS[now.month - 1]}")
    has_views = detail and any(v is not None for _, _, v in items)
    chips = [("постів", str(n_posts))]
    if detail and w["views"] is not None:
        chips.append(("переглядів", short(w["views"])))
    if detail and w["subs_delta"] is not None:
        chips.append(("підписників", ("+" if w["subs_delta"] >= 0 else "−") + short(abs(w["subs_delta"]))))
    if detail and w["subs_end"] is not None:
        chips.append(("усього в каналі", short(w["subs_end"])))
    png = imagecards.week_collage([(c, label) for c, label, _ in items],
                                  "Топ-5 тижня" if has_views else "Підсумок тижня", span,
                                  settings.get("accent", "#7c5cff"), settings.get("sig_text") or "Music L.F.",
                                  views=[short(v) if (has_views and v is not None) else "" for _, _, v in items],
                                  chips=chips)
    lines = [f"📊 <b>Підсумок тижня</b> · {html.escape(span)}", ""]
    lines.append("🔥 <b>Топ-5 за переглядами:</b>" if has_views else "🎵 <b>Пісні тижня:</b>")
    lines += [f"{k}. {html.escape(label)}" + (f" · 👁 {num(v)}" if has_views and v is not None else "")
              for k, (_, label, v) in enumerate(items, 1)]
    lines += [""] + stat_lines(w, detail)
    try:
        import botconfig

        sig = botconfig.signature()
        if sig:
            lines += ["", sig]
    except Exception:
        pass
    return png, "\n".join(lines)


def send(settings, target=None, now=None):
    """Надсилає підсумок. -> (True, куди) або (False, причина)."""
    import botconfig
    import sender

    refresh_numbers()
    png, caption = build(settings, now)
    if png is None:
        return False, caption
    target = target or settings.get("week_sum_target", "main")
    if target == "chat":
        chat = str(settings.get("notify_chat_id", "")).strip()
        if not chat:
            return False, "не вказано Chat ID для сповіщень"
        chat = int(chat) if chat.lstrip("-").isdigit() else chat
    else:
        try:
            chat = botconfig.target_channel(target)
        except ValueError as e:
            return False, str(e)

    async def go():
        from aiogram.types import BufferedInputFile

        bot = sender._make_bot()
        try:
            await sender._retry(lambda: bot.send_photo(chat, BufferedInputFile(png, filename="week.png"),
                                                       caption=caption[:1024], parse_mode="HTML"), "підсумок тижня")
        finally:
            await bot.session.close()

    import tgrun

    tgrun.run(go)
    return True, TARGETS.get(target, target)


def check(settings, now=None):
    """Викликає фоновий потік: у вибраний день і час — один раз на тиждень."""
    now = now or datetime.now()
    if not due(settings, now):
        return None
    A.put_state(week_sum_week=_week_key(now))  # спершу позначка: не надсилати двічі
    try:
        ok, where = send(settings, now=now)
        log.info("Підсумок тижня: %s", where if ok else f"не надіслано — {where}")
        return ok
    except Exception as e:
        log.warning("Підсумок тижня не надіслано: %s", e)
        return False
