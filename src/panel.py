"""Панель керування каналом Music L.F. (запускається через Streamlit)."""
import time as _time
from pathlib import Path as _Path

_T0 = _time.perf_counter()  # скільки малюється сторінка (для автоматичного легкого режиму)

import streamlit as st

try:  # 70: на телефоні меню сховане (відкривається кнопкою ☰), щоб не закривало сторінку
    _PHONE = any(w in (st.context.headers.get("User-Agent") or "") for w in ("Mobi", "Android", "iPhone"))
except Exception:
    _PHONE = False
st.set_page_config(page_title="Music L.F.", page_icon="🎵", layout="wide",
                   initial_sidebar_state="collapsed" if _PHONE else "expanded")

try:  # усі файли з одного архіву? якщо ні — скаже, які замінити (до решти імпортів, щоб не впасти на них)
    import files_check
except Exception:
    files_check = None
if files_check:
    files_check.gate(st)

import palette  # noqa: E402
import splash  # noqa: E402
import studio_style  # noqa: E402

# =====================================================================
#  ЕКРАН ЗАВАНТАЖЕННЯ: малюється раніше за важкі імпорти (aiogram, telethon...),
#  щоб при першому відкритті одразу було видно, що панель запускається.
# =====================================================================
_BOOT = "booted" not in st.session_state
_CSS_SLOT = st.empty()  # тут живе CSS теми (і заставка, поки панель стартує)
_FX_SLOT = st.empty()  # перехід між сторінками (див. splash.page_css)
if _BOOT:
    _CSS_SLOT.markdown(
        splash.inline_css(palette.read_look(_Path(__file__).parent), "Відкриваю панель…"),
        unsafe_allow_html=True,
    )

# Перехід між сторінками: поки нова сторінка будується, її не видно, а потім
# вона з'являється вся разом. Так старі й нові елементи не змішуються, і сторінка
# не «збирається на очах» шматками.
_VIEW = (st.session_state.get("nav"), bool(st.session_state.get("kiosk")), st.session_state.get("set_section"))
_TRANSITION = not _BOOT and "_view" in st.session_state and st.session_state["_view"] != _VIEW
_FX_SLOT.markdown(
    (splash.page_css("hide") if _TRANSITION else "") + '<div class="css-only"></div>', unsafe_allow_html=True
)

import asyncio  # noqa: E402
import random  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import zlib  # noqa: E402

import jobs  # noqa: E402

import streamlit.components.v1 as components  # noqa: E402

from datetime import date, datetime, timedelta
from html import escape as esc
from datetime import time as dtime

import appsettings as A  # noqa: E402
import autostart  # noqa: E402
import ads
import ads_page
import library
import library_page
import progress
import queue_extras
import target_ui
import applog
import botconfig
import media
import settings_page
import setup_page
import stats
import tagger
import theme
import ui
from appsettings import PAGES
from fsutil import atomic_write_text
from poster import BASE, QUEUE, list_queue
from queueutil import QUEUE_LOCK, find_by_uid, get_target, next_free_name, post_uid, renumber_queue, set_target
from sender import preview_folder
from scheduler import (
    SendError,
    clear_schedule,
    delete_post,
    get_error,
    get_schedule,
    is_running,
    scheduled_times,
    send_folder,
    set_schedule,
    start_background,
    swap_posts,
)
from theme import FONTS, KIOSK_CSS

try:
    import tg_schedule
except Exception:  # Telethon не встановлено або файл відсутній
    tg_schedule = None


def tg_status():
    if tg_schedule is None:
        return False, "Модуль tg_schedule недоступний (перевір, що файли tg_schedule.py та tg_config.py лежать поруч із panel.py)."
    return tg_schedule.status()

# =====================================================================
#  ВИГЛЯД (налаштування читаються з settings.json, див. appsettings.py)
# =====================================================================
S = A.load()
_auto = palette.auto_mode(S, datetime.now())
if _auto:  # «тема сама»: увечері й уночі темна, вдень світла
    S = A.put(**_auto)
if S["accent_from_cover"]:  # колір теми — з обкладинки наступного поста (лише на показ, не зберігається)
    try:
        import imagecards
        import tagger as _tg

        import today_page as _tp

        _np = _tp.next_post()  # і черга, і відкладені в Telegram
        _nxt = (_np[2], _np[1]) if _np else None
        _songs = sorted(_nxt[1].glob("*.mp3")) if _nxt else []
        _col = imagecards.dominant_color(_tg._thumb_source(_songs[0], S)) if _songs else ""
        if _col:
            S = dict(S, accent=_col, preset="")
    except Exception:
        pass
if not A.load_state().get("tg_style_mig"):  # новий стиль за замовчуванням — як у Telegram (раз)
    A.put_state(tg_style_mig=True)
    if S.get("ui_style") != "telegram":
        S = dict(S, ui_style=A.put(ui_style="telegram")["ui_style"])
if not A.load_state().get("space_style_mig"):  # новий стиль «Космос» за замовчуванням (раз; повернути — у Налаштуваннях)
    A.put_state(space_style_mig=True)
    if S.get("ui_style") != "space" or S.get("mode") != "dark":
        S = dict(S, **A.put(ui_style="space", mode="dark", mode_follow=False))
        theme.sync_streamlit_theme(A.load())
if S.get("mode_follow"):  # 65: тема — як у Windows
    _wm = theme.windows_mode()
    if _wm and _wm != S["mode"]:
        S = dict(S, mode=A.put(mode=_wm)["mode"])
        theme.sync_streamlit_theme(A.load())
if S["font"] not in FONTS:
    S["font"] = A.DEFAULTS["font"]
ui.BTN_EMOJI["mode"] = S["btn_emoji"]  # значки лише в головних кнопках — так їх легше знайти
ui.install_buttons(st)
if hasattr(ui, "mark_boxes"):
    ui.mark_boxes(st)
if not A.load_state().get("today_intro"):  # один раз: нова стартова сторінка «Сьогодні» замість старої стандартної
    A.put_state(today_intro=True)
    if S["start_page"] == "new":
        S = A.put(start_page="today")


def _paint(status=None, done=False):
    """CSS теми; під час запуску ще й заставка з поточним кроком."""
    css = theme.build_css(S) + '<div class="css-only"></div>'
    if _BOOT and (status or done):
        css += splash.inline_css(S, status or "", done=done)
    _CSS_SLOT.markdown(css, unsafe_allow_html=True)


def _boot_step(status):
    if _BOOT:
        _paint(status)


def _boot_done():
    """Панель домальована: заставка плавно зникає й більше не показується в цій вкладці."""
    if _BOOT and not st.session_state.get("booted"):
        st.session_state["booted"] = True
        _paint(done=True)
        components.html(splash.READY_JS, height=0)  # заставка зникне, коли сторінка справді домальована


def _view_done():
    """Сторінку домальовано: показуємо її одним плавним рухом і гортаємо вгору."""
    st.session_state["_view"] = (
        st.session_state.get("nav"), bool(st.session_state.get("kiosk")), st.session_state.get("set_section")
    )
    if _TRANSITION:
        components.html(splash.SCROLL_TOP_JS.replace("__NONCE__", str(datetime.now().timestamp())), height=0)
        motion = S["ui_motion"] and not S["lite_mode"]
        _FX_SLOT.markdown(splash.page_css("show", motion) + '<div class="css-only"></div>', unsafe_allow_html=True)


_paint("Готую вигляд…" if _BOOT else None)
theme.sync_streamlit_theme(S)  # config.toml: світла/темна основа для календаря, таблиць і галочок

try:  # невидимий «прогрів» із заставки програми (splash.PAGE)
    _WARM = getattr(st, "query_params", {}).get("warm") == "1"
except Exception:
    _WARM = False

# Перший вхід: поки не вказано токен і канал, питаємо їх. Коли все є, більше не питаємо.
if not _WARM and (not botconfig.is_configured() or A.load_state().get("setup_stage")) and not st.session_state.get("setup_skipped"):
    _boot_done()
    _view_done()
    setup_page.render_wizard(S)
    st.stop()


# =====================================================================
#  ДОПОМІЖНІ ФУНКЦІЇ
# =====================================================================
def next_id():
    # нумерація тільки по черзі: після публікації вона скидається
    return next_free_name().name


def swap(a, b):
    # часові слоти лишаються на місці, а пости міняються місцями (спільно з ботом)
    swap_posts(a, b)


def natural_key(name):
    # щоб 2.mp3 ішов перед 10.mp3
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def _toast(text, icon="✓"):
    """Коротке спливаюче підтвердження (якщо версія Streamlit уміє)."""
    fn = getattr(st, "toast", None)
    if fn:
        try:
            fn(text, icon=icon)
        except Exception:
            pass


def _save_target_cb(uid):
    """Перемикач «куди публікувати» в черзі: зберігає одразу."""
    folder = find_by_uid(uid)
    if folder is not None:
        target = st.session_state.get(f"tgt_{uid}", "main")
        set_target(folder, target)
        _toast(f"Пост {folder.name} піде {'в тестовий канал' if target == 'test' else 'в основний канал'}", "🧪" if target == "test" else "📢")


def save_time_cb(uid, kd, kt):
    """Зберігає час поста одразу, щойно змінили дату або час."""
    folder = find_by_uid(uid)
    try:
        if folder is not None:
            old = _undo_times([folder])
            new = datetime.combine(st.session_state[kd], st.session_state[kt])
            set_schedule(folder, new)
            _undo_set(f"Пост {folder.name}: {fmt_dt(new)}.", "time", old)
    except Exception:
        pass


def on_pause_change():
    A.put(paused=bool(st.session_state["w_paused"]), paused_until="")


def on_pause_today():
    import scheduler as _sch

    _sch.pause_today()


_boot_step("Перевіряю чергу…")
renumber_queue()  # вирівнює номери черги (001, 002, ...) при кожному відкритті


@st.cache_resource
def _start_scheduler():
    mine = start_background()
    try:
        import chatbot

        if mine:  # інакше і пости, і бот — на іншій копії програми
            chatbot.start_background()  # чат з ботом у Telegram (див. «Налаштування -> Чат з ботом»)
    except Exception as e:
        print(f"Чат з ботом не запущено: {e}")
    if tg_schedule:
        tg_schedule.archive_past()
    return True


_boot_step("Запускаю планувальник і чат з ботом…")
_start_scheduler()


@st.cache_resource
def _panel_started():
    return datetime.now()


PANEL_START = _panel_started()

_boot_step("Підключаю Telegram…")
ok_tg, tg_msg = tg_status()
if _WARM:  # прогрів: модулі, планувальник, бот і Telegram уже запущено — решта сторінки не потрібна
    try:
        library.scan()
        import batchstudio  # noqa: F401
        import playerbar  # noqa: F401
        import tgview  # noqa: F401
        import today_page  # noqa: F401
    except Exception:
        pass
    # заставці програми: «готово» — тепер вона відкриє справжню панель (вже прогріту)
    components.html("<script>try{window.parent.parent.postMessage('mlf-warm-done','*')}catch(e){}</script>", height=0)
    st.stop()

def fragment(fn):
    """st.fragment, якщо версія Streamlit його має: зміни всередині перемальовують
    лише цю частину сторінки. Інакше — звичайна функція."""
    if hasattr(st, "fragment"):
        try:
            return st.fragment(fn)
        except Exception:
            return fn
    return fn


def auto_refresh(seconds):
    """Оновлює частину сторінки сама (якщо версія Streamlit це вміє)."""

    def deco(fn):
        if hasattr(st, "fragment"):
            try:
                return st.fragment(run_every=seconds)(fn)
            except TypeError:
                return fn
        return fn

    return deco


TIME_OPTIONS = sorted(
    {f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)} | set(S["default_times"])
)


def fmt_dt(dt):
    return ui.when_text(dt)  # «сьогодні о 21:00», «пт 12.12 о 15:00» — однаково всюди


def fmt_full(dt):
    return dt.strftime("%d.%m.%Y %H:%M")


def make_slots(count, start_day, times, taken):
    """Підбирає `count` вільних моментів часу, починаючи з дня start_day."""
    return library.week_slots(A.load(), count, start_day, taken, times=times)

def human_delta(td):
    s = int(abs(td.total_seconds()))
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m = s // 60
    if d:
        return f"{d} дн. {h} год"
    if h:
        return f"{h} год {m} хв"
    if m:
        return f"{m} хв"
    return "менше хвилини"


def human_size(n):
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if n < 1024 or unit == "ТБ":
            return f"{n:.0f} {unit}" if unit == "Б" else f"{n:.1f} {unit}"
        n /= 1024


def sb_card(title, big, sub="", cls="", small=False):
    big_cls = "sb-big sm" if small else "sb-big"
    return (
        f'<div class="sb-card {cls}"><div class="sb-title">{title}</div>'
        f'<div class="{big_cls}">{big}</div><div class="sb-sub">{sub}</div></div>'
    )


def sb_rows(items, with_seconds=False):
    if not items:
        return '<div class="sb-empty">Поки що нічого немає</div>'
    rows = []
    for dt, text, via in items:
        fmt = "%d.%m %H:%M:%S" if with_seconds else "%d.%m %H:%M"
        rows.append(
            f'<div class="sb-row"><span class="sb-time">{dt.strftime(fmt)}</span>'
            f'<span class="sb-text">{esc(text)}</span><span class="sb-tag">{esc(via)}</span></div>'
        )
    return "".join(rows)


@auto_refresh(15)
def render_standby():
    d = stats.collect()
    now = d["now"]
    upcoming = d["upcoming"]
    nxt = upcoming[0] if upcoming else None

    # герой: годинник і зворотний відлік до наступного поста (оновлюються в браузері)
    target = str(int(nxt["dt"].timestamp() * 1000)) if nxt else "0"
    last_ms = str(int(d["last"]["dt"].timestamp() * 1000)) if d["last"] else "0"
    label = ((f"№{nxt['folder'].name} · " if len(nxt["folder"].name) <= 6 else "")
             + f"{stats.summary(nxt['folder'])} · {nxt['via']}") if nxt else ""
    clock = theme.standby_html(S, target, last_ms, label)
    components.html(clock, height=theme.STANDBY_HEIGHT)

    cards = []

    # 0. що вийде далі: обкладинка першої пісні, назви, коли
    if nxt:
        cover = queue_extras.cover_uri(nxt["folder"], side=144)
        info = stats.describe(nxt["folder"])
        art = f'<img src="{cover}" alt="">' if cover else '<div class="sb-ph">🎵</div>'
        first_song = info["songs"][0] if info["songs"] else ("🎬 відео" if info["video"] else "порожній пост")
        more = (f"<br>+ ще {len(info['songs']) - 1}" if len(info["songs"]) > 1 else "")
        cards.append(sb_card(
            "Далі в ефірі",
            f'<div class="sb-next">{art}<div class="sb-nt"><b>{esc(first_song)}</b>'
            f'{nxt["dt"]:%d.%m о %H:%M} · '
            + (f'№{esc(nxt["folder"].name)}' if len(nxt["folder"].name) <= 6 else "у Telegram") + f'{more}</div></div>',
            "", small=True,
        ))

    # 1. головне число
    first = f"з {d['first']:%d.%m.%Y}" if d["first"] else "ще нічого не опубліковано"
    cards.append(
        sb_card(
            "Опубліковано всього",
            d["total"],
            f"через бот: <b>{d['via_bot']}</b><br>через Telegram: <b>{d['via_tg']}</b><br>{first}",
            "hero",
        )
    )

    # 2. за періоди
    cards.append(
        sb_card(
            "Сьогодні",
            d["today"],
            f"за 7 днів: <b>{d['week']}</b> · за 30 днів: <b>{d['month']}</b><br>"
            f"у середньому {d['avg14']:.1f} пост/день (14 днів)",
        )
    )

    # 3. останній пост
    last = d["last"]
    if last:
        fmt = "%d.%m.%Y %H:%M:%S" if last["seconds"] else "%d.%m.%Y %H:%M"
        info = stats.describe(last["folder"])
        lines = (["🎬 відео"] if info["video"] else []) + [f"🎵 {t}" for t in info["songs"]]
        ago = human_delta(now - last["dt"]) + " тому" if last["dt"] <= now else "щойно"
        cards.append(
            sb_card(
                "Останній пост",
                last["dt"].strftime(fmt),
                f"{ago} · через {esc(last['via'])}<br>" + "<br>".join(esc(x) for x in lines),
                small=True,
            )
        )
    else:
        cards.append(sb_card("Останній пост", "—", "Публікацій ще не було", small=True))

    # 4. наступний пост
    if nxt:
        left = nxt["dt"] - now
        when = "уже час" if left.total_seconds() <= 0 else "через " + human_delta(left)
        cards.append(
            sb_card(
                "Наступний пост",
                nxt["dt"].strftime("%d.%m %H:%M"),
                f"{when} · {esc(nxt['via'])}<br>{esc(stats.summary(nxt['folder']))}",
                "good",
                small=True,
            )
        )
    else:
        cards.append(sb_card("Наступний пост", "—", "Нічого не заплановано", "warn", small=True))

    # 5-6. черга та Telegram
    cards.append(
        sb_card(
            "У черзі (локально)",
            d["queue_count"],
            f"з часом: {d['queue_count'] - d['no_time']} · без часу: {d['no_time']}",
        )
    )
    cards.append(
        sb_card(
            "Відкладено в Telegram",
            d["tg_count"],
            f"повідомлень: {d['tg_msgs']} із 100<br>вийдуть самі, навіть без ноутбука",
        )
    )

    # 7. запас постів
    if upcoming:
        left = upcoming[-1]["dt"] - now
        warn = "warn" if left < timedelta(days=1) else ""
        cards.append(
            sb_card(
                "Запас постів",
                upcoming[-1]["dt"].strftime("%d.%m %H:%M"),
                f"запланованих постів: {len(upcoming)}<br>"
                + (
                    f"вистачить ще на {human_delta(left)}"
                    if left.total_seconds() > 0
                    else "останній пост уже мав вийти"
                ),
                warn,
                small=True,
            )
        )
    else:
        cards.append(
            sb_card("Запас постів", "порожньо", "Додай нові пости й призначи їм час", "warn", small=True)
        )

    # 8. система
    cfg = A.load()
    if cfg["paused"]:
        planner, big, cls = "⏸ на паузі", "⏸", "warn"
    elif is_running():
        planner, big, cls = "🟢 працює", "OK", "good"
    else:
        planner, big, cls = "🔴 вимкнений", "!", "bad"
    tgstat = "🟢 підключено" if ok_tg else "⚪ не налаштовано"
    awake = "так" if cfg["keep_awake"] else "ні"
    cards.append(
        sb_card(
            "Система",
            big,
            f"планувальник: {planner}<br>Telegram: {tgstat}<br>"
            f"не даю ПК засинати: {awake}<br>"
            f"панель працює: {human_delta(now - PANEL_START)}<br>"
            f"оновлено: {now:%H:%M:%S}",
            cls,
        )
    )

    # 9. диск
    free_pct = d["disk_free"] / d["disk_total"] * 100 if d["disk_total"] else 0
    cards.append(
        sb_card(
            "Місце на диску",
            human_size(d["disk_free"]),
            f"вільно ({free_pct:.0f}%)<br>черга: {human_size(d['size_queue'])} · "
            f"Telegram: {human_size(d['size_tg'])} · архів: {human_size(d['size_done'])}",
            "warn" if free_pct < 10 else "",
            small=True,
        )
    )

    # 10. проблеми
    if d["errors"] or d["overdue"]:
        lines = [f"пост {esc(n)}: {esc(e)}" for n, e in d["errors"][:3]]
        if len(d["errors"]) > 3:
            lines.append(f"і ще {len(d['errors']) - 3}")
        if d["overdue"]:
            lines.append(f"прострочених постів: {d['overdue']}")
        cards.append(sb_card("Проблеми", len(d["errors"]) + d["overdue"], "<br>".join(lines), "bad"))
    else:
        cards.append(sb_card("Проблеми", "немає", "Усе працює штатно", "good", small=True))

    st.markdown('<div class="sb-grid">' + "".join(cards) + "</div>", unsafe_allow_html=True)

    # списки
    left_col, right_col = st.columns(2)
    with left_col:
        st.subheader("Найближчі публікації")
        st.markdown(
            sb_rows([(u["dt"], stats.summary(u["folder"]), u["via"]) for u in upcoming[:8]]),
            unsafe_allow_html=True,
        )
    with right_col:
        st.subheader("Останні опубліковані")
        st.markdown(
            sb_rows(
                [(r["dt"], stats.summary(r["folder"]), r["via"]) for r in d["recent"]],
                with_seconds=True,
            ),
            unsafe_allow_html=True,
        )

    # графік: свій, у стилі панелі (дні йдуть по порядку, кольори теми, без завантаження Vega)
    st.subheader("Публікації за останні 14 днів")
    st.markdown(ui.bars(d["per_day"], now.date()), unsafe_allow_html=True)


