"""Сторінка «Сьогодні»: увесь стан каналу за 5 секунд — що вийде, що потребує уваги, на скільки
вистачить контенту, чи все працює — і найчастіші дії одним кліком."""
from datetime import datetime, timedelta

import streamlit as st

import appsettings as A
import queue_extras
import todaystudio
import ui
from poster import list_queue
from queueutil import get_target, post_uid
from scheduler import get_error, get_schedule

SS = st.session_state


# ---------------------------------------------------------------------
#  Дані — у todaystudio.py (спільні з новою програмою)
# ---------------------------------------------------------------------
_tg_items = todaystudio.tg_items
next_post = todaystudio.next_post
stock_days = todaystudio.stock_days


def _human(delta):
    mins = int(delta.total_seconds() // 60)
    if mins < 1:
        return "менше хвилини"
    if mins < 60:
        return f"{mins} хв"
    h, m = divmod(mins, 60)
    if h < 24:
        return f"{h} год {m} хв" if m else f"{h} год"
    return f"{h // 24} дн {h % 24} год"


def when_text(dt, now=None):
    """Однаково по всій панелі (див. ui.when_text)."""
    return ui.when_text(dt, now)


# ---------------------------------------------------------------------
#  Дії (колбеки)
# ---------------------------------------------------------------------
def _go(page, state=None):
    for k, v in (state or {}).items():
        SS[k] = v
    SS["_page"] = SS["nav"] = page


def _skip(uid):
    """«Пропустити»: пост переходить на наступний вільний час після свого."""
    got = todaystudio.skip(uid)
    if got:
        SS["today_msg"] = got


def _fill_days():
    SS["today_msg"] = todaystudio.fill_days()


def _pause_today():
    import scheduler

    scheduler.pause_today()


def _unpause():
    A.put(paused=False, paused_until="")


# ---------------------------------------------------------------------
#  Блоки
# ---------------------------------------------------------------------
def _quick(S):
    """20. Найчастіші дії одним кліком."""
    c = st.columns(4)
    c[0].button("✦ Новий пост", key="td_new", on_click=_go, args=("new",), use_container_width=True)
    c[1].button("⚡ Усе на тиждень", key="td_week", on_click=_go, args=("batch", {"batch_src": "lib"}),
                use_container_width=True, help="Відкриє «Пакетно»: пости на 7 днів з файлів у папках.")
    c[2].button("♫ Плеєр", key="td_player", on_click=_go, args=("player",), use_container_width=True)
    if S["paused"]:
        c[3].button("▶ Зняти паузу", key="td_unpause", on_click=_unpause, use_container_width=True)
    else:
        c[3].button("🌙 Пауза на сьогодні", key="td_pause", on_click=_pause_today, use_container_width=True,
                    help="Сьогодні більше нічого не вийде, завтра все ввімкнеться саме.")


def _next_card(S, send_folder, SendError, now):
    """14. Наступний пост: обкладинка, коли, і що з ним можна зробити."""
    nxt = next_post(now)
    with st.container(border=True):
        if not nxt:
            st.markdown(ui.empty("◌", "Запланованих постів немає", "Склади пости з файлів у папках — «⚡ Усе на тиждень»."),
                        unsafe_allow_html=True)
            return
        kind, folder, dt = nxt
        names = queue_extras.song_names(folder) if kind == "queue" else []
        title = " · ".join(names[:2]) or f"Пост {folder.name}"
        cover = queue_extras.cover_uri(folder, 160) if kind == "queue" else ""
        late = dt < now
        left = f"прострочено на {_human(now - dt)}" if late else f"через {_human(dt - now)}"
        where = "відкладений у Telegram" if kind == "tg" else (
            "🧪 у тестовий канал" if get_target(folder) == "test" else "в основний канал")
        chips = [(when_text(dt, now), "bad" if late else "accent"), (left, "bad" if late else ""), (where, "")]
        if kind == "queue" and queue_extras.has_8d(folder):
            chips.append(("🌀 8D", ""))
        if kind == "queue" and get_error(folder):
            chips.append(("помилка", "bad"))
        img = f'<img class="nx-cover" src="{cover}" alt="">' if cover else '<div class="nx-cover nx-none">♪</div>'
        st.markdown(f'<div class="nx">{img}<div class="nx-body"><div class="sec-label">Наступний пост</div>'
                    f'<div class="nx-title">{ui.esc(title)}</div>{ui.chips(chips)}</div></div>', unsafe_allow_html=True)
        if kind != "queue":
            st.button("☁ Відкрити Telegram", key="td_tg", on_click=_go, args=("queue",))
            return
        uid = post_uid(folder)
        if SS.get("td_ask") == uid:
            st.warning(f"Опублікувати пост {folder.name} просто зараз? Це не можна скасувати.")
            y, n = st.columns(2)
            if y.button("Так, опублікувати", key="td_yes", type="primary", use_container_width=True):
                SS.pop("td_ask", None)
                try:
                    send_folder(folder)
                    SS["today_msg"] = ("ok", f"Пост {folder.name} опубліковано!")
                except SendError as e:
                    import humanize

                    SS["today_msg"] = ("error", "Не вдалося опублікувати. " + " ".join(humanize.explain(e)))
                st.rerun()
            n.button("Скасувати", key="td_no", on_click=lambda: SS.pop("td_ask", None), use_container_width=True)
            return
        b = st.columns(3)
        b[0].button("Опублікувати зараз", key="td_now", on_click=lambda: SS.__setitem__("td_ask", uid),
                    use_container_width=True)
        b[1].button("На наступний вільний час", key="td_skip", on_click=_skip, args=(uid,), use_container_width=True,
                    help="Пост пропускає свій час і стає на найближчий вільний після нього.")
        b[2].button("Відкрити в черзі", key="td_open", on_click=_go, args=("queue", {"q_search": folder.name, "q_filter": "all"}),
                    use_container_width=True)


def _timeline(S, now):
    """13. Доба: пости, реклама, питання дня."""
    import ads

    folders = list_queue()
    sched = {f: get_schedule(f) for f in folders}
    extra = [(dt, "Telegram") for _, dt, _ in _tg_items()]
    for a in ads.upcoming():
        dt = ads.parse_dt(a.get("when"))
        if dt:
            extra.append((dt, "Реклама", "ad"))
    if S.get("q_enabled"):
        for day in (now.date(), now.date() + timedelta(days=1)):
            for t in S.get("q_times") or []:
                try:
                    h, m = map(int, t.split(":"))
                    extra.append((datetime.combine(day, datetime.min.time()).replace(hour=h, minute=m), "Питання", "q"))
                except ValueError:
                    pass
    st.markdown(queue_extras.timeline_html(folders, sched, now.date(), now, extra)
                + queue_extras.timeline_html(folders, sched, now.date() + timedelta(days=1), now, extra),
                unsafe_allow_html=True)


def _attention(S, now):
    """16. Що потребує уваги — з переходом туди, де це виправляється."""
    items = queue_extras.todo(S, now)
    important = [t for t in items if t[2] in ("bad", "warn")]
    st.markdown('<div class="sec-label">Потребує уваги</div>', unsafe_allow_html=True)
    if not important:
        st.markdown('<div class="todo"><div class="good"><b>✓</b><span>Усе гаразд — нічого робити не треба.</span></div></div>',
                    unsafe_allow_html=True)
        return
    st.markdown('<div class="todo">' + "".join(
        f'<div class="{tone}"><b>{ui.esc(icon)}</b><span>{ui.esc(text)}</span></div>'
        for icon, text, tone in important[:4]) + "</div>", unsafe_allow_html=True)
    st.button(f"Відкрити чергу ({len(items)})", key="td_todo", on_click=_go, args=("queue",))


def _holiday_make(h):
    import holidays

    try:
        folder, why = holidays.make_post(h, A.load())
        SS["today_msg"] = ("ok", f"Пост на свято «{h[2]}» — у черзі як {folder.name} ({why}).")
    except Exception as e:
        SS["today_msg"] = ("error", f"Пост на свято не створено: {e}")


def _holidays(S, now):
    """50/93. Скоро свято: готовий пост одним кліком."""
    import holidays
    import library

    todo = todaystudio.holidays_todo(S, now)
    if not todo:
        return
    st.markdown('<div class="sec-label">Скоро свято</div>', unsafe_allow_html=True)
    songs = [s for s in library.scan()["songs"] if not library.is_8d(s)]
    for h in todo[:2]:
        left = (h[0] - now.date()).days
        hits = holidays.match_songs(h, songs, 2)
        pick = (" Пісні під свято: " + ", ".join(f"«{s.get('title') or s['name']}»" for _, s in hits) + "."
                if hits else " Пісень зі святковими словами в назві не знайшлось — візьму найстарішу.")
        with st.container(border=True):
            st.markdown(f'<div class="hol"><b>{ui.esc(h[3])} {ui.esc(h[2])}</b>'
                        f'<span>{h[0]:%d.%m} · {"сьогодні" if left == 0 else ("завтра" if left == 1 else f"через {left} дн.")}</span>'
                        f'<div class="hol-t">{ui.esc(h[4])}</div><small>{ui.esc(pick)}</small></div>', unsafe_allow_html=True)
            a, b = st.columns([2, 1])
            a.button("🎉 Зробити пост на свято", key=f"hol_go_{h[1]}", type="primary", use_container_width=True,
                     on_click=_holiday_make, args=(h,),
                     help="Відео з папки + пісня, що пасує, святковий підпис, перша година розкладу того дня.")
            b.button("Не треба", key=f"hol_no_{h[1]}", on_click=todaystudio.holiday_skip, args=(h,), use_container_width=True)


def _stock(S, now):
    """15. На скільки днів вистачить контенту."""
    planned, folders = stock_days(S, now)
    total = planned + folders
    tone = "bad" if total < 3 else ("warn" if total < 7 else "good")
    scale = 14.0
    w1 = min(100.0, planned / scale * 100)
    w2 = min(100.0 - w1, folders / scale * 100)
    until = now + timedelta(days=total)
    st.markdown(
        f'<div class="sec-label">Запас контенту</div><div class="stk {tone}"><div class="stk-v">'
        f'{total:.0f} <small>дн. · до {ui.esc(queue_extras.WEEK_DAYS[until.weekday()].lower())} {until:%d.%m}</small></div><div class="stk-bar"><i style="width:{w1:.1f}%"></i>'
        f'<em style="width:{w2:.1f}%"></em></div><div class="stk-l"><span><i></i>заплановано: {planned:.1f} дн.</span>'
        f'<span><em></em>можна скласти з папок: {folders:.1f} дн.</span></div></div>',
        unsafe_allow_html=True,
    )


def _system(S):
    """19. Чотири крапки: усе працює чи ні. Деталі — у підказці й у «Перевірці системи»."""
    import shutil

    import botconfig
    import media
    import scheduler
    from poster import BASE

    free = shutil.disk_usage(BASE).free / 1024 ** 3
    running = scheduler.is_running()
    rows = [
        ("Бот і канал", "good" if botconfig.is_configured() else "bad",
         "налаштовано" if botconfig.is_configured() else "не вказано токен або канал"),
        ("Публікація", "warn" if S["paused"] else ("good" if running else "bad"),
         "на паузі" if S["paused"] else ("працює" if running else "планувальник не запущений")),
        ("ffmpeg", "good" if media.ffmpeg_path() else "warn", "є" if media.ffmpeg_path() else "немає: без 8D і стиснення"),
        ("Диск", "good" if free >= 5 else ("warn" if free >= 1 else "bad"), f"вільно {free:.0f} ГБ"),
    ]
    mark = {"good": "✓", "warn": "!", "bad": "✕"}  # не лише колір: значок теж каже, що не так
    st.markdown('<div class="sec-label">Система</div><div class="sysd">' + "".join(
        f'<span class="{tone}" title="{ui.esc(name)}: {ui.esc(text)}"><i>{mark[tone]}</i>{ui.esc(name)}'
        f'<small>{ui.esc(text)}</small></span>' for name, tone, text in rows) + "</div>", unsafe_allow_html=True)


def _channel(now):
    """18. Підсумок каналу: підписники й публікації."""
    import stats

    subs = A.load_state().get("subs") or {}
    rows = []
    if subs:
        last_day = max(subs)
        count = int(subs[last_day])
        week_ago = [k for k in subs if k <= (now.date() - timedelta(days=7)).isoformat()]
        delta = count - int(subs[max(week_ago)]) if week_ago else None
        rows.append(ui.mini("Підписників", f"{count:,}".replace(",", " ")))
        if delta is not None:
            rows.append(ui.mini("За тиждень", f"{delta:+d}", "good" if delta > 0 else ("bad" if delta < 0 else "")))
    try:
        posts = stats.published_posts()
        rows.append(ui.mini("Вийшло за 7 днів", sum(1 for p in posts if p["dt"] >= now - timedelta(days=7))))
    except Exception:
        pass
    if rows:
        st.markdown('<div class="sec-label">Канал</div>' + ui.minis(rows), unsafe_allow_html=True)


def _week(now):
    """17. Тиждень: порожні дні видно одразу, заповнити — одна кнопка."""
    folders = list_queue()
    sched = {f: get_schedule(f) for f in folders}
    tg = queue_extras.week_tg()
    st.markdown('<div class="sec-label">Тиждень</div>' + queue_extras.week_html(folders, sched, now, tg=tg)
                + '<div class="wk-legend" style="margin-top:6px"><span><i style="background:var(--accent)"></i>у черзі програми</span>'
                '<span><i style="background:#38bdf8"></i>☁ уже в Telegram</span></div>',
                unsafe_allow_html=True)
    times = [d for d in sched.values() if d] + [d for _, d in tg if d]
    empty = sum(1 for k in range(7) if not any(d.date() == (now + timedelta(days=k)).date() for d in times))
    no_time = sum(1 for d in sched.values() if not d)
    if empty and no_time:
        st.button(f"Заповнити порожні дні постами без часу ({no_time})", key="td_fill", on_click=_fill_days)
    elif empty:
        st.caption(f"Порожніх днів: {empty}. Скласти пости з папок — «⚡ Усе на тиждень» вище.")


def _vacation(S):
    """99. «Відпустка» одним кліком: пости з папок на N днів і все — у Telegram."""
    import jobs
    import vacation

    with st.expander("🏖 Відпустка: усе наперед одним кліком"):
        days = st.radio("На скільки днів", [7, 14, 21], horizontal=True, key="vac_days",
                        index=[7, 14, 21].index(S["vacation_days"]) if S["vacation_days"] in (7, 14, 21) else 1,
                        format_func=lambda d: f"{d} днів")
        plan, queued, tg_ok = vacation.preview(S, days)
        lines = [f"• з файлів у папках буде створено **{len(plan)}** пост(ів)" + (
            f" ({plan[0]['dt']:%d.%m} – {plan[-1]['dt']:%d.%m})" if plan else ""),
            f"• уже заплановано на ці дні: {queued}"]
        lines.append("• усе заплановане піде в Telegram — вийде навіть із вимкненим комп'ютером" if tg_ok
                     else "• Telegram-акаунт не налаштовано: пости вийдуть, лише коли комп'ютер увімкнено")
        st.markdown("\n".join(lines))
        if st.button("Підготувати все", key="vac_go", type="primary", disabled=not (plan or (queued and tg_ok))):
            A.put(vacation_days=days)
            jobs.start("vacation", f"Відпустка на {days} днів", lambda: vacation.prepare(A.load(), days, push_tg=tg_ok))
            SS["today_msg"] = ("ok", "Готую все наперед у фоні — прогрес видно в боковій панелі («У фоні»).")
            st.rerun()


def render(S, send_folder, SendError):
    if "today_msg" in SS:
        kind, text = SS.pop("today_msg")
        ui.notify(st, kind, text)
    now = datetime.now()
    _quick(S)
    left, right = st.columns([1.65, 1], gap="large")
    with left:  # головне зверху: що вийде далі й що зламано; потім — що буде сьогодні
        _next_card(S, send_folder, SendError, now)
        _attention(S, now)
        _holidays(S, now)
        _timeline(S, now)
    with right:  # стан: чи все працює, на скільки вистачить, як росте канал
        _system(S)
        _stock(S, now)
        _channel(now)
    _week(now)
    _vacation(S)
