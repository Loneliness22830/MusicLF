"""Дрібні будівельні блоки інтерфейсу: повертають готовий HTML (без Streamlit).

Усі рядки однорядкові й без відступів: Markdown у Streamlit інакше сприйняв би
їх як блок коду. Тексти користувача завжди проходять через esc().
"""
import html

TONES = ("", "good", "warn", "bad", "accent", "hero")


def esc(x):
    return html.escape(str(x), quote=True)


def _tone(tone):
    return tone if tone in TONES else ""


def chip(text, tone="", html_text=False):
    body = text if html_text else esc(text)
    return f'<span class="chip {_tone(tone)}">{body}</span>'


def chips(items):
    """items: [(текст, тон)] -> рядок чипів."""
    return '<div class="chips">' + "".join(chip(t, tone) for t, tone in items) + "</div>"


def tile(label, value, sub="", tone="", small=False, html_sub=True):
    """Картка-«зірка»: назва, велике значення, пояснення."""
    cls = "sb-big sm" if small else "sb-big"
    sub_html = sub if html_sub else esc(sub)
    return (
        f'<div class="sb-card {_tone(tone)}"><div class="sb-title">{label}</div>'
        f'<div class="{cls}">{value}</div><div class="sb-sub">{sub_html}</div></div>'
    )


def tiles(items):
    return '<div class="sb-grid">' + "".join(items) + "</div>"


def mini(label, value, tone=""):
    """Невелика плитка підсумку над списками."""
    return f'<div class="mini {_tone(tone)}"><div class="mini-l">{esc(label)}</div><div class="mini-v">{value}</div></div>'


def minis(items):
    return '<div class="minis">' + "".join(items) + "</div>"


def step(num, title, sub=""):
    sub_html = f'<div class="step-s">{esc(sub)}</div>' if sub else ""
    return (
        f'<div class="step"><span class="step-n">{int(num):02d}</span>'
        f'<div><div class="step-t">{esc(title)}</div>{sub_html}</div></div>'
    )


def empty(glyph, title, text=""):
    text_html = f'<div class="empty-s">{esc(text)}</div>' if text else ""
    return f'<div class="empty"><div class="empty-g">{esc(glyph)}</div><div class="empty-t">{esc(title)}</div>{text_html}</div>'


def post_head(num, title, files, pills, cover="", state="", compact=False):
    """Верхня частина картки поста. pills: [(текст, тон)]. cover — data URI обкладинки (необов'язково).
    state — кольорова смужка зліва: good (готовий) / warn (без часу) / bad (помилка) / test.
    compact — назви файлів не окремим рядком, а в підказці при наведенні на назву."""
    files_html = f'<div class="post-files">{esc(files)}</div>' if files and not compact else ""
    tip = f' title="{esc(files)}"' if files and compact else ""
    num_html = (f'<div class="post-num has-cover"><img src="{esc(cover)}" alt=""><span>{esc(num)}</span></div>'
                if cover else f'<div class="post-num">{esc(num)}</div>')
    cls = f"post-head st-{state}" if state else "post-head"
    return (
        f'<div class="{cls}">{num_html}<div class="post-body">'
        f'<div class="post-title"{tip}>{esc(title)}</div>{files_html}'
        f'<div class="post-pills">{"".join(chip(t, tone) for t, tone in pills)}</div></div></div>'
    )


def kv(rows):
    return "".join(f'<div class="kv"><span>{esc(k)}</span><span>{esc(v)}</span></div>' for k, v in rows)


def rail_row(label, value, tone=""):
    return f'<div class="rail-row"><span>{esc(label)}</span><b class="{_tone(tone)}">{value}</b></div>'


_LOGO = {}


def logo_uri():
    """Свій логотип каналу (logo.png поруч із програмою) як data URI або ""."""
    import base64

    from poster import BASE

    p = BASE / "logo.png"
    try:
        st_ = p.stat()
    except OSError:
        return ""
    key = (st_.st_mtime_ns, st_.st_size)
    if _LOGO.get("key") != key:
        data = p.read_bytes()
        mime = "image/png" if data[:4] == b"\x89PNG" else ("image/jpeg" if data[:3] == b"\xff\xd8\xff" else "")
        _LOGO.update(key=key, uri=f"data:{mime};base64,{base64.b64encode(data).decode()}" if mime else "")
    return _LOGO["uri"]