def set_kiosk(value):
    st.session_state["kiosk"] = value



# =====================================================================
#  ОБОЛОНКА: БОКОВА ПАНЕЛЬ І ЗАГОЛОВКИ
# =====================================================================
def _cols(spec, **kw):
    try:
        return st.columns(spec, vertical_alignment="center", **kw)
    except TypeError:  # старіша версія Streamlit
        return st.columns(spec, **kw)


# Головна дія в шапці сторінки: найімовірніший наступний крок звідси (одна, справа).
HEADER_ACTION = {
    "new": "queue",      # додав пост — глянути чергу
    "batch": "queue",    # створив пачку — перевірити чергу
    "queue": "new",      # у черзі — додати ще один
    "player": "queue",
    "history": "queue",
}


def _go_page(key):
    st.session_state["_page"] = st.session_state["nav"] = key


def _go_back():
    hist = st.session_state.get("_hist") or []
    if len(hist) >= 2:
        hist.pop()  # поточна
        _go_page(hist.pop())  # попередня (додасться знову, коли відкриється)


def page_header(title, sub=""):
    sub_html = f'<div class="ph-sub">{esc(sub)}</div>' if sub else ""
    _hist = st.session_state.get("_hist") or []
    if len(_hist) >= 2 and _hist[-2] != st.session_state.get("_page") and _hist[-2] in PAGES:
        st.button("← " + A.page_name(_hist[-2]), key="ph_back", on_click=_go_back, help="Назад, де був щойно")
    pages = [k for k in S["menu_order"] if k not in S["hidden_pages"]]
    cur = st.session_state.get("_page")
    label = A.page_name(cur)
    group = A.PAGE_GROUPS.get(cur, "")
    eyebrow = f"{group} · {label}" if group and S["menu_groups"] else label  # «Розклад · Черга»
    head = (f'<div class="ph"><div class="ph-eyebrow">{esc(eyebrow)}</div>'
            f'<div class="ph-title">{esc(title)}</div>{sub_html}</div>')
    target = HEADER_ACTION.get(cur)
    if target in pages and target != cur:
        try:
            left, right = st.columns([5, 1.4], vertical_alignment="center")
        except TypeError:  # старий Streamlit
            left, right = st.columns([5, 1.4])
        left.markdown(head, unsafe_allow_html=True)
        right.button(A.PAGES[target] + " →", key="ph_go", on_click=_go_page, args=(target,), use_container_width=True,
                     help=f"Перейти: {A.page_name(target)}")
    else:
        st.markdown(head, unsafe_allow_html=True)
    import tours

    tours.render(st, cur, S, A.put)


def tag_hint():
    """Що автоматично станеться з піснями (за налаштуваннями «Пісні»)."""
    text = tagger.describe(S)
    if text:
        st.caption("🎵 " + text)


def flash():
    """Повідомлення, яке залишила попередня дія (queue_msg)."""
    if "queue_msg" in st.session_state:
        kind, text = st.session_state.pop("queue_msg")
        ui.notify(st, kind, text)


def _dir_sig(path):
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return 0


def _cache_data(**kw):
    """st.cache_data, якщо є (у дуже старих версіях Streamlit його немає)."""
    deco = getattr(st, "cache_data", None)
    return deco(**kw) if deco else (lambda fn: fn)


@_cache_data(ttl=3, show_spinner=False)
def _next_any(now=None):
    """Найближчий пост — і з черги, і відкладений у Telegram. -> (час, "черга"/"Telegram") або None."""
    now = now or datetime.now()
    cands = [(d, "черга") for f in list_queue() for d in [get_schedule(f)] if d]
    try:
        cands += [(d, "Telegram") for _, d, _ in (tg_schedule.list_scheduled() if tg_schedule else []) if d and d >= now]
    except Exception:
        pass
    return min(cands, default=None)


def _rail_data(sig):
    """Дані для бокової панелі. Кешуються на 3 с і скидаються одразу, щойно
    в черзі з'явився, зник або перейменувався пост (sig = час зміни папок)."""
    return {
        "q_count": len(list_queue()),
        "next": _next_any(),
        "sending": len([p for p in QUEUE.glob("sending_*") if p.is_dir()]),
        "tg_count": len(tg_schedule.list_scheduled()) if tg_schedule else 0,
        "ads": [a["when"] for a in ads.upcoming()],
        "ads_bad": len(ads.attention()),
        "q_err": sum(1 for f in list_queue() if get_error(f)),
    }


def rail_status():
    """Блок «Система» в боковій панелі."""
    now = datetime.now()
    sched_dir = getattr(tg_schedule, "SCHEDULED_DIR", BASE / "scheduled") if tg_schedule else BASE / "scheduled"
    data = _rail_data((_dir_sig(QUEUE), _dir_sig(sched_dir)))
    q_count, sending, tg_count = data["q_count"], data["sending"], data["tg_count"]
    times = [data["next"][0]] if data["next"] else []
    via_next = data["next"][1] if data["next"] else ""
    if S["paused"] and S["paused_until"]:
        tone, state = "warn", "пауза до кінця дня"
    elif S["paused"]:
        tone, state = "warn", "на паузі"
    elif is_running():
        tone, state = "good", "працює"
    elif __import__("scheduler").other_instance():
        tone, state = "warn", "працює в іншому вікні"
    else:
        tone, state = "bad", "вимкнено"
    rows = [ui.rail_row("Планувальник", f'<i class="dot"></i>{state}', tone), ui.rail_row("У черзі", q_count)]
    if times:
        nxt = times[0]
        left = f"<small>через {human_delta(nxt - now)}</small>" if nxt >= now else ""
        rows.append(ui.rail_row("Далі", fmt_dt(nxt) + (" ☁" if via_next == "Telegram" else "") + left,
                                "bad" if nxt < now else ""))
    if tg_count:
        rows.append(ui.rail_row("У Telegram", tg_count))
    if data["ads"]:
        nxt_ad = ads.parse_dt(data["ads"][0])
        rows.append(ui.rail_row("Реклама", f"{len(data['ads'])} · {fmt_dt(nxt_ad)}" if nxt_ad else len(data["ads"])))
    if data["ads_bad"]:
        rows.append(ui.rail_row("Реклама не вийшла", data["ads_bad"], "bad"))
    if S["daily_limit"]:
        rows.append(ui.rail_row("Сьогодні", f"{A.today_count()}/{S['daily_limit']}"))
    if sending:
        rows.append(ui.rail_row("Відправляється", sending, "warn"))
    if A.in_quiet_hours(S):
        rows.append(ui.rail_row("Тихі години", "🌙 зараз"))
    _bg = jobs.active()
    if _bg:  # одне місце для всього, що йде у фоні (стиснення, завантаження, 8D…)
        rows.append(ui.rail_row("У фоні", esc(", ".join(j["label"] for j in _bg)[:60]), "warn"))
    html = '<div class="rail-card">' + "".join(rows) + "</div>"
    if not botconfig.is_configured():
        html += '<div class="rail-alert">Не вказано токен або канал: Налаштування → Бот і канал</div>'
    elif A.load_state().get("token_bad"):
        html += ('<div class="rail-alert">Telegram не приймає токен бота. Встав новий від @BotFather: '
                 "Налаштування → Канал і бот.</div>")
    if autostart.stray_files():
        html += (
            '<div class="rail-alert">У «Автозавантаженні» лежить копія MusicLF.exe: через неї помилка '
            "при вході в Windows. Виправ: Налаштування → Система.</div>"
        )
    return html


def _radio_stretch(*args, **kw):
    """st.radio на всю ширину. У нових версіях Streamlit радіо за замовчуванням
    вузьке («за вмістом»); старі версії параметра width не знають."""
    try:
        return st.radio(*args, width="stretch", **kw)
    except TypeError:
        return st.radio(*args, **kw)


def menu_groups_css(visible):
    """Заголовки груп над пунктами меню («Створити», «Розклад», «Інше»). Порядок пунктів може бути
    будь-який (його міняють у налаштуваннях), тож заголовок ставиться над першим пунктом кожної нової групи."""
    rules, prev = [], None
    for n, key in enumerate(visible, 1):
        group = A.PAGE_GROUPS.get(key, "")
        if group and group != prev:
            sel = f'[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] > :nth-child({n})'
            rules.append(f'{sel} {{ margin-top: {"18px" if n == 1 else "26px"} !important; position: relative; }}')
            rules.append(f'{sel}::after {{ content: "{group}"; }}')
        prev = group
    if not rules:
        return ""
    return "<style>" + " ".join(rules) + "</style>"


def menu_badges_css(visible):
    """Лічильники біля пунктів меню (Черга · 14) і червона крапка там, де щось не вийшло — видно, куди йти,
    ще до кліку. Підписи самого меню не змінюються (лише CSS), тож вибір сторінки не «злітає»."""
    try:
        sched_dir = getattr(tg_schedule, "SCHEDULED_DIR", BASE / "scheduled") if tg_schedule else BASE / "scheduled"
        data = _rail_data((_dir_sig(QUEUE), _dir_sig(sched_dir)))
    except Exception:
        return ""
    counts = {"queue": data["q_count"] + data["tg_count"], "ads": len(data["ads"])}
    errors = {"queue": data.get("q_err", 0), "ads": data["ads_bad"]}
    rules = []
    for n, key in enumerate(visible, 1):
        sel = f'[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] > :nth-child({n})'
        if counts.get(key):
            rules.append(f'{sel} p::after {{ content: "{int(counts[key])}"; }}')
        if errors.get(key):
            rules.append(f'{sel} p::before {{ content: ""; }}')
    return ("<style>" + " ".join(rules) + "</style>") if rules else ""


def _events():
    """🔔 Події сьогодні: що вийшло, що зламалось, що добрано (з журналу)."""
    try:
        events = applog.today_events()
    except Exception:
        return
    if not events:
        return
    bad = sum(1 for _, t, _ in events if t == "bad")
    mark = {"ok": "✓", "warn": "!", "bad": "✕"}
    with st.container(key="evt_box"), st.expander(f"🔔 Події сьогодні · {len(events)}" + (f" · помилок {bad}" if bad else ""),
                                                   expanded=False):
        st.markdown('<div class="evt">' + "".join(
            f'<div class="{tone}"><b>{mark[tone]}</b><span>{esc(t)}</span><em>{esc(text[:140])}</em></div>'
            for t, tone, text in events) + "</div>", unsafe_allow_html=True)


def render_sidebar(visible, cur):
    """Бокова панель: бренд, меню, стан системи, пауза. Повертає обрану сторінку."""
    with st.sidebar:
        _power_button()  # ⏻ — у верхньому куті, над значком програми
        st.markdown(ui.brand(), unsafe_allow_html=True)
        _space = S.get("ui_style", "space") == "space"
        _menu_css = (menu_groups_css(visible) if S["menu_groups"] and not _space else "") + menu_badges_css(visible)
        if _space:  # вузьке меню з іконками; назви випливають, коли наводиш
            import space_style

            _menu_css += "<style>" + space_style.nav_css(visible) + "</style>"
        if _menu_css:
            # обидва набори правил — в одному <style> (два теги в одному блоці Markdown зламали б CSS)
            _menu_css = "<style>" + _menu_css.replace("<style>", "").replace("</style>", " ") + "</style>"
            st.markdown(_menu_css + '<div class="css-only"></div>', unsafe_allow_html=True)
        page = _radio_stretch(
            "Меню",
            visible,
            index=visible.index(cur),
            format_func=A.page_name if _space else PAGES.get,
            key="nav",
            label_visibility="collapsed",
        )
        st.markdown('<div class="rail-title">Система</div>', unsafe_allow_html=True)
        def _rail_live():  # 5. стан і події оновлюються самі раз на пів хвилини, без перемальовування сторінки
            st.markdown(rail_status(), unsafe_allow_html=True)
            _events()

        auto_refresh(30)(_rail_live)()
        st.session_state["w_paused"] = S["paused"]
        getattr(st, "toggle", st.checkbox)(
            "Пауза публікації",
            key="w_paused",
            on_change=on_pause_change,
            help="Зупиняє публікацію постів із черги. Пости, вже відкладені в Telegram, вийдуть самі.",
        )
        if not S["paused"]:
            st.button("🌙 Пауза на сьогодні", key="w_pause_today", on_click=on_pause_today, use_container_width=True,
                      help="Сьогодні більше нічого не вийде, а завтра публікація ввімкнеться сама.")
        st.markdown(
            f'<div class="rail-foot">Панель працює {esc(human_delta(datetime.now() - PANEL_START))}</div>',
            unsafe_allow_html=True,
        )
    return page


def _shutdown():
    """Повна зупинка: сервер панелі завершується, а вікно й значок у треї закриваються слідом самі."""
    import logging
    import os

    try:
        import memo

        memo.flush()  # кеш і копії — на диск, щоб нічого не загубилось
    except Exception:
        pass
    logging.shutdown()
    os._exit(0)


def _power_button():
    """⏻ Вимкнення — маленька кнопка у верхньому куті бокової панелі; підтвердження коротке: «Так» / «Ні»."""
    ss = st.session_state
    with st.container(key="pwr_box"):
        if not ss.get("pwr_ask"):
            st.button("⏻", key="pwr_btn", help="Вимкнути програму", on_click=lambda: ss.__setitem__("pwr_ask", True))
            return
        a, b = st.columns(2)  # питання «Вимкнути програму?» малює CSS над кнопками (.st-key-pwr_box::before)
        if a.button("Так", key="power_off", type="primary", use_container_width=True):
            _shutdown()
        b.button("Ні", key="pwr_no", use_container_width=True, on_click=lambda: ss.__setitem__("pwr_ask", False))


