"""Сторінка «Реклама»: рекламний пост із посиланнями на словах,
публікація одразу або за розкладом, список запланованих і опублікованих.

Чернетка форми зберігається на диск (ads/_draft), тож текст і картинка
не губляться при переході на іншу сторінку чи перезапуску програми.
"""
import base64
import functools
import json
import re
from datetime import date, datetime, timedelta
from datetime import time as dtime
from pathlib import Path

import streamlit as st

import ads
import botconfig
import target_ui
import ui
from ui import esc

SS = st.session_state
BTN = range(ads.BUTTONS_MAX)
MODES = {"now": "🚀 Зараз", "later": "🗓 Запланувати"}
WHICH = {"first": "Лише перше", "all": "Усі"}


def _next_hour():
    t = datetime.now() + timedelta(hours=1)
    return t.replace(minute=0, second=0, microsecond=0)


def _defaults():
    nh = _next_hour()
    d = {
        "ad_text": "", "ad_note": "", "ad_phrase": "", "ad_kind": "link", "ad_url": "", "ad_which": "first",
        "ad_btn_on": False, "ad_prev": False, "ad_silent": False, "ad_pin": False, "ad_unpin": 0, "ad_del": 0,
        "ad_mode": "now", "ad_date": nh.date(), "ad_time": nh.time(),
        "ad_photo_path": "", "ad_edit": "", "ad_photo_n": 0, "ad_confirm": False, "ad_target": "main",
    }
    for i in BTN:
        d[f"ad_b{i}t"] = ""
        d[f"ad_b{i}u"] = ""
    return d


# що потрапляє в чернетку на диску (решта — службове)
DRAFT_KEYS = [k for k in _defaults() if k not in ("ad_phrase", "ad_kind", "ad_url", "ad_which", "ad_photo_n", "ad_confirm")]


def _fix(key, value, default):
    """Перевіряє значення з чернетки/сесії: невідоме або зіпсоване -> за замовчуванням."""
    if key == "ad_date":
        if isinstance(value, str):
            try:
                value = date.fromisoformat(value)
            except ValueError:
                return default
        return value if isinstance(value, date) and value >= date.today() else default
    if key == "ad_time":
        if isinstance(value, str):
            try:
                h, m = value.split(":")[:2]
                value = dtime(int(h), int(m))
            except ValueError:
                return default
        return value if isinstance(value, dtime) else default
    if key == "ad_unpin":
        return value if value in ads.UNPIN_HOURS else default
    if key == "ad_del":
        return value if value in ads.DELETE_HOURS else default
    if key == "ad_mode":
        return value if value in MODES else default
    if key == "ad_kind":
        return value if value in ads.KINDS else default
    if key == "ad_which":
        return value if value in WHICH else default
    if key == "ad_target":
        return value if value in ("main", "test") else default
    if key == "ad_photo_path":
        return value if isinstance(value, str) and value and Path(value).is_file() else ""
    if key == "ad_edit":
        ad = ads.load(value) if value else None
        return value if ad and ad["status"] in ("scheduled", "error", "missed") else ""
    if isinstance(default, bool):
        return value if isinstance(value, bool) else default
    if isinstance(default, int):
        return value if isinstance(value, int) and not isinstance(value, bool) else default
    if isinstance(default, str):
        return value if isinstance(value, str) else default
    return default


def _init():
    """Значення форми: із сесії, а чого там нема (віджет не малювався) — з чернетки на диску."""
    draft = None
    for key, default in _defaults().items():
        if key in SS:
            fixed = _fix(key, SS[key], default)
            if fixed is not SS[key] and fixed != SS[key]:
                SS[key] = fixed
            continue
        if draft is None:
            draft = ads.load_draft()
        SS[key] = _fix(key, draft.get(key, default), default)


def _draft_data():
    out = {}
    for k in DRAFT_KEYS:
        v = SS.get(k)
        if isinstance(v, date):
            v = v.isoformat()
        elif isinstance(v, dtime):
            v = v.strftime("%H:%M")
        out[k] = v
    return out


def _save_draft():
    data = _draft_data()
    sig = json.dumps(data, ensure_ascii=False, sort_keys=True)
    if SS.get("_ad_draft_sig") == sig:
        return
    try:
        ads.save_draft(data)
        SS["_ad_draft_sig"] = sig
    except OSError:
        pass  # чернетка — зручність, а не обов'язок


def _flash(kind, text):
    SS["ad_msg"] = (kind, text)


def _show_flash():
    if "ad_msg" in SS:
        kind, text = SS.pop("ad_msg")
        ui.notify(st, kind, text)