def brand():
    logo = logo_uri()
    mark = (f'<div class="mark logo"><img src="{logo}" alt=""></div>' if logo
            else '<div class="mark"><i></i><i></i><i></i><i></i></div>')
    return (
        f'<div class="brand">{mark}<div>'
        '<div class="brand-name">Music L.F.</div><div class="brand-sub">панель каналу</div></div></div>'
    )


CELEBRATE_FROM = 5  # стільки постів за раз — привід для святкової анімації


def celebrate(settings):
    """Святкова анімація (кульки) і тост: після великої пачки постів або кожного сотого поста."""
    import streamlit as st

    text = st.session_state.pop("celebrate", None)
    if not settings.get("celebrate_on", True):  # «без святкувань»: лише коротке повідомлення
        if text and hasattr(st, "toast"):
            st.toast(text)
        return
    try:
        import appsettings as A
        import stats

        total = len(stats.published_posts())
        hundreds = total // 100
        seen = A.load_state().get("milestone")
        if seen is None:  # перший запуск: лише запам'ятовуємо, скільки вже є, без вітань
            A.put_state(milestone=hundreds)
        elif hundreds > int(seen or 0):
            A.put_state(milestone=hundreds)
            text = f"🎉 Уже {hundreds * 100}-й пост у каналі! Так тримати."
    except Exception:
        pass
    if not text:
        return
    if settings.get("ui_motion", True) and not settings.get("lite_mode"):
        st.balloons()
    st.toast(text)


def when_text(dt, now=None):
    """76. Час однаково по всій панелі: «сьогодні о 21:00», «завтра о 10:00», «пт 12.12 о 15:00»
    (інший рік — «12.01.2027 о 15:00»)."""
    from datetime import datetime

    now = now or datetime.now()
    d = (dt.date() - now.date()).days
    if d == 0:
        day = "сьогодні"
    elif d == 1:
        day = "завтра"
    elif d == -1:
        day = "вчора"
    elif dt.year != now.year:
        day = dt.strftime("%d.%m.%Y")
    else:
        day = f"{_WD[dt.weekday()].lower()} {dt:%d.%m}"
    return f"{day} о {dt:%H:%M}"


def when_pill(dt, now, fmt="%d.%m %H:%M"):
    """Чип часу публікації: звичайний, прострочений або «скоро»."""
    from datetime import timedelta

    if dt is None:
        return ("без часу", "")
    days = (dt.date() - now.date()).days
    if fmt == "%d.%m %H:%M" and 0 <= days <= 6:  # близькі дні — словами: «сьогодні 18:00», «Пт 12.12 09:00»
        label = "◷ " + when_text(dt, now)
    else:
        label = "◷ " + dt.strftime(fmt)
    if dt < now:
        return (label + " · прострочено", "bad")
    if dt - now < timedelta(hours=1):
        return (label + " · скоро", "accent")
    if days == 0:
        return (label, "accent")  # сьогодні — колір теми
    return (label, "good" if days <= 6 else "")  # цей тиждень — зелений, далі — спокійний


_WD = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"]


def bars(per_day, today=None):
    """Стовпчики «публікацій за день»: [(дата, кількість)] по порядку днів."""
    per_day = list(per_day or [])
    if not per_day:
        return empty("◌", "Даних ще немає", "Графік з'явиться після перших публікацій.")
    counts = [int(c) for _, c in per_day]
    top = max(counts) or 1
    total = sum(counts)
    best_day, best = max(per_day, key=lambda x: x[1])
    cols = []
    for (day, count), n in zip(per_day, counts):
        h = max(4, round(n / top * 100)) if n else 2
        cls = "bar-col" + (" today" if today is not None and day == today else "") + ("" if n else " zero")
        cols.append(
            f'<div class="{cls}" title="{day:%d.%m}: {n}"><b>{n if n else ""}</b>'
            f'<i style="--h:{h}%"></i><span>{_WD[day.weekday()]}<br>{day:%d}</span></div>'
        )
    head = (
        f'<div class="bars-head">Усього <b>{total}</b> · у середньому <b>{total / len(per_day):.1f}</b> на день'
        + (f' · найбільше <b>{best}</b> ({best_day:%d.%m})' if best else "")
        + "</div>"
    )
    return f'<div class="bars-wrap">{head}<div class="bars">{"".join(cols)}</div></div>'