def _mini_view():
    """Маленьке вікно поверх усіх (трей → «Маленьке вікно»): наступний пост і скільки до нього."""
    import today_page

    st.markdown('<style>[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], header { display: none !important; }'
                '.main .block-container, [data-testid="stMainBlockContainer"] { max-width: none !important; margin: 0 !important; '
                'padding: 10px 14px !important; border: 0 !important; box-shadow: none !important; }</style>'
                '<div class="css-only"></div>', unsafe_allow_html=True)

    @auto_refresh(30)
    def body():
        now = datetime.now()
        nxt = today_page.next_post(now)
        if not nxt:
            st.markdown('<div class="mini-w"><small>Наступний пост</small><b>немає запланованих</b></div>',
                        unsafe_allow_html=True)
            return
        kind, folder, dt = nxt
        names = queue_extras.song_names(folder) if kind == "queue" else []
        title = " · ".join(names[:2]) or f"Пост {folder.name}"
        left = dt - now
        mins = int(left.total_seconds() // 60)
        when = (f"через {mins // 60} год {mins % 60} хв" if mins >= 60 else f"через {max(mins, 0)} хв") if mins >= 0 \
            else "прострочено"
        st.markdown(f'<div class="mini-w"><small>Наступний · {esc(today_page.when_text(dt, now))}</small>'
                    f'<b>{esc(title)}</b><em>{esc(when)}</em></div>', unsafe_allow_html=True)

    body()


try:
    _mini = st.query_params.get("page") == "mini"
except Exception:
    _mini = False
if _mini:
    _boot_done()
    _mini_view()
    st.stop()

def _view(page_key, ss_key):
    """Новий («studio») чи старий вигляд сторінки — з налаштувань (Налаштування → Зручність → Вигляд сторінок)."""
    v = st.session_state.get(ss_key)  # для тестів і разового перемикання
    return v if v in ("studio", "classic") else S.get("view_" + page_key, "studio")


def _pin_gate():
    """75. PIN на відкриття панелі (якщо поставлено). Пам'ятається, доки відкрита вкладка.
    Екран — вікно в стилі «Пакетно» (lockscreen.py); PIN перевіряється тут, у Python."""
    import time as _t

    import lockscreen
    import secretbox

    ss = st.session_state
    if not S.get("pin_hash") or ss.get("pin_ok"):
        return
    _boot_done()
    _view_done()
    err, left = "", 0
    wait = ss.get("pin_wait", 0) - _t.time()
    with st.container(key="pin_wrap"):
        try:
            _pf = st.form("pin_form", border=False)
        except TypeError:
            _pf = st.form("pin_form")
        with _pf:  # приховане поле: сюди кладе PIN вікно блокування (і воно ж — запасне, якщо вікно не змогло)
            pin = st.text_input("PIN", type="password", key="pin_in", label_visibility="collapsed", placeholder="• • • •")
            go = st.form_submit_button("Розблокувати", type="primary", use_container_width=True)
    if go and wait <= 0:
        if secretbox.pin_ok(pin, S["pin_hash"]):
            ss["pin_ok"] = True
            ss.pop("pin_tries", None)
            st.rerun()
        ss["pin_tries"] = ss.get("pin_tries", 0) + 1
        ss["pin_n"] = ss.get("pin_n", 0) + 1
        if ss["pin_tries"] >= 5:
            ss["pin_wait"], ss["pin_tries"] = _t.time() + 60, 0
            wait = 60
        else:
            err, left = "PIN не той", 5 - ss["pin_tries"]
    st.markdown(lockscreen.HIDE_CSS, unsafe_allow_html=True)
    lockscreen.render(S, err=err, left=left, wait=wait, nonce=ss.get("pin_n", 0))
    st.stop()


_pin_gate()
_boot_step("Малюю сторінку…")
_visible = [k for k in S["menu_order"] if k not in S["hidden_pages"]]
if st.session_state.get("nav") not in _visible:
    st.session_state.pop("nav", None)  # пункт сховали або перейменували: починаємо з початкової сторінки
if "_qp_page" not in st.session_state:  # ярлик / трей: відкрити одразу потрібну сторінку (?page=queue)
    try:
        _qp = st.query_params.get("page")
    except Exception:
        _qp = None
    if _qp == "tg":  # колишня сторінка «Telegram» тепер — правий стовпчик «Черги»
        _qp = "queue"
    if _qp == "stock":  # «Добір відео» прибрано (старий пункт у треї веде в «Пакетно»)
        _qp = "batch"
    st.session_state["_qp_page"] = _qp or ""
    if _qp in _visible:
        st.session_state["_page"] = _qp
        st.session_state["nav"] = _qp
UI_MEM_KEYS = ("q_search", "q_filter", "set_section")
_SECTIONS_OK = {"bot", "songs", "look", "work", "notify", "chat", "ui", "system"}
if "_mem_restored" not in st.session_state:  # новий запуск: повертаємо, де зупинились минулого разу
    st.session_state["_mem_restored"] = True
    if S["ui_memory"]:
        _mem = A.load_state().get("ui_mem") or {}
        if not st.session_state.get("_qp_page") and "_page" not in st.session_state and _mem.get("page") in _visible:
            st.session_state["_page"] = st.session_state["nav"] = _mem["page"]
        for _k in UI_MEM_KEYS:
            if _k in _mem and _k not in st.session_state:
                st.session_state[_k] = _mem[_k]
        if st.session_state.get("q_filter") not in queue_extras.FILTERS:
            st.session_state.pop("q_filter", None)  # збережене значення має бути серед варіантів, інакше Streamlit падає
        if st.session_state.get("set_section") not in _SECTIONS_OK:
            st.session_state.pop("set_section", None)
        if not isinstance(st.session_state.get("q_search", ""), str):
            st.session_state.pop("q_search", None)
_cur = st.session_state.get("_page")
if _cur not in _visible:
    _cur = S["start_page"]
if st.session_state.get("kiosk", False) and _cur == "standby":
    page = _cur  # повноекранний режим: без бокової панелі
else:
    page = render_sidebar(_visible, _cur)
st.session_state["_page"] = page
try:  # плеєр, що грає на всіх сторінках (смужка зверху); сам рушій ставиться один раз
    import playerbar

    playerbar.inject(playerbar.palette(S), A.page_name("player"))
except Exception:
    pass
if S["hotkeys"]:  # клавіші сторінок і Ctrl+K (рядок команд)
    import hotkeys

    try:
        _posts_k = []
        for _f in list_queue()[:200]:  # пости черги для Ctrl+K
            _d = get_schedule(_f)
            _posts_k.append((_f.name, " · ".join(queue_extras.song_names(_f)[:2]) or "пост", ui.when_text(_d) if _d else "без часу"))
        components.html(hotkeys.script(_visible, {k: A.page_name(k) for k in PAGES}, _posts_k), height=0)
    except Exception:
        pass
_h = st.session_state.setdefault("_hist", [])
if not _h or _h[-1] != page:  # куди ходив — для «← Назад»
    _h.append(page)
    del _h[:-12]
_pd = theme.page_density_css(S, page)
if _pd:  # своя щільність для цієї сторінки
    st.markdown(_pd + '<div class="css-only"></div>', unsafe_allow_html=True)
if S["ui_memory"]:  # запам'ятати сторінку, пошук і фільтри — на випадок закриття
    _now_mem = {"page": page, **{k: st.session_state[k] for k in UI_MEM_KEYS
                                 if isinstance(st.session_state.get(k), (str, int))}}
    if A.load_state().get("ui_mem") != _now_mem:
        A.put_state(ui_mem=_now_mem)
ui.celebrate(S)
try:  # не всі файли оновлення скопійовано — кажемо одразу, яких бракує
    import diagnostics as _diag

    _lost = _diag.missing_files()
    if _lost:
        st.error("Бракує файлів програми: " + ", ".join(_lost) + ". Скопіюй їх у папку програми з "
                 "останнього архіву оновлення і перезапусти програму.")
except Exception:
    pass
if page not in ("standby", "setup"):
    import whatsnew

    whatsnew.render(st, S, A.put)


# ---------- спільні дії над постами ----------
def _bulk_bar(folders, view):
    """Масові дії над вибраними постами (галочка «Вибрати» в картці)."""
    ss = st.session_state
    sel = [f for f in view if ss.get(f"sel_{post_uid(f)}")]
    if not sel:
        return
    uids = [post_uid(f) for f in sel]

    def done(msg, kind="ok", undo=None):
        for u in uids:  # картки ще не намальовані в цьому прогоні — галочки можна скинути
            ss.pop(f"sel_{u}", None)
        ss.pop("bulk_ask", None)
        if undo and kind == "ok":
            _undo_set(msg, *undo)  # замість звичайного повідомлення — смужка з «Скасувати»
        else:
            ss["queue_msg"] = (kind, msg)
        st.rerun()

    try:  # панель масових дій «прилипає» вгорі, поки гортаєш вибрані пости
        box = st.container(border=True, key="bulkbar")
    except TypeError:
        box = st.container(border=True)
    with box:
        st.markdown(f'<div class="card-h"><div class="card-t">✓ Вибрано постів: {len(sel)}</div>'
                    '<div class="card-s">Що зробити з усіма вибраними разом?</div></div>', unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        with c1:
            mins = st.number_input("Зсунути час на, хв (мінус — раніше)", min_value=-1440, max_value=1440, value=30,
                                   step=15, key="bulk_min")
            if st.button("⏱ Зсунути час", key="bulk_shift", use_container_width=True):
                old = _undo_times([find_by_uid(u) for u in uids])
                now, moved, skipped = datetime.now(), 0, 0
                for u in uids:
                    f = find_by_uid(u)
                    dt = get_schedule(f) if f else None
                    if dt is None:
                        continue
                    new = dt + timedelta(minutes=int(mins))
                    if new <= now:
                        skipped += 1
                        continue
                    set_schedule(f, new)
                    moved += 1
                done(f"Час зсунуто для {moved} пост(ів)" + (f", {skipped} пропущено (опинились би в минулому)" if skipped else "")
                     + ".", undo=("time", old))
        with c2:
            if target_ui.has_test():
                tgt = st.selectbox("Куди публікувати", list(target_ui.LABELS), format_func=target_ui.label, key="bulk_target")
                if st.button("Застосувати канал", key="bulk_target_go", use_container_width=True):
                    for u in uids:
                        f = find_by_uid(u)
                        if f:
                            set_target(f, tgt)
                    done(f"Канал змінено для {len(uids)} пост(ів).")
            if st.button("🗓 Прибрати час", key="bulk_clear", use_container_width=True,
                         help="Пости лишаться в черзі без часу."):
                old = _undo_times([find_by_uid(u) for u in uids])
                for u in uids:
                    f = find_by_uid(u)
                    if f:
                        clear_schedule(f)
                done(f"Час прибрано в {len(uids)} пост(ів).", undo=("time", old))
        with c3:
            if st.button(f"↩ У папки ({len(sel)})", key="bulk_back", use_container_width=True,
                         help="Відео й пісні — назад у video/music; дублікати й 8D видаляються."):
                ss["bulk_ask"] = "back"
            if st.button(f"🗑 У кошик ({len(sel)})", key="bulk_del", use_container_width=True,
                         help="Одразу в кошик: 10 секунд можна натиснути «Скасувати», а кошик зберігає пости 7 днів."):
                slots = [delete_post(f) for f in (find_by_uid(u) for u in uids) if f is not None]
                done(f"Постів у кошику: {len(slots)}.", undo=("del", slots))
            if st.button(f"⧉ Дублювати ({len(sel)})", key="bulk_dup", use_container_width=True,
                         help="Копії постів стануть у кінець черги без часу — зручно повторити вдалий пост."):
                made = []
                with QUEUE_LOCK:
                    for u in uids:
                        f = find_by_uid(u)
                        if f is None:
                            continue
                        dest = next_free_name()
                        shutil.copytree(f, dest, ignore=shutil.ignore_patterns(
                            "schedule.txt", "last_error.txt", "tg_info.json", "sent.json", ".post_id"))
                        made.append(dest.name)
                done(f"Створено копій: {len(made)} ({', '.join(made)}). Вони в кінці черги без часу.")
            if st.button("✕ Зняти вибір", key="bulk_none", use_container_width=True):
                for u in uids:
                    ss.pop(f"sel_{u}", None)
                st.rerun()
        ask = ss.get("bulk_ask")
        if ask:
            st.warning(f"{'Повернути в папки' if ask == 'back' else 'Перенести в кошик'} {len(sel)} пост(ів)?")
            y1, y2 = st.columns(2)
            if y1.button("Так", key="bulk_yes", type="primary", use_container_width=True):
                ok_n, errs, slots = 0, [], []
                for u in uids:
                    f = find_by_uid(u)
                    if f is None:
                        continue
                    try:
                        if ask == "back":
                            library.return_post(f)
                        else:
                            slots.append(delete_post(f))
                        ok_n += 1
                    except Exception as e:
                        errs.append(f"{f.name}: {e}")
                what = "повернуто в папки" if ask == "back" else "перенесено в кошик"
                done(f"Постів {what}: {ok_n}." + (" Не вдалося: " + "; ".join(errs[:3]) if errs else ""),
                     "ok" if not errs else "error", undo=("del", slots) if ask == "del" else None)
            if y2.button("Скасувати", key="bulk_no", use_container_width=True):
                ss.pop("bulk_ask", None)
                st.rerun()


# =====================================================================
#  «Скасувати» (10 секунд після дії) — замість «Ви впевнені?» для того, що можна повернути
# =====================================================================
UNDO_SEC = 10


def _undo_set(text, kind, data):
    import time as _t

    st.session_state["undo"] = {"text": text, "kind": kind, "data": data, "until": _t.time() + UNDO_SEC}


def _undo_times(folders):
    """Запам'ятати час постів перед зміною: [(uid, час або None)]."""
    return [(post_uid(f), get_schedule(f)) for f in folders if f is not None]


def _undo_do():
    ss = st.session_state
    u = ss.pop("undo", None)
    if not u:
        return
    try:
        if u["kind"] == "del":
            import trash

            names = [trash.restore(slot).name for slot in u["data"] if slot and _Path(slot).exists()]
            ss["queue_msg"] = ("ok", "Повернуто з кошика: " + ", ".join(names) + " (час публікації той самий).")
        elif u["kind"] == "time":
            with QUEUE_LOCK:
                for uid, old in u["data"]:
                    f = find_by_uid(uid)
                    if f is None:
                        continue
                    if old:
                        set_schedule(f, old)
                    else:
                        clear_schedule(f)
            ss["queue_msg"] = ("ok", "Час повернуто як був.")
        elif u["kind"] == "swap":
            a, b = (find_by_uid(x) for x in u["data"])
            if a is not None and b is not None:
                swap(a, b)
            ss["queue_msg"] = ("ok", "Порядок повернуто.")
    except Exception as e:
        ss["queue_msg"] = ("error", f"Не вдалося скасувати: {e}")


def _del_now(uid):
    f = find_by_uid(uid)
    if f is None:
        return
    if jobs.busy(f"cmp:{f.name}"):
        st.session_state[f"ask_{uid}"] = "busy"
        return
    slot = delete_post(f)
    _undo_set(f"Пост {f.name} у кошику.", "del", [slot])


def _undo_bar():
    import time as _t

    u = st.session_state.get("undo")
    if not u:
        return
    if _t.time() > u["until"]:
        st.session_state.pop("undo", None)
        return
    c1, c2 = st.columns([4, 1.1])
    c1.markdown(f'<div class="undo">{esc(u["text"])}</div>', unsafe_allow_html=True)
    c2.button("↶ Скасувати", key="undo_go", on_click=_undo_do, use_container_width=True)


def _time_quick(uid, how):
    """Швидка зміна часу: +1 год, +1 день, наступний вільний (з «Скасувати»)."""
    f = find_by_uid(uid)
    cur = get_schedule(f) if f is not None else None
    if f is None:
        return
    base = cur or datetime.now().replace(second=0, microsecond=0)
    if how == "hour":
        new = base + timedelta(hours=1)
    elif how == "day":
        new = base + timedelta(days=1)
    else:
        taken = set(scheduled_times()) - ({cur} if cur else set())
        slots = library.week_slots(S, 1, (cur or datetime.now()).date(), taken, now=max(base, datetime.now()))
        if not slots:
            return
        new = slots[0]
    old = _undo_times([f])
    with QUEUE_LOCK:
        set_schedule(f, new)
    _undo_set(f"Пост {f.name}: {fmt_dt(new)}.", "time", old)


def day_label(dt, now):
    """«Сьогодні · пт 11.12», «Завтра · сб 12.12», «пн 14.12», «Без часу»."""
    if dt is None:
        return "Без часу"
    wd = queue_extras.WEEK_DAYS[dt.weekday()].lower()
    d = (dt.date() - now.date()).days
    head = {0: "Сьогодні", 1: "Завтра", -1: "Вчора"}.get(d)
    return f"{head} · {wd} {dt:%d.%m}" if head else f"{wd} {dt:%d.%m}"


def post_state(f, cur, now):
    """Стан для кольорової смужки картки: bad — помилка/прострочено, warn — без часу, test — тестовий канал, good — готовий."""
    if get_error(f) or (cur and cur < now - timedelta(minutes=5)):
        return "bad"
    if cur is None:
        return "warn"
    if get_target(f) == "test":
        return "test"
    return "good"


def _week_view(folders, now):
    """Вигляд «Тиждень»: календар на 14 днів, доба сьогодні й завтра, заповнення порожніх днів."""
    sched = {f: get_schedule(f) for f in folders}
    _wk_tg = queue_extras.week_tg()
    st.markdown(
        '<div class="wk-legend"><span><i style="background:var(--accent)"></i>основний канал</span>'
        '<span><i style="background:#38bdf8"></i>☁ уже в Telegram</span>'
        '<span><i style="background:#eab308"></i>тестовий</span><span><i style="background:var(--bad)"></i>помилка</span>'
        '<span>🌀 з 8D</span></div>' + queue_extras.week_html(folders, sched, now, tg=_wk_tg)
        + queue_extras.week_html(folders, sched, now + timedelta(days=7), tg=_wk_tg),
        unsafe_allow_html=True,
    )
    tg_list = tg_schedule.list_scheduled() if tg_schedule else []
    tg_extra = [(dt, "Telegram") for _, dt, _ in tg_list]
    st.markdown(queue_extras.timeline_html(folders, sched, now.date(), now, tg_extra)
                + queue_extras.timeline_html(folders, sched, now.date() + timedelta(days=1), now, tg_extra),
                unsafe_allow_html=True)
    try:  # 69: розклад тижня картинкою (поділитися в каналі чи зберегти)
        import imagecards

        edge = now + timedelta(days=7)
        items = [(d, " · ".join(queue_extras.song_names(f)[:1]) or f"пост {f.name}") for f, d in sched.items()
                 if d and now <= d <= edge] + [(d, "у Telegram") for _, d, _ in tg_list if now <= d <= edge]
        if items:
            png = imagecards.week_schedule(items, S["accent"], S.get("sig_text") or "Music L.F.", start=now.date())
            if png:
                st.download_button("⬇ Розклад тижня картинкою", data=png, file_name=f"rozklad-{now:%Y-%m-%d}.png",
                                   mime="image/png", key="week_png")
    except Exception:
        pass
    fill = queue_extras.fill_plan(folders, sched, S, now, days=14, taken={dt for _, dt, _ in tg_list})
    no_time = sum(1 for d in sched.values() if not d)
    if st.button(f"Заповнити порожні дні ({len(fill)})", key="fill_days", disabled=not fill,
                 help="Пости без часу стануть у найближчі 14 днів, де ще немає жодного поста, у твої звичні години."
                 if fill else ("Немає постів без часу — створи їх у «Пакетно» (⚡ Усе на тиждень)."
                               if not no_time else "Порожніх днів на 14 днів уперед немає.")):
        old = _undo_times([f for f, _ in fill])
        with QUEUE_LOCK:
            for f, dt in fill:
                set_schedule(f, dt)
        _undo_set("Розставлено в порожні дні: " + ", ".join(f"№{f.name} → {dt:%d.%m %H:%M}" for f, dt in fill[:5])
                  + (" …" if len(fill) > 5 else ""), "time", old)
        st.rerun()


def _pick_row(uid):
    st.session_state["q_pick"] = uid


def _tg_time_save(uid):
    folder = find_by_uid(uid)
    ss = st.session_state
    if folder is None:
        return
    d, t = ss.get(f"tgq_d_{uid}"), ss.get(f"tgq_t_{uid}")
    if d and t:
        with QUEUE_LOCK:
            set_schedule(folder, datetime.combine(d, t))
        ss["queue_msg"] = ("ok", f"Пост №{folder.name}: {fmt_full(datetime.combine(d, t))}.")


def _tg_view(view, folders, now, show):
    """Черга як канал у Telegram: дні, бульбашки, відео й пісні грають просто тут; під кожним — дрібні дії."""
    import tgview
    from queueutil import get_target

    ss = st.session_state
    order = {f: i for i, f in enumerate(folders)}
    st.caption("Так пости виглядатимуть у каналі. Натисни на відео чи пісню — заграє. "
               "Більше дій — «⚙» під постом (відкриє звичну картку).")
    last = None
    with tgview.feed("queue"):
        for f in view[:show]:
            dt = get_schedule(f)
            label = tgview.day_label(dt.date(), now.date()) if dt else "Без часу"
            if label != last:
                tgview.date_sep(label)
                last = label
            uid = post_uid(f)
            err = get_error(f)
            status = "bad" if err else ("warn" if dt and dt < now else ("ok" if dt else ""))
            note = f"№{f.name}" + (" · тест" if get_target(f) == "test" else "")
            tgview.post(f, key=uid, note=note, status=status)
            if err:
                st.markdown(f'<div class="tgx-err">⚠ {esc(err)}</div>', unsafe_allow_html=True)
            i = order.get(f, 0)
            with st.container(key=f"tgact_{uid}"):
                c = st.columns([1.25, 1, .55, .55, .75])
                pop = getattr(c[0], "popover", None)
                box = None
                if pop is not None:
                    try:
                        box = c[0].popover("🕒 " + (dt.strftime("%d.%m %H:%M") if dt else "Час"), use_container_width=True)
                    except TypeError:
                        box = c[0].popover("🕒 Час")
                if box is not None:
                    with box:
                        ss.setdefault(f"tgq_d_{uid}", (dt or now + timedelta(hours=1)).date())
                        ss.setdefault(f"tgq_t_{uid}", (dt or now.replace(minute=0) + timedelta(hours=1)).time())
                        st.date_input("Дата", key=f"tgq_d_{uid}")
                        st.time_input("Час", key=f"tgq_t_{uid}", step=300)
                        st.button("Зберегти", key=f"tgq_s_{uid}", type="primary", on_click=_tg_time_save, args=(uid,),
                                  use_container_width=True)
                c[1].button("▶ Зараз", key=f"tgq_now_{uid}", use_container_width=True, help="Опублікувати зараз (з підтвердженням)",
                            on_click=lambda u=uid: (ss.update({"q_view_w": "cards"}), _ask(u, "now")))
                if c[2].button("↑", key=f"tgq_up_{uid}", disabled=i == 0, use_container_width=True, help="Вище в черзі"):
                    other = post_uid(folders[i - 1])
                    swap(f, folders[i - 1])
                    _undo_set(f"Пост {f.name} піднято вище.", "swap", (uid, other))
                    st.rerun()
                if c[3].button("↓", key=f"tgq_dn_{uid}", disabled=i >= len(folders) - 1, use_container_width=True,
                               help="Нижче в черзі"):
                    other = post_uid(folders[i + 1])
                    swap(f, folders[i + 1])
                    _undo_set(f"Пост {f.name} опущено нижче.", "swap", (uid, other))
                    st.rerun()
                c[4].button("⚙", key=f"tgq_card_{uid}", use_container_width=True,
                            help="Відкрити картку поста: підпис, теги, інструменти відео, у кошик…",
                            on_click=lambda u=uid: ss.update({"q_view_w": "cards", "q_search": find_by_uid(u).name
                                                              if find_by_uid(u) else ""}))
    if len(view) > show:
        st.button(f"Показати ще ({len(view) - show})", key="q_more_tg",
                  on_click=lambda: ss.__setitem__("q_show", show + 15), use_container_width=True)


def _list_view(view, now):
    """Вигляд «Список»: один рядок на пост, згруповано за днями (порожні дні тижня — пунктиром),
    а праворуч — вибраний пост «як у Telegram» і дії з ним."""
    ss = st.session_state
    sched = {f: get_schedule(f) for f in view}
    order = sorted(view, key=lambda f: (sched[f] is None, sched[f] or datetime.max, f.name))
    uids = [post_uid(f) for f in order]
    if ss.get("q_pick") not in uids:
        ss["q_pick"] = uids[0] if uids else None
    left, right = st.columns([1.15, 1], gap="large")
    with left:
        # порожні дні найближчого тижня — щоб їх було видно серед заповнених
        days_with = {d.date() for d in sched.values() if d}
        empty_days = [now.date() + timedelta(days=k) for k in range(7)
                      if now.date() + timedelta(days=k) not in days_with]
        prev, shown = None, 0
        limit = max(30, int(ss.get("q_show_list", 30)))
        for f in order:
            dt = sched[f]
            day = dt.date() if dt else None
            if day != prev:
                for e in [d for d in empty_days if (day is None or d < day) and (prev is None or d > prev)]:
                    st.markdown(f'<div class="q-day empty">{esc(day_label(datetime.combine(e, dtime(0)), now))}'
                                '<span>порожньо</span></div>', unsafe_allow_html=True)
                st.markdown(f'<div class="q-day">{esc(day_label(dt, now))}</div>', unsafe_allow_html=True)
                prev = day
            if shown >= limit:
                break
            uid = post_uid(f)
            names = queue_extras.song_names(f)
            mark = " 🌀" if queue_extras.has_8d(f) else ""
            bad = " ⚠" if post_state(f, dt, now) == "bad" else ""
            label = f"{dt:%H:%M}" if dt else "—:—"
            st.button(f"{label}   №{f.name}   {' · '.join(names[:2]) or 'без пісень'}{mark}{bad}", key=f"qrow_{uid}",
                      on_click=_pick_row, args=(uid,), use_container_width=True)
            shown += 1
        if prev is not None:
            for e in [d for d in empty_days if d > prev]:
                st.markdown(f'<div class="q-day empty">{esc(day_label(datetime.combine(e, dtime(0)), now))}'
                            '<span>порожньо</span></div>', unsafe_allow_html=True)
        if len(order) > shown:
            st.button(f"Показати ще ({len(order) - shown})", key="q_more_list",
                      on_click=lambda: ss.__setitem__("q_show_list", limit + 30), use_container_width=True)
        if ss.get("q_pick"):  # підсвітити вибраний рядок
            st.markdown(f'<style>.st-key-qrow_{ss["q_pick"]} button {{ border-color: var(--accent) !important; '
                        'box-shadow: 0 0 0 2px rgba(var(--accent-rgb), .18) !important; }</style><div class="css-only"></div>',
                        unsafe_allow_html=True)
    with right:
        f = find_by_uid(ss.get("q_pick")) if ss.get("q_pick") else None
        if f is None:
            return
        uid, cur = post_uid(f), get_schedule(f)
        st.markdown(f'<div class="sec-label">Пост №{esc(f.name)} · {esc(day_label(cur, now))}'
                    f'{" о " + cur.strftime("%H:%M") if cur else ""}</div>', unsafe_allow_html=True)
        st.markdown(queue_extras.preview_html(f), unsafe_allow_html=True)
        t1, t2, t3 = st.columns(3)
        t1.button("+1 год", key=f"lq_h_{uid}", on_click=_time_quick, args=(uid, "hour"), use_container_width=True)
        t2.button("+1 день", key=f"lq_d_{uid}", on_click=_time_quick, args=(uid, "day"), use_container_width=True)
        t3.button("Вільний час", key=f"lq_f_{uid}", on_click=_time_quick, args=(uid, "free"), use_container_width=True,
                  help="Найближчий вільний час після поточного.")
        o1, o2 = st.columns(2)
        o1.button("Відкрити картку", key=f"lq_open_{uid}", use_container_width=True,
                  on_click=lambda n=f.name: ss.update(q_search=n, q_filter="all", q_view_w="cards") or A.put(q_view="cards"))
        if o2.button("У кошик", key=f"lq_del_{uid}", use_container_width=True):
            slot = delete_post(f)
            _undo_set(f"Пост {f.name} у кошику.", "del", [slot])
            ss.pop("q_pick", None)
            st.rerun()


def _month_calendar(posts, now):
    """67. Календар публікацій за місяць: скільки постів вийшло кожного дня."""
    import calendar

    per = {}
    for p in posts:
        if p["dt"].year == now.year and p["dt"].month == now.month:
            per[p["dt"].day] = per.get(p["dt"].day, 0) + 1
    top = max(per.values(), default=1)
    months = ["", "Січень", "Лютий", "Березень", "Квітень", "Травень", "Червень", "Липень", "Серпень", "Вересень",
              "Жовтень", "Листопад", "Грудень"]
    cells = "".join(f"<b>{d}</b>" for d in ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"))
    for week in calendar.Calendar().monthdayscalendar(now.year, now.month):
        for day in week:
            if not day:
                cells += "<span></span>"
                continue
            n = per.get(day, 0)
            alpha = 0.12 + 0.6 * n / top if n else 0
            style = f' style="background: rgba(var(--accent-rgb), {alpha:.2f})"' if n else ""
            today = " now" if day == now.day else ""
            cells += f'<span class="d{today}"{style} title="{n} пост.">{day}{f"<i>{n}</i>" if n else ""}</span>'
    return f'<div class="hcal"><div class="hcal-t">{months[now.month]} {now.year}: {sum(per.values())} пост.</div>' \
           f'<div class="hcal-g">{cells}</div></div>'


def _bars(rows, value_label):
    """Прості горизонтальні смужки (тижні, виконавці) — без важких графіків."""
    top_v = max((v for _, v in rows), default=0) or 1
    return '<div class="hbars">' + "".join(
        f'<div><span>{esc(label)}</span><i style="width:{v / top_v * 100:.1f}%"></i><b>{v:,}</b></div>'.replace(",", " ")
        for label, v in rows) + f'<small>{esc(value_label)}</small></div>'


def _remove_post(path):
    import insights

    try:
        insights.remove_from_channel(_Path(path))
        st.session_state["queue_msg"] = ("ok", "Пост прибрано з каналу.")
    except Exception as e:
        import humanize

        st.session_state["queue_msg"] = ("error", "Не вдалося прибрати з каналу. " + " ".join(humanize.explain(e)))
    st.session_state.pop("rm_ask", None)


def _insights_box(posts, now):
    """51–57, 18: перегляди, найкращі години, «Топ тижня», виконавці, тижні, підписники, прибрати з каналу."""
    import insights

    tg_ok = bool(tg_schedule and tg_schedule.status()[0])
    viewed = insights.with_views(posts)
    with st.expander("📊 Статистика каналу", expanded=bool(viewed)):
        a, b = st.columns([3, 1.3])
        if not viewed:
            a.caption("Перегляди видно для постів, опублікованих після цього оновлення, і лише з Telegram-акаунтом "
                      "(вкладка «Telegram»): бот переглядів не бачить. Оновлюються самі раз на кілька годин.")
        else:
            a.caption(f"Перегляди відомі для {len(viewed)} пост(ів).")
        if b.button("Оновити перегляди", key="views_go", disabled=not tg_ok, use_container_width=True,
                    help=None if tg_ok else "Потрібен Telegram-акаунт (вкладка «Telegram»)."):
            with st.spinner("Питаю Telegram…"):
                n, err = insights.refresh()
            st.session_state["queue_msg"] = ("ok", f"Оновлено переглядів: {n}.") if not err else ("error", err)
            st.rerun()
        if viewed:
            best = insights.best_hours(posts)
            if best:
                st.markdown("**⏰ Коли заходить найкраще:** " + ", ".join(
                    f"{h:02d}:00 — у середньому {v:.0f} ({n} пост.)" for h, v, n in best[:3]))
            tops = insights.top(posts, days=7)
            if tops:
                st.markdown("**🏆 Топ тижня**")
                st.markdown(_bars([(f"{p['dt']:%d.%m %H:%M} · {stats.summary(p['folder'])}"[:60], v) for p, v in tops],
                                  "переглядів"), unsafe_allow_html=True)
        chan = S.get("tag_artist", "") if S.get("tag_artist_on") else ""
        arts = insights.artists(posts, chan)
        if arts:
            st.markdown("**🎤 Виконавці, яких ставиш найчастіше**")
            st.markdown(_bars([(a_ + (f" · 👁 {v:.0f}" if v else ""), c) for a_, c, v in arts[:8]], "постів"),
                        unsafe_allow_html=True)
        ab = insights.ab_result(posts)
        if ab:  # 56
            st.markdown("**🆎 Підпис А чи Б:** " + insights.ab_verdict(ab))
        pairs = insights.good_pairs(posts, channel_artist=chan)
        if pairs:  # 97
            st.markdown("**🤝 Пари, що зайшли** — «Пакетно» пропонуватиме такі поєднання охочіше")
            st.markdown(_bars([(f"{_Path(vn).stem[:28]} + {', '.join(a_)[:26]}", v) for vn, a_, v in pairs], "переглядів"),
                        unsafe_allow_html=True)
        wk = insights.weekly(posts, weeks=8, now=now)
        if any(c for _, c, _ in wk):
            st.markdown("**📅 Тижні**")
            st.markdown(_bars([(f"з {d:%d.%m}", c) for d, c, _ in wk], "постів за тиждень"), unsafe_allow_html=True)
        subs = insights.subs_series(A.load_state())
        if len(subs) >= 2:
            st.markdown(f"**👥 Підписники:** {subs[0][1]} → {subs[-1][1]} ({subs[-1][1] - subs[0][1]:+d} з {subs[0][0][5:]})")
            st.markdown(_bars([(d[5:], v) for d, v in subs[-10:]], "підписників"), unsafe_allow_html=True)
        try:  # 96: підсумок місяця картинкою
            import imagecards

            months = sorted({(p["dt"].year, p["dt"].month) for p in posts}, reverse=True)[:12]
            if months:
                m1, m2 = st.columns([1.3, 2])
                ym = m1.selectbox("Місяць", months, key="month_pick", label_visibility="collapsed",
                                  format_func=lambda t: f"{insights.MONTHS[t[1]]} {t[0]}")
                data = insights.month(posts, A.load_state(), ym[0], ym[1], chan)
                m2.download_button("🖼 Підсумок місяця картинкою", key="month_png",
                                   data=imagecards.month_report(data, S["accent"], S.get("sig_text") or "Music L.F."),
                                   file_name=f"pidsumok-{ym[0]}-{ym[1]:02d}.png", mime="image/png",
                                   use_container_width=True)
        except Exception as e:
            st.caption(f"Підсумок місяця не вийшов: {e}")
        # 18: прибрати опублікований пост з каналу
        removable = [p for p in posts[:60] if insights.msgs(p["folder"]) and not insights.removed(p["folder"])]
        if removable:
            st.markdown("**🗑 Прибрати пост з каналу**")
            labels = {str(p["folder"]): f"{p['dt']:%d.%m %H:%M} — {stats.summary(p['folder'])}" for p in removable}
            pick = st.selectbox("Пост", list(labels), format_func=labels.get, key="rm_pick", label_visibility="collapsed")
            if st.session_state.get("rm_ask") == pick:
                st.warning("Прибрати цей пост з каналу? Повідомлення зникнуть у підписників — повернути їх не можна.")
                y, n_ = st.columns(2)
                y.button("Так, прибрати", key="rm_yes", type="primary", on_click=_remove_post, args=(pick,),
                         use_container_width=True)
                n_.button("Скасувати", key="rm_no", on_click=lambda: st.session_state.pop("rm_ask", None),
                          use_container_width=True)
            else:
                r1, r2 = st.columns(2)
                r1.button("Прибрати з каналу", key="rm_go", on_click=lambda p=pick: st.session_state.__setitem__("rm_ask", p),
                          use_container_width=True)
                if S.get("channel_delete_days"):  # 44: виняток з автовидалення
                    keep = _Path(pick) / insights.KEEP_FILE
                    if keep.exists():
                        r2.button("Можна прибирати автоматично", key="rm_keep", use_container_width=True,
                                  on_click=lambda k=keep: k.unlink(missing_ok=True))
                    else:
                        r2.button("📌 Не прибирати автоматично", key="rm_keep", use_container_width=True,
                                  on_click=lambda k=keep: k.write_text("1", encoding="utf-8"),
                                  help=f"Цей пост лишиться в каналі, хоча інші прибираються через {S['channel_delete_days']} дн.")


def _polls_box():
    """45. Опитування за розкладом."""
    import polls

    ss = st.session_state
    up = polls.upcoming()
    with st.expander("🗳 Опитування за розкладом" + (f" · {len(up)}" if up else "")):
        for p in up:
            a, b = st.columns([5, 1])
            a.markdown(f"**{esc(p['when'][8:10])}.{esc(p['when'][5:7])} {esc(p['when'][11:])}** — {esc(p['question'])}  \n"
                       f"<span class='muted'>{esc(' · '.join(p['options']))}</span>", unsafe_allow_html=True)
            if b.button("✕", key=f"poll_rm_{p['id']}", help="Скасувати опитування"):
                polls.remove(p["id"])
                st.rerun()
        for p in polls.recent(3):
            st.caption(("✅ " if p["status"] == "sent" else "⚠ ") + f"{p['when']} — {p['question'][:60]}"
                       + (f" ({p.get('error', '')[:80]})" if p["status"] != "sent" else ""))
        if st.button("🎵 Заповнити: «Яка пісня тижня краща?»", key="poll_tpl"):
            opts = polls.week_songs_options()
            if len(opts) < 2:
                ss["queue_msg"] = ("warn", "За тиждень вийшло менше двох пісень — заповни варіанти сам.")
            else:
                ss["poll_q"] = "Яка пісня цього тижня сподобалась найбільше? 🎧"
                ss["poll_o"] = "\n".join(opts)
        st.text_input("Питання", key="poll_q", placeholder="напр. Що слухаємо в п'ятницю ввечері?")
        st.text_area("Варіанти — кожен з нового рядка (2–10)", key="poll_o", height=110)
        c1, c2, c3 = st.columns([1, 1, 1.4])
        d_ = c1.date_input("День", key="poll_d", min_value=date.today())
        t_ = c2.time_input("Час", key="poll_t", value=dtime(19, 0), step=300)
        multi = c3.checkbox("Можна кілька відповідей", key="poll_m")
        if st.button("🗳 Запланувати опитування", key="poll_add", type="primary"):
            try:
                item = polls.add(ss.get("poll_q", ""), ss.get("poll_o", ""), datetime.combine(d_, t_), multi)
                ss["queue_msg"] = ("ok", f"Опитування вийде {item['when'][8:10]}.{item['when'][5:7]} о {item['when'][11:]}.")
                for k in ("poll_q", "poll_o"):
                    ss.pop(k, None)
            except Exception as e:
                ss["queue_msg"] = ("warn", f"Не заплановано: {e}")
            st.rerun()
        st.caption("Опитування публікує бот в основний канал (анонімне). Бот має бути адміністратором каналу.")


def _trash_box():
    """Кошик під чергою: відновити або видалити назавжди."""
    import spotify
    import trash

    items = trash.items()
    if not items:
        return
    with st.expander(f"🗑 Кошик · {len(items)} (зберігається {trash.KEEP_DAYS} днів)"):
        for it in items[:20]:
            slot = it["slot"]
            if it.get("kind") == "file":
                title = f"Файл {it.get('label') or ''} · з {it.get('from', '')}"
            elif it.get("kind") == "ad":
                title = f"Реклама «{it.get('label') or ''}»"
            else:
                songs = sorted(slot.glob("*.mp3"))
                title = f"Пост {it.get('from', '')}" + (f" · {_Path(spotify.nice_name(songs[0])).stem}" if songs else "")
            a, b, c = st.columns([4, 1.2, 1.2])
            a.markdown(f'<div class="adl"><b>{ui.esc(title)}</b><span>ще {it["days_left"]} дн.</span></div>',
                       unsafe_allow_html=True)
            if b.button("↩ Відновити", key=f"tr_back_{slot.name}", use_container_width=True):
                try:
                    dest = trash.restore(slot)
                    st.session_state["queue_msg"] = ("ok", f"Відновлено: {dest.name}" + (" (у кінці черги)" if it.get("kind") not in ("file", "ad") else ""))
                except Exception as e:
                    st.session_state["queue_msg"] = ("error", f"Не вдалося відновити: {e}")
                st.rerun()
            if c.button("✕ Назавжди", key=f"tr_rm_{slot.name}", use_container_width=True):
                trash.remove_forever(slot)
                st.rerun()
        sure = st.checkbox("Так, очистити кошик повністю", key="tr_sure")
        if st.button("🧹 Очистити кошик", key="tr_all", disabled=not sure):
            for it in items:
                trash.remove_forever(it["slot"])
            st.session_state.pop("tr_sure", None)
            st.rerun()


def _ask(uid, what):
    folder = find_by_uid(uid)
    if folder is not None and jobs.busy_prefix(":" + folder.name):
        # відео саме стискається: публікувати, видаляти чи повертати зараз не можна (файл зайнятий)
        st.session_state[f"ask_{uid}"] = "busy"
        return
    st.session_state[f"ask_{uid}"] = what


def _unask(uid):
    st.session_state.pop(f"ask_{uid}", None)


def _fix_error(uid, action):
    """Кнопки «Виправити» під помилкою поста (колбек: виконується до перемальовування сторінки)."""
    ss = st.session_state
    folder = find_by_uid(uid)
    if folder is None:
        return
    if action == "settings_bot":
        ss["_page"] = ss["nav"] = "settings"
        ss["set_section"] = "bot"
        return
    try:
        if action == "compress":
            video = folder / "video.mp4"
            if video.exists():
                jobs.start(f"cmp:{folder.name}", f"Стиснення відео поста №{folder.name}",
                           lambda p=video: jobs.compress_job(p, 30),
                           resume={"kind": "compress", "path": str(video), "crf": 30})
        elif action == "fix_songs":
            import audiofix

            notes = []
            for song in sorted(folder.glob("*.mp3")):
                done_, why = audiofix.ensure(song)
                if done_ or why:
                    notes.append(f"{song.name}: {done_ or why}")
            if notes:
                ss["queue_msg"] = ("ok", "Пісні перевірено: " + "; ".join(notes))
        with QUEUE_LOCK:
            set_schedule(folder, datetime.now() + timedelta(seconds=20))  # повтор за хвилину (після стиснення)
        if action == "retry" or "queue_msg" not in ss:
            ss["queue_msg"] = ("ok", f"Пост №{folder.name}: помилку прибрано, повторна спроба за хвилину"
                               + (" — щойно відео стиснеться." if action == "compress" else "."))
    except Exception as e:
        ss["queue_msg"] = ("error", f"Не вдалося виправити: {e}")


def _sound_cb(uid, again):
    """Кнопка «Додати звук із пісні» / «Інший фрагмент» у «Перегляді» поста."""
    import videosound

    folder = find_by_uid(uid)
    if folder is None:
        return
    if jobs.busy_prefix(":" + folder.name):
        st.session_state[f"snd_msg_{uid}"] = ("error", "Відео ще стискається — спробуй за кілька хвилин.")
        return
    mode = S["video_sound_from"]
    if again:  # чергуємо: приспів <-> початок
        prev = videosound.mark(folder) or {}
        mode = "start" if prev.get("start", 0) > 0 else "chorus"
    try:
        with QUEUE_LOCK:
            text = videosound.add(folder, mode, force=again)
        st.session_state[f"snd_msg_{uid}"] = ("ok", f"Готово: {text}." if text else "Звук уже є.")
    except Exception as e:
        st.session_state[f"snd_msg_{uid}"] = ("error", f"Не вдалося: {e}")


_VT_FRAMES = {}


def _vt_frame(video, at):
    """Кадр для прев'ю обкладинки (кеш: файл + час кадру)."""
    import videotools

    key = (str(video), video.stat().st_mtime_ns, round(at, 1))
    if key not in _VT_FRAMES:
        if len(_VT_FRAMES) > 24:
            _VT_FRAMES.clear()
        try:
            _VT_FRAMES[key] = videotools.frame(video, at, width=360)
        except Exception:
            _VT_FRAMES[key] = None
    return _VT_FRAMES[key]


def _vt_start(folder, what, fn):
    jobs.start(f"vt:{folder.name}", f"{what} · пост {folder.name}", fn)


def _video_tools(f, uid, songs):
    """32–35, 92. Обкладинка з кадру, обрізати, довжина під пісню, логотип, відео для Reels."""
    import videotools as vt

    ss = st.session_state
    video = f / "video.mp4"
    stt = vt.state(f)
    busy = jobs.busy_prefix(":" + f.name)
    with st.expander("🎬 Інструменти відео" + (" · змінено" if stt["orig"] else "")):
        if busy:
            st.caption("⏳ Відео зараз обробляється — кнопки повернуться, щойно закінчиться.")
            return
        got = vt.video_info(video)
        dur = got[0] if got else 0.0
        if dur <= 0:
            st.caption("Відео не читається — інструменти недоступні.")
            return
        t1, t2, t3, t4, t5 = st.tabs(["🖼 Обкладинка", "✂ Обрізати", "⏱ Довжина", "📱 Reels", "🎞 Альбом"])
        with t5:
            _album_tab(f, uid)
        with t1:
            c1, c2 = st.columns([1, 1.4])
            at = c2.slider("Кадр (секунда відео)", 0.0, max(0.1, round(dur - 0.1, 1)), value=round(dur / 3, 1),
                           step=0.1, key=f"vt_at_{uid}")
            img = _vt_frame(video, at)
            if img:
                c1.image(img, use_container_width=True)
            c2.caption("Квадратна обкладинка з цього кадру — для пісень цього поста (у Telegram — мініатюра пісні).")
            if c2.button("🖼 Зробити обкладинкою", key=f"vt_cov_{uid}", use_container_width=True):
                try:
                    vt.cover_from_video(f, at)
                    ss["queue_msg"] = ("ok", f"Пост №{f.name}: обкладинка — кадр {int(at) // 60}:{int(at) % 60:02d}.")
                except Exception as e:
                    ss["queue_msg"] = ("error", f"Обкладинку не зроблено: {e}")
                st.rerun()
            if stt["cover"] and c2.button("Прибрати свою обкладинку", key=f"vt_uncov_{uid}", use_container_width=True):
                vt.remove_cover(f)
                st.rerun()
        with t2:
            a, b = st.columns(2)
            start = a.number_input("Від, с", min_value=0.0, max_value=max(0.0, dur - 1), value=0.0, step=0.5,
                                   key=f"vt_s_{uid}")
            end = b.number_input("До, с", min_value=1.0, max_value=max(1.0, dur), value=max(1.0, dur), step=0.5,
                                 key=f"vt_e_{uid}")
            st.caption(f"Відео зараз {int(dur) // 60}:{int(dur) % 60:02d}. Лишиться {max(0.0, end - start):.1f} с. "
                       "Оригінал збережеться — його можна повернути.")
            if st.button("✂ Обрізати", key=f"vt_trim_{uid}", disabled=end - start < 1 or (start < 0.05 and end >= dur - 0.05)):
                _vt_start(f, "Обрізаю відео", lambda: vt.trim(f, start, end))
                st.rerun()
        with t3:
            sl = vt.song_length(f) if songs else 0.0
            opts = [15, 30, 60] + ([int(round(sl))] if sl >= 5 else [])
            labels = {15: "15 с", 30: "30 с", 60: "1 хв"}
            if sl >= 5:
                labels[int(round(sl))] = f"як пісня ({int(sl) // 60}:{int(sl) % 60:02d})"
            want = st.radio("Довжина", opts, format_func=labels.get, key=f"vt_len_{uid}", horizontal=True,
                            label_visibility="collapsed")
            st.caption("Довше відео — обріжеться; коротше — повториться по колу. Звук, узятий програмою з пісні, "
                       "ляже заново на всю довжину.")
            if st.button("⏱ Зробити такої довжини", key=f"vt_fit_{uid}", disabled=abs(dur - want) < 0.5):
                _vt_start(f, "Змінюю довжину відео", lambda: vt.fit_length(f, want))
                st.rerun()
        with t4:
            if not songs:
                st.caption("Потрібна пісня в пості.")
            else:
                secs = st.radio("Тривалість", [15, 30, 60], index=1, key=f"vt_rl_{uid}", horizontal=True,
                                format_func=lambda s_: f"{s_} с", label_visibility="collapsed")
                st.caption("Вертикальне 1080×1920: відео по центру на розмитому тлі, звук — приспів пісні, "
                           "назва пісні внизу. Для Reels, TikTok, YouTube Shorts.")
                if st.button("📱 Зробити відео для Reels", key=f"vt_reel_{uid}"):
                    _vt_start(f, "Роблю відео для Reels", lambda: str(vt.reels(f, secs)))
                    st.rerun()
                for rf in vt.reels_files(f)[-2:]:
                    st.download_button(f"⬇ {rf.name} ({rf.stat().st_size / 1e6:.1f} МБ)", data=rf.read_bytes(),
                                       file_name=rf.name, mime="video/mp4", key=f"vt_dl_{uid}_{rf.name}")
        bits = []
        circ = st.checkbox("⭕ Надіслати кругом (як відеоповідомлення)", value=stt["circle"], key=f"vt_circ_{uid}",
                           help="Квадрат по центру кадру, до 60 с. Підпис до відео піде окремим повідомленням.")
        if circ != stt["circle"]:
            vt.set_circle(f, circ)
            st.rerun()
        if vt.logo_file() is not None and not stt["logo"]:
            if st.button("🏷 Поставити логотип у кут", key=f"vt_logo_{uid}",
                         help="Логотип і його місце — Налаштування → Пости й розклад → «Логотип на відео»."):
                _vt_start(f, "Ставлю логотип", lambda: vt.add_logo(f, A.load()))
                st.rerun()
        elif stt["logo"]:
            bits.append("логотип стоїть")
        if stt["orig"]:
            if st.button("↩ Повернути відео як було", key=f"vt_undo_{uid}"):
                try:
                    with QUEUE_LOCK:
                        vt.restore(f)
                    ss["queue_msg"] = ("ok", f"Пост №{f.name}: відео повернуто як було.")
                except Exception as e:
                    ss["queue_msg"] = ("error", f"Не вдалося: {e}")
                st.rerun()
        if bits:
            st.caption(" · ".join(bits))


def _album_tab(f, uid):
    """47. Кілька відео одним альбомом (до 10): друге й далі — тут."""
    import sender
    import videotools as vt

    ss = st.session_state
    vids = sender.album_videos(f)
    st.caption("Кілька відео вийдуть одним альбомом (гортаються в одному дописі), підпис — під першим. До 10 відео."
               + (f" Зараз в альбомі: {len(vids)}." if len(vids) > 1 else ""))
    for v in vids[1:]:
        a, b = st.columns([4, 1])
        a.caption(f"🎞 {v.name} · {v.stat().st_size / 1e6:.1f} МБ")
        if b.button("✕", key=f"alb_rm_{uid}_{v.name}", help="Прибрати з альбому (у кошик)"):
            try:
                vt.album_remove(f, v.name)
            except Exception as e:
                ss["queue_msg"] = ("error", f"Не вдалося: {e}")
            st.rerun()
    if len(vids) >= sender.ALBUM_MAX:
        return
    try:
        free = library.free_files()[0][:200]
    except Exception:
        free = []
    if free:
        c1, c2 = st.columns([3, 1])
        opts = [""] + [v["rel"] for v in free]
        pick = c1.selectbox("Відео з папки", opts, key=f"alb_pick_{uid}", label_visibility="collapsed",
                            format_func=lambda r: _Path(r).name if r else "＋ Відео з папки video…")
        if c2.button("Додати", key=f"alb_add_{uid}", disabled=not pick, use_container_width=True):
            try:
                with QUEUE_LOCK:
                    name = vt.album_add(f, library.BASE / pick, move=True)
                library.invalidate()
                ss["queue_msg"] = ("ok", f"Пост №{f.name}: в альбом додано {name}.")
            except Exception as e:
                ss["queue_msg"] = ("error", f"Не вдалося додати: {e}")
            st.rerun()
    up = st.file_uploader("Або завантаж відео", type=["mp4"], key=f"alb_up_{uid}_{ss.get('alb_n', 0)}")
    if up is not None:
        try:
            with QUEUE_LOCK:
                name = vt.album_add(f, up.getbuffer())
            ss["queue_msg"] = ("ok", f"Пост №{f.name}: в альбом додано {name}.")
        except Exception as e:
            ss["queue_msg"] = ("error", f"Не вдалося додати: {e}")
        ss["alb_n"] = ss.get("alb_n", 0) + 1
        st.rerun()


def _drop_zone():
    """Перетягни на сторінку черги відео й пісні — пост створюється сам (у кінці черги)."""
    ss = st.session_state
    n = ss.get("drop_n", 0)
    files = st.file_uploader(
        "➕ Перетягни сюди відео (mp4) і 1–2 пісні (mp3) — пост створиться сам",
        type=["mp4", "mp3"], accept_multiple_files=True, key=f"drop_{n}",
        help="Одне відео + до двох пісень = один пост у кінці черги. Час можна поставити в його картці "
             "або кнопкою «🧩 Заповнити порожні дні».",
    ) or []
    if not files:
        return
    vids = [f for f in files if f.name.lower().endswith(".mp4")]
    songs = [f for f in files if f.name.lower().endswith(".mp3")]
    if len(vids) > 1 or len(songs) > 2:
        st.warning("Для одного поста — одне відео і до двох пісень. Прибери зайве або скористайся «Пакетно».")
        return
    when = None
    if S["drop_auto_time"]:
        when = next(iter(make_slots(1, date.today(), S["default_times"], scheduled_times())), None)
    with QUEUE_LOCK:
        folder = next_free_name()
        folder.mkdir(parents=True)
        if vids:
            (folder / "video.mp4").write_bytes(vids[0].getbuffer())
        errs = []
        for i, sf in enumerate(songs, 1):
            path = folder / f"song{i}.mp3"
            path.write_bytes(sf.getbuffer())
            _, err = tagger.process(path, sf.name)
            if err:
                errs.append(f"теги: {err}")
        if when:
            set_schedule(folder, when)
    sound = None
    if vids and songs:
        import videosound

        sound = videosound.ensure(folder, S)
        if sound:
            errs.append(f"🔊 відео було без звуку — додано {sound}")
    ss["drop_n"] = n + 1  # новий ключ — поле очищається, і той самий файл не створить другий пост
    ss["queue_msg"] = ("ok", f"Пост №{folder.name} створено з перетягнутих файлів"
                       + (f", вийде {fmt_dt(when)}." if when else " (без часу).")
                       + (" " + "; ".join(errs) if errs else ""))
    st.rerun()


def _use_template(uid, cap_key):
    """Вибір шаблону підпису: текст іде в поле підпису (зберегти — кнопкою форми)."""
    tpl = st.session_state.get(f"tpl_{uid}") or ""
    if tpl:
        st.session_state[cap_key] = tpl
        st.session_state[f"tpl_{uid}"] = ""


def _use_slot(dt):
    """Кнопка «Найближчий вільний слот»: підставляє дату й час у форму нового поста."""
    st.session_state["new_sched"] = True
    st.session_state["new_date"] = dt.date()
    st.session_state["new_time"] = dt.time().replace(second=0, microsecond=0)


def _file_size(f):
    size = getattr(f, "size", None)
    return f" · {human_size(size)}" if isinstance(size, int) else ""


def post_files_text(folder):
    names = [
        p.name for p in sorted(folder.iterdir())
        if p.name not in ("schedule.txt", "last_error.txt", "sent.json", "target.txt", "spotify.txt", "tiktok.txt",
                          "passport.json", "attempts.txt", "msgs.json", "views.json", "holiday.txt", "circle.txt")
        and not p.name.startswith(".")
    ]
    return ", ".join(names)


# =====================================================================
#  СТОРІНКИ
# =====================================================================
# ---------- Новий пост ----------
def _tg_column():
    """Відкладені в Telegram — правий стовпчик сторінки «Черга»."""
    st.markdown('<div class="sec-label">☁ Відкладені в Telegram — вийдуть самі, навіть з вимкненим ПК</div>', unsafe_allow_html=True)

    if not ok_tg:
        st.caption(f"Telegram-акаунт не підключено: {tg_msg}")
        with st.expander("Як підключити (один раз) — потрібен акаунт Telegram, не бот"):
            st.markdown(
                """
1. Зайди на **my.telegram.org** → *API development tools* → створи додаток і скопіюй `api_id` та `api_hash`.
2. У терміналі: `python -m pip install telethon hachoir`
3. Впиши `API_ID` та `API_HASH` у файл **tg_config.py**.
4. У терміналі в папці проєкту: `python login.py` (введеш номер телефону, код з Telegram і пароль 2FA, якщо є).
5. Перезапусти панель.
"""
            )
    else:
        if st.button("🔄 Скільки відкладених зараз у каналі"):
            try:
                st.info(f"У каналі відкладених повідомлень: {tg_schedule.remote_count()} із 100.")
            except tg_schedule.TgError as e:
                st.error(f"Помилка: {e}")

        @auto_refresh(30)
        def render_tg_items():
            tg_schedule.archive_past()  # опубліковані зникають зі списку
            items = tg_schedule.list_scheduled()
            now_ = datetime.now()
            if not items:
                st.markdown(
                    ui.empty("◌", "У Telegram поки нічого",
                             "Пости з часом можна передати сюди з черги ліворуч — тоді вони вийдуть навіть з вимкненим ПК."),
                    unsafe_allow_html=True,
                )
                return
            future = [dt for _, dt, _ in items if dt >= now_]
            summary = [ui.mini("у Telegram", len(items)), ui.mini("повідомлень", sum(len(ids) for _, _, ids in items))]
            if future:
                summary.append(ui.mini("найближчий", esc(fmt_dt(min(future))), "good"))
                summary.append(ui.mini("останній", esc(fmt_dt(max(future)))))
            st.markdown(ui.minis(summary), unsafe_allow_html=True)

            import tgview

            st.caption("Так вони виглядатимуть у каналі. Натисни на відео чи пісню — заграє.")
            last = None
            with tgview.feed("tg"):
                for f, dt, ids in items:
                    key_s = dt.strftime("%Y%m%d%H%M")
                    label = tgview.day_label(dt.date(), now_.date())
                    if label != last:
                        tgview.date_sep(label)
                        last = label
                    late = dt < now_
                    tgview.post(f, key=f"tgs_{f.name}_{key_s}", when=dt, status="warn" if late else "ok",
                                note=("час настав — мав уже вийти" if late else f"у Telegram · повідомлень: {len(ids)}"))
                    with st.container(key=f"tgact_s_{f.name}_{key_s}"):
                        c1, c2 = st.columns([1, 1.4])
                        if not late:
                            box = c1.popover("🕒 " + dt.strftime("%d.%m %H:%M"), use_container_width=True)
                            with box:
                                nd = st.date_input("Нова дата", value=dt.date(), min_value=date.today(),
                                                   key=f"tgd_{f.name}_{key_s}")
                                nt = st.time_input("Новий час", value=dt.time(), key=f"tgt_{f.name}_{key_s}")
                                if st.button("Змінити час", key=f"tgr_{f.name}_{key_s}", type="primary",
                                             use_container_width=True):
                                    with st.spinner("Змінюю час у Telegram..."):
                                        try:
                                            tg_schedule.reschedule_post(f, datetime.combine(nd, nt))
                                            st.session_state["queue_msg"] = (
                                                "ok", f"Час змінено: {fmt_full(datetime.combine(nd, nt))}.")
                                        except tg_schedule.TgError as e:
                                            st.session_state["queue_msg"] = ("error", f"Не вдалося змінити час: {e}")
                                    st.rerun()
                        if c2.button("↩ Повернути в чергу", key=f"tgc_{f.name}", use_container_width=True,
                                     help="Скасувати в Telegram і повернути пост у чергу програми"):
                            try:
                                tg_schedule.cancel_post(f)
                                st.session_state["queue_msg"] = ("ok", "Пост повернуто в чергу.")
                            except tg_schedule.TgError as e:
                                st.session_state["queue_msg"] = ("error", f"Не вдалося скасувати: {e}")
                            st.rerun()

        render_tg_items()



if page in studio_style.PAGES:  # вигляд «як у Пакетно»: аркуш на всю ширину, щільні панелі, пласкі кнопки
    st.markdown(studio_style.MARK, unsafe_allow_html=True)

if page == "today":
    import today_page

    page_header("Сьогодні", "Наступний пост, що потребує уваги, і на скільки вистачить контенту.")
    today_page.render(S, send_folder, SendError)

elif page == "new":
    import new_page

    page_header("Новий пост", "Файли → підпис → час. Чернетка зберігається сама.")
    new_page.render(S)

# ---------- Пакетне планування ----------
elif page == "batch":
    page_header("Пакетно", "Багато постів із папок за раз — з часом публікації.")

    if "batch_src" not in st.session_state:  # є файли в папках -> одразу пропозиції
        try:
            _lib0 = library.scan()
            _has = _lib0["videos"] or _lib0["songs"]  # є файли в папках -> одразу пропозиції
            st.session_state["batch_src"] = "lib" if _has else "upload"
        except Exception:
            st.session_state["batch_src"] = "upload"
    _studio = _view("batch", "lib_ui") == "studio"
    with st.container(key="bt_head"):  # джерело файлів угорі; новий / старий вигляд — у Налаштуваннях
        st.radio(
            "Звідки файли",
            ["lib", "upload"],
            format_func={"lib": "🤖 Пропозиції з папок на ПК", "upload": "⬆ Завантажити файли"}.get,
            key="batch_src",
            horizontal=True,
            label_visibility="collapsed",
        )
    if st.session_state["batch_src"] == "lib":
        if _studio:
            import batchstudio_ui

            batchstudio_ui.render(S, ok_tg=ok_tg)
        else:
            library_page.render(S, ok_tg=ok_tg, tg_schedule=tg_schedule)
    else:

        n = st.session_state.setdefault("batch_n", 0)
        seed = st.session_state.setdefault("batch_seed", 1)

        if "batch_msg" in st.session_state:
            st.success(st.session_state.pop("batch_msg"))

        st.markdown(
            ui.step(1, "Файли", "Закинь одразу все: відео й пісні самі розкладуться по постах за порядком назв."),
            unsafe_allow_html=True,
        )
        c_left, c_right = st.columns(2)
        with c_left:
            b_videos = st.file_uploader(
                "Відео (mp4)",
                type=["mp4"],
                accept_multiple_files=True,
                key=f"b_videos_{n}",
            )
        with c_right:
            b_songs = st.file_uploader(
                "Пісні (mp3)",
                type=["mp3"],
                accept_multiple_files=True,
                key=f"b_songs_{n}",
            )
        if b_songs:
            tag_hint()

        st.markdown(ui.step(2, "Параметри", "Скільки пісень у пості та коли публікувати."), unsafe_allow_html=True)
        with st.container(border=True):
            o_left, o_right = st.columns(2)
            with o_left:
                per_post = st.radio(
                    "Пісень у кожному пості", [1, 2], index=0 if A.batch_per(S) == 1 else 1, horizontal=True
                )
            with o_right:
                shuffle = st.checkbox("Перемішати пісні (інакше порядок за назвами файлів)")
                if shuffle and st.button("🔀 Перемішати ще раз"):
                    st.session_state["batch_seed"] = random.random()
                    st.rerun()

            b_target = target_ui.picker("b_target")
            use_sched = st.checkbox("Призначити час публікації", value=True, key="b_use_sched")
            sched_times = []
            start_day = date.today()
            push_after = False
            if use_sched:
                s_left, s_right = st.columns(2)
                start_day = s_left.date_input(
                    "Починаючи з дати", value=date.today(), min_value=date.today(), key="b_start"
                )
                sched_times = s_right.multiselect(
                    "Час публікації щодня (скільки часів, стільки постів на день)",
                    TIME_OPTIONS,
                    default=S["default_times"],
                    key="b_times",
                )
                if not sched_times:
                    st.warning("Обери хоча б один час.")
                st.caption(
                    "Уже зайняті часи в черзі пропускаються. Автопублікація працює, поки комп'ютер "
                    "увімкнений і панель відкрита."
                )
                if ok_tg:
                    push_after = st.checkbox(
                        "☁️ Одразу передати в Telegram (пости вийдуть самі, навіть коли ноутбук "
                        "вимкнений; завантаження може зайняти час)",
                        key="b_push",
                    )

        vids = sorted(b_videos, key=lambda f: natural_key(f.name))
        sngs = sorted(b_songs, key=lambda f: natural_key(f.name))
        if shuffle:
            random.Random(seed).shuffle(sngs)

        plan = []
        n_posts = max(len(vids), -(-len(sngs) // per_post))
        for i in range(n_posts):
            v = vids[i] if i < len(vids) else None
            s = sngs[i * per_post:(i + 1) * per_post]
            plan.append((v, s))

        if vids or sngs:
            for w in stats.check_uploads(vids, sngs):
                st.warning(w)

        slots = []
        if plan and use_sched and sched_times:
            slots = make_slots(len(plan), start_day, sched_times, scheduled_times())

        st.markdown(ui.step(3, "План", "Так будуть створені пости. Перевір і підтверди."), unsafe_allow_html=True)
        if not plan:
            st.markdown(ui.empty("◌", "Плану ще немає", "Додай відео й пісні вище: тут з'явиться список постів із часом."), unsafe_allow_html=True)
        else:
            start = int(next_id())
            summary = [ui.mini("постів", len(plan)), ui.mini("відео", len(vids)), ui.mini("пісень", len(sngs))]
            if slots:
                summary.append(ui.mini("перший", esc(fmt_dt(slots[0])), "good"))
                summary.append(ui.mini("останній", esc(fmt_dt(slots[-1]))))
                summary.append(ui.mini("днів", (slots[-1].date() - slots[0].date()).days + 1))
            st.markdown(ui.minis(summary), unsafe_allow_html=True)
            rows = []
            for i, (v, s) in enumerate(plan):
                row = {
                    "Пост": f"{start + i:03d}",
                    "Відео": v.name if v else "—",
                    "Пісні": ", ".join(x.name for x in s) if s else "—",
                }
                if use_sched:
                    row["Час"] = fmt_full(slots[i]) if i < len(slots) else "—"
                rows.append(row)
            st.table(rows)

            if any(v is None for v, _ in plan):
                st.warning("Пісень більше, ніж відео: деякі пости будуть без відео.")
            if any(not s for _, s in plan):
                st.warning("Відео більше, ніж пісень: деякі пости будуть без пісень.")
            if any(v is not None and 0 < len(s) < per_post for v, s in plan):
                st.info("В останньому пості пісень менше, ніж обрано.")

            if st.button("✅ Створити пости в черзі", type="primary", use_container_width=True):
                created = []
                tag_errors = []
                n_push = min(len(plan), len(slots)) if (push_after and slots) else 0
                tg_note = ""
                with progress.chain("Створюю пости", total=len(plan) * 2 + n_push) as step:
                    to_tag = []
                    # під блокуванням лише копіюємо файли: планувальник не чекає, поки обробляються теги
                    with QUEUE_LOCK:
                        # номер беремо заново: поки ти дивився план, пост міг вийти
                        start = int(next_id())
                        for i, (v, s) in enumerate(plan):
                            folder = QUEUE / f"{start + i:03d}"
                            step(f"📁 Пост {folder.name}: копіюю файли")
                            folder.mkdir(parents=True)
                            if v:
                                (folder / "video.mp4").write_bytes(v.getbuffer())
                            for j, sg in enumerate(s, 1):
                                song_file = folder / f"song{j}.mp3"
                                song_file.write_bytes(sg.getbuffer())
                                to_tag.append((post_uid(folder), song_file.name, sg.name))
                            if i < len(slots):
                                set_schedule(folder, slots[i])
                            set_target(folder, b_target)
                            created.append(post_uid(folder))
                    for k, uid in enumerate(created):
                        step(f"🎵 Обробляю пісні ({k + 1} з {len(created)})")
                        folder = find_by_uid(uid)
                        for _, song_name, orig in [t for t in to_tag if t[0] == uid]:
                            if folder is not None:
                                _, err = tagger.process(folder / song_name, orig)
                                if err:
                                    tag_errors.append(err)

                    if n_push:
                        sent, bad = 0, []
                        for i in range(n_push):
                            folder = find_by_uid(created[i])
                            if folder is None:
                                bad.append(f"{start + i:03d}: пост уже не в черзі")
                                continue
                            step(f"☁️ Передаю в Telegram пост {folder.name}")
                            try:
                                tg_schedule.push_post(folder, slots[i], renumber=False)
                                sent += 1
                            except tg_schedule.TgError as e:
                                bad.append(f"{folder.name}: {e}")
                        renumber_queue()
                        tg_note = f" У Telegram передано постів: {sent}."
                        if bad:
                            tg_note += " Не передано (лишились у черзі): " + "; ".join(bad)
                    step.done(f"Додано постів: {len(plan)}")

                msg = f"Готово! Додано постів у чергу: {len(plan)}" + (" (у тестовий канал)" if b_target == "test" else "")
                if slots:
                    msg += f". Перший вийде {fmt_full(slots[0])}, останній {fmt_full(slots[-1])}."
                msg += tg_note
                if tag_errors:
                    msg += " Не вдалося обробити теги (пісні додано як є): " + "; ".join(tag_errors)
                st.session_state["batch_msg"] = msg
                st.session_state["batch_n"] = n + 1  # очищає завантажувачі
                st.rerun()

# ---------- Черга ----------
elif page == "queue" and _view("queue", "q_ui") == "studio":
    import queuestudio

    page_header("Черга", "Усі пости — і в черзі програми, і відкладені в Telegram — за днями. Клік — відео, пісні, підпис і час.")
    flash()
    jobs.render(st)
    st.caption("↑ ↓ — по списку · ▶ на кадрі — переглянути відео · підпис і час змінюються прямо тут")
    queuestudio.render(S, ok_tg=ok_tg)

elif page == "queue":
    page_header("Черга", "Ліворуч — черга програми, праворуч — відкладене прямо в Telegram.")
    flash()
    jobs.render(st)
    # два стовпці без st.columns (у картках черги свої колонки, а Streamlit не дає вкладати їх глибше):
    # контейнери стають поруч завдяки CSS (.st-key-qsplit)
    _qsplit = st.container(key="qsplit")
    _qsplit.__enter__()
    _qcol = st.container(key="qmain")
    _qcol.__enter__()  # уся черга — у лівому стовпці

    folders = list_queue()
    now = datetime.now()
    with_time = [f for f in folders if get_schedule(f)]
    n_err = len([f for f in folders if get_error(f)])
    n_late = len([f for f in with_time if get_schedule(f) < now])

    if not folders:
        st.markdown(
            ui.empty("◌", "Черга порожня", "Найшвидше — скласти пости на тиждень з файлів у папках."),
            unsafe_allow_html=True,
        )
        _e1, _e2, _e3 = st.columns([1, 1.4, 1])
        _e2.button("⚡ Усе на тиждень", key="empty_week", type="primary", use_container_width=True,
                   on_click=_go_page, args=("batch",))
    else:
        st.markdown(
            ui.minis([
                ui.mini("у черзі", len(folders)),
                ui.mini("з часом", len(with_time), "good" if with_time else ""),
                ui.mini("без часу", len(folders) - len(with_time), "warn" if len(folders) > len(with_time) else ""),
                ui.mini("з помилкою", n_err, "bad" if n_err else ""),
                ui.mini("прострочено", n_late, "bad" if n_late else ""),
            ]),
            unsafe_allow_html=True,
        )
    with st.expander("➕ Додати пост перетягуванням файлів", expanded=not folders):
        _drop_zone()
    todo_items = queue_extras.todo(S, now)
    if todo_items:
        with st.expander(f"🔔 Що варто зробити · {len(todo_items)}", expanded=any(t == "bad" for _, _, t in todo_items)):
            st.markdown(
                '<div class="todo">' + "".join(
                    f'<div class="{tone}"><b>{ui.esc(icon)}</b><span>{ui.esc(text)}</span></div>'
                    for icon, text, tone in todo_items
                ) + "</div>",
                unsafe_allow_html=True,
            )

    if with_time and ok_tg:
        if st.button(f"☁️ Передати заплановані в Telegram ({len(with_time)})", type="primary"):
            sent, bad = [], []
            bar = st.progress(0.0, text="Передаю в Telegram...")
            targets = [(post_uid(f), f.name) for f in with_time]
            for k, (uid, name) in enumerate(targets):
                f = find_by_uid(uid)
                dt = get_schedule(f) if f else None
                if dt is None:
                    bad.append(f"пост {name}: уже не в черзі або без часу")
                    bar.progress((k + 1) / len(targets), text="Передаю в Telegram...")
                    continue
                try:
                    tg_schedule.push_post(f, dt, renumber=False)
                    sent.append(f"{f.name} → {fmt_full(dt)}")
                except tg_schedule.TgError as e:
                    bad.append(f"пост {f.name}: {e}")
                bar.progress((k + 1) / len(with_time), text="Передаю в Telegram...")
            renumber_queue()
            text = f"Передано в Telegram: {len(sent)}."
            if bad:
                text += " Не передано: " + "; ".join(bad)
            st.session_state["queue_msg"] = ("ok" if sent else "error", text)
            st.rerun()
    elif with_time and not ok_tg:
        st.caption(f"☁️ Відкладені пости Telegram не налаштовані: {tg_msg}")

    if folders:
        with st.expander("🗓 Інструменти черги: розставити або зсунути час"):
            t_left, t_right = st.columns(2, gap="large")
            with t_left:
                st.markdown(ui.step(1, "Розставити час заново", "За порядком черги, у вільні слоти."), unsafe_allow_html=True)
                rs_date = st.date_input(
                    "Починаючи з дати", value=date.today(), min_value=date.today(), key="rs_date"
                )
                rs_times = st.multiselect(
                    "Час публікації щодня",
                    TIME_OPTIONS,
                    default=S["default_times"],
                    key="rs_times",
                    placeholder="Обери час…",
                )
                only_free = st.checkbox("Тільки пости без часу", key="rs_only_free")
                if st.button("Розставити час", key="rs_go", use_container_width=True):
                    if not rs_times:
                        st.error("Обери хоча б один час.")
                    else:
                        targets = [f for f in folders if not (only_free and get_schedule(f))]
                        taken = {dt for _, dt, _ in tg_schedule.list_scheduled()} if tg_schedule else set()
                        if only_free:
                            taken |= {get_schedule(f) for f in folders if get_schedule(f)}
                        slots = make_slots(len(targets), rs_date, rs_times, taken)
                        with QUEUE_LOCK:
                            for f, dt in zip(targets, slots):
                                set_schedule(f, dt)
                        st.session_state["queue_msg"] = (
                            "ok",
                            f"Час розставлено для постів: {min(len(targets), len(slots))}.",
                        )
                        st.rerun()

            with t_right:
                st.markdown(ui.step(2, "Зсунути час усіх запланованих", "Усе разом, на однакову відстань."), unsafe_allow_html=True)
                z1, z2 = st.columns(2)
                amount = z1.number_input("На скільки", min_value=1, max_value=999, value=1, key="sh_amount")
                unit = z2.selectbox("Одиниця", ["хвилин", "годин", "днів"], index=1, key="sh_unit")
                delta = {
                    "хвилин": timedelta(minutes=int(amount)),
                    "годин": timedelta(hours=int(amount)),
                    "днів": timedelta(days=int(amount)),
                }[unit]
                b1, b2 = st.columns(2)
                for label, sign, key in (("⏪ Раніше", -1, "sh_earlier"), ("⏩ Пізніше", 1, "sh_later")):
                    if (b1 if sign == -1 else b2).button(
                        label, key=key, disabled=not with_time, use_container_width=True
                    ):
                        with QUEUE_LOCK:
                            for f in with_time:
                                cur_dt = get_schedule(f)
                                if cur_dt:
                                    set_schedule(f, cur_dt + sign * delta)
                        st.session_state["queue_msg"] = (
                            "ok",
                            f"Час зсунуто для постів: {len(with_time)}.",
                        )
                        st.rerun()

    SEG = {"off": "▴ Згорнути", "time": "◷ Час", "view": "▶ Перегляд", "edit": "✎ Підпис і теги"}
    TOOL = {"now": ("▶ Зараз", "Опублікувати цей пост просто зараз"), "up": ("↑", "Підняти вище в черзі"),
            "down": ("↓", "Опустити нижче в черзі"), "del": ("✕", "Видалити пост"),
            "back": ("↩", "Повернути файли в папки video і music (для майбутніх публікацій)")}
    SEG_HELP = None
    if S["icon_tools"]:  # компактні картки: лише іконки, підписи — при наведенні
        TOOL["now"] = ("▶", "Опублікувати цей пост просто зараз")
        SEG = {"off": "▴", "time": "◷", "view": "👁", "edit": "✎"}
        SEG_HELP = "▴ згорнути · ◷ час і канал · 👁 перегляд · ✎ підпис і теги"

    Q_STEP = 15  # скільки карток малювати одразу: велика черга не гальмує сторінку
    QVIEWS = {"tg": "💬 Як у Telegram", "cards": "▦ Картки", "list": "☰ Список", "week": "▤ Тиждень"}
    TOOL_LONG = {"up": "↑ Вище в черзі", "down": "↓ Нижче в черзі", "del": "✕ У кошик", "back": "↩ Повернути файли в папки"}

    def _queue_list():
        """Список постів. Це «фрагмент»: перемикання розділів картки, підтвердження тощо
        перемальовують лише список, а не всю сторінку — тому без блимання."""
        folders = list_queue()
        now = datetime.now()
        show = max(Q_STEP, int(st.session_state.get("q_show", Q_STEP)))
        if not folders:
            return
        _undo_bar()
        ss = st.session_state
        if not A.load_state().get("q_tg_mig"):  # новий головний вигляд черги — як у Telegram (раз)
            A.put(q_view="tg")
            A.put_state(q_tg_mig=True)
            if "q_view_w" not in ss:
                ss["q_view_w"] = "tg"
        if ss.get("q_view_w") not in QVIEWS:
            ss["q_view_w"] = S["q_view"] if S["q_view"] in QVIEWS else "tg"
        if ss.get("q_filter") not in queue_extras.FILTERS:
            ss["q_filter"] = "all"
        s1, s2 = st.columns([2.2, 1.3])
        s1.text_input("Пошук у черзі", key="q_search", placeholder="🔎 Назва пісні, виконавець, номер поста…",
                      label_visibility="collapsed")
        s2.radio("Вигляд", list(QVIEWS), format_func=QVIEWS.get, key="q_view_w", horizontal=True,
                 label_visibility="collapsed", on_change=lambda: A.put(q_view=st.session_state["q_view_w"]),
                 help="Картки — усе про пост; Список — рядок на пост і перегляд праворуч; Тиждень — календар.")
        qv = ss["q_view_w"]
        if qv == "week":
            _week_view(folders, now)
            return
        st.radio("Фільтр", list(queue_extras.FILTERS), format_func=queue_extras.FILTERS.get, key="q_filter",
                 horizontal=True, label_visibility="collapsed")
        q_text, q_flt = ss.get("q_search", ""), ss.get("q_filter", "all")
        view = [f for f in folders if queue_extras.matches(f, q_text, q_flt, now)]
        if len(view) != len(folders):
            st.caption(f"Знайдено {len(view)} з {len(folders)}.")
        if not view:
            st.markdown(ui.empty("⌕", "Нічого не знайдено", "Зміни пошук або фільтр."), unsafe_allow_html=True)
            return
        if qv == "list":
            _list_view(view, now)
            return
        if qv == "tg":
            _tg_view(view, folders, now, show)
            return
        if st.button(f"☑ Вибрати всі ({len(view)})", key="q_all", disabled=not view,
                     help="Позначити всі показані пости — далі зсунути, змінити канал тощо. "
                          "Напр.: фільтр «Сьогодні» + «Вибрати всі» + «Зсунути на 60 хв»."):
            for f in view:  # картки ще не намальовані — галочки ставити можна
                st.session_state[f"sel_{post_uid(f)}"] = True
        _bulk_bar(folders, view)
        prev_day = "-"
        for f in view[:show]:
            if not f.is_dir():  # пост щойно прибрали (у кошик / в папки) — пропускаємо
                continue
            i = folders.index(f)
            files = post_files_text(f)
            cur = get_schedule(f)
            cur_key = cur.strftime("%Y%m%d%H%M") if cur else "none"
            # Ключі кнопок прив'язані до самого поста, а не до номера: якщо черга
            # перенумерувалась між показом сторінки й кліком, клік не влучить у сусіда.
            uid = post_uid(f)
            kd, kt = f"d_{uid}_{cur_key}", f"t_{uid}_{cur_key}"
            err = get_error(f)
            pills = [ui.when_pill(cur, now)]
            f_target = get_target(f)
            if target_ui.pill(f_target):
                pills.append(target_ui.pill(f_target) if target_ui.has_test() else ("🧪 тестовий канал не вказано!", "bad"))
            if err:
                pills.append(("помилка відправки", "bad"))
            if queue_extras.has_8d(f):
                pills.append(("🌀 8D", "accent"))
            try:
                vsize = (f / "video.mp4").stat().st_size
                if vsize > 49 * 1024 ** 2:
                    pills.append((f"відео {human_size(vsize)}: понад ліміт бота", "warn"))
            except OSError:
                pass
            checks = queue_extras.preflight(f, S) if cur is None or cur <= now + timedelta(days=7) else []
            n_bad = sum(1 for lvl, _ in checks if lvl == "bad")
            if n_bad:
                pills.append((f"🧪 перевірка: {n_bad} проблем(и) — див. «▶ Перегляд»", "bad"))

            day_key = cur.date() if cur else None
            if day_key != prev_day:  # пости згруповано за днями: «Сьогодні», «Завтра», «пт 12.12», «Без часу»
                st.markdown(f'<div class="q-day">{esc(day_label(cur, now))}</div>', unsafe_allow_html=True)
                prev_day = day_key
            with st.container(border=True):
                h_info, h_tools = _cols([3.2, 1.8])
                with h_info:
                    st.markdown(ui.post_head(f.name, stats.summary(f), files, pills,
                                             cover=queue_extras.cover_uri(f) if S["queue_covers"] else "",
                                             state=post_state(f, cur, now), compact=True),
                                unsafe_allow_html=True)
                    st.checkbox("Вибрати", key=f"sel_{uid}", help="Для масових дій: зсунути час, канал, у папки, у кошик.")
                with h_tools:
                    order = S["post_order"]
                    pop = getattr(st, "popover", None)
                    if pop is not None:  # часте — видно, рідкісне (вгору/вниз, у папки, видалити) — у «⋯»
                        c_now, c_more = st.columns([1.6, 1])
                        rare = [k for k in order if k != "now"]
                        cols = [c_now] + [None] * len(rare)
                        order = ["now"] + rare
                        try:
                            more_box = c_more.popover("⋯", use_container_width=True, help="Ще дії з постом")
                        except TypeError:
                            more_box = c_more.popover("⋯")
                    else:
                        cols, more_box = st.columns(len(order)), None
                    for col, key in zip(cols, order):
                        if col is None:
                            col = more_box
                        label, tip = TOOL[key]
                        if more_box is not None and col is more_box and key in TOOL_LONG:
                            label = TOOL_LONG[key]
                        if key == "now":
                            col.button(label, key=f"post{uid}", help=tip, on_click=_ask, args=(uid, "now"), use_container_width=True)
                        elif key == "up":
                            if col.button(label, key=f"up{uid}", help=tip, disabled=(i == 0), use_container_width=True):
                                other = post_uid(folders[i - 1])
                                swap(f, folders[i - 1])
                                _undo_set(f"Пост {f.name} піднято вище.", "swap", (uid, other))
                                st.rerun()
                        elif key == "down":
                            if col.button(label, key=f"down{uid}", help=tip, disabled=(i == len(folders) - 1), use_container_width=True):
                                other = post_uid(folders[i + 1])
                                swap(f, folders[i + 1])
                                _undo_set(f"Пост {f.name} опущено нижче.", "swap", (uid, other))
                                st.rerun()
                        elif key == "del":  # у кошик одразу: є «Скасувати» на 10 с і кошик на 7 днів — питати не треба
                            col.button(label, key=f"del{uid}", help=tip + " (у кошик, можна скасувати)",
                                       on_click=_del_now, args=(uid,), use_container_width=True)
                        elif key == "back":
                            col.button(label, key=f"back{uid}", help=tip, on_click=_ask, args=(uid, "back"), use_container_width=True)
                    if more_box is not None:  # 87: паспорт поста
                        more_box.button("ℹ Паспорт поста", key=f"pass{uid}", use_container_width=True,
                                        on_click=lambda k=f"show_pass_{uid}": st.session_state.update({k: not st.session_state.get(k)}),
                                        help="Звідки файли й що з постом відбувалось.")
                    if more_box is not None and queue_extras.can_add_8d(f):  # 72: 8D прямо з картки
                        busy8 = jobs.busy(f"8d_{f.name}")
                        if more_box.button("⏳ Роблю 8D…" if busy8 else "🌀 Додати 8D-версію", key=f"add8d{uid}",
                                           disabled=busy8, use_container_width=True,
                                           help="Друга пісня поста — 8D-версія першої (за хвилину-дві, у фоні)."):
                            jobs.start(f"8d_{f.name}", f"8D для поста {f.name}",
                                       lambda f=f: queue_extras.add_8d(f, A.load()))
                            st.rerun()

                if st.session_state.get(f"show_pass_{uid}"):
                    import passport

                    st.markdown(passport.html(f), unsafe_allow_html=True)
                if err:
                    import humanize

                    humanize.show(st, err, prefix="Пост не вийшов. ")
                    st.caption(f"Програма спробує ще раз через {S['retry_minutes']} хв "
                               "(частина повідомлень могла вже піти в канал).")
                    fixes = queue_extras.fix_actions(err)
                    for col, (action, label) in zip(st.columns(len(fixes)), fixes):
                        col.button(label, key=f"fix_{action}_{uid}", on_click=_fix_error, args=(uid, action),
                                   use_container_width=True)

                asking = st.session_state.get(f"ask_{uid}")
                if asking == "busy":
                    st.warning("Відео цього поста ще стискається у фоні — публікувати, видаляти чи повертати "
                               "можна, щойно воно закінчиться (кілька хвилин).")
                    st.button("Зрозуміло", key=f"busy_ok_{uid}", on_click=_unask, args=(uid,))
                elif asking == "now":
                    st.warning(f"Опублікувати пост {f.name} у {botconfig.target_name(f_target)} просто зараз? Це не можна скасувати.")
                    y1, y2 = st.columns(2)
                    if y1.button("Так, опублікувати", key=f"yes_now_{uid}", type="primary", use_container_width=True):
                        _unask(uid)
                        n_files = len(list(f.glob("*.mp3"))) + (f / "video.mp4").exists() + 1
                        try:
                            with progress.chain(f"Публікую пост {f.name}", total=n_files) as step:
                                send_folder(f, on_step=step)
                            st.session_state["queue_msg"] = ("ok", f"Пост {f.name} опубліковано!")
                        except SendError as e:
                            import humanize

                            st.session_state["queue_msg"] = ("error", "Не вдалося опублікувати. " + " ".join(humanize.explain(e)))
                        st.rerun()
                    y2.button("Скасувати", key=f"no_now_{uid}", on_click=_unask, args=(uid,), use_container_width=True)
                elif asking == "back":
                    plan = library.return_plan(f)
                    dups = [x for x in plan if x["dup"]]
                    d8s = [x for x in plan if x.get("is8d")]
                    rest = [x for x in plan if not x["dup"] and not x.get("is8d")]
                    where = {"video": "🎬", "song": "🎵"}
                    rows = [(f"{where[x['kind']]} {x['src'].name}", f"→ {x['dest'].parent.name}/{x['dest'].name}")
                            for x in rest]
                    rows += [(f"{where[x['kind']]} {x['src'].name}", f"уже є: {x['dup']}") for x in dups]
                    rows += [(f"🌀 {x['src'].name}", "8D-версія — буде видалена") for x in d8s]
                    if not plan:
                        st.warning(f"У пості {f.name} немає файлів, які можна повернути.")
                    elif dups:
                        st.warning(
                            f"Пост {f.name}: " + ("усі файли вже лежать у папках" if not rest else
                                                  f"у папках уже є {len(dups)} з {len(plan)} файлів")
                            + ". Однакові копії з поста не потрібні — їх можна видалити повністю."
                        )
                    elif not rest:
                        st.warning(f"У пості {f.name} лише 8D-версії — у папки повертати нічого. Пост можна видалити.")
                    else:
                        st.info(f"Повернути пост {f.name} у папки? Він зникне з черги, а файли знову з'являться "
                                "в «Пакетно → Пропозиції з папок».")
                    if d8s:
                        st.caption("🌀 8D-версії в папки не повертаються, а видаляються: інакше потім програма "
                                   "могла б зробити 8D з уже 8D-пісні. Потрібну 8D вона зробить знову з оригіналу.")
                    if rows:
                        st.markdown(ui.kv(rows), unsafe_allow_html=True)
                    y1, y2, y3 = st.columns(3)
                    if rest and y1.button(
                        "↩ Повернути" + (" решту, дублікати видалити" if dups else " в папки"),
                        key=f"yes_back_{uid}", type="primary", use_container_width=True,
                    ):
                        _unask(uid)
                        try:
                            moved, removed = library.return_post(f, plan)
                            st.session_state["queue_msg"] = (
                                "ok", f"Пост {f.name} повернуто в папки: файлів {moved}"
                                + (f", дублікатів видалено {removed}" if removed else "") + ".")
                        except Exception as e:
                            st.session_state["queue_msg"] = ("error", f"Не вдалося повернути: {e}")
                        st.rerun()
                    if (dups or not rest) and plan and y2.button(
                        "🗑 Видалити пост повністю", key=f"yes_backdel_{uid}", use_container_width=True,
                        help="Файли цього поста вже є в папках (або це лише 8D), тож пост можна просто видалити.",
                    ):
                        _unask(uid)
                        delete_post(f)
                        st.session_state["queue_msg"] = ("ok", f"Пост {f.name} видалено повністю.")
                        st.rerun()
                    y3.button("Скасувати", key=f"no_back_{uid}", on_click=_unask, args=(uid,), use_container_width=True)
                elif asking == "del":
                    st.warning(f"Перенести пост {f.name} у кошик? Протягом 10 секунд можна натиснути «Скасувати», "
                               "а з кошика — відновити ще 7 днів.")
                    y1, y2 = st.columns(2)
                    if y1.button("Так, у кошик", key=f"yes_del_{uid}", type="primary", use_container_width=True):
                        _unask(uid)
                        slot = delete_post(f)
                        _undo_set(f"Пост {f.name} у кошику.", "del", [slot])
                        st.rerun()
                    y2.button("Скасувати", key=f"no_del_{uid}", on_click=_unask, args=(uid,), use_container_width=True)

                seg = st.radio(
                    "Розділ поста",
                    list(SEG),
                    index=1 if i == 0 else 0,
                    format_func=SEG.get,
                    horizontal=True,
                    key=f"seg_{uid}",
                    label_visibility="collapsed",
                    help=SEG_HELP,
                )

                if seg == "time":
                    d1, d2 = st.columns(2)
                    new_d = d1.date_input(
                        "Дата",
                        value=(cur.date() if cur else date.today()),
                        key=kd,
                        on_change=save_time_cb,
                        args=(uid, kd, kt),
                    )
                    new_t = d2.time_input(
                        "Час",
                        value=(cur.time() if cur else dtime(9, 0)),
                        key=kt,
                        on_change=save_time_cb,
                        args=(uid, kd, kt),
                    )
                    st.caption("Зміна дати чи часу зберігається автоматично.")
                    q1, q2, q3 = st.columns(3)
                    q1.button("+1 год", key=f"qh_{uid}", on_click=_time_quick, args=(uid, "hour"), use_container_width=True)
                    q2.button("+1 день", key=f"qd_{uid}", on_click=_time_quick, args=(uid, "day"), use_container_width=True)
                    q3.button("Наступний вільний", key=f"qf_{uid}", on_click=_time_quick, args=(uid, "free"),
                              use_container_width=True, help="Найближчий вільний час після поточного (за розкладом).")
                    if target_ui.has_test() or f_target == "test":
                        st.session_state.setdefault(f"tgt_{uid}", f_target)
                        target_ui.picker(f"tgt_{uid}", on_change=_save_target_cb, args=(uid,))

                    s1, s2, s3 = st.columns(3)
                    if s1.button("💾 Зберегти час", key=f"sch_{uid}_{cur_key}", use_container_width=True):
                        set_schedule(f, datetime.combine(new_d, new_t))
                        st.rerun()
                    if s2.button(
                        "✖ Без розкладу", key=f"clr_{uid}_{cur_key}", disabled=(cur is None), use_container_width=True
                    ):
                        clear_schedule(f)
                        st.rerun()
                    if s3.button(
                        "☁️ В Telegram",
                        key=f"tg_{uid}_{cur_key}",
                        disabled=(cur is None or not ok_tg),
                        help="Завантажити в Telegram як відкладений пост",
                        use_container_width=True,
                    ):
                        with st.spinner("Передаю в Telegram..."):
                            try:
                                tg_schedule.push_post(f, cur)
                                st.session_state["queue_msg"] = (
                                    "ok",
                                    f"Пост заплановано в Telegram на {fmt_full(cur)}.",
                                )
                            except tg_schedule.TgError as e:
                                st.session_state["queue_msg"] = ("error", f"Не вдалося передати: {e}")
                        st.rerun()

                songs_here = sorted(f.glob("*.mp3"))
                video_here = f / "video.mp4"

                if seg == "view":
                    if checks:
                        st.markdown('<div class="todo">' + "".join(
                            f'<div class="{lvl}"><b>{"⛔" if lvl == "bad" else "⚠️"}</b><span>{ui.esc(t)}</span></div>'
                            for lvl, t in checks) + "</div>", unsafe_allow_html=True)
                    elif video_here.exists() or songs_here:
                        st.caption("🧪 Перевірка перед публікацією: усе гаразд.")
                    if video_here.exists() or songs_here:
                        st.markdown(queue_extras.preview_html(f), unsafe_allow_html=True)
                        st.caption("Так пост виглядатиме в каналі. Нижче — самі файли.")
                    if not video_here.exists() and not songs_here:
                        st.caption("У пості немає файлів для перегляду.")
                    elif target_ui.has_test() and st.button(
                        "🧪 Надіслати копію в тестовий канал",
                        key=f"pv_{uid}",
                        use_container_width=True,
                        help="Подивитись, як пост виглядатиме в Telegram. Сам пост лишається в черзі.",
                    ):
                        try:
                            with progress.chain("Надсилаю копію в тестовий канал", total=len(songs_here) + video_here.exists()) as step:
                                asyncio.run(preview_folder(f, botconfig.test_channel(), on_step=step))
                            st.session_state["queue_msg"] = ("ok", f"Копію поста {f.name} надіслано в {botconfig.target_name('test')}.")
                        except Exception as e:
                            st.session_state["queue_msg"] = ("error", f"Не вдалося надіслати копію: {e}")
                        st.rerun()
                    if video_here.exists() and songs_here and media.ffmpeg_path():
                        import videosound

                        vs = videosound.info(video_here)
                        mk = videosound.mark(f)
                        note = st.session_state.pop(f"snd_msg_{uid}", None)
                        if note:
                            (st.success if note[0] == "ok" else st.error)(note[1])
                        s1, s2 = st.columns([2, 1])
                        if vs and not vs[1]:
                            s1.caption("🔇 Відео без звуку. Можна покласти на нього фрагмент пісні з цього поста.")
                            s2.button("🔊 Додати звук із пісні", key=f"snd_{uid}", on_click=_sound_cb, args=(uid, False),
                                      use_container_width=True)
                        elif mk:
                            m_, s_ = divmod(int(mk.get("start", 0)), 60)
                            s1.caption(f"🔊 Звук додано програмою: «{_Path(mk.get('song', '')).stem}» з {m_}:{s_:02d}.")
                            s2.button("🔄 Інший фрагмент", key=f"snd_{uid}", on_click=_sound_cb, args=(uid, True),
                                      use_container_width=True,
                                      help="Перемикає між приспівом і початком пісні (і бере поточну пісню поста).")
                    if video_here.exists() and media.ffmpeg_path():
                        _video_tools(f, uid, songs_here)
                    if video_here.exists():
                        import tgview

                        tgview.video_player(video_here, autoplay=False)
                    for sg in songs_here:
                        st.caption(stats.song_title(str(sg)))
                        wave = media.waveform_png(sg, S["accent"]) if S["show_waveform"] else None
                        if wave:
                            st.image(str(wave), use_container_width=True)
                        st.audio(str(sg))

                if seg == "edit":
                    cap_file = f / "caption.txt"
                    try:
                        cur_cap = cap_file.read_text(encoding="utf-8")
                    except OSError:
                        cur_cap = ""
                    cap_key = f"cap_{uid}_{zlib.crc32(cur_cap.encode())}"  # новий ключ, коли підпис змінився у файлі
                    if cap_key not in st.session_state:
                        st.session_state[cap_key] = cur_cap
                    if S["caption_templates"]:
                        st.selectbox(
                            "Вставити шаблон підпису", [""] + S["caption_templates"], key=f"tpl_{uid}",
                            format_func=lambda t: "📝 Вставити шаблон підпису…" if not t else t.replace("\n", " ")[:90],
                            on_change=_use_template, args=(uid, cap_key), label_visibility="collapsed",
                        )
                    with st.form(key=f"form_{uid}"):
                        new_cap = st.text_area(
                            "Підпис до відео (необов'язково)",
                            key=cap_key,
                            height=90,
                            help="Якщо порожньо, береться підпис за замовчуванням з налаштувань. "
                                 "Змінні {привітання}, {виконавець}, {свято}… підставляються самі.",
                        )
                        link_inputs = []  # (файл, нове значення) для Spotify і TikTok
                        for lkey, lfile, lname in botconfig.SIG_LINKS:
                            if not (songs_here and S[f"{lkey}_sig_on"]):
                                continue
                            try:
                                cur_l = (f / lfile).read_text(encoding="utf-8").strip()
                            except OSError:
                                cur_l = ""
                            new_l = st.text_input(
                                f"{S[f'{lkey}_sig_emoji']} Посилання {lname} для цього поста".strip(),
                                value=cur_l,
                                key=f"{lkey}_{uid}",
                                placeholder=S[f"{lkey}_sig_url"] or "https://…",
                                help=f"Порожньо — посилання за замовчуванням із налаштувань. «-» — без {lname} у цьому пості.",
                            )
                            link_inputs.append((f / lfile, lname, new_l))
                        tag_inputs = []
                        for si, sg in enumerate(songs_here):
                            tg = stats.get_song_tags(sg)
                            t1, t2 = st.columns(2)
                            nt = t1.text_input(f"Назва ({sg.name})", value=tg["title"], key=f"tt_{uid}_{si}")
                            na = t2.text_input("Виконавець", value=tg["artist"], key=f"ta_{uid}_{si}")
                            tag_inputs.append((sg, nt, na))
                        saved = st.form_submit_button("💾 Зберегти підпис і теги")
                    if saved:
                        try:
                            if new_cap.strip():
                                atomic_write_text(cap_file, new_cap.strip())
                            else:
                                cap_file.unlink(missing_ok=True)
                            for lpath, lname, raw in link_inputs:
                                val = raw.strip()
                                if val and val != "-" and not A.valid_url(val):
                                    raise ValueError(f"посилання {lname} має починатися з https://")
                                if val:
                                    atomic_write_text(lpath, val)
                                else:
                                    lpath.unlink(missing_ok=True)
                            for sg, nt, na in tag_inputs:
                                before = stats.get_song_tags(sg)
                                if (nt.strip(), na.strip()) != (before["title"], before["artist"]):
                                    stats.set_song_tags(sg, nt, na)
                            st.session_state["queue_msg"] = ("ok", f"Пост {f.name}: підпис і теги збережено.")
                        except Exception as e:
                            st.session_state["queue_msg"] = ("error", f"Не вдалося зберегти: {e}")
                        st.rerun()

                    if video_here.exists():
                        size_mb = video_here.stat().st_size / 1024 ** 2
                        st.caption(
                            f"Відео: {size_mb:.1f} МБ"
                            + (" (більше ліміту бота, 50 МБ)" if size_mb > 49 else "")
                        )
                        if media.ffmpeg_path():
                            m1, m2 = st.columns([1, 2])
                            crf = m1.selectbox(
                                "Якість (CRF)",
                                [23, 26, 28, 30, 32],
                                index=2,
                                key=f"crf_{uid}",
                                help="Менше число: краща якість і більший файл.",
                            )
                            jkey = f"cmp:{f.name}"
                            if jobs.busy(jkey):
                                m2.caption("🗜 Стискається у фоні — можна працювати далі. Пост не вийде, поки не закінчиться.")
                            elif m2.button("🗜 Стиснути відео", key=f"cmp_{uid}",
                                           help="Стискання йде у фоні: панель не зависає, результат прийде повідомленням."):
                                jobs.start(jkey, f"Стиснення відео поста №{f.name}",
                                           lambda p=video_here, c=int(crf): jobs.compress_job(p, c),
                                           resume={"kind": "compress", "path": str(video_here), "crf": int(crf)})
                                st.session_state["queue_msg"] = ("ok", f"🗜 Почав стискати відео поста №{f.name} у фоні.")
                                st.rerun()
                        else:
                            st.caption("Щоб стискати відео, встанови ffmpeg: winget install ffmpeg")

        if len(view) > show:
            more = min(Q_STEP, len(view) - show)
            st.button(
                f"⌄ Показати ще {more} (знайдено {len(view)}, показано {show})",
                key="q_more",
                on_click=lambda: st.session_state.__setitem__("q_show", show + Q_STEP),
                use_container_width=True,
            )

    (auto_refresh(5)(_queue_list) if jobs.active() else fragment(_queue_list))()
    _polls_box()
    _trash_box()
    _qcol.__exit__(None, None, None)
    with st.container(key="qtg"):
        _tg_column()
    _qsplit.__exit__(None, None, None)

# ---------- Плеєр ----------
elif page == "files":
    import filesview

    page_header("Провідник", "Що лежить у папках video і music: відео — значками з кадром (клік — перегляд), "
                "пісні — списком (▶ — послухати). ⋯ — показати в Провіднику Windows або прибрати в кошик.")
    filesview.render(S)

elif page == "player":
    page_header("Плеєр", "Пісні черги, Telegram, папки music чи архіву — як у Spotify.")
    import player_page

    player_page.render(S)

# ---------- Реклама ----------
elif page == "ads" and _view("ads", "ad_ui") == "studio":
    import adstudio

    page_header("Реклама", "Замовлення на рекламу: пост, вільне вікно між піснями, формат «1/24», оплата.")
    flash()
    st.caption("Виділи слово в тексті — і зроби його жирним чи посиланням · прев'ю праворуч — як побачать підписники")
    adstudio.render(S, ok_tg=ok_tg)

elif page == "ads":
    page_header("Реклама", "Рекламні пости — одразу або в потрібний час.")
    ads_page.render(S)

# ---------- Екран очікування ----------
elif page == "standby" and _view("standby", "sb_ui") == "studio":
    import standbystudio

    _kiosk = st.session_state.get("kiosk", False)
    _hist_sb = st.session_state.get("_hist") or []
    standbystudio.render(S, [(k, A.page_name(k)) for k in _visible],
                         _hist_sb[-2] if len(_hist_sb) >= 2 and _hist_sb[-2] in _visible else _visible[0],
                         channel=botconfig.channel() or "", kiosk=_kiosk,
                         on_kiosk=lambda: set_kiosk(not st.session_state.get("kiosk", False)))

elif page == "standby":
    _kiosk = st.session_state.get("kiosk", False)
    if _kiosk:
        st.markdown(KIOSK_CSS + '<div class="css-only"></div>', unsafe_allow_html=True)
        _, k_r = _cols([4, 1.4])
        k_r.button("✖ Вийти з чистого екрана", on_click=set_kiosk, args=(False,), use_container_width=True)
    else:
        page_header("Екран очікування", "Годинник, відлік до наступного поста, лічильники й стан програми.")
        b_l, b_r = _cols([4, 1.4])
        with b_l:
            st.caption("Залиш сторінку відкритою, коли відходиш від комп'ютера: годинник іде, дані оновлюються самі. "
                       "Для справжнього повного екрана — F11.")
        b_r.button("🖥 Чистий екран", on_click=set_kiosk, args=(True,), use_container_width=True,
                   help="Ховає бокову панель і заголовок")
    render_standby()

# ---------- Історія ----------
elif page == "history" and _view("history", "h_ui") == "studio":
    import historystudio

    page_header("Історія", "Що вийшло і як зайшло: пости за днями, перегляди, статистика каналу й архів.")
    flash()
    st.caption("Клік по посту — відео, пісні, перегляди й паспорт · «📊 Статистика» — календар, топи, підписники, архів")
    historystudio.render(S, ok_tg=ok_tg)

elif page == "history":
    page_header("Історія", "Що вийшло, як зайшло, і архів.")
    flash()

    posts = stats.published_posts()
    now = datetime.now()
    if not posts:
        st.markdown(ui.empty("◌", "Опублікованих постів ще немає", "Тут з'явиться історія після першої публікації."), unsafe_allow_html=True)
        _e1, _e2, _e3 = st.columns([1, 1.4, 1])
        _e2.button("✦ Новий пост", key="empty_hist", use_container_width=True, on_click=_go_page, args=("new",))
    else:
        month_ago = now - timedelta(days=30)
        week_ago = now - timedelta(days=7)
        st.markdown(
            ui.minis([
                ui.mini("усього", len(posts)),
                ui.mini("за 7 днів", len([x for x in posts if x["dt"] >= week_ago]), "good"),
                ui.mini("за 30 днів", len([x for x in posts if x["dt"] >= month_ago])),
                ui.mini("через бот", len([x for x in posts if x["via"] == "бот"])),
                ui.mini("через Telegram", len([x for x in posts if x["via"] == "Telegram"])),
            ]),
            unsafe_allow_html=True,
        )

        _insights_box(posts, now)

        f1, f2, f3 = _cols([1, 1, 1])
        count = f1.number_input(
            "Показати останніх", min_value=1, max_value=len(posts), value=min(30, len(posts))
        )
        via = f2.selectbox("Спосіб публікації", ["Усі", "бот", "Telegram"])
        hq = st.text_input("Пошук в історії", key="h_search", placeholder="🔎 Пісня, виконавець, дата (напр. 12.12)…",
                           label_visibility="collapsed").strip().lower()
        view = [x for x in posts if (via == "Усі" or x["via"] == via)
                and (not hq or hq in (stats.summary(x["folder"]) + x["dt"].strftime(" %d.%m.%Y %H:%M")).lower())][: int(count)]
        st.markdown(_month_calendar(posts, now), unsafe_allow_html=True)

        import csv
        import io

        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=";")
        writer.writerow(["Дата", "Час", "Спосіб", "Вміст"])
        for x in posts:
            writer.writerow(
                [
                    x["dt"].strftime("%d.%m.%Y"),
                    x["dt"].strftime("%H:%M"),
                    x["via"],
                    stats.summary(x["folder"]),
                ]
            )
        f3.download_button(
            "⬇️ Експорт історії (CSV)",
            data=buf.getvalue().encode("utf-8-sig"),
            file_name="history.csv",
            mime="text/csv",
            use_container_width=True,
        )

        st.dataframe(
            [
                {
                    "Дата і час": x["dt"].strftime("%d.%m.%Y %H:%M"),
                    "Спосіб": x["via"] + (" · 🧪 тестовий канал" if get_target(x["folder"]) == "test" else ""),
                    "Вміст": stats.summary(x["folder"]),
                    "👁": __import__("insights").views_of(x["folder"]),
                }
                for x in view
            ],
            use_container_width=True,
        )

        h_left, h_right = st.columns(2, gap="large")
        with h_left:
            st.markdown(ui.step(1, "Повторити пост", "Копія опублікованого поста потрапить у чергу."), unsafe_allow_html=True)
            with st.container(border=True):
                if view:
                    labels = [f"{x['dt']:%d.%m.%Y %H:%M} — {stats.summary(x['folder'])}"
                              + (" · 🧪 тест" if get_target(x["folder"]) == "test" else "") for x in view]
                    pick = st.selectbox(
                        "Обери пост", list(range(len(labels))), format_func=lambda k: labels[k]
                    )
                    with st.expander("ℹ Паспорт цього поста"):  # 87
                        import passport

                        st.markdown(passport.html(view[pick]["folder"]), unsafe_allow_html=True)
                    again = st.button("🔁 Повторити через місяць", key="h_month", use_container_width=True,
                                      help="Копія в чергу на той самий час через 30 днів (або найближчий вільний після).")
                    if st.button("🔁 Скопіювати в чергу", use_container_width=True) or again:
                        with QUEUE_LOCK:
                            dest = next_free_name()
                            shutil.copytree(
                                view[pick]["folder"],
                                dest,
                                ignore=shutil.ignore_patterns(
                                    "schedule.txt", "last_error.txt", "tg_info.json", "sent.json", "target.txt",
                                    "msgs.json", "views.json", "removed.json", "attempts.txt", "passport.json",
                                    ".pinned_best", ".keep_in_channel", ".caption_ab", ".hour_checked",
                                    ".video_dropped", ".post_id",
                                ),
                            )
                        try:
                            import passport

                            passport.created(dest, f"повтором поста від {view[pick]['dt']:%d.%m.%Y}")
                        except Exception:
                            pass
                        if again:  # 68: той самий час через 30 днів, а якщо зайнято — найближчий вільний після
                            want = max(view[pick]["dt"] + timedelta(days=30), datetime.now() + timedelta(hours=1))
                            want = want.replace(second=0, microsecond=0)
                            taken = set(scheduled_times())
                            if want in taken:
                                slots = library.week_slots(S, 1, want.date(), taken, now=want)
                                want = slots[0] if slots else want
                            set_schedule(dest, want)
                            st.success(f"Пост повториться {ui.when_text(want)} (у черзі як {dest.name}).")
                        else:
                            st.success(f"Пост скопійовано в чергу як {dest.name} (в основний канал). "
                                       "Призначити час чи інший канал можна на сторінці «Черга».")
                else:
                    st.caption("За цим фільтром постів немає.")

        with h_right:
            st.markdown(ui.step(2, "Очистка архіву", "Видаляє старі пости назавжди."), unsafe_allow_html=True)
            with st.container(border=True):
                days = st.number_input(
                    "Видалити пости з архіву старші за (днів)", min_value=7, max_value=3650, value=90
                )
                cutoff = now - timedelta(days=int(days))
                old = [x for x in posts if x["dt"] < cutoff]
                size = sum(stats.dir_size(x["folder"]) for x in old)
                st.caption(f"Під видалення потрапить постів: {len(old)} ({human_size(size)}).")
                sure = st.checkbox("Так, видалити без можливості відновлення", key="h_sure")
                if st.button("🗑 Очистити архів", disabled=not (old and sure), use_container_width=True):
                    for x in old:
                        shutil.rmtree(x["folder"], ignore_errors=True)
                    st.session_state["queue_msg"] = ("ok", f"Видалено постів з архіву: {len(old)}.")
                    st.rerun()

    with st.expander("📋 Журнал подій (останні записи)"):
        st.code(applog.tail(80) or "Журнал порожній.", language=None)

# ---------- Налаштування ----------
elif _view("settings", "set_ui") == "studio":
    import settingsstudio

    page_header("Налаштування", "Згруповано за тим, що хочеш зробити. Зміни зберігаються одразу.")
    flash()
    _ss_map = {"bot": "channel", "chat": "bot", "work": "plan", "songs": "songs", "notify": "notify", "look": "look",
               "ui": "ui", "system": "system"}
    _ss_want = st.session_state.get("set_section")  # перехід «у налаштування бота» з інших сторінок
    if _ss_want and _ss_want != st.session_state.get("_ss_last"):
        st.session_state["set_section_go"] = _ss_map.get(_ss_want, _ss_want)
    st.session_state["_ss_last"] = _ss_want
    st.caption("Пошук ліворуч угорі знаходить будь-яке налаштування · • — змінено, ↺ — повернути стандартне")
    settingsstudio.render(S)

else:
    page_header("Налаштування", "Зміни зберігаються одразу.")
    settings_page.render(S)

# Сторінку домальовано: прибираємо екран завантаження (лише при першому відкритті)
# і показуємо нову сторінку, якщо щойно перейшли з іншої.
_view_done()
_boot_done()


def _auto_lite():
    """Слабкий ПК: якщо сторінки тричі поспіль малюються довше 3 с — сам вмикаємо легкий режим (раз)."""
    ss = st.session_state
    times = ss.setdefault("_render_s", [])
    times.append(_time.perf_counter() - _T0)
    del times[:-3]
    if (S.get("auto_lite") and not S.get("lite_mode") and len(times) == 3 and min(times) > 3.0
            and not A.load_state().get("auto_lite_done")):
        A.put(lite_mode=True)
        A.put_state(auto_lite_done=True)
        ui.notify(st, "info", "Панель малювалась повільно, тож увімкнено легкий режим (без скла й анімацій). "
                              "Вимкнути: Налаштування → Вигляд → Анімації і швидкодія.")


_auto_lite()