# =====================================================================
#  Дії (колбеки виконуються до того, як сторінка намалюється знову)
# =====================================================================
def _apply_tool():
    phrase = SS.get("ad_phrase", "")
    kind = SS.get("ad_kind", "link")
    new, n, err = ads.wrap(SS.get("ad_text", ""), phrase, kind, SS.get("ad_url", ""), SS.get("ad_which", "first"))
    if err:
        SS["ad_tool_msg"] = ("error", err)
        return
    SS["ad_text"] = new
    what = "посиланням" if kind == "link" else f"«{ads.KINDS[kind][0].lower()}»"
    SS["ad_tool_msg"] = ("ok", f"Готово: «{phrase.strip()}» тепер {what}" + (f" ({n} рази)" if n > 1 else "") + ".")
    SS["ad_phrase"] = ""
    _save_draft()


def _unwrap(index):
    SS["ad_text"] = ads.unwrap_link(SS.get("ad_text", ""), index)
    SS["ad_tool_msg"] = ("ok", "Посилання прибрано, текст лишився.")
    _save_draft()


def _on_photo(key):
    f = SS.get(key)
    if f is None:
        return
    try:
        path = ads.save_draft_photo(f.getvalue())
    except ValueError as e:
        _flash("error", f"Картинку не додано: {e}.")
        SS["ad_photo_n"] = SS.get("ad_photo_n", 0) + 1
        return
    SS["ad_photo_path"] = str(path)
    _save_draft()


def _remove_photo():
    path = SS.get("ad_photo_path", "")
    if path and Path(path).parent == ads.DRAFT_DIR:
        ads.clear_draft_photo()
    SS["ad_photo_path"] = ""
    SS["ad_photo_n"] = SS.get("ad_photo_n", 0) + 1
    _save_draft()


def _reset_form():
    keep_n = SS.get("ad_photo_n", 0)
    for k, v in _defaults().items():
        SS[k] = v
    SS["ad_photo_n"] = keep_n + 1
    SS.pop("ad_tool_msg", None)
    ads.clear_draft_photo()
    _save_draft()


def _ask_reset():
    SS["_ad_reset"] = True


def _confirm(on):
    SS["ad_confirm"] = on


def _on_mode():
    SS["ad_confirm"] = False
    _save_draft()


def _ask(ad_id, what):
    SS[f"ad_ask_{ad_id}"] = what


def _fill_from(ad_id, as_new):
    """Переносить рекламу у форму: для редагування (as_new=False) або як основу для нової."""
    ad = ads.load(ad_id)
    if not ad:
        _flash("error", "Цієї реклами вже немає.")
        return
    d = _defaults()
    for k, v in d.items():
        if k not in ("ad_photo_n",):
            SS[k] = v
    SS["ad_text"] = ad["source"]
    SS["ad_note"] = ad["note"][:300]
    SS["ad_btn_on"] = bool(ad["buttons"])
    for i in BTN:
        b = ad["buttons"][i] if i < len(ad["buttons"]) else {"text": "", "url": ""}
        SS[f"ad_b{i}t"], SS[f"ad_b{i}u"] = b["text"], b["url"]
    SS["ad_prev"], SS["ad_silent"], SS["ad_pin"] = ad["preview"], ad["silent"], ad["pin"]
    SS["ad_target"] = ad["target"]
    SS["ad_unpin"] = ad["unpin_after_h"] if ad["unpin_after_h"] in ads.UNPIN_HOURS else 0
    SS["ad_del"] = ad["delete_after_h"] if ad["delete_after_h"] in ads.DELETE_HOURS else 0
    w = ads.when(ad)
    if not as_new and w and w > datetime.now():
        SS["ad_mode"], SS["ad_date"], SS["ad_time"] = "later", w.date(), w.time().replace(second=0, microsecond=0)
    elif not as_new:
        SS["ad_mode"] = "later"  # пропущена чи з помилкою: найчастіше треба новий час
    photo = ads.photo_path(ad)
    SS["ad_photo_path"] = str(ads.draft_photo_copy(photo)) if photo else ""
    if not photo:
        ads.clear_draft_photo()
    SS["ad_photo_n"] = SS.get("ad_photo_n", 0) + 1
    SS["ad_edit"] = "" if as_new else ad_id
    _save_draft()
    _flash("ok", "Рекламу перенесено у форму. Зміни й опублікуй." if as_new else
           "Редагуєш рекламу: зміни текст чи час і натисни «Зберегти зміни».")


def _pending():
    """Дії, які мають змінити форму, виконуються тут — до того, як намалюються її поля."""
    if SS.pop("_ad_reset", False):
        _reset_form()
    load = SS.pop("_ad_load", None)
    if load:
        _fill_from(*load)


# =====================================================================
#  Попередній перегляд
# =====================================================================
@functools.lru_cache(maxsize=48)
def _thumb_uri(path, mtime, size, side=720):
    try:
        import io

        from PIL import Image

        img = Image.open(path)
        img.thumbnail((side, side))
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=82)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return ""


def _photo_uri(path, side=720):
    try:
        p = Path(path)
        stat = p.stat()
        return _thumb_uri(str(p), stat.st_mtime_ns, stat.st_size, side)
    except (OSError, TypeError):
        return ""