# =====================================================================
#  Повідомлення: одне місце й одна логіка для всієї панелі
# =====================================================================
def notify(st, kind, text):
    """ok / info — тост у кутку, зникає сам (не займає місце на сторінці);
    warn / error — лишаються на сторінці, бо їх треба прочитати й, можливо, щось виправити."""
    if kind in ("ok", "info") and hasattr(st, "toast"):
        try:
            st.toast(text, icon="✅" if kind == "ok" else "ℹ️")
            return
        except Exception:
            pass
    {"ok": st.success, "info": st.info, "warn": st.warning}.get(kind, st.error)(text)


# =====================================================================
#  Кнопки: значок лише в головних (type="primary"), решта — текстом
# =====================================================================
import re as _re  # noqa: E402

BTN_EMOJI = {"mode": "main"}
# 92: підказки для кнопок, на яких лише значок (якщо підказки не задали)
ICON_HELP = {"✕": "Прибрати", "×": "Прибрати", "🗑": "У кошик", "⬆": "Вище", "⬇": "Нижче", "↑": "Вище", "↓": "Нижче",
             "↺": "Повернути як було", "↩": "Повернути", "▶": "Відтворити / опублікувати", "⋯": "Ще дії", "✎": "Змінити",
             "👁": "Переглянути", "🔄": "Оновити", "⏸": "Пауза", "＋": "Додати", "+": "Додати", "📋": "Скопіювати"}  # "main" — значки лише в головних кнопках; "all" — як було, всюди
_KEEP = set("✓✕✗×+−-←→↶↷")  # ці значки — частина змісту («Так», «Скасувати», «Назад»)
_LEAD = _re.compile(r"^\s*([^\w\s«\"'(\[{]+)\s+(?=\S)")


def button_label(label, primary=False):
    """«⬇ Завантажити» -> «Завантажити» для звичайних кнопок. Кнопки лише зі значка не чіпаємо."""
    if BTN_EMOJI.get("mode") == "all" or primary or not isinstance(label, str):
        return label
    m = _LEAD.match(label)
    if not m or set(m.group(1)) & _KEEP:
        return label
    rest = label[m.end():]
    return rest if rest.strip() else label


def mark_boxes(st):
    """Один раз на процес: картки з рамкою (st.container(border=True)) отримують невидиму позначку .bx-mark.
    Нові версії Streamlit самі їх ніяк не позначають, а стилю треба знати, де картка."""
    if getattr(st, "_mlf_boxes", False):
        return
    try:
        from streamlit.delta_generator import DeltaGenerator
    except Exception:
        return
    orig = st.container
    if not isinstance(DeltaGenerator, type):
        return
    st._mlf_boxes = True

    def container(*args, **kw):
        box = orig(*args, **kw)
        if kw.get("border"):
            try:
                box.markdown('<div class="bx-mark css-only"></div>', unsafe_allow_html=True)
            except Exception:
                pass
        return box

    st.container = container


def install_buttons(st):
    """Один раз на процес: st.button і кнопки в колонках проходять через button_label."""
    if getattr(st, "_mlf_buttons", False):
        return
    st._mlf_buttons = True

    def _fix(args, kw, skip=0):
        primary = kw.get("type") == "primary"
        label = kw.get("label", args[skip] if len(args) > skip else "")
        if isinstance(label, str) and not kw.get("help") and not _re.search(r"[^\W\d_]", label):
            tip = ICON_HELP.get(label.strip().replace("\ufe0f", ""))  # кнопка лише зі значка — підказка при наведенні
            if tip:
                kw["help"] = tip
        if "label" in kw:
            kw["label"] = button_label(kw["label"], primary)
        elif len(args) > skip:
            args = args[:skip] + (button_label(args[skip], primary),) + args[skip + 1:]
        return args, kw

    orig = getattr(st, "button", None)
    if orig is not None:
        def button(*args, **kw):
            args, kw = _fix(args, kw)
            return orig(*args, **kw)

        st.button = button
    try:  # кнопки в колонках і контейнерах: a.button(...)
        from streamlit.delta_generator import DeltaGenerator

        meth = DeltaGenerator.button

        def dg_button(self, *args, **kw):
            args, kw = _fix(args, kw)
            return meth(self, *args, **kw)

        DeltaGenerator.button = dg_button
    except Exception:
        pass