def _channel_name(target=None):
    target = target or SS.get("ad_target", "main")
    if target == "test":
        return botconfig.target_name("test")
    ch = botconfig.channel()
    if isinstance(ch, str):
        return ch
    return "Канал" if ch is None else "Твій канал"


def _domain(url):
    m = re.match(r"^[a-z]+://([^/?#]+)", url or "", re.I)
    return m.group(1) if m else url


def preview_html(source, photo_path="", buttons=(), show_preview=False, when=None, caption="", side=720, target=None):
    """Пост так, як його побачать у каналі (один рядок HTML — див. ui.py).
    side: розмір мініатюри картинки (у списках менший, щоб сторінка була легкою)."""
    htm, _ = ads.to_html(source)
    body = re.sub(r"\n?<blockquote>", "<blockquote>", htm)
    body = re.sub(r"</blockquote>\n?", "</blockquote>", body)
    body = body.replace('<span class="tg-spoiler">', '<span class="adp-sp" title="Спойлер: розкриється по кліку">')
    body = body.replace("<blockquote>", '<blockquote class="adp-q">')
    body = re.sub(r'<a href="([^"]*)">', r'<a href="\1" target="_blank" rel="noopener noreferrer">', body)
    body = body.replace("\n", "<br>")
    uri = _photo_uri(photo_path, side) if photo_path else ""
    img = f'<img class="adp-img" src="{uri}" alt="">' if uri else ""
    text = f'<div class="adp-text">{body}</div>' if body.strip() else ""
    if not (img or text):
        text = '<div class="adp-text adp-empty">Тут з\'явиться твій рекламний пост</div>'
    wp = ""
    if show_preview and not img:
        first = re.search(r'<a href="([^"]*)"', htm)
        if first:
            wp = (f'<div class="adp-wp"><b>{esc(_domain(first.group(1)))}</b>'
                  "<span>прев'ю сторінки за першим посиланням</span></div>")
    t = (when or datetime.now()).strftime("%H:%M")
    meta = f'<div class="adp-meta">👁 1,2K · {t}</div>'
    btns = ""
    if buttons:
        btns = '<div class="adp-btns">' + "".join(
            f'<a class="adp-btn" href="{esc(b["url"])}" target="_blank" rel="noopener noreferrer">{esc(" ".join(str(b["text"]).split()))}<i>↗</i></a>'
            for b in buttons
        ) + "</div>"
    name = _channel_name(target)
    cls = "adp-msg has-img" if img else "adp-msg"
    cap = f'<div class="adp-cap">{esc(caption)}</div>' if caption else ""
    return (
        f'<div class="adp"><div class="adp-top"><b class="adp-av">{esc(name.lstrip("@")[:1].upper() or "M")}</b>'
        f'<div><div class="adp-name">{esc(name)}</div><div class="adp-sub">канал</div></div></div>'
        f'<div class="adp-chat"><div class="{cls}">{img}{text}{wp}{meta}</div>{btns}</div>{cap}</div>'
    )


# =====================================================================
#  Форма
# =====================================================================
def _hours(n, zero):
    return zero if not n else f"через {n} год"


def _buttons_from_form():
    if not SS.get("ad_btn_on"):
        return []
    return [{"text": SS.get(f"ad_b{i}t", ""), "url": SS.get(f"ad_b{i}u", "")} for i in BTN]


def _use_ad_template():
    """Шаблон іде в поле тексту (якщо там уже щось було — додається нижче)."""
    key = SS.get("ad_tpl") or ""
    tpl = ads.AD_TEMPLATES.get(key)
    if not tpl:
        return
    cur = (SS.get("ad_text") or "").rstrip()
    SS["ad_text"] = (cur + "\n\n" + tpl) if cur else tpl
    SS["ad_tpl"] = ""
    _save_draft()


def _composer():
    editing = SS.get("ad_edit", "")
    if editing:
        ed = ads.load(editing)
        what = "заплановану рекламу" if ed and ed["status"] == "scheduled" else "рекламу, яка не вийшла"
        st.info(f"✎ Редагуєш {what}. Збережи зміни або скасуй редагування.")
        st.button("✕ Скасувати редагування", key="ad_cancel_edit", on_click=_ask_reset)

    st.markdown(ui.step(1, "Текст реклами", "Встав текст. Слова-посилання і жирний шрифт — інструментом нижче."), unsafe_allow_html=True)
    st.selectbox("Шаблон", [""] + list(ads.AD_TEMPLATES), key="ad_tpl", on_change=_use_ad_template,
                 format_func=lambda k: "📋 Почати з готового шаблону…" if not k else k, label_visibility="collapsed",
                 help="Готові блоки з емодзі й позначками. Заміни слова в [дужках] на свої.")
    st.text_area(
        "Текст реклами",
        key="ad_text",
        height=230,
        placeholder="Наприклад:\nНайкраща музика для навчання — у каналі Lo-Fi Room. Підписуйся!",
        on_change=_save_draft,
        label_visibility="collapsed",
    )
    with st.expander("✍ Позначки для оформлення (можна писати й вручну)"):
        st.markdown(
            "`[текст](@канал)` — слово-посилання · `**жирний**` · `__курсив__` · `++підкреслений++` · "
            "`~~закреслений~~` · `||спойлер||` · `` `моноширинний` `` · `> цитата` на початку рядка\n\n"
            "Посилання може бути **@канал**, **t.me/канал**, **https://сайт** або просто **сайт.com**."
        )

    text = SS.get("ad_text", "")
    with st.container(border=True):
        st.markdown(
            '<div class="card-h"><div class="card-t">🔗 Зробити слово посиланням</div>'
            '<div class="card-s">Впиши слово чи фразу з тексту й куди вона має вести. '
            "Читач натисне на неї — і перейде на канал чи сайт.</div></div>",
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns([1.3, 1])
        c1.text_input("Слово або фраза з тексту", key="ad_phrase", placeholder="наприклад: Lo-Fi Room")
        c2.selectbox("Що зробити", list(ads.KINDS), format_func=lambda k: ads.KINDS[k][0], key="ad_kind")
        kind = SS.get("ad_kind", "link")
        if kind == "link":
            st.text_input(
                "Куди веде посилання",
                key="ad_url",
                placeholder="@канал, t.me/канал або https://сайт",
                help="@імя_каналу перетвориться на https://t.me/імя_каналу.",
            )
            raw_url = SS.get("ad_url", "").strip()
            if raw_url and not ads.normalize_url(raw_url):
                st.caption("⚠ Це не схоже на посилання: потрібен @канал, t.me/канал або https://сайт.")
        phrase = SS.get("ad_phrase", "").strip()
        hits = ads.find_phrase(text, phrase, whole_links=(kind == "link")) if phrase else []
        if len(hits) > 1:
            st.radio(f"Фраза є в тексті {len(hits)} рази. Оформити:", list(WHICH), format_func=WHICH.get,
                     key="ad_which", horizontal=True)
        elif phrase and not hits:
            st.caption("Такої фрази в тексті поки немає (або вона вже посилання). Перевір написання.")
        ready = bool(phrase and hits and (kind != "link" or ads.normalize_url(SS.get("ad_url", ""))))
        st.button("✓ Застосувати", key="ad_apply", on_click=_apply_tool, disabled=not ready, use_container_width=True)
        if "ad_tool_msg" in SS:
            k, m = SS.pop("ad_tool_msg")
            (st.success if k == "ok" else st.error)(m)

    found = ads.links(text)
    if found:
        st.markdown('<div class="rail-title">Посилання в тексті</div>', unsafe_allow_html=True)
        for i, (label, raw, norm, _, _) in enumerate(found):
            a, b = st.columns([6, 1])
            label_txt = re.sub(r"[*_+~|`]", "", label)
            if norm:
                a.markdown(
                    f'<div class="adl"><b>{esc(label_txt)}</b><span>→</span>'
                    f'<a href="{esc(norm)}" target="_blank" rel="noopener noreferrer">{esc(norm)}</a></div>',
                    unsafe_allow_html=True,
                )
            else:
                a.markdown(f'<div class="adl bad"><b>{esc(label_txt)}</b><span>→</span><em>{esc(raw)} — неправильна адреса</em></div>',
                           unsafe_allow_html=True)
            b.button("✕", key=f"ad_unw_{i}", on_click=_unwrap, args=(i,), help="Прибрати посилання (текст лишиться)",
                     use_container_width=True)

    st.markdown(ui.step(2, "Картинка і кнопки", "Необов'язково. Кнопки з'являться під постом."), unsafe_allow_html=True)
    path = SS.get("ad_photo_path", "")
    if path and Path(path).is_file():
        a, b = st.columns([3, 2])
        size = Path(path).stat().st_size
        a.markdown(ui.chips([(f"🖼 Картинка додана · {size / 1024:.0f} КБ", "accent")]), unsafe_allow_html=True)
        b.button("✕ Прибрати картинку", key="ad_photo_rm", on_click=_remove_photo, use_container_width=True)
    else:
        up_key = f"ad_photo_up_{SS.get('ad_photo_n', 0)}"
        st.file_uploader(
            "Картинка (необов'язково)",
            type=["jpg", "jpeg", "png", "webp"],
            key=up_key,
            on_change=_on_photo,
            args=(up_key,),
            help=f"З картинкою текст може бути до {ads.CAPTION_LIMIT} символів (обмеження Telegram).",
        )
    getattr(st, "toggle", st.checkbox)("Кнопки під постом", key="ad_btn_on", on_change=_save_draft)
    if SS.get("ad_btn_on"):
        for i in BTN:
            a, b = st.columns(2)
            a.text_input(f"Кнопка {i + 1}: напис", key=f"ad_b{i}t", max_chars=64, on_change=_save_draft,
                         placeholder="Підписатися" if i == 0 else "")
            b.text_input(f"Кнопка {i + 1}: посилання", key=f"ad_b{i}u", on_change=_save_draft,
                         placeholder="@канал або https://…" if i == 0 else "")
        st.caption("Порожні кнопки не додаються.")

    st.markdown(ui.step(3, "Параметри", "Як поводитися посту в каналі."), unsafe_allow_html=True)
    with st.container(border=True):
        a, b = st.columns(2)
        has_photo = bool(path and Path(path).is_file())
        a.checkbox("Прев'ю посилання під текстом", key="ad_prev", on_change=_save_draft, disabled=has_photo,
                   help="Telegram покаже картку сайту чи каналу з першого посилання. З картинкою не працює.")
        a.checkbox("Без звуку", key="ad_silent", on_change=_save_draft,
                   help="Підписники отримають сповіщення без звуку.")
        b.checkbox("📌 Закріпити в каналі", key="ad_pin", on_change=_save_draft,
                   help="Боту потрібне право адміністратора «Редагувати повідомлення».")
        b.selectbox("Відкріпити", ads.UNPIN_HOURS, format_func=lambda n: _hours(n, "Не відкріплювати"),
                    key="ad_unpin", on_change=_save_draft, disabled=not SS.get("ad_pin"))
        st.selectbox(
            "Прибрати з каналу",
            ads.DELETE_HOURS,
            format_func=lambda n: _hours(n, "Не прибирати") + (" (максимум для бота)" if n == 47 else ""),
            key="ad_del",
            on_change=_save_draft,
            help=f"Бот може видаляти свої повідомлення лише протягом {ads.DELETE_LIMIT_H} годин після публікації. "
            "Наприклад, формат «1/24»: закріпити на 1 год, прибрати через 24 год.",
        )
        st.text_input("Нотатка для себе (у канал не йде)", key="ad_note", on_change=_save_draft,
                      placeholder="замовник, ціна, умови…", max_chars=300)


def _fields(when):
    return {
        "source": SS.get("ad_text", ""),
        "note": SS.get("ad_note", "").strip(),
        "buttons": _buttons_from_form(),
        "preview": bool(SS.get("ad_prev")),
        "silent": bool(SS.get("ad_silent")),
        "pin": bool(SS.get("ad_pin")),
        "unpin_after_h": int(SS.get("ad_unpin") or 0) if SS.get("ad_pin") else 0,
        "delete_after_h": int(SS.get("ad_del") or 0),
        "when": when.strftime(ads.FMT),
        "target": SS.get("ad_target", "main") if target_ui.has_test() else "main",
    }


def _photo_src():
    p = SS.get("ad_photo_path", "")
    return p if p and Path(p).is_file() else None


def _publish_now(fields):
    """Створює (або оновлює редаговану) рекламу і відразу публікує."""
    try:
        ad = ads.store(fields, _photo_src(), ad_id=SS.get("ad_edit") or None, sending=True)
    except (ValueError, OSError) as e:
        return False, str(e)
    ok, msg = ads.publish(ad["id"], claimed=True)
    if not ok:
        SS["ad_edit"] = ad["id"]  # наступна спроба оновить цей самий запис, а не створить копію
    return ok, msg


def _side(configured):
    text = SS.get("ad_text", "")
    photo = _photo_src()
    buttons, _ = ads.norm_buttons(_buttons_from_form())
    htm, length, limit, errors, warnings = ads.check(text, bool(photo), _buttons_from_form())
    mode = SS.get("ad_mode", "now")
    when = datetime.combine(SS["ad_date"], SS["ad_time"]) if mode == "later" else datetime.now()

    st.markdown(ui.step(4, "Як це виглядатиме", "Посилання в прев'ю можна натиснути."), unsafe_allow_html=True)
    st.markdown(
        preview_html(text, photo or "", buttons, bool(SS.get("ad_prev")) and not photo, when),
        unsafe_allow_html=True,
    )
    n_links = len(re.findall(r"<a href=", htm))
    stats = [(f"{length} / {limit} символів", "bad" if length > limit else ("warn" if length > limit * 0.9 else ""))]
    if n_links:
        stats.append((f"🔗 посилань: {n_links}", "accent"))
    if buttons:
        stats.append((f"кнопок: {len(buttons)}", ""))
    st.markdown(ui.chips(stats), unsafe_allow_html=True)
    if text.strip() or photo:
        for e in errors:
            st.error(e)
        for w in warnings:
            st.warning(w)

    st.markdown(ui.step(5, "Публікація", "Одразу або в обраний час."), unsafe_allow_html=True)
    editing = SS.get("ad_edit", "")
    blocked = bool(errors) or not (text.strip() or photo)
    with st.container(border=True):
        target_ui.picker("ad_target", on_change=_save_draft)
        st.radio("Коли", list(MODES), format_func=MODES.get, key="ad_mode", horizontal=True,
                 on_change=_on_mode, label_visibility="collapsed")
        if SS.get("ad_mode") == "later":
            a, b = st.columns(2)
            with a:
                _date_input("Дата", key="ad_date", min_value=date.today(), on_change=_save_draft)
            b.time_input("Час", key="ad_time", step=300, on_change=_save_draft)
            when = datetime.combine(SS["ad_date"], SS["ad_time"])
            late = when <= datetime.now()
            if late:
                st.warning("Цей час уже минув. Обери пізніший або публікуй зараз.")
            else:
                st.caption(
                    f"Вийде {when:%d.%m.%Y о %H:%M} ({_human_until(when)}). Програма має бути запущена в цей час; "
                    "пауза черги рекламу не зупиняє."
                )
            label = "💾 Зберегти зміни" if editing else "🗓 Запланувати"
            if st.button(label, key="ad_schedule", type="primary", disabled=blocked or late, use_container_width=True):
                try:
                    ads.store(_fields(when), _photo_src(), ad_id=editing or None)
                except (ValueError, OSError) as e:
                    _flash("error", f"Не вдалося зберегти: {e}")
                else:
                    _flash("ok", f"Рекламу заплановано на {when:%d.%m.%Y %H:%M}.")
                    SS["_ad_reset"] = True
                st.rerun()
        elif not SS.get("ad_confirm"):
            st.button("🧪 Опублікувати зараз у тестовий канал" if SS.get("ad_target") == "test" else "🚀 Опублікувати зараз",
                      key="ad_now", type="primary", on_click=_confirm, args=(True,),
                      disabled=blocked or not configured, use_container_width=True)
            if not configured:
                st.caption("Спершу вкажи бота й канал: Налаштування → Бот і канал.")
        else:
            st.info(f"Опублікувати рекламу в {_channel_name()} просто зараз?")
            a, b = st.columns(2)
            if a.button("✓ Так, опублікувати", key="ad_now_yes", type="primary", disabled=blocked,
                        use_container_width=True):
                SS["ad_confirm"] = False
                with st.spinner("Публікую рекламу…"):
                    ok, msg = _publish_now(_fields(datetime.now()))
                if ok:
                    _flash("ok" if msg == "Опубліковано." else "warn", "Рекламу опубліковано в каналі. " +
                           ("" if msg == "Опубліковано." else msg))
                    SS["_ad_reset"] = True
                else:
                    _flash("error", f"Не вдалося опублікувати: {msg}")
                st.rerun()
            b.button("Скасувати", key="ad_now_no", on_click=_confirm, args=(False,), use_container_width=True)
        st.button("🧹 Очистити форму", key="ad_clear", on_click=_ask_reset, use_container_width=True)


def _date_input(label, **kw):
    """Дата у звичному форматі ДД.ММ.РРРР (старі версії Streamlit параметра format не знають)."""
    try:
        return st.date_input(label, format="DD.MM.YYYY", **kw)
    except TypeError:
        return st.date_input(label, **kw)


def _human_until(dt):
    secs = int((dt - datetime.now()).total_seconds())
    if secs < 3600:
        return f"через {max(1, secs // 60)} хв"
    if secs < 86400:
        return f"через {secs // 3600} год {secs % 3600 // 60} хв"
    return f"через {secs // 86400} дн"


# =====================================================================
#  Списки
# =====================================================================
def _auto_refresh(seconds):
    def deco(fn):
        if hasattr(st, "fragment"):
            try:
                return st.fragment(run_every=seconds)(fn)
            except TypeError:
                return fn
        return fn

    return deco


def _ad_pills(ad, now):
    pills = []
    st_ = ad["status"]
    if st_ == "scheduled":
        pills.append(ui.when_pill(ads.when(ad), now))
    elif st_ == "sent":
        sent = ads.parse_dt(ad["sent_at"])
        pills.append((f"✓ {sent:%d.%m %H:%M}" if sent else "✓ опубліковано", "good"))
        if ad["deleted_at"]:
            pills.append(("прибрано з каналу", ""))
        if ad["pinned"]:
            pills.append(("📌 закріплено", "accent"))
        unpin_at = ads.parse_dt(ad["unpin_at"])
        if ad["pinned"] and unpin_at:
            pills.append((f"відкріпиться {unpin_at:%d.%m %H:%M}", ""))
        delete_at = ads.parse_dt(ad["delete_at"])
        if delete_at and not ad["deleted_at"]:
            pills.append((f"🗑 прибереться {delete_at:%d.%m %H:%M}", "warn"))
    elif st_ == "sending":
        pills.append(("відправляється…", "warn"))
    else:
        w = ads.when(ad)
        pills.append((f"{ads.STATUS[st_]}" + (f" · {w:%d.%m %H:%M}" if w else ""), "bad"))
    if st_ != "sent":
        if ad["pin"]:
            pills.append(("📌 закріпити" + (f" на {ad['unpin_after_h']} год" if ad["unpin_after_h"] else ""), ""))
        if ad["delete_after_h"]:
            pills.append((f"🗑 прибрати через {ad['delete_after_h']} год", ""))
    if target_ui.pill(ad["target"]):
        pills.append(target_ui.pill(ad["target"]))
    if ad["photo"]:
        pills.append(("🖼 картинка", ""))
    if ad["buttons"]:
        pills.append((f"кнопок: {len(ad['buttons'])}", ""))
    n = len(ads.links(ad["source"]))
    if n:
        pills.append((f"🔗 {n}", "accent"))
    return pills


def _card(ad, now):
    aid = ad["id"]
    ask = SS.get(f"ad_ask_{aid}")
    with st.container(border=True):
        st.markdown(ui.post_head("📣", ads.title(ad), ad["note"], _ad_pills(ad, now)), unsafe_allow_html=True)
        if ad["error"] and ad["status"] in ("error", "missed"):
            retry = ads.parse_dt(ad.get("retry_at", ""))
            st.caption("⚠ " + ad["error"] + (f" · спробую ще раз о {retry:%H:%M} (спроба {ad['auto_tries']} з {ads.AUTO_TRIES})"
                                             if retry else ""))
        if ad["warning"]:
            st.caption("⚠ " + ad["warning"])
        link = ads.message_link(ad["chat"], ad["message_id"]) if ad["status"] == "sent" and not ad["deleted_at"] else ""
        if link:
            st.markdown(f'<div class="adl-open"><a href="{esc(link)}" target="_blank" rel="noopener noreferrer">'
                        "Відкрити в Telegram ↗</a></div>", unsafe_allow_html=True)
        # прев'ю малюємо лише на вимогу: картинка й HTML не ганяються з кожним оновленням списку
        if st.checkbox("👁 Як виглядає", key=f"ad_pv_{aid}"):
            st.markdown(preview_html(ad["source"], ads.photo_path(ad) or "", ad["buttons"],
                                     ad["preview"] and not ad["photo"], ads.when(ad) or now, side=360,
                                     target=ad["target"]),
                        unsafe_allow_html=True)

        if ask:
            question = {
                "now": f"Опублікувати цю рекламу в {_channel_name(ad['target'])} зараз?",
                "del": "Видалити цю рекламу? Вона не вийде.",
                "chan": "Прибрати пост із каналу? Підписники його більше не побачать.",
            }[ask]
            st.warning(question)
            a, b = st.columns(2)
            if a.button("✓ Так", key=f"ad_yes_{aid}", type="primary", use_container_width=True):
                SS.pop(f"ad_ask_{aid}", None)
                if ask == "now":
                    with st.spinner("Публікую…"):
                        ok, msg = ads.publish(aid)
                    _flash("ok" if ok else "error", "Рекламу опубліковано." if ok else f"Не вдалося: {msg}")
                elif ask == "del":
                    try:
                        ads.remove(aid)
                        _flash("ok", "Рекламу перенесено в кошик (унизу сторінки, 7 днів).")
                    except ValueError as e:
                        _flash("error", str(e))
                else:
                    with st.spinner("Прибираю з каналу…"):
                        ok, msg = ads.delete_from_channel(aid)
                    _flash("ok" if ok else "error", msg if ok else f"Не вдалося прибрати: {msg}")
                st.rerun()
            b.button("Ні", key=f"ad_no_{aid}", on_click=_ask, args=(aid, None), use_container_width=True)
            return

        status = ad["status"]
        if status == "sending":
            st.caption("Реклама саме відправляється. Оновлю список за кілька секунд.")
            return
        cols = st.columns(3)
        if status in ("scheduled", "error", "missed"):
            if cols[0].button("✎ Змінити", key=f"ad_ed_{aid}", use_container_width=True):
                SS["_ad_load"] = (aid, False)
                st.rerun()
            cols[1].button("🚀 Зараз", key=f"ad_pn_{aid}", on_click=_ask, args=(aid, "now"), use_container_width=True)
            cols[2].button("🗑 Видалити", key=f"ad_rm_{aid}", on_click=_ask, args=(aid, "del"), use_container_width=True)
        else:
            if cols[0].button("↻ Як новий", key=f"ad_cp_{aid}", use_container_width=True,
                              help="Перенести текст, картинку й кнопки у форму, щоб опублікувати ще раз."):
                SS["_ad_load"] = (aid, True)
                st.rerun()
            sent = ads.parse_dt(ad["sent_at"])
            can_delete = (not ad["deleted_at"] and sent is not None
                          and now - sent < timedelta(hours=ads.DELETE_LIMIT_H))
            if ad["pinned"]:
                if cols[1].button("📌 Відкріпити", key=f"ad_up_{aid}", use_container_width=True):
                    ok, msg = ads.unpin(aid)
                    _flash("ok" if ok else "error", msg if ok else f"Не вдалося відкріпити: {msg}")
                    st.rerun()
            elif can_delete:
                cols[1].button("🗑 З каналу", key=f"ad_dc_{aid}", on_click=_ask, args=(aid, "chan"),
                               use_container_width=True, help="Прибрати пост із каналу (бот може це лише 48 год).")
            if cols[2].button("✕ Зі списку", key=f"ad_fg_{aid}", use_container_width=True,
                              help="Прибрати лише запис у панелі. Пост у каналі лишиться."):
                try:
                    ads.remove(aid)
                except ValueError as e:
                    _flash("error", str(e))
                st.rerun()


def _grid(items, now):
    cols = st.columns(2)
    for i, ad in enumerate(items):
        with cols[i % 2]:
            _card(ad, now)


SENT_SHOW = 20


@_auto_refresh(30)
def _lists():
    now = datetime.now()
    up, att, done = ads.upcoming(), ads.attention(), ads.sent()
    if att:
        st.markdown(ui.step(6, "Потребують уваги", "Реклама, яка не вийшла: опублікуй вручну або признач новий час."),
                    unsafe_allow_html=True)
        _grid(att, now)
    st.markdown(ui.step(7 if att else 6, "Рекламні пости", "Заплановані й уже опубліковані."), unsafe_allow_html=True)
    t1, t2 = st.tabs([f"🗓 Заплановані · {len(up)}", f"✓ Опубліковані · {len(done)}"])
    with t1:
        if up:
            show = max(SENT_SHOW // 2, int(SS.get("ad_up_show", SENT_SHOW // 2)))
            _grid(up[:show], now)
            if len(up) > show:
                st.button(f"⌄ Показати ще ({show} з {len(up)})", key="ad_up_more", use_container_width=True,
                          on_click=lambda: SS.__setitem__("ad_up_show", show + SENT_SHOW // 2))
        else:
            st.markdown(ui.empty("◌", "Запланованої реклами немає", "Обери «Запланувати» у формі вище."),
                        unsafe_allow_html=True)
    with t2:
        if done:
            _grid(done[:SENT_SHOW], now)
            if len(done) > SENT_SHOW:
                st.caption(f"І ще {len(done) - SENT_SHOW} старіших (лежать у папці ads).")
        else:
            st.markdown(ui.empty("◌", "Опублікованої реклами ще немає"), unsafe_allow_html=True)
    _ad_trash()


def _ad_trash():
    """95. Видалена реклама — тиждень у кошику."""
    import trash

    gone = [it for it in trash.items() if it.get("kind") == "ad"]
    if not gone:
        return
    with st.expander(f"🗑 Видалена реклама · {len(gone)} (зберігається {trash.KEEP_DAYS} днів)"):
        for it in gone[:15]:
            a, b = st.columns([4, 1.3])
            a.markdown(f'<div class="adl"><b>{esc(it.get("label") or "реклама")}</b><span>ще {it["days_left"]} дн.</span></div>',
                       unsafe_allow_html=True)
            if b.button("↩ Відновити", key=f"ad_tr_{it['slot'].name}", use_container_width=True):
                try:
                    trash.restore(it["slot"])
                    _flash("ok", "Рекламу відновлено.")
                except Exception as e:
                    _flash("error", f"Не вдалося відновити: {e}")
                st.rerun()


def _summary():
    up, att, done = ads.upcoming(), ads.attention(), ads.sent()
    now = datetime.now()
    month = [a for a in done if (ads.parse_dt(a["sent_at"]) or now) > now - timedelta(days=30)]
    items = [ui.mini("заплановано", len(up))]
    if up:
        w = ads.when(up[0])
        items.append(ui.mini("найближча", esc(w.strftime("%d.%m %H:%M")) if w else "—", "good"))
    items.append(ui.mini("за 30 днів", len(month)))
    live = [a for a in done if not a["deleted_at"] and a["pinned"]]
    if live:
        items.append(ui.mini("закріплено", len(live), "accent"))
    if att:
        items.append(ui.mini("потребують уваги", len(att), "bad"))
    st.markdown(ui.minis(items), unsafe_allow_html=True)


def render(S=None):
    _pending()
    _init()
    configured = botconfig.is_configured()
    if not configured:
        st.warning(f"{botconfig.problem()}: Налаштування → Бот і канал. Скласти рекламу можна вже зараз, "
                   "опублікувати — після налаштування.")
    _summary()
    _fragment(_editor)(configured)
    _lists()
    _save_draft()


def _fragment(fn):
    if hasattr(st, "fragment"):
        try:
            return st.fragment(fn)
        except Exception:
            return fn
    return fn


def _editor(configured):
    """Форма + прев'ю. Окремий фрагмент: поки пишеш текст і тиснеш інструменти,
    перемальовується лише він, а не вся сторінка зі списками."""
    _pending()
    _init()
    _show_flash()
    left, right = st.columns([1.2, 1], gap="large")
    with left:
        _composer()
    with right:
        _side(configured)
    _save_draft()
