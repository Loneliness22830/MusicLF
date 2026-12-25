"""Сторінка «Налаштування»: розділи ліворуч, кожна зміна зберігається одразу."""
import asyncio
import html
import re
from pathlib import Path
import json
import os
from datetime import datetime

import streamlit as st

import appsettings as A
import applog
import botconfig
import autostart
import diagnostics
import media
import setup_page
import tagger
import theme
import ui
from poster import BASE, DONE, QUEUE, list_queue
from scheduler import notify_test, send_digest_now

# Розділи — за задачами: що саме хочеш налаштувати (а не як це влаштовано всередині).
SECTIONS = {
    "bot": "📡 Канал і бот",
    "work": "🗓 Пости й розклад",
    "songs": "🎵 Пісні й відео",
    "notify": "🔔 Сповіщення",
    "look": "🎨 Вигляд",
    "ui": "🧩 Меню й сторінки",
    "system": "🛠 Система",
}
SECTION_ALIAS = {"chat": "bot"}  # старі назви розділів (збережені в пам'яті інтерфейсу, посилання з інших сторінок)

_S = {}  # поточні налаштування (їх передає render)


# =====================================================================
#  Допоміжне: віджети, які зберігають значення одразу після зміни
# =====================================================================
def _on_change(key, wkey, from_widget, extra):
    value = st.session_state[wkey]
    if from_widget:
        value = from_widget(value)
    if key == "sig_url" and str(value).strip() and not A.valid_url(value):
        # некоректне посилання не зберігаємо, а попереднє не стираємо
        st.session_state["settings_msg"] = ("error", "Посилання має починатися з https:// (або tg://), тому його не збережено.")
        return
    data = {key: value}
    if extra:
        data.update(extra)
    new = A.put(**data)
    if key in A.LOOK_KEYS:
        theme.sync_streamlit_theme(new)


ALWAYS_SHOW = set()  # вимкнені, але все одно показані (поки таких немає)
_BOUND = []  # налаштування, показані в поточному розділі (для «Скинути цей розділ»)
LOOK_KEYS = ["mode", "preset", "accent", "radius", "font", "density", "glass", "bg_style", "bg_strength", "bg_motion",
             "bg_dim", "bg_blur", "sheet_transp", "side_transp", "glass_blur", "ui_motion", "lite_mode", "neon_c1",
             "neon_c2", "neon_shape", "neon_width", "neon_effect", "neon_speed", "auto_mode", "dark_from", "dark_to",
             "head_font", "accent_from_cover"]
NO_RESET = {"paused", "chat_admins", "notify_chat_id", "test_channel", "ui_version", "pin_hash"}


LABELS = {}  # ключ налаштування -> підпис (для «Змінено» і пошуку)


def bind(widget, label, key, *, to_widget=None, from_widget=None, extra=None, **kw):
    """Малює віджет, значення якого береться з settings.json і туди ж
    зберігається при зміні. extra: ще налаштування, які змінюються разом.
    Залежне налаштування, вимкнене через інше (disabled=True), не малюється зовсім — менше шуму."""
    if key not in _BOUND:
        _BOUND.append(key)
    LABELS.setdefault(key, label)
    if kw.get("disabled") is True and key not in ALWAYS_SHOW:
        return _S[key]
    if widget is st.multiselect:  # замість англійського «Choose options»
        kw.setdefault("placeholder", "Нічого не приховано" if key == "hidden_pages" else "Обери…")
    wkey = f"cfg_{key}"
    value = _S[key]
    st.session_state[wkey] = to_widget(value) if to_widget else value
    return widget(label, key=wkey, on_change=_on_change, args=(key, wkey, from_widget, extra), **kw)


def _time_widget(label, key, **kw):
    return bind(
        st.time_input, label, key,
        to_widget=A.parse_time, from_widget=lambda t: t.strftime("%H:%M"),
        step=300, **kw,
    )


def show_all():
    return bool(_S.get("set_all"))


def _card(title, hint=None, adv=False):
    """Картка налаштувань. adv=True — додаткова: у режимі «Прості» вона згорнута в один рядок."""
    if adv and not show_all():
        return st.expander(f"{title} · додатково")
    box = st.container(border=True)
    with box:
        sub = f'<div class="card-s">{html.escape(hint)}</div>' if hint else ""
        st.markdown(
            f'<div class="card-h"><div class="card-t">{html.escape(title)}</div>{sub}</div>',
            unsafe_allow_html=True,
        )
    return box


def _flash():
    if "settings_msg" in st.session_state:
        kind, text = st.session_state.pop("settings_msg")
        ui.notify(st, kind, text)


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


# =====================================================================
#  Розділ «Бот і канал»
# =====================================================================
def _use_channel_link(url):
    A.put(sig_url=url)


def _sig_link_block(key, title, toggle_label, url_label, placeholder, how, emojis):
    """Частина підпису під піснею з посиланням (Spotify, TikTok)."""
    name = {"spotify": "Spotify", "tiktok": "TikTok"}[key]
    st.markdown(f'<div class="rail-title">{html.escape(title)}</div>', unsafe_allow_html=True)
    bind(st.toggle if hasattr(st, "toggle") else st.checkbox, toggle_label, f"{key}_sig_on",
         help="Через невеликий проміжок після основного підпису, тим самим шрифтом.")
    if not _S[f"{key}_sig_on"]:
        return
    bind(st.text_input, url_label, f"{key}_sig_url", placeholder=placeholder,
         help=f"{how} Для окремого поста своє посилання можна вказати в «Черга» → «✎ Підпис і теги».")
    c1, c2 = st.columns([1, 2])
    with c1:
        bind(st.selectbox, "Смайлик", f"{key}_sig_emoji", options=emojis, format_func=lambda e: e or "без смайлика")
    with c2:
        bind(st.text_input, "Текст", f"{key}_sig_text", max_chars=40)
    url = _S[f"{key}_sig_url"]
    if not url:
        st.caption(f"⚠ Посилання ще не вказано — поки його нема, «{name}» у підписі не з'явиться.")
    elif key not in url.lower():
        st.caption(f"⚠ Це посилання не схоже на {name} — перевір, чи скопіював правильне.")


def _save_test_channel():
    raw = st.session_state.get("test_ch_in", "").strip()
    if not raw:
        A.put(test_channel="")
        st.session_state["settings_msg"] = ("ok", "Тестовий канал прибрано: усе публікується в основний.")
        return
    value, err = botconfig.normalize_channel(raw)
    if err:
        st.session_state["settings_msg"] = ("error", f"Тестовий канал не збережено: {err}")
        return
    if str(value) == str(botconfig.channel()):
        st.session_state["settings_msg"] = ("error", "Це твій основний канал. Для тестів потрібен окремий канал.")
        return
    A.put(test_channel=str(value))
    st.session_state["test_ch_in"] = str(value)
    st.session_state["settings_msg"] = ("ok", f"Тестовий канал збережено: {value}. Тепер при публікації можна обрати, куди.")


def _clear_test_channel():
    st.session_state["test_ch_in"] = ""
    _save_test_channel()


def _test_channel_card(cred):
    with _card(
        "🧪 Тестовий канал",
        "Окремий канал, щоб подивитись, як виглядатиме пост, перш ніж публікувати по-справжньому. "
        "Додай туди бота адміністратором із правом «Публікація повідомлень». Після цього в «Новий пост», "
        "«Пакетно», «Реклама» й у черзі з'явиться вибір: основний канал чи тестовий.",
        adv=True,
    ):
        cur = botconfig.test_channel()
        st.markdown(
            f'<div class="kv"><span>Тестовий канал</span><span>{html.escape(str(cur)) if cur else "не вказано"}</span></div>',
            unsafe_allow_html=True,
        )
        if "test_ch_in" not in st.session_state:
            st.session_state["test_ch_in"] = str(cur) if cur else ""
        st.text_input("Тестовий канал", key="test_ch_in", placeholder="@мій_тестовий_канал, t.me/… або -100…")
        c1, c2, c3 = st.columns(3)
        c1.button("💾 Зберегти", key="test_ch_save", on_click=_save_test_channel, use_container_width=True)
        check = c2.button("🔌 Перевірити", key="test_ch_check", disabled=not (cur and botconfig.valid_token(cred["token"])),
                          use_container_width=True)
        c3.button("✕ Прибрати", key="test_ch_clear", on_click=_clear_test_channel, disabled=not cur,
                  use_container_width=True)
        if check:
            with st.spinner("Перевіряю тестовий канал..."):
                try:
                    results, _ok = asyncio.run(botconfig.check_online(cred["token"], cur))
                except Exception as e:
                    results = [(botconfig.BAD, "Перевірка Telegram", f"не вдалася: {e}")]
            setup_page.show_results(results)


def section_bot():
    cred = botconfig.load()
    value, _ = botconfig.normalize_channel(cred["channel"])
    with _card("Бот і канал", "Зміни діють одразу, перезапускати панель не треба."):
        has_token = botconfig.valid_token(cred["token"])
        st.markdown(
            f'<div class="kv"><span>Токен бота</span><span>{botconfig.mask(cred["token"]) if has_token else "не заповнено"}</span></div>'
            f'<div class="kv"><span>Канал</span><span>{value if value is not None else "не заповнено"}</span></div>',
            unsafe_allow_html=True,
        )
        setup_page.flash()
        setup_page.credentials_form("set")
        if botconfig.is_configured() and st.button("🔌 Перевірити зв'язок із Telegram"):
            with st.spinner("Перевіряю..."):
                try:
                    results, _ok = asyncio.run(botconfig.check_online(cred["token"], value))
                except Exception as e:
                    results = [(botconfig.BAD, "Перевірка Telegram", f"не вдалася: {e}")]
            setup_page.show_results(results)

    _test_channel_card(cred)

    with _card(
        "Підпис під піснями",
        "Текст, який бот додає під кожною піснею. Натискання на нього відкриває посилання.",
    ):
        c1, c2 = st.columns(2)
        with c1:
            bind(st.text_input, "Текст підпису", "sig_text", max_chars=200,
                 help="Порожньо: пісні підуть без підпису.")
        with c2:
            bind(st.text_input, "Посилання з підпису", "sig_url",
                 help="Куди веде натискання на підпис. Починається з https://. Порожньо: підпис без посилання.")
        c1, c2 = st.columns(2)
        with c1:
            bind(st.checkbox, "Жирний", "sig_bold")
        with c2:
            bind(st.checkbox, "Курсив", "sig_italic")
        suggested = botconfig.suggest_link(cred["channel"])
        if suggested and suggested != _S["sig_url"]:
            st.button(f"🔗 Підставити посилання на мій канал ({suggested})",
                      on_click=_use_channel_link, args=(suggested,))
        _sig_link_block("spotify", "🎧 Spotify у підписі", "Додавати посилання на плейлист Spotify",
                        "Посилання на плейлист за замовчуванням", "https://open.spotify.com/playlist/…",
                        "Spotify → плейлист → «…» → «Поділитися» → «Копіювати посилання».", A.SPOTIFY_EMOJI)
        _sig_link_block("tiktok", "🎵 TikTok у підписі", "Додавати посилання на TikTok",
                        "Посилання на TikTok за замовчуванням", "https://www.tiktok.com/@…",
                        "TikTok → профіль → «Поділитися профілем» → «Копіювати посилання».", A.TIKTOK_EMOJI)
        bind(st.checkbox, "🔘 Spotify і TikTok — кнопками під піснею (а не посиланнями в тексті)", "sig_buttons",
             help="Під кожною піснею з'являться кнопки. Для файлів понад 50 МБ (через Telegram-акаунт) "
                  "кнопок не буває — там посилання лишаться в тексті.")
        bind(st.checkbox, "📢 Додати кнопку «Поділитися» (надіслати посилання на канал друзям)", "share_button",
             disabled=not _S["sig_buttons"],
             help="Працює, якщо «Посилання з підпису» — це посилання t.me на канал.")
        st.caption("Так це виглядатиме під піснею:")
        setup_page.signature_preview(_S)
        if _S["sig_buttons"]:
            btns = botconfig.link_buttons(_S)
            if btns:
                st.markdown('<div class="adp-btns" style="max-width:420px">' + "".join(
                    f'<span class="adp-btn">{html.escape(t)}</span>' for t, _ in btns) + "</div>", unsafe_allow_html=True)
            else:
                st.caption("Кнопок поки немає: увімкни Spotify або TikTok і вкажи посилання.")
        st.caption("Підпис під відео задається окремо: «Публікація» → «Підпис до відео за замовчуванням».")


# =====================================================================
#  Розділ «Пісні»
# =====================================================================
COVER_LABELS = {
    "replace": "Замінювати на мою",
    "remove": "Прибирати обкладинку",
    "keep": "Не чіпати",
}


def _on_cover_upload():
    up = st.session_state.get("cover_upload")
    if up is None:
        return
    ok, msg = tagger.save_cover(up.getvalue())
    if ok and (A.load()["tag_cover_mode"] != "replace" or not A.load()["tag_auto"]):
        A.put(tag_cover_mode="replace", tag_auto=True)  # завантажив свою — значить, хоче її бачити
        msg += "; увімкнено «ставити мою обкладинку»"
    st.session_state["settings_msg"] = ("ok" if ok else "error", msg[:1].upper() + msg[1:] + ".")


def _on_cover_remove():
    tagger.remove_cover()
    st.session_state["settings_msg"] = ("ok", "Обкладинку видалено.")


def _tg_audio_preview(cover):
    """Як пісня виглядатиме в каналі: мініатюра, назва, виконавець, підпис."""
    import base64

    thumb = tagger.make_thumb(cover.read_bytes())
    img = f'<img src="data:image/jpeg;base64,{base64.b64encode(thumb).decode()}">' if thumb else "<i>♪</i>"
    artist = html.escape(_S["tag_artist"].strip() or "Music L.F.") if _S["tag_artist_on"] else "виконавець із файлу"
    return (
        f'<div class="tgp"><div class="tgp-cover">{img}<b>▶</b></div><div class="tgp-body">'
        f'<div class="tgp-t">Назва пісні</div><div class="tgp-a">{artist}</div></div>'
        '<div class="tgp-d">3:24</div></div><div class="tgp-cap">Так пісня виглядатиме в Telegram</div>'
    )


def section_songs():
    on = _S["tag_auto"]
    with _card(
        "Автообробка при додаванні",
        "Спрацьовує, коли додаєш пісні у «Новий пост» і «Пакетно». Назва пісні не змінюється "
        "(лише якщо в файлі її немає зовсім, береться з імені файлу).",
    ):
        bind(st.toggle if hasattr(st, "toggle") else st.checkbox, "Обробляти пісні автоматично", "tag_auto")
        bind(st.checkbox, "Міняти виконавця (рядок під назвою пісні в Telegram)", "tag_artist_on", disabled=not on)
        bind(
            st.text_input, "Виконавець за замовчуванням", "tag_artist", max_chars=100,
            disabled=not (on and _S["tag_artist_on"]),
            help="Цей текст замінить виконавця в кожній доданій пісні.",
        )
        bind(
            st.checkbox, "Прибирати коментарі з тегів", "tag_clear_comment", disabled=not on,
            help="Часто в коментарях лежать посилання на сайти, звідки скачано пісню.",
        )

    with _card("Обкладинка", "Картинка, яка показується біля пісні в Telegram."):
        bind(
            st.radio, "Що робити з обкладинкою пісні", "tag_cover_mode",
            options=A.COVER_MODES, format_func=COVER_LABELS.get, disabled=not on,
        )
        cp = tagger.cover_path()
        if cp is not None:
            st.markdown(_tg_audio_preview(cp), unsafe_allow_html=True)
            if _S["tag_cover_mode"] != "replace" or not _S["tag_auto"]:
                st.caption("Обкладинку збережено, але вона не ставиться: обери вище «ставити мою обкладинку».")
        else:
            st.info("Обкладинку ще не задано. Завантаж картинку нижче, інакше пісні лишаться зі своїми.")
        import imagecards

        bind(st.selectbox, "🎨 Оформлення обкладинки", "cover_style", options=list(imagecards.COVER_STYLES),
             format_func=imagecards.COVER_STYLES.get, disabled=not on,
             help="Діє на твою обкладинку й на обкладинки постів, надіслані боту. «Сезонна» сама міняє колір "
                  "рамки за порою року (взимку — зі «сніжинками») і на свята.")
        if cp is not None and _S["cover_style"] != "none":
            st.image(imagecards.style_cover(cp.read_bytes(), _S["cover_style"], _S["accent"], _S["sig_text"]),
                     caption="Так виглядатиме обкладинка", width=220)
        st.file_uploader(
            "Нова обкладинка (JPG або PNG): зберігається одразу", type=["jpg", "jpeg", "png"],
            key="cover_upload", on_change=_on_cover_upload,
        )
        if cp is not None:
            st.button("🗑 Прибрати збережену обкладинку", on_click=_on_cover_remove)
        st.caption(
            "Картинку зменшують до 1000 px і вшивають у кожну пісню. Окремо бот передає в Telegram "
            "квадратну мініатюру 320 px: без неї Telegram часто показує не твою картинку, а знайдену "
            "в інтернеті за назвою пісні. Файл cover.jpg лежить поруч із panel.py."
        )

    with _card("Пісні, що вже в черзі", "Застосувати поточні налаштування до пісень, які вже додано. Назви не чіпаються.", adv=True):
        if st.button("🔄 Обробити пісні в черзі"):
            with st.spinner("Обробляю..."):
                changed, errors = tagger.process_queue()
            if errors:
                st.session_state["settings_msg"] = ("error", f"Оброблено: {changed}. Помилки: " + "; ".join(errors))
            else:
                st.session_state["settings_msg"] = ("ok", f"Оброблено пісень: {changed}.")
            st.rerun()

    with _card(
        "🩺 Пісні, які Telegram показує як файл",
        "Буває, що файл .mp3 усередині не MP3 (AAC/M4A, WAV, OGG, перейменований) або з пошкодженим "
        "заголовком — тоді в каналі він виглядає як документ із «00:00» і не грає в Telegram. "
        "Програма сама перевіряє кожну пісню при додаванні й перед публікацією та перекодовує такі "
        "в справжній MP3 (назва, виконавець і обкладинка зберігаються). Тут можна перевірити всю чергу одразу.",
        adv=True,
    ):
        import audiofix
        import media

        if not media.ffmpeg_path():
            st.warning("ffmpeg не знайдено: програма лише попередить про такі пісні, а виправити не зможе. "
                       "Встанови його командою: winget install ffmpeg")
        if st.button("🩺 Перевірити й виправити пісні в черзі", key="audiofix_queue"):
            songs = [p for f in list_queue() for p in sorted(f.glob("*.mp3"))]
            fixed, bad = [], []
            bar = st.progress(0.0) if songs else None
            for n, song in enumerate(songs, 1):
                if bar is not None:
                    bar.progress(n / len(songs), text=f"{song.parent.name}/{song.name}")
                done, err = audiofix.ensure(song)
                if done:
                    fixed.append(f"{song.parent.name}/{song.name}")
                if err:
                    bad.append(err)
            if bad:
                st.session_state["settings_msg"] = ("error", f"Перевірено: {len(songs)}, виправлено: {len(fixed)}. "
                                                    "Не вдалося: " + "; ".join(bad[:3]))
            else:
                st.session_state["settings_msg"] = ("ok", f"Перевірено пісень: {len(songs)}. "
                                                    + (f"Перекодовано: {', '.join(fixed[:5])}." if fixed
                                                       else "Усі пісні Telegram покаже як музику."))
            st.rerun()
        st.caption("Пісню, яка вже вийшла як файл, виправити в Telegram не можна: видали її з каналу й опублікуй "
                   "ще раз (наприклад, «🔁 Скопіювати в чергу» в «Історії») — тепер вона піде вже виправленою.")

    _spotify_card()


def _spotify_card():
    import library
    import spotify

    d = spotify.folder()
    with _card(
        "🎧 Папка spotify",
        "Пісні, які вже вийшли в канал, копіюються в папку spotify з назвами «Виконавець - Назва.mp3» — "
        "звідти їх зручно додати у свій плейлист. Однакові пісні не дублюються, тестові пости не потрапляють.",
        adv=True,
    ):
        on_toggle = st.toggle if hasattr(st, "toggle") else st.checkbox
        bind(on_toggle, "Копіювати пісні після публікації", "spotify_enabled")
        bind(st.checkbox, "Копіювати й 8D-версії", "spotify_8d", disabled=not _S["spotify_enabled"])
        n = len(list(d.glob("*.mp3")))
        st.markdown(f'<div class="kv"><span>Папка</span><span>{html.escape(str(d))} · пісень: {n}</span></div>',
                    unsafe_allow_html=True)
        a, b = st.columns(2)
        if a.button("📂 Відкрити папку", key="spotify_open", use_container_width=True):
            if not library.open_folder(d):
                st.session_state["settings_msg"] = ("warn", f"Відкрий папку вручну: {d}")
                st.rerun()
        if b.button("📤 Додати пісні з уже опублікованих", key="spotify_backfill", use_container_width=True,
                    help="Пройде весь архів опублікованих постів і скопіює пісні, яких ще нема в папці."):
            bar = st.progress(0.0)
            added = spotify.export_history(lambda i, total: bar.progress(i / max(1, total), text=f"Пост {i} з {total}"))
            st.session_state["settings_msg"] = ("ok", f"Додано в папку spotify пісень: {added}.")
            st.rerun()
        st.caption("Spotify на комп'ютері: Налаштування → «Файли на цьому пристрої» → увімкни «Показувати локальні "
                   "файли» → «Додати джерело» → обери цю папку. Пісні з'являться в «Локальні файли».")


# =====================================================================
#  Розділ «Вигляд»
# =====================================================================
def _set_look(**data):
    theme.sync_streamlit_theme(A.put(**data))


def _apply_preset(name):
    _set_look(preset=name, accent=theme.PRESETS[name][_S["mode"]])


def _on_mode():
    _set_look(mode=st.session_state["look_mode"])


def _on_custom_accent():
    _set_look(accent=st.session_state["look_accent"], preset=theme.CUSTOM)


def _pick_bg(key):
    _set_look(bg_style=key)


def _on_photo():
    up = st.session_state.get("bg_upload")
    if up is None:
        return
    ok, msg = theme.save_photo(up.getvalue())
    if ok:
        _set_look(bg_style="photo")
        st.session_state["settings_msg"] = ("ok", "Фото встановлено як фон.")
    else:
        st.session_state["settings_msg"] = ("error", msg)


def _remove_photo():
    theme.remove_photo()
    _set_look(bg_style=A.DEFAULTS["bg_style"])
    st.session_state["settings_msg"] = ("ok", "Фото прибрано, повернуто стандартний фон.")


def _reset_look():
    _set_look(**{k: A.DEFAULTS[k] for k in A.LOOK_KEYS})


def _neon_preset(name):
    c1, c2 = theme.NEON_PRESETS[name]
    _set_look(neon_c1=c1, neon_c2=c2, bg_style="neon")


def _neon_swap():
    _set_look(neon_c1=_S["neon_c2"], neon_c2=_S["neon_c1"])


def _neon_card():
    with _card("Неонова стрічка", "Колір, форма, товщина й рух стрічки. Видно одразу на фоні.", adv=True):
        names = list(theme.NEON_PRESETS)
        for col, name in zip(st.columns(len(names)), names):
            c1, c2 = theme.NEON_PRESETS[name]
            on = (c1, c2) == (_S["neon_c1"], _S["neon_c2"])
            with col:
                st.markdown(
                    f'<div class="npre{" on" if on else ""}" style="--c1:{c1};--c2:{c2}"></div>',
                    unsafe_allow_html=True,
                )
                st.button(("✓ " if on else "") + name, key=f"neon_{name}", on_click=_neon_preset,
                          args=(name,), use_container_width=True)
        c1, c2, c3 = st.columns([1, 1, 1.2])
        with c1:
            bind(st.color_picker, "Колір на початку", "neon_c1")
        with c2:
            bind(st.color_picker, "Колір у кінці", "neon_c2")
        with c3:
            st.button("⇄ Поміняти кольори", on_click=_neon_swap, use_container_width=True)
        bind(st.radio, "Форма", "neon_shape", options=A.NEON_SHAPES, format_func=theme.NEON_SHAPES.get, horizontal=True)
        bind(st.radio, "Ефект", "neon_effect", options=A.NEON_EFFECTS, format_func=theme.NEON_EFFECTS.get, horizontal=True,
             help="«Біжуче світло» трохи важче для слабких ПК, решта майже нічого не коштує.")
        c1, c2 = st.columns(2)
        with c1:
            bind(st.slider, "Товщина трубки, px", "neon_width", min_value=1, max_value=12)
        with c2:
            bind(st.slider, "Швидкість", "neon_speed", min_value=1, max_value=5,
                 disabled=_S["neon_effect"] == "still" or not _S["bg_motion"] or _S["lite_mode"],
                 help="1 = ледь помітно, 5 = швидко. Рух вмикається в «Анімації і швидкодія».")


def _disk_usage_html():
    """Плитки «що скільки займає»: папки програми й вільне місце."""
    import shutil

    import library
    import stats

    parts = [
        ("🎬 Папка video", library.video_dir()), ("🎵 Папка music", library.music_dir()),
        ("📋 Черга", QUEUE), ("☁️ Відкладені в Telegram", BASE / "scheduled"), ("🗄 Архів (done)", DONE),
        ("🗑 Кошик", BASE / "trash"), ("⏳ Тимчасові", BASE / "temp_8d"), ("🎧 spotify", BASE / "spotify"),
    ]
    tiles = []
    for name, path in parts:
        try:
            size = stats.dir_size(path) if Path(path).exists() else 0
        except Exception:
            size = 0
        tiles.append(f"<div><b>{_human(size)}</b>{html.escape(name)}</div>")
    try:
        du = shutil.disk_usage(BASE)
        tiles.append(f"<div><b>{_human(du.free)}</b>💾 вільно на диску з {_human(du.total)}</div>")
    except OSError:
        pass
    return '<div class="du">' + "".join(tiles) + "</div>"


def _save_page_density(page):
    dens = dict(A.load()["page_density"])
    val = st.session_state.get(f"pd_{page}") or ""
    if val:
        dens[page] = val
    else:
        dens.pop(page, None)
    A.put(page_density=dens)


def _save_genre_caption(key):
    vals = dict(A.load().get("genre_captions") or {})
    vals[key] = st.session_state.get(f"cfg_gc_{key}", "").strip()
    A.put(genre_captions={k: v for k, v in vals.items() if v})


def _save_day_caption(i):
    vals = list(A.load()["day_captions"])
    vals[i] = st.session_state.get(f"cfg_dc_{i}", "").strip()
    A.put(day_captions=vals)


def _split_templates(text):
    parts = re.split(r"(?m)^\s*---+\s*$", text or "")
    return [p.strip() for p in parts if p.strip()][:20]


def section_look():
    mode = _S["mode"]
    preset = _S["preset"] if _S["preset"] in theme.PRESETS else theme.CUSTOM
    style = _S["bg_style"]

    # --- стиль усієї програми ---
    import future_style

    with _card("Стиль програми", "«Космос» — темна диспетчерська панель: скляні картки, синє сяйво, великі цифри. «Telegram» — як Telegram Desktop: меню як список чатів, картки-бульбашки, "
                                 "фірмовий синій. «Майбутнє» — мінімалізм зі світними лініями. «Класичний» — як було."):
        bind(st.radio, "Стиль", "ui_style", options=list(future_style.STYLES), format_func=future_style.STYLES.get,
             horizontal=True, label_visibility="collapsed")
        if _S.get("ui_style") in ("telegram", "space"):
            bind(st.checkbox, "Залишити мій колір акценту (замість кольору стилю)", "tg_own_accent")
        fut = {"mode": "dark", "bg_style": "glow", "bg_motion": False, "ui_motion": True, "glass": True,
               "sheet_transp": 30, "side_transp": 30, "lite_mode": False}
        if _S.get("ui_style") == "future" and any(_S.get(k) != v for k, v in fut.items()):
            a, b = st.columns([3, 1.4])
            a.caption("✦ Як задумано: темна тема, м'яке сяйво з сіткою, скло й анімації.")
            if b.button("Увімкнути", key="look_future", use_container_width=True):
                theme.sync_streamlit_theme(A.put(**fut))
                st.session_state["settings_msg"] = ("ok", "Увімкнено вигляд «Майбутнє».")
                st.rerun()

    # --- одним кліком: спокійний вигляд для щоденної роботи ---
    calm = {"bg_style": "aurora", "bg_motion": False, "neon_effect": "still", "ui_motion": True, "glass": True,
            "sheet_transp": 12, "side_transp": 20}
    if _S.get("ui_style") == "classic" and any(_S.get(k) != v for k, v in calm.items()):
        a, b = st.columns([3, 1.4])
        a.caption("🌿 Спокійний вигляд: м'який фон без руху, текст добре читається — найзручніше на щодень.")
        if b.button("Зробити спокійно", key="look_calm", use_container_width=True):
            theme.sync_streamlit_theme(A.put(**calm))
            st.session_state["settings_msg"] = ("ok", "Увімкнено спокійний вигляд.")
            st.rerun()

    # --- тема й колір ---
    with _card("Тема і колір", "Світла чи темна тема та колір кнопок, позначок і підсвічування."):
        st.session_state["look_mode"] = mode
        st.radio(
            "Тема", A.MODES, format_func=theme.MODE_LABELS.get, key="look_mode",
            on_change=_on_mode, horizontal=True, label_visibility="collapsed",
        )
        bind(st.checkbox, "Як у Windows (світла чи темна — сама, разом із системою)", "mode_follow",
             help="Windows: Параметри → Персоналізація → Кольори → «Режим застосунків».")
        bind(st.toggle if hasattr(st, "toggle") else st.checkbox, "🌗 Тема сама: темна ввечері й уночі", "auto_mode",
             help="Перемикається, коли ти щось натискаєш у панелі після потрібної години.")
        if _S["auto_mode"]:
            a1, a2 = st.columns(2)
            with a1:
                _time_widget("Темна з", "dark_from")
            with a2:
                _time_widget("Світла з", "dark_to")
            st.caption("Поки ввімкнено «тема сама», ручний вибір світлої/темної діє до наступного перемикання.")
        names = list(theme.PRESETS)
        for row in range(0, len(names), 4):
            for col, name in zip(st.columns(4), names[row:row + 4]):
                with col:
                    on = name == preset
                    st.markdown(theme.palette_html(name, _S, on), unsafe_allow_html=True)
                    st.button(
                        ("✓ " if on else "") + name, key=f"preset_{name}",
                        on_click=_apply_preset, args=(name,), use_container_width=True,
                    )
        c1, c2 = st.columns([1, 2.2])
        with c1:
            st.session_state["look_accent"] = theme.effective_accent(_S)
            st.color_picker("Свій колір", key="look_accent", on_change=_on_custom_accent)
        with c2:
            if preset == theme.CUSTOM:
                st.caption("Зараз діє свій колір. Він однаковий у світлій і темній темі; палітри підбирають відтінок під кожну тему самі.")
            else:
                st.caption(f"Палітра «{preset}». Свій колір можна обрати ліворуч.")

    # --- фон ---
    with _card("Фон", "Що видно навколо аркуша з вмістом і крізь бокову панель."):
        st.markdown(theme.preview_css(_S) + '<div class="css-only"></div>', unsafe_allow_html=True)
        keys = list(theme.BACKGROUNDS)
        per_row = 5
        for row in range(0, len(keys), per_row):
            for col, key in zip(st.columns(per_row), keys[row:row + per_row]):
                label, hint = theme.BACKGROUNDS[key]
                with col:
                    on = key == style
                    st.markdown(theme.preview_html(key, on), unsafe_allow_html=True)
                    st.button(
                        ("✓ " if on else "") + label, key=f"bg_{key}", help=hint,
                        on_click=_pick_bg, args=(key,), use_container_width=True,
                    )
        if style == "photo":
            st.file_uploader(
                "Зображення для фону (JPG, PNG, WEBP)", type=["jpg", "jpeg", "png", "webp"],
                key="bg_upload", on_change=_on_photo,
                help="Фото зменшується до 1920 px і зберігається поруч із панеллю (background.jpg).",
            )
            if theme.has_photo():
                c1, c2 = st.columns(2)
                with c1:
                    bind(st.slider, "Приглушити фото, %", "bg_dim", min_value=0, max_value=90,
                         help="Робить фото світлішим (у світлій темі) або темнішим (у темній), щоб текст читався.")
                with c2:
                    bind(st.slider, "Розмити фото, px", "bg_blur", min_value=0, max_value=40)
                st.button("🗑 Прибрати фото", on_click=_remove_photo)
            else:
                st.info("Завантаж зображення, і воно стане фоном. Поки фото немає, показується «Сяйво».")
        else:
            bind(
                st.slider, "Яскравість сяйва, %" if style == "neon" else "Інтенсивність фону, %",
                "bg_strength", min_value=0, max_value=100,
                disabled=style not in theme.STRENGTH,
                help="Наскільки помітні візерунок, кольори або сяйво фону.",
            )

    if style == "neon":
        _neon_card()

    # --- панелі ---
    with _card("Панелі", "Наскільки фон просвічує крізь аркуш із вмістом і бокову панель.", adv=True):
        c1, c2 = st.columns(2)
        lite = _S["lite_mode"]
        with c1:
            bind(st.slider, "Прозорість головної панелі, %", "sheet_transp", min_value=0, max_value=70, disabled=lite,
                 help="0 = суцільна. Що більше, то краще видно фон крізь аркуш.")
            bind(st.slider, "Прозорість бічної панелі, %", "side_transp", min_value=0, max_value=70, disabled=lite)
        with c2:
            bind(st.checkbox, "Скло: розмивати фон під панелями", "glass", disabled=lite,
                 help="З розмиттям текст на прозорій панелі читається краще, але слабкий ПК може гальмувати.")
            bind(st.slider, "Сила розмиття, px", "glass_blur", min_value=0, max_value=40,
                 disabled=lite or not _S["glass"])
        if lite:
            st.caption("Увімкнено легкий режим: панелі суцільні, без скла (див. «Анімації і швидкодія»).")

    # --- анімації ---
    with _card("Анімації і швидкодія", "Усі анімації рухають лише положення й прозорість, тому майже не навантажують процесор.", adv=True):
        c1, c2 = st.columns(2)
        lite = _S["lite_mode"]
        with c1:
            bind(st.checkbox, "Анімації інтерфейсу", "ui_motion", disabled=lite,
                 help="Плавна поява елементів, реакція на наведення, пульсація статусів, годинник.")
            bind(st.checkbox, "Рух фону", "bg_motion", disabled=lite or style not in theme.MOVING,
                 help="Аврора пливе, неон рухається, зорі мерехтять, хвилі ледь зсуваються.")
        with c2:
            bind(st.checkbox, "⚡ Легкий режим для слабкого ПК", "lite_mode",
                 help="Вимикає скло, прозорість і всі анімації одразу. Фон лишається, але не рухається.")
            if lite:
                st.caption("Легкий режим увімкнено: найшвидший варіант.")

    # --- шрифт і форма ---
    with _card("Шрифт і форма", adv=True):
        c1, c2 = st.columns(2)
        with c1:
            bind(st.selectbox, "Шрифт", "font", options=list(theme.FONTS),
                 help="Шрифти завантажуються з Google Fonts. Без інтернету буде системний.")
            bind(st.radio, "Щільність", "density", options=A.DENSITIES, horizontal=True)
        with c2:
            bind(st.selectbox, "Шрифт заголовків", "head_font", options=[""] + list(theme.FONTS),
                 format_func=lambda f: f or "Той самий, що й основний",
                 help="Окремий шрифт для заголовків сторінок і карток, напр. Unbounded або Geologica.")
            bind(st.slider, "Заокруглення кутів, px", "radius", min_value=0, max_value=28)

    with _card("🎨 Колір із обкладинки", "Акцент теми підлаштовується під обкладинку наступного поста.", adv=True):
        bind(st.checkbox, "Брати колір теми з обкладинки наступного поста", "accent_from_cover",
             help="Лише на показ: твоя палітра в налаштуваннях не змінюється. Вимкни — і повернеться звичний колір.")

    with _card("Фон екрана очікування", "Окрема картинка лише для сторінки «Очікування» (затемнюється, щоб текст читався).", adv=True):
        sb_file = BASE / theme.STANDBY_BG
        up_sb = st.file_uploader("Фон очікування", type=["jpg", "jpeg", "png"], key="sb_bg_up", label_visibility="collapsed")
        if up_sb is not None and st.button("Поставити фон", key="sb_bg_set"):
            from fsutil import atomic_write_bytes

            atomic_write_bytes(sb_file, up_sb.getvalue())
            st.session_state["settings_msg"] = ("ok", "Фон екрана очікування оновлено.")
            st.rerun()
        if sb_file.exists():
            st.image(str(sb_file), width=260)
            if st.button("Прибрати фон очікування", key="sb_bg_rm"):
                sb_file.unlink(missing_ok=True)
                st.rerun()

    with _card("Логотип каналу", "Своя картинка замість стандартної позначки в лівому верхньому куті (квадратна, PNG або JPG).", adv=True):
        logo_file = BASE / "logo.png"
        l1, l2 = st.columns([1, 4])
        if logo_file.exists():
            l1.markdown(f'<div class="brand"><div class="mark logo"><img src="{ui.logo_uri()}" alt=""></div></div>',
                        unsafe_allow_html=True)
        up_logo = l2.file_uploader("Логотип", type=["png", "jpg", "jpeg"], key="logo_up", label_visibility="collapsed")
        if up_logo is not None and l2.button("Поставити логотип", key="logo_set"):
            data = up_logo.getvalue()
            if len(data) > 3 * 1024 ** 2:
                st.session_state["settings_msg"] = ("error", "Картинка завелика (більше 3 МБ).")
            else:
                from fsutil import atomic_write_bytes

                atomic_write_bytes(logo_file, data)
                st.session_state["settings_msg"] = ("ok", "Логотип оновлено.")
            st.rerun()
        if logo_file.exists() and l2.button("Повернути стандартний", key="logo_rm"):
            logo_file.unlink(missing_ok=True)
            st.rerun()

    st.button("↩ Скинути вигляд", on_click=_reset_look)
    st.caption(
        "Усе застосовується одразу. Календар, таблиці й галочки підлаштовуються під світлу чи "
        "темну тему після наступного оновлення сторінки (а якщо ні, після перезапуску панелі)."
    )


# =====================================================================
#  Розділ «Публікація»
# =====================================================================
def _sound_card():
    import videosound

    with _card("🔊 Звук для німих відео", "Якщо відео без звуку, програма кладе на нього "
               "фрагмент пісні з цього ж поста — з плавною появою й затуханням. Картинка не перекодовується."):
        bind(st.checkbox, "Додавати звук із пісні поста, якщо відео німе", "video_sound",
             help="Під час створення поста й перед публікацією. Потрібен ffmpeg. Можна зробити й вручну: "
                  "«Черга» → пост → «👁 Перегляд» → «🔊 Додати звук із пісні».")
        bind(st.radio, "Звідки брати фрагмент", "video_sound_from", options=list(videosound.STARTS),
             format_func=videosound.STARTS.get, horizontal=True, disabled=not _S["video_sound"])


def section_work():
    with _card("📥 Папка inbox", "Сюди можна кидати будь-які відео й пісні (mov, mkv, m4a, wav…)."):
        bind(st.checkbox, "Розкладати inbox самостійно (без питання)", "inbox_auto",
             help="Вимкнено: файли з inbox переїжджають у video й music лише тоді, коли ти натиснеш "
                  "«Розкласти inbox» у «Пакетно». Увімкнено: програма робить це сама раз на кілька хвилин.")
    with _card("Розклад за замовчуванням", "Підставляється в «Пакетно» та в «Перепланувати чергу»."):
        times = sorted(set(f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)) | set(_S["default_times"]))
        bind(st.multiselect, "Час публікації щодня", "default_times", options=times)
        w_times = sorted(set(times) | set(_S["weekend_times"]))
        bind(st.multiselect, "Час публікації у вихідні (порожньо — як у будні)", "weekend_times", options=w_times,
             help="Субота й неділя. Діє для «⚡ Усе на тиждень», пропозицій, «Розставити час» і «Заповнити порожні дні», "
                  "коли обрано стандартні години.")
        st.caption("Потрібен хоча б один час: порожній список повернеться до 09:00 і 18:00.")
        bind(st.radio, "Пісень у кожному пості (пакетне планування)", "batch_per", options=list(A.BATCH_PER),
             format_func=A.BATCH_PER.get, horizontal=True,
             help="Що стоїть одразу при переході в «Пакетно», в «⚡ Усе на тиждень» і в пропозиціях бота. "
                  "«1 + 8D»: пісня з папки music і її 8D-версія (з папки, якщо є файл із «8D» у назві, "
                  "або програма зробить її сама).")
        bind(st.checkbox, "Пост із файлів, перетягнутих у «Черзі», — одразу в найближчий вільний час", "drop_auto_time",
             help="Інакше він стане в кінець черги без часу.")
        bind(st.number_input, "Попереджати, якщо пости ближче ніж, хв", "min_gap", min_value=0, max_value=720, step=5,
             help="«Черга → Що варто зробити» підкаже, де два пости стоять майже поруч. 0 — не попереджати.")

    with _card("Відправка", adv=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            bind(
                st.number_input, "Пауза між постами, с", "pause_between",
                min_value=0, max_value=3600, step=5,
                help="Скільки чекати між двома постами, коли треба наздогнати кілька відразу.",
            )
        with c2:
            bind(
                st.number_input, "Повтор після помилки, хв", "retry_minutes",
                min_value=1, max_value=1440, step=1,
                help="Через скільки хвилин спробувати ще раз, якщо пост не вийшов.",
            )
        with c3:
            bind(
                st.number_input, "Ліміт постів на добу", "daily_limit",
                min_value=0, max_value=500, step=1,
                help="0 = без обмежень. Рахуються пости, які публікує панель; "
                     "відкладені в Telegram не рахуються. Решта вийде наступного дня.",
            )
        used = A.today_count()
        if _S["daily_limit"]:
            st.caption(f"Сьогодні панель опублікувала: {used} із {_S['daily_limit']}.")
        else:
            st.caption(f"Сьогодні панель опублікувала: {used}.")
        cdel = {0: "Ніколи", 7: "Через тиждень", 14: "Через 2 тижні", 30: "Через місяць", 90: "Через 3 місяці"}
        if _S["channel_delete_days"] not in cdel:
            cdel[_S["channel_delete_days"]] = f"Через {_S['channel_delete_days']} днів"
        bind(st.selectbox, "🧽 Прибирати пости з каналу", "channel_delete_days", options=list(cdel), format_func=cdel.get,
             help="Старі пости зникають із каналу самі (до 5 за годину). Закріплений найкращий пост тижня й пости, "
                  "позначені в Історії «Не прибирати», лишаються. Бот видаляє лише пости молодші за 48 год — "
                  "старші прибирає Telegram-акаунт (якщо підключений).")
        bind(st.checkbox, "🔎 За годину до виходу — повна перевірка поста (і повідомлення в боті, якщо щось не так)",
             "hour_check", help="Перевіряє файли, бота й канал, наперед виправляє пісні, додає звук і логотип.")
        bind(st.checkbox, "🛟 Якщо бот не може надіслати (токен, права, бота вигнали) — надіслати через Telegram-акаунт",
             "account_fallback", help="Потрібен вхід у Telegram-акаунт (той, що для відкладених постів). "
                                      "Кнопки під піснями в такому разі не з'являться — їх уміє лише бот.")

    with _card("Підпис до відео за замовчуванням", "Для окремого поста свій підпис можна задати у вкладці «Черга»."):
        bind(st.text_area, "Текст під кожним відео (можна залишити порожнім)", "default_caption", height=90)
        import captions

        if _S["default_caption"].strip():  # живий приклад: як підпис виглядатиме з найближчим постом черги
            sample = next(iter(list_queue()), None)
            try:
                shown = captions.render(_S["default_caption"], sample, datetime.now())
                st.markdown(f'<div class="sig-preview">{html.escape(shown)}</div>', unsafe_allow_html=True)
                st.caption("Так виглядатиме" + (f" з постом №{sample.name}" if sample else "") + " (змінні вже підставлено).")
            except Exception:
                pass

        with st.expander("✨ Змінні для підпису: підставляються самі"):
            st.markdown(ui.kv(captions.HELP), unsafe_allow_html=True)
            st.caption("Приклад: «{привітання} Сьогодні у нас {виконавець} — {назва} 🎧 {хештеги}». "
                       "Працює і тут, і в підписі окремого поста в черзі.")
        with st.expander("🎸 Свій підпис під жанр пісні" + (" · задано" if _S["genre_captions"] else "")):
            st.caption("Жанр береться з тегів пісні. Важливіший за підпис дня тижня й загальний; свій підпис поста — "
                       "найважливіший. Змінні працюють і тут.")
            _BOUND.append("genre_captions")
            for gk, (glabel, _) in captions.GENRE_GROUPS.items():
                wk = f"cfg_gc_{gk}"
                st.session_state[wk] = (_S["genre_captions"] or {}).get(gk, "")
                st.text_input(glabel, key=wk, on_change=_save_genre_caption, args=(gk,),
                              placeholder="порожньо — як звичайно")
        with st.expander("🆎 Два варіанти загального підпису — який кращий" + (" · іде перевірка" if _S["caption_b"] else "")):
            st.caption("Пости по черзі отримують підпис А (загальний, вище) і Б (тут). За переглядами видно, "
                       "який працює краще. Потрібен Telegram-акаунт, щоб бачити перегляди.")
            bind(st.text_area, "Варіант Б", "caption_b", height=80)
            if _S["caption_b"].strip():
                import insights
                import stats

                st.caption("📊 " + insights.ab_verdict(insights.ab_result(stats.published_posts())))
        with st.expander("📅 Свій підпис для кожного дня тижня" + (" · задано" if any(_S["day_captions"]) else "")):
            st.caption("Якщо в поста немає свого підпису, береться підпис його дня тижня, а якщо й тут порожньо — "
                       "загальний (вище). Змінні працюють і тут.")
            _BOUND.append("day_captions")
            for i, day in enumerate(["Понеділок", "Вівторок", "Середа", "Четвер", "П'ятниця", "Субота", "Неділя"]):
                wk = f"cfg_dc_{i}"
                st.session_state[wk] = _S["day_captions"][i]
                st.text_input(day, key=wk, on_change=_save_day_caption, args=(i,),
                              placeholder="порожньо — загальний підпис")
        bind(st.text_area, "📝 Шаблони підписів (між шаблонами — рядок ---)", "caption_templates", height=140,
             to_widget=lambda v: "\n---\n".join(v), from_widget=_split_templates,
             placeholder="{привітання} {виконавець} — {назва} 🎧\n---\n{свято} Музика на вечір 🌙",
             help="У картці поста в «Черзі» (✎ Підпис і теги) шаблон вставляється одним вибором.")

    with _card("Режим роботи"):
        bind(st.toggle if hasattr(st, "toggle") else st.checkbox, "⏸ Пауза автопублікації", "paused",
             help="Зупиняє публікацію постів із черги. Відкладені в Telegram вийдуть самі.")
        bind(
            st.checkbox, "Не давати комп'ютеру засинати, поки працює панель (лише Windows)", "keep_awake",
            help="Екран може вимкнутись, але сама система не піде в сон і автопублікація працюватиме.",
        )

    _auto_week_card()
    _logo_card()
    _rubrics_card()
    _profiles_card()


def _video_card():
    with _card("Стиснення великих відео", "Бот не приймає файли понад ~50 МБ.", adv=True):
        bind(
            st.checkbox, "Автоматично стискати відео більші за 49 МБ перед відправкою", "auto_compress",
            help="Бот не приймає файли понад ~50 МБ. Зі стисненням такі відео підуть через бота, "
                 "а не через акаунт Telethon.",
        )
        crfs = sorted({23, 26, 28, 30, 32, _S["compress_crf"]})
        bind(
            st.selectbox, "Якість стиснення (CRF)", "compress_crf", options=crfs,
            help="Менше число: краща якість і більший файл.",
        )
        if media.ffmpeg_path():
            st.caption("ffmpeg знайдено.")
        else:
            st.warning("ffmpeg не знайдено, стискати нічим. Встанови: winget install ffmpeg")



def _polish_card():
    with _card("🎚 Гучність і повтори", "Щоб пісні звучали однаково й не повторювались надто часто."):
        bind(st.checkbox, "Вирівнювати гучність пісень (як у стрімінгах)", "audio_loudnorm",
             help="Тихі пісні стануть голосніші, гучні — тихіші. Пісня перекодовується в 320 кбіт/с; робиться один раз.")
        bind(st.checkbox, "Обрізати тишу на початку й у кінці пісні", "audio_trim")
        if (_S["audio_loudnorm"] or _S["audio_trim"]) and not media.ffmpeg_path():
            st.caption("⚠ Потрібен ffmpeg: winget install ffmpeg")
        c1, c2 = st.columns(2)
        with c1:
            bind(st.number_input, "Попереджати, якщо пісня була за стільки днів", "repeat_days", min_value=0,
                 max_value=365, step=1, help="0 — не перевіряти. Попередження видно в картці поста, «Пакетно» й «Новий пост».")
        with c2:
            bind(st.number_input, "Той самий виконавець — не частіше, ніж раз на (днів)", "artist_gap_days",
                 min_value=0, max_value=30, step=1, help="0 — не перевіряти. «Сьогодні» й «Черга» підкажуть, де надто близько.")


def section_media():
    """«Пісні й відео»: теги й обкладинки пісень, 8D, звук для німих відео, стиснення."""
    section_songs()
    _polish_card()
    _sound_card()
    _video_card()


def section_channel():
    """«Канал і бот»: підключення, тестовий канал, чат з ботом, питання дня."""
    section_bot()
    section_chat()


# ---------- профілі: «Звичайний тиждень», «Відпустка»… ----------
PROFILE_KEYS = ["default_times", "weekend_times", "daily_limit", "min_gap", "batch_per", "paused", "paused_until",
                "q_enabled", "q_times", "notify", "quiet_from", "quiet_to", "confirm_on", "digest_enabled", "digest_time"]


def _profiles():
    return dict(A.load_state().get("profiles") or {})


def _profile_apply(name):
    data = _profiles().get(name) or {}
    A.put(**{k: v for k, v in data.items() if k in A.DEFAULTS})
    A.put_state(profile_active=name)
    st.session_state["settings_msg"] = ("ok", f"Профіль «{name}» застосовано.")


def _profile_save():
    name = (st.session_state.get("prof_name") or "").strip()[:40]
    if not name:
        st.session_state["settings_msg"] = ("warn", "Напиши назву профілю, напр. «Відпустка».")
        return
    cur = A.load()
    profs = _profiles()
    profs[name] = {k: cur[k] for k in PROFILE_KEYS if k in cur}
    A.put_state(profiles=profs, profile_active=name)
    st.session_state["prof_name"] = ""
    st.session_state["settings_msg"] = ("ok", f"Поточні налаштування збережено як профіль «{name}».")


def _profile_delete(name):
    profs = _profiles()
    profs.pop(name, None)
    A.put_state(profiles=profs)


WD_FULL = ["Понеділок", "Вівторок", "Середа", "Четвер", "П'ятниця", "Субота", "Неділя"]


def _rubric_set(day):
    val = st.session_state.get(f"rub_{day}") or ""
    cur = dict(_S.get("rubrics") or {})
    if val:
        cur[str(day)] = val
    else:
        cur.pop(str(day), None)
    A.put(rubrics=cur)


def _rubrics_card():
    """40. Рубрики: певного дня тижня — пісні з окремої підпапки music («Ретро-п'ятниця»)."""
    import library

    with _card("📚 Рубрики за днями тижня", "Напр. у п'ятницю — пісні з папки music/retro. Діє для «⚡ Усе на тиждень», "
               "«Відпустки» і /plan у боті.", adv=True):
        folders = library.rubric_folders()
        if not folders:
            st.caption("Створи в папці music підпапку (напр. retro чи lofi) і поклади туди пісні — тут з'явиться вибір.")
            return
        cur = _S.get("rubrics") or {}
        cols = st.columns(4)
        for day in range(7):
            key = f"rub_{day}"
            if key not in st.session_state:
                st.session_state[key] = cur.get(str(day), "")
            cols[day % 4].selectbox(WD_FULL[day], [""] + folders, key=key, on_change=_rubric_set, args=(day,),
                                    format_func=lambda f: f or "—")


def _logo_card():
    """35. Логотип у кутку відео."""
    import videotools as vt

    with _card("🏷 Логотип на відео", "Знак каналу в кутку кожного відео — щоб у репостах було видно, звідки воно."):
        cur = vt.logo_file()
        a, b = st.columns([1, 2])
        if cur is not None:
            a.image(cur.read_bytes(), width=110)
        up = b.file_uploader("Логотип (PNG з прозорим тлом — найкраще)", type=["png", "jpg", "jpeg", "webp"],
                             key="logo_up")
        if up is not None and b.button("Зберегти логотип", key="logo_save"):
            try:
                vt.save_logo(up.getvalue())
                st.session_state["settings_msg"] = ("ok", "Логотип збережено.")
            except Exception as e:
                st.session_state["settings_msg"] = ("error", f"Не вдалося прочитати картинку: {e}")
            st.rerun()
        if cur is None:
            st.caption("Спершу завантаж логотип.")
            return
        on = bind(st.checkbox, "Ставити логотип на відео постів (за добу-дві до виходу, у фоні)", "logo_on",
                  help="Робиться наперед, коли ПК вільний; на окремий пост — кнопкою в «Перегляді» поста. "
                       "Повернути відео як було можна там само.")
        c1, c2, c3 = st.columns(3)
        with c1:
            bind(st.selectbox, "Де", "logo_pos", options=list(vt.POSITIONS), format_func=vt.POSITIONS.get, disabled=not on)
        with c2:
            bind(st.slider, "Розмір, % ширини", "logo_size", min_value=4, max_value=40, disabled=not on)
        with c3:
            bind(st.slider, "Непрозорість, %", "logo_opacity", min_value=10, max_value=100, step=5, disabled=not on)
        if st.button("Прибрати логотип", key="logo_del"):
            for n in vt.LOGO_FILES:
                (BASE / n).unlink(missing_ok=True)
            A.put(logo_on=False)
            st.rerun()


def _auto_week_card():
    with _card("🗓 Тиждень сам", "Як програма складає тиждень і що робить щонеділі."):
        bind(st.checkbox, "Постів менше, ніж годин у розкладі, — розподіляти рівно по днях", "stretch",
             help="Напр. 7 постів на тиждень із трьома годинами на день: по одному щодня, а не всі в перші два дні.")
        bind(st.checkbox, "Щонеділі ввечері нагадувати в боті «/plan», якщо на тиждень заплановано мало", "sunday_plan")
        bind(st.checkbox, "Щонеділі після 20:00 закріплювати найкращий за переглядами пост тижня", "pin_weekly",
             help="Потрібен Telegram-акаунт (щоб бачити перегляди) і бот-адміністратор із правом закріплювати.")
        on = bind(st.checkbox, "🎉 Нагадувати про свята й пропонувати готовий пост", "holidays_on",
                  help="Новий рік, 14 лютого, 8 Березня, Великдень, День Незалежності, Різдво та інші.")
        bind(st.slider, "За скільки днів нагадувати", "holiday_days", min_value=2, max_value=30, disabled=not on)


def _profiles_card():
    """56. Профілі: розклад, ліміти, сповіщення — перемкнути одним кліком (напр. «Відпустка»)."""
    with _card("🗂 Профілі", "Збережи поточний розклад, ліміти й сповіщення під назвою — і перемикайся одним кліком: "
               "«Звичайний тиждень», «Відпустка», «Свята»…"):
        profs = _profiles()
        active = A.load_state().get("profile_active")
        if profs:
            for name in profs:
                a, b, c = st.columns([3, 1.2, 0.6])
                a.markdown(f'<div class="np-file">{"● " if name == active else ""}{ui.esc(name)}'
                           f'<small>{len(profs[name])} налаштувань</small></div>', unsafe_allow_html=True)
                b.button("Застосувати", key=f"prof_go_{name}", on_click=_profile_apply, args=(name,),
                         use_container_width=True, disabled=(name == active))
                c.button("✕", key=f"prof_rm_{name}", on_click=_profile_delete, args=(name,), help="Видалити профіль")
        a, b = st.columns([3, 1.8])
        a.text_input("Назва профілю", key="prof_name", placeholder="напр. Відпустка", label_visibility="collapsed")
        b.button("Зберегти поточні", key="prof_save", on_click=_profile_save, use_container_width=True)
        st.caption("У профіль іде: розклад (будні й вихідні), денний ліміт, проміжок між постами, формат пакетно, "
                   "пауза, питання дня, сповіщення й тихі години, підтвердження з телефону, дайджест, добір відео.")


# =====================================================================
#  Розділ «Сповіщення»
# =====================================================================
def section_notify():
    st.caption(
        "Бот пише тобі в особисті. Сповіщення стосуються публікацій, які робить панель; "
        "пости, відкладені в Telegram, виходять без сповіщень."
    )
    with _card("Основне"):
        bind(st.toggle if hasattr(st, "toggle") else st.checkbox, "Увімкнути сповіщення", "notify")
        bind(st.text_input, "Твій Chat ID (число)", "notify_chat_id")
        st.caption(
            "Дізнатись ID: напиши боту @getidsbot. Також натисни /start у чаті зі своїм ботом, "
            "інакше він не зможе тобі писати."
        )
        if st.button("📨 Надіслати тестове сповіщення"):
            A.put(notify_chat_id=st.session_state.get("cfg_notify_chat_id", _S["notify_chat_id"]))
            ok, msg = notify_test()
            (st.success if ok else st.error)(
                "Сповіщення надіслано, перевір Telegram." if ok else f"Не вдалося: {msg}"
            )

    with _card("Про що повідомляти"):
        c1, c2 = st.columns(2)
        with c1:
            bind(st.checkbox, "Пост опубліковано ✅", "notify_on_success")
        with c2:
            bind(st.checkbox, "Помилка публікації ❌", "notify_on_error")
        c1, c2 = st.columns(2)
        with c1:
            bind(
                st.number_input, "Запас постів менше, ніж (годин)", "low_stock_hours",
                min_value=0, max_value=720, step=1,
                help="Бот напише, коли запланованих постів залишається менше, ніж на цей час. 0 = вимкнено.",
            )
        with c2:
            bind(
                st.number_input, "Мало місця на диску, ГБ", "disk_warn_gb",
                min_value=0, max_value=1000, step=1,
                help="Бот напише, коли вільного місця менше за цей поріг. 0 = вимкнено.",
            )

    with _card("🌙 Тихі години", "У цей час сповіщення приходять без звуку, щоб не будити.", adv=True):
        bind(st.checkbox, "Вмикати тихі години", "quiet_enabled")
        c1, c2 = st.columns(2)
        with c1:
            _time_widget("З", "quiet_from", disabled=not _S["quiet_enabled"])
        with c2:
            _time_widget("До", "quiet_to", disabled=not _S["quiet_enabled"])
        if _S["quiet_enabled"]:
            state = "зараз тихі години" if A.in_quiet_hours(_S) else "зараз звичайний режим"
            st.caption(f"Сповіщення без звуку з {_S['quiet_from']} до {_S['quiet_to']} ({state}).")
        bind(st.checkbox, "Уночі не надсилати, а зібрати все в одне повідомлення зранку", "night_digest",
             disabled=not _S["quiet_enabled"],
             help="Усі сповіщення за тихі години (помилки, «пост вийшов» тощо) прийдуть одним списком, "
                  "щойно тихі години закінчаться.")

    with _card("✅ Підтвердження з телефону", "Перед кожним постом бот питає: «Публікувати о 18:00?» — "
               "з кнопками «Так», «+1 година», «Пропустити». Не відповів — пост вийде як заплановано.", adv=True):
        bind(st.checkbox, "Питати перед кожним постом", "confirm_on")
        bind(st.number_input, "За скільки хвилин питати", "confirm_minutes", min_value=5, max_value=240, step=5,
             disabled=not _S["confirm_on"])
        if _S["confirm_on"] and not _S["notify_chat_id"].strip():
            st.caption("⚠ Вкажи Chat ID для сповіщень (вище) — туди прийде питання.")

    with _card("☀️ Ранковий дайджест", "Щодня в обраний час бот надішле план публікацій на день і запас постів.", adv=True):
        bind(st.checkbox, "Надсилати дайджест", "digest_enabled")
        _time_widget("О котрій", "digest_time", disabled=not _S["digest_enabled"])
        if st.button("📨 Надіслати дайджест зараз"):
            A.put(notify_chat_id=st.session_state.get("cfg_notify_chat_id", _S["notify_chat_id"]))
            ok, msg = send_digest_now()
            (st.success if ok else st.error)(
                "Дайджест надіслано, перевір Telegram." if ok else f"Не вдалося: {msg}"
            )


# =====================================================================
#  Розділ «Чат з ботом»
# =====================================================================
_CHAT_STATE = {
    "running": "працює ✅",
    "starting": "запускається…",
    "error": "помилка ❌",
    "off": "вимкнено",
}


def _new_pair_code():
    import chatbot

    chatbot.pair_code(new=True)


_Q_TIMES = sorted({f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)})


def _send_question_now():
    import questions

    s = A.load()
    try:
        state = A.load_state().get("q_state", {})
        msg, new_state = questions.send_next(s, state)
        A.put_state(q_state=new_state)
        why = questions.CARD_ERROR.get("text") if s.get("q_image") else ""
        if why:
            st.session_state["settings_msg"] = ("warn", f"Надіслано текстом, без картинки ({why}): {msg}")
        else:
            st.session_state["settings_msg"] = ("ok", f"Надіслано{' картинкою' if s.get('q_image') else ''}: {msg}")
    except Exception as e:
        st.session_state["settings_msg"] = ("error", f"Не вдалося надіслати: {e}")


def _questions_card():
    import questions

    with _card(
        "💭 Питання дня",
        "Кілька разів на день бот надсилає питання, над яким хочеться подумати: романтичні, глибокі, "
        f"про музику й мрії. Відповідати не треба. Усього питань: {len(questions.QUESTIONS)}, "
        "і вони не повторюються, поки не пройде все коло.",
    ):
        bind(st.toggle if hasattr(st, "toggle") else st.checkbox, "Надсилати питання дня", "q_enabled")
        on = _S["q_enabled"]
        targets = list(questions.TARGETS)
        if botconfig.test_channel() is None and _S["q_target"] != "test":
            targets.remove("test")
        bind(st.radio, "Куди надсилати", "q_target", options=targets, format_func=questions.TARGETS.get,
             horizontal=True, disabled=not on,
             help="«Мені в чат» — бачиш лише ти (і інші власники бота). У канал — побачать усі підписники.")
        opts = sorted(set(_Q_TIMES) | set(_S["q_times"]))
        bind(st.multiselect, "О котрій (щодня)", "q_times", options=opts, disabled=not on,
             help="За замовчуванням 3 рази: 10:00, 15:00 і 21:00. Якщо комп'ютер був вимкнений, "
                  "пропущені питання не надсилаються пачкою.")
        bind(st.multiselect, "Жанри", "q_genres", options=list(questions.GENRES), format_func=questions.GENRES.get,
             disabled=not on, help="Романтика — основний жанр, решта додає різноманіття.")
        n = questions.count(_S["q_genres"])
        used = len(A.load_state().get("q_state", {}).get("used", []))
        now_hm = datetime.now().strftime("%H:%M")
        nxt = next((t for t in sorted(_S["q_times"]) if t > now_hm), None)
        info = f"У вибраних жанрах: {n} питань · уже було в цьому колі: {min(used, n)}"
        if on and _S["q_times"]:
            info += f" · наступне: {'сьогодні о ' + nxt if nxt else 'завтра о ' + sorted(_S['q_times'])[0]}"
        st.caption(info)
        genre, sample = questions.random_question(_S["q_genres"])
        st.markdown(f'<div class="sig-preview">{html.escape(questions.format_message(genre, sample))}</div>',
                    unsafe_allow_html=True)
        bind(st.checkbox, "🖼 Надсилати питання лише картинкою (текстом — тільки якщо картинка не вийде)",
             "q_image", disabled=not on)
        if _S["q_image"] and st.checkbox("Показати, як виглядатиме картинка", key="q_img_show"):
            png = questions.card_png(genre, sample, _S)
            if png:
                st.image(png, width=320)
            else:
                st.warning("Картинку не вдалося намалювати: " + (questions.CARD_ERROR.get("text") or "невідома причина")
                           + ". Питання надсилатимуться текстом.")
            if png and questions.CARD_ERROR.get("via") == "ffmpeg":
                st.caption("Основний спосіб (Pillow) не спрацював — " + questions.CARD_ERROR.get("pillow", "")
                           + ". Картинку намальовано запасним способом (через ffmpeg).")
        st.button("📨 Надіслати питання зараз", key="q_send_now", on_click=_send_question_now,
                  disabled=not botconfig.is_configured())

    import weekly

    with _card("📊 Підсумок тижня картинкою", "Раз на тиждень — топ-5 пісень тижня за переглядами (обкладинки з "
               "переглядами), а під картинкою: постів, переглядів (і як це порівняно з минулим тижнем), підписників "
               "(скільки прийшло й пішло), найкращий пост і виконавець тижня.", adv=True):
        bind(st.checkbox, "Надсилати підсумок тижня", "week_sum_on")
        bind(st.checkbox, "Показувати цифри (перегляди, підписники)", "week_sum_detail",
             help="Вимкни, якщо не хочеш показувати в каналі кількість переглядів і підписників — "
                  "тоді буде лише список пісень і кількість постів.")
        st.caption("«Прийшло / пішло» рахує чат-бот (має бути ввімкнений і бути адміністратором каналу) — "
                   "з моменту оновлення. Без нього видно лише, на скільки змінилася кількість підписників.")
        w1, w2, w3 = st.columns(3)
        with w1:
            bind(st.selectbox, "День", "week_sum_day", options=list(range(7)),
                 format_func=lambda d: ["Понеділок", "Вівторок", "Середа", "Четвер", "П'ятниця", "Субота", "Неділя"][d],
                 disabled=not _S["week_sum_on"])
        with w2:
            _time_widget("О котрій", "week_sum_time")
        with w3:
            bind(st.selectbox, "Куди", "week_sum_target", options=list(weekly.TARGETS), format_func=weekly.TARGETS.get,
                 disabled=not _S["week_sum_on"])
        b1, b2 = st.columns(2)
        if b1.button("👁 Показати підсумок зараз", key="ws_preview"):
            with st.spinner("Оновлюю перегляди й підписників…"):
                weekly.refresh_numbers()
            png, cap = weekly.build(_S)
            st.session_state["ws_png"] = (png, cap)
        if b2.button("🧪 Надіслати пробний у тестовий канал / мені", key="ws_send",
                     disabled=not botconfig.is_configured()):
            try:
                ok_, where = weekly.send(_S, target="test" if botconfig.test_channel() else "chat")
                st.session_state["settings_msg"] = ("ok" if ok_ else "error",
                                                    f"Підсумок надіслано: {where}." if ok_ else f"Не надіслано: {where}")
            except Exception as e:
                st.session_state["settings_msg"] = ("error", f"Не надіслано: {e}")
            st.rerun()
        prev = st.session_state.get("ws_png")
        if prev:
            if prev[0]:
                st.image(prev[0], use_container_width=True)
                import html as _html

                _cap = _html.unescape(prev[1].replace("<b>", "**").replace("</b>", "**"))
                with st.container(border=True):
                    st.markdown(_cap.replace("\n", "  \n"))
            else:
                st.caption(f"Поки нічого показати: {prev[1]}.")


def section_chat():
    import chatbot

    st.caption(
        "Напиши своєму боту в Telegram: він покаже стан панелі, чергу, статистику, "
        "кількість підписників і дозволить поставити публікацію на паузу чи опублікувати пост."
    )
    with _card("💬 Чат з ботом"):
        bind(st.toggle if hasattr(st, "toggle") else st.checkbox, "Бот відповідає на повідомлення", "chat_enabled")
        bind(
            st.checkbox, "Дозволити «Опублікувати зараз» із чату", "chat_allow_send",
            help="Перед публікацією бот завжди питає підтвердження.",
        )
        info = chatbot.STATUS
        line = f"Стан чату: {_CHAT_STATE.get(info['state'], info['state'])}"
        if info["state"] == "off" and info["detail"]:
            line += f" ({info['detail']})"
        st.caption(line)
        if info["state"] == "error" and info["detail"]:
            st.error(f"Telegram повідомляє: {info['detail']}")
        if info["username"]:
            st.markdown(f"Твій бот: [@{info['username']}](https://t.me/{info['username']})")

    with _card("Прив'язка акаунта", "Бот слухається лише власників. Код одноразовий."):
        code = chatbot.pair_code()
        st.markdown("Відправ боту в Telegram цю команду:")
        st.code(f"/start {code}", language=None)
        st.button("🔄 Новий код", on_click=_new_pair_code)
        ids = sorted(chatbot.admin_ids(_S))
        st.markdown(
            f'<div class="kv"><span>Мають доступ</span><span>{", ".join(map(str, ids)) if ids else "нікого"}</span></div>',
            unsafe_allow_html=True,
        )
        bind(
            st.text_input, "ID власників (через кому)", "chat_admins",
            help="Додаються автоматично після «/start КОД». Тут можна видалити зайвий ID. "
                 "Chat ID зі сповіщень теж має доступ.",
        )
        bind(st.text_input, "Лише перегляд: Telegram ID через кому", "chat_viewers",
             help="Ці люди бачать у боті стан, чергу, тиждень, статистику й /top, але нічого не можуть змінити. "
                  "Свій ID людина дізнається, написавши боту /id.")

    _questions_card()

    with _card("Що вміє бот", adv=True):
        st.markdown("\n".join(f"- `/{c}`: {d}" for c, d in chatbot.COMMAND_MENU))
        st.caption("Команди можна писати й словами: «стан», «черга», «канал».")


# =====================================================================
#  Розділ «Інтерфейс»
# =====================================================================
def _move(key, idx, delta):
    lst = list(A.load()[key])
    j = idx + delta
    if 0 <= j < len(lst):
        lst[idx], lst[j] = lst[j], lst[idx]
        A.put(**{key: lst})


def _reset_order(key):
    A.put(**{key: list(A.DEFAULTS[key])})


def _order_editor(key, labels, prefix):
    order = _S[key]
    for idx, k in enumerate(order):
        c1, c2, c3 = st.columns([6, 1, 1])
        c1.markdown(f"**{idx + 1}.** {labels[k]}")
        c2.button("⬆️", key=f"{prefix}_up_{k}", disabled=(idx == 0), on_click=_move, args=(key, idx, -1))
        c3.button("⬇️", key=f"{prefix}_dn_{k}", disabled=(idx == len(order) - 1), on_click=_move, args=(key, idx, 1))
    st.button("↩️ Порядок за замовчуванням", key=f"{prefix}_reset", on_click=_reset_order, args=(key,))


SCALE_PRESETS = (80, 90, 100, 110, 125, 150)


def _set_scale(v):
    A.put(ui_scale=int(v))


def _scale_widget():
    """Масштаб інтерфейсу: будь-яке число 60–200 % + швидкі кнопки (в одному ряду — колонки не вкладаються)."""
    spec = [3] + [1] * len(SCALE_PRESETS)
    try:
        cols = st.columns(spec, vertical_alignment="bottom")
    except TypeError:  # старіша версія Streamlit
        cols = st.columns(spec)
    with cols[0]:
        bind(st.number_input, "Масштаб інтерфейсу, %", "ui_scale", min_value=60, max_value=200, step=5,
             help="Усе разом більше або менше: текст, кнопки, відступи. Впиши своє число (наприклад 107) "
                  "і натисни Enter, або зміни кнопками − / +. Праворуч — швидкі значення.")
    for col, v in zip(cols[1:], SCALE_PRESETS):
        col.button(f"{v}%", key=f"scale_{v}", on_click=_set_scale, args=(v,), use_container_width=True,
                   type="primary" if int(_S["ui_scale"]) == v else "secondary")


def section_ui():
    with _card("🗂 Вигляд сторінок"):
        st.caption("Новий — вікно в стилі «Провідника». Старий — як було раніше, з усіма старими інструментами.")
        _vc = st.columns(2)
        for _i, (_k, _l) in enumerate((("view_batch", "Пакетно"), ("view_queue", "Черга"), ("view_ads", "Реклама"),
                                        ("view_history", "Історія"), ("view_settings", "Налаштування"), ("view_standby", "Очікування"))):
            with _vc[_i % 2]:
                bind(st.radio, _l, _k, options=["studio", "classic"], format_func={"studio": "Новий", "classic": "Старий"}.get,
                     horizontal=True)
    with _card("Меню"):
        visible = [k for k in _S["menu_order"] if k not in _S["hidden_pages"]]
        bind(st.selectbox, "Сторінка, що відкривається першою", "start_page", options=visible, format_func=A.PAGES.get)
        bind(st.checkbox, "Пам'ятати, де я зупинився (сторінка, пошук і фільтр черги)", "ui_memory",
             help="Після перезапуску програми відкриється остання сторінка, а не стартова.")
        _scale_widget()
        bind(st.checkbox, "Сповіщення Windows: пост вийшов або не вийшов (коли панель відкрита у вікні програми)",
             "win_notify")
        bind(st.checkbox, "Клавіші: T N B Q P G R H S — сторінки, Ctrl+K — рядок команд, ? — підказка", "hotkeys",
             help="Літера — це клавіша (працює й з українською розкладкою). Поки друкуєш у полі, клавіші не спрацьовують.")
        bind(st.checkbox, "Святкування (кульки й вітання після великої пачки постів)", "celebrate_on")
        bind(st.checkbox, "Заголовки груп у меню («Створити», «Розклад», «Інше»)", "menu_groups",
             help="Пункти меню поділені за тим, що робиш: створюєш пости, плануєш чи дивишся й налаштовуєш.")
        bind(st.radio, "Значки в кнопках", "btn_emoji", options=["main", "all"], horizontal=True,
             format_func={"main": "Лише в головних", "all": "У всіх кнопках"}.get,
             help="«Лише в головних»: значок має тільки головна кнопка сторінки, решта — текстом. "
                  "Так око одразу знаходить головну дію.")
        bind(
            st.multiselect, "Приховати з меню", "hidden_pages",
            options=[k for k in A.PAGE_KEYS if k != "settings"], format_func=A.PAGES.get,
            help="Наприклад, «Telegram», якщо відкладені пости не використовуєш. «Налаштування» сховати не можна.",
        )
    with _card("💡 Підказки", "Коротка екскурсія вгорі кожної сторінки, поки її не закрили."):
        bind(st.checkbox, "Показувати підказки на сторінках", "tours_on")
        if _S["tours_seen"] and st.button("↺ Показати всі підказки знову", key="tours_reset"):
            A.put(tours_seen=[], tours_on=True)
            st.rerun()
        bind(st.checkbox, "🎚 «Еквалайзер» на екрані очікування", "standby_viz")
    with _card("Щільність окремих сторінок", "Наприклад, «Черга» компактна, а «Налаштування» просторі. "
               "Порожньо — як загальна (Вигляд → Щільність).", adv=True):
        dens = dict(_S["page_density"])
        pages = [k for k in _S["menu_order"] if k not in _S["hidden_pages"]]
        cols = st.columns(2)
        for n, pg in enumerate(pages):
            wk = f"pd_{pg}"
            st.session_state[wk] = dens.get(pg, "")
            cols[n % 2].selectbox(A.PAGES[pg], [""] + list(A.DENSITIES), key=wk,
                                  format_func=lambda d: d or f"Як загальна ({_S['density']})",
                                  on_change=_save_page_density, args=(pg,))
        _BOUND.append("page_density")

    with _card("Картки й плеєр", adv=True):
        bind(st.checkbox, "Компактні кнопки в картках поста (лише іконки, підписи — при наведенні)", "icon_tools")
        bind(st.checkbox, "🌊 Хвиля звуку над піснями в «Перегляді» поста", "show_waveform",
             help="Малюється через ffmpeg один раз і запам'ятовується.")
        st.caption("🎧 Пісні черги тепер слухаються на окремій сторінці «Плеєр» у меню.")
    with _card("Порядок пунктів меню", adv=True):
        _order_editor("menu_order", A.PAGES, "mo")
    with _card("Порядок кнопок у пості", "Вкладка «Черга».", adv=True):
        _order_editor("post_order", A.POST_LABELS, "po")


# =====================================================================
#  Розділ «Система»
# =====================================================================
def _server_port():
    try:
        return int(st.get_option("server.port") or 8501)
    except Exception:
        return 8501


def _panel_path():
    return str(BASE / "panel.py")


def _on_autostart():
    try:
        if st.session_state["w_autostart"]:
            autostart.enable(_panel_path(), A.load()["open_browser"], _server_port())
            st.session_state["settings_msg"] = ("ok", "Автозапуск увімкнено.")
        else:
            autostart.disable()
            st.session_state["settings_msg"] = ("ok", "Автозапуск вимкнено.")
    except Exception as e:
        st.session_state["settings_msg"] = ("error", f"Не вдалося змінити автозапуск: {e}")


def _fix_stray():
    removed = autostart.remove_stray()
    try:
        if autostart.is_enabled():  # оновлюємо правильний скрипт автозапуску
            autostart.enable(_panel_path(), A.load()["open_browser"], _server_port())
    except Exception as e:
        st.session_state["settings_msg"] = ("error", f"Копію прибрано, але скрипт автозапуску не оновився: {e}")
        return
    if removed:
        st.session_state["settings_msg"] = ("ok", "Прибрано з автозавантаження: " + ", ".join(removed) + ". Помилки при вході в Windows більше не буде.")
    else:
        st.session_state["settings_msg"] = ("error", "Не вдалося прибрати файл (можливо, він відкритий). Видали його вручну: Win+R → shell:startup.")


def _on_browser():
    value = bool(st.session_state["cfg_open_browser"])
    A.put(open_browser=value)
    try:
        if autostart.is_enabled():
            autostart.enable(_panel_path(), value, _server_port())
    except Exception as e:
        st.session_state["settings_msg"] = ("error", f"Не вдалося оновити автозапуск: {e}")


def _restore(data):
    new = A.replace_all(data)
    theme.sync_streamlit_theme(new)


def _update_card():
    import updater

    with _card("⬆️ Оновлення програми", "Архів із файлами, які треба замінити (як ті, що надсилає Claude). "
               "Старі версії зберігаються — оновлення можна відкотити."):
        up = st.file_uploader("Архів оновлення (.zip)", type=["zip"], key="upd_zip", label_visibility="collapsed")
        if up is not None:
            data = up.getvalue()
            try:
                replace, add, skipped = updater.preview(data)
                st.caption(f"Буде замінено: {len(replace)}" + (f" ({', '.join(replace[:8])}{' …' if len(replace) > 8 else ''})" if replace else "")
                           + (f" · нових: {', '.join(add)}" if add else "")
                           + (f" · пропущено (не файли програми): {len(skipped)}" if skipped else ""))
                if st.button("⬆️ Оновити", key="upd_go", type="primary"):
                    slot, n = updater.apply(data)
                    st.session_state["settings_msg"] = (
                        "ok", f"Оновлено файлів: {n}. Перезапусти програму (значок у треї → «Вийти», потім запусти "
                              f"знову), щоб зміни запрацювали. Відкотити можна тут же.")
                    st.rerun()
            except Exception as e:
                st.error(f"Це оновлення не підходить: {e}")
        prev = updater.backups()
        if prev:
            last = prev[0]
            try:
                when = datetime.strptime(last["slot"], "%Y-%m-%d_%H-%M-%S").strftime("%d.%m.%Y %H:%M")
            except ValueError:
                when = last["slot"]
            st.caption(f"Останнє оновлення: {when} · файлів: {len(last['files'])}")
            if st.button("↩ Відкотити останнє оновлення", key="upd_back"):
                n = updater.rollback(last["slot"])
                st.session_state["settings_msg"] = ("ok", f"Повернуто попередні версії ({n} файлів). Перезапусти програму.")
                st.rerun()


def _phone_card():
    """71. Панель з телефону по Wi-Fi: галочка + QR-код адреси."""
    import lan
    import qrmini

    with _card("📱 Панель з телефону (Wi-Fi)",
               "Телефон і ПК — в одній мережі Wi-Fi: наведи камеру на QR-код і керуй чергою з телефону."):
        has_pin = bool(_S.get("pin_hash"))
        if not has_pin:
            st.caption("Спершу постав PIN (картка «🔒 PIN на панель» вище): без нього з мережі панель не відкривається.")
        bind(st.checkbox, "Дозволити відкривати панель з телефону в моїй мережі", "lan_access", disabled=not has_pin)
        try:
            addr, port = st.get_option("server.address"), st.get_option("server.port")
        except Exception:
            addr, port = "localhost", 8501
        if has_pin and _S["lan_access"]:
            if not lan.is_open(addr):
                st.info("Залишився один крок: перезапусти програму (значок у треї → «Вийти», потім відкрий знову). "
                        "Windows може спитати дозвіл для мережі — дозволь для «Приватних мереж».")
                return
            u = lan.url(port)
            if not u:
                st.warning("ПК зараз не в мережі — під'єднай Wi-Fi чи кабель.")
                return
            q1, q2 = st.columns([1, 2])
            q1.markdown(f'<div class="qr">{qrmini.svg(u, px=5)}</div>', unsafe_allow_html=True)
            with q2:
                st.code(u, language=None)
                st.caption("Відкрий камеру телефона й наведи на код, або введи адресу в браузері телефона. "
                           "Панель попросить PIN. Працює, поки ПК увімкнений і програма запущена. "
                           "Додай сторінку на головний екран — буде як застосунок.")
        elif lan.is_open(addr):
            st.caption("Зараз панель ще відкрита для мережі. Після перезапуску програми — лише для цього ПК.")


def _move_card():
    """83. Переїзд на інший ПК: що зробити й скільки займають папки."""
    import library

    with _card("🚚 Переїзд на інший ПК", adv=True):
        rows = [("Черга", QUEUE), ("Опубліковані", DONE)]
        for d in (library.video_dir(create=False), library.music_dir(create=False)):
            if d is not None:
                rows.append((f"Папка {d.name}", d))
        for name, path in rows:
            size = _human(_dir_size(path)) if path.exists() else "—"
            st.markdown(f'<div class="kv"><span>{html.escape(name)}</span><span>{size}</span></div>',
                        unsafe_allow_html=True)
        st.markdown(
            "1. Тут: «Повна копія» нижче → галочка «з токеном» → **пароль** → завантаж файл.\n"
            f"2. Скопіюй усю папку програми `{BASE}` (на флешку чи в хмару). Найбільше важать "
            "черга, опубліковані й папки з відео — «Опубліковані» можна й не брати.\n"
            "3. На новому ПК: поклади папку, запусти MusicLF.exe → Налаштування → Система → "
            "«Відновити повну копію» → пароль.\n"
            "4. Токен бота на новому ПК знову зашифрується сам. Тут програму після переїзду краще закрити, "
            "щоб два ПК не публікували одне й те саме.")


def _cloud_card():
    """85. Копія в хмару: щодня повна копія (без токена) в OneDrive / Google Диск / Dropbox."""
    import housekeeping

    with _card("☁ Копія в хмару", "Щодня — повна копія налаштувань, реклами й оформлення (без токена) в папку хмари, "
                                   "що синхронізується на цьому ПК. Зламається диск — усе буде в хмарі."):
        found = housekeeping.cloud_dirs()
        on = bind(st.checkbox, "Щодня класти копію в хмару", "cloud_on")
        if not on:
            if not found:
                st.caption("Хмарних папок не знайдено. Встанови OneDrive, Google Диск чи Dropbox — або вкажи папку.")
            return
        opts = [str(p) for _, p in found]
        names = {str(p): f"{n} — {p}" for n, p in found}
        if found and not _S.get("cloud_dir"):
            A.put(cloud_dir=opts[0])
            _S["cloud_dir"] = opts[0]
        if found:
            st.caption("Знайдено: " + "; ".join(names.values()))
        bind(st.text_input, "Папка хмари", "cloud_dir", help="Копії лягають у підпапку MusicLF; зберігаються останні 7.")
        last = A.load_state().get("cloud_last")
        st.caption(f"Остання копія в хмарі: {last}" if last else "Перша копія з'явиться протягом години.")
        if st.button("☁ Скопіювати зараз", key="cloud_now"):
            try:
                n = housekeeping.cloud_backup(A.load(), datetime.now())
                st.session_state["settings_msg"] = ("ok", "Копію покладено в хмару." if n else "Сьогоднішня копія вже є.")
            except Exception as e:
                st.session_state["settings_msg"] = ("error", f"Не вдалося: {e}")
            st.rerun()


def _resources_card():
    """12. Пам'ять, процесор, диск і кеші."""
    with _card("📊 Ресурси", "Скільки програма займає зараз і чим стискає відео.", adv=True):
        if st.button("Показати", key="res_show") or st.session_state.get("res_on"):
            st.session_state["res_on"] = True
            rows = diagnostics.resources()
            st.markdown(ui.kv([(n, f"{v}" + (f" · {h}" if h else "")) for n, v, h in rows]), unsafe_allow_html=True)
        bind(st.checkbox, "Стискати відео відеокартою, якщо вона вміє (NVIDIA, Intel, AMD)", "gpu_encode",
             help="У рази швидше й не вантажить процесор. Якщо не вийде — програма сама стисне процесором.")


def _selfcheck_card():
    """84. Самоперевірка одним кліком: усе разом і зведення."""
    with _card("🩺 Перевірка системи", "Одна кнопка: файли, бот і канал, ffmpeg, 8D, шрифти, черга, годинник, "
                                       "копії, місце на диску."):
        a, b = st.columns(2)
        check = a.button("🩺 Перевірити все", key="self_check", type="primary", use_container_width=True)
        if b.button("Виправити все, що можна", key="fix_all", use_container_width=True,
                    help="Створити відсутні папки, прибрати тимчасові файли й зайву копію з автозавантаження, "
                         "запустити планувальник. Те, що потребує тебе, — буде в списку."):
            with st.spinner("Виправляю…"):
                done = diagnostics.fix_all()
            if not done:
                st.success("Нічого виправляти не треба — усе гаразд.")
            for ok_, text in done:
                (st.success if ok_ else st.warning)(("✓ " if ok_ else "Потрібна твоя дія: ") + text)
        if check:
            with st.spinner("Перевіряю… (до пів хвилини)"):
                results = diagnostics.run_checks() + diagnostics.deep_checks()
            st.session_state["self_check_res"] = results
        results = st.session_state.get("self_check_res")
        if results:
            bad = [r for r in results if r[0] == diagnostics.BAD]
            warn = [r for r in results if r[0] == diagnostics.WARN]
            if bad:
                st.error(f"Проблем: {len(bad)}" + (f", зауважень: {len(warn)}" if warn else "") + ". Вони — першими в списку.")
            elif warn:
                st.warning(f"Працює, але є зауваження: {len(warn)}.")
            else:
                st.success(f"Усе гаразд — перевірено {len(results)} пунктів.")
            order = {diagnostics.BAD: 0, diagnostics.WARN: 1}
            for level, name, detail in sorted(results, key=lambda r: order.get(r[0], 2)):
                st.markdown(f"{diagnostics.ICON[level]} **{name}:** {detail}")
            st.download_button("⬇ Звіт перевірки (щоб переслати)", key="self_check_dl",
                               data=diagnostics.report_text(results).encode("utf-8"),
                               file_name=f"musiclf-check-{datetime.now():%Y-%m-%d}.txt", mime="text/plain")


def section_system():
    _update_card()
    with _card("Автозапуск"):
        stray = autostart.stray_files()
        if stray:
            st.warning(
                "У папці «Автозавантаження» лежить копія програми: " + ", ".join(p.name for p in stray) + ". "
                "Без папки _internal поруч вона не запускається, тому при вході в Windows з'являється "
                "помилка «Failed to load Python DLL». Для автозапуску потрібна лише галочка нижче: "
                "вона кладе туди маленький скрипт, який запускає програму з цієї папки."
            )
            st.button("🧹 Прибрати копію з автозавантаження", on_click=_fix_stray, type="primary")
        if autostart.supported():
            st.session_state["w_autostart"] = autostart.is_enabled()
            st.checkbox("Запускати панель разом із Windows", key="w_autostart", on_change=_on_autostart)
            st.session_state["cfg_open_browser"] = _S["open_browser"]
            st.checkbox("Показувати вікно панелі після запуску (інакше лише значок у треї або фон)", key="cfg_open_browser", on_change=_on_browser)
            st.caption(
                "Скрипт запуску кладеться в папку «Автозавантаження» Windows. Панель стартує "
                "через 10-20 секунд після входу в систему. З MusicLF.exe відкривається вікно "
                "програми, з Python-запуску - браузер."
            )
        else:
            st.info("Автозапуск доступний лише у Windows.")
        if autostart.supported():
            st.markdown('<div class="rail-title">🖥 Ярлик на робочому столі</div>', unsafe_allow_html=True)
            sc1, sc2 = st.columns([2, 1])
            pages = {k: A.PAGES[k] for k in ("queue", "batch", "new", "ads", "standby", "settings")}
            sc_page = sc1.selectbox("Сторінка", list(pages), format_func=pages.get, key="sc_page",
                                    label_visibility="collapsed")
            if sc2.button("Створити ярлик", key="sc_make", use_container_width=True):
                try:
                    label = pages[sc_page].split(" ", 1)[-1]
                    name = autostart.desktop_shortcut(sc_page, label)
                    st.session_state["settings_msg"] = ("ok", f"На робочому столі з'явився ярлик «{name[:-4]}».")
                except Exception as e:
                    st.session_state["settings_msg"] = ("error", f"Ярлик не створено: {e}")
                st.rerun()
            st.caption("Ярлик відкриває програму одразу на цій сторінці. Ті самі сторінки є в меню значка в треї "
                       "(права кнопка миші).")

    _selfcheck_card()
    _resources_card()

    with _card("Дані на диску", adv=True):
        rows = [
            ("Черга", QUEUE),
            ("Відкладені в Telegram", BASE / "scheduled"),
            ("Архів опублікованих", DONE),
        ]
        for name, path in rows:
            size = _human(_dir_size(path)) if path.exists() else "—"
            st.markdown(f'<div class="kv"><span>{name}</span><span>{size}</span></div>', unsafe_allow_html=True)
        st.caption("Чистка старого архіву: вкладка «Історія».")
        log_text = applog.tail(2000)
        st.download_button(
            "⬇️ Журнал подій (panel.log)", data=(log_text or "Журнал порожній.").encode("utf-8"),
            file_name="panel.log", mime="text/plain",
        )

    with _card(
        "🧹 Прибирання",
        "Видалені пости лежать у кошику 7 днів (його видно під «Чергою»), тимчасові файли прибираються самі. "
        "Програма також наперед перевіряє пісні постів, що вийдуть протягом доби.",
        adv=True,
    ):
        bind(st.checkbox, "Не заважати, коли ПК зайнятий: важке (стиснення архіву, перетворення відео, перевірка "
             "пісень наперед) чекає, поки йде гра, програма на весь екран чи процесор завантажений", "polite_busy",
             help="Публікації це не стосується — вони виходять вчасно завжди.")
        keep = {0: "Завжди", 30: "30 днів", 60: "60 днів", 90: "90 днів", 180: "Пів року", 365: "Рік"}
        if _S["archive_keep_days"] not in keep:
            keep[_S["archive_keep_days"]] = f"{_S['archive_keep_days']} днів"
        bind(st.selectbox, "Скільки зберігати опубліковані пости в архіві", "archive_keep_days",
             options=list(keep), format_func=keep.get,
             help="Старші пости видаляються з архіву (папка done) — звільняє місце. Пісні в папці spotify лишаються.")
        comp = {0: "Ні", 30: "Старші за 30 днів", 90: "Старші за 90 днів", 180: "Старші за пів року"}
        if _S["archive_compress_days"] not in comp:
            comp[_S["archive_compress_days"]] = f"Старші за {_S['archive_compress_days']} днів"
        bind(st.selectbox, "🗜 Стискати відео в архіві", "archive_compress_days", options=list(comp), format_func=comp.get,
             help="Відео вже опублікованих постів перестискаються сильніше (CRF 32) — архів займає в 2–4 рази менше. "
                  "По 3 відео за раз, у фоні, з низьким пріоритетом; від батареї — чекає зарядки. Потрібен ffmpeg.")
        vid = {0: "Ні, тримати", 30: "Через 30 днів", 90: "Через 90 днів", 180: "Через пів року"}
        if _S["archive_video_days"] not in vid:
            vid[_S["archive_video_days"]] = f"Через {_S['archive_video_days']} днів"
        bind(st.selectbox, "🗑 Видаляти відео з архіву", "archive_video_days", options=list(vid), format_func=vid.get,
             help="Відео — найважче в архіві. Пісні, підпис, паспорт поста й статистика лишаються, "
                  "але «Повторити» такий пост уже не вийде.")
        bind(st.number_input, "Журнал: зберігати старі копії, днів", "log_keep_days", min_value=1, max_value=365, step=1,
             help="Старі копії журналу щогодини пакуються в zip (папка logs, по місяцю), а старші за цей строк — "
                  "видаляються.")
        bind(st.checkbox, "Обкладинки пісень у картках черги", "queue_covers")
        if st.checkbox("💽 Показати, що скільки займає", key="du_show"):
            st.markdown(_disk_usage_html(), unsafe_allow_html=True)
        if st.button("🧹 Прибрати зараз", key="hk_now"):
            import housekeeping

            rep = housekeeping.run(A.load(), force=True) or {}
            st.session_state["settings_msg"] = ("ok", "Готово: " + (", ".join(f"{k} — {v}" for k, v in rep.items() if v)
                                                               or "прибирати нічого"))
            st.rerun()

    import housekeeping

    days = housekeeping.auto_backups()
    if days:
        with _card("🗓 Щоденні копії налаштувань", "Програма сама зберігає налаштування раз на день (останні 7). "
                   "Якщо щось налаштував не так — поверни, як було того дня."):
            pick = st.selectbox("День", [str(p) for _, p in days], key="ab_pick",
                                format_func=lambda p: dict((str(p_), d) for d, p_ in days).get(p, p))
            if st.button("Відновити налаштування цього дня", key="ab_restore"):
                try:
                    theme.sync_streamlit_theme(housekeeping.restore_backup(pick))
                    st.session_state["settings_msg"] = ("ok", "Налаштування відновлено з копії.")
                except Exception as e:
                    st.session_state["settings_msg"] = ("error", f"Не вдалося відновити: {e}")
                st.rerun()
    _move_card()
    _cloud_card()

    with _card("Резервна копія", "Файл налаштувань — без токена й каналу. Повна копія — ще й реклама, обкладинка та фон."):
        st.download_button(
            "⬇️ Зберегти налаштування у файл",
            data=json.dumps(A.load(), ensure_ascii=False, indent=2).encode("utf-8"),
            file_name=f"musiclf-settings-{datetime.now():%Y-%m-%d}.json", mime="application/json",
        )
        up = st.file_uploader("Відновити з файлу", type=["json"], key="restore_file")
        if up is not None and st.button("♻️ Застосувати налаштування з файлу"):
            try:
                data = json.loads(up.getvalue().decode("utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("у файлі має бути об'єкт JSON")
                _restore(data)
                st.session_state["settings_msg"] = ("ok", "Налаштування відновлено.")
            except Exception as e:
                st.session_state["settings_msg"] = ("error", f"Не вдалося відновити: {e}")
            st.rerun()

        st.markdown("**📦 Повна копія** — налаштування, уся реклама, обкладинка пісень і фон панелі одним архівом.")
        secrets_in = st.checkbox("Разом із токеном бота й ключами Telegram (такий архів нікому не пересилай)",
                                 key="bk_secrets")
        pw = st.text_input("Пароль на копію (необов'язково, але з токеном — дуже раджу)", type="password", key="bk_pw",
                           help="Без пароля копію не відкрити. Пароль ніде не зберігається — запам'ятай його.")
        if st.button("📦 Підготувати повну копію", key="bk_make"):
            import backup
            import secretbox

            data, n = backup.build(secrets_in)
            if pw:
                data = secretbox.encrypt(data, pw)
            st.session_state["bk_data"] = (data, n, bool(pw))
        made = st.session_state.get("bk_data")
        if made:
            locked = len(made) > 2 and made[2]
            st.download_button(f"⬇️ Завантажити копію ({made[1]} файлів, {_human(len(made[0]))})"
                               + (" · під паролем" if locked else ""), data=made[0],
                               file_name=f"musiclf-backup-{datetime.now():%Y-%m-%d}." + ("mlfbak" if locked else "zip"),
                               mime="application/octet-stream" if locked else "application/zip", key="bk_dl")
        up_zip = st.file_uploader("Відновити повну копію (.zip або .mlfbak)", type=["zip", "mlfbak"], key="bk_restore")
        up_pw = ""
        if up_zip is not None:
            import secretbox

            if secretbox.is_encrypted(up_zip.getvalue()[:16]):
                up_pw = st.text_input("Пароль від копії", type="password", key="bk_up_pw")
        if up_zip is not None and st.button("♻️ Відновити з копії", key="bk_go"):
            import backup
            import secretbox

            try:
                n, skipped = backup.restore(secretbox.decrypt(up_zip.getvalue(), up_pw))
                theme.sync_streamlit_theme(A.load())
                st.session_state["settings_msg"] = (
                    "ok", f"Відновлено файлів: {n}." + (f" Пропущено сторонніх: {skipped}." if skipped else ""))
            except Exception as e:
                st.session_state["settings_msg"] = ("error", f"Не вдалося відновити: {e}")
            st.rerun()

        sure = st.checkbox("Так, скинути все до заводських", key="reset_sure")
        if st.button("🧹 Скинути всі налаштування", disabled=not sure):
            theme.sync_streamlit_theme(A.reset_all())
            st.session_state["settings_msg"] = ("ok", "Усі налаштування скинуто.")
            st.rerun()

    with _card("🔒 PIN на панель", "Якщо комп'ютером користуються інші: панель відкриється лише з PIN. "
               "Публікація при цьому працює як завжди."):
        import secretbox

        if _S.get("pin_hash"):
            st.caption("PIN поставлено.")
            cur = st.text_input("Поточний PIN", type="password", key="pin_cur")
            if st.button("Зняти PIN", key="pin_off"):
                if secretbox.pin_ok(cur, _S["pin_hash"]):
                    A.put(pin_hash="")
                    st.session_state["settings_msg"] = ("ok", "PIN знято.")
                else:
                    st.session_state["settings_msg"] = ("error", "PIN не той.")
                st.rerun()
        else:
            a, b = st.columns(2)
            p1 = a.text_input("Новий PIN (4–12 цифр)", type="password", key="pin_new1")
            p2 = b.text_input("Ще раз", type="password", key="pin_new2")
            if st.button("Поставити PIN", key="pin_set", disabled=not p1):
                if not (p1.isdigit() and 4 <= len(p1) <= 12):
                    st.session_state["settings_msg"] = ("warn", "PIN — від 4 до 12 цифр.")
                elif p1 != p2:
                    st.session_state["settings_msg"] = ("warn", "PIN-и не збігаються.")
                else:
                    A.put(pin_hash=secretbox.pin_hash(p1))
                    st.session_state["pin_ok"] = True
                    st.session_state["settings_msg"] = ("ok", "PIN поставлено. Наступного разу панель його попросить.")
                st.rerun()

    _phone_card()

    st.caption("⏻ Вимкнути програму — маленька кнопка ⏻ у верхньому куті бокової панелі, а також значок у треї → «Вийти».")


RENDER = {
    "bot": section_channel,
    "work": section_work,
    "songs": section_media,
    "notify": section_notify,
    "look": section_look,
    "ui": section_ui,
    "system": section_system,
}


def _search_index():
    """Пошук по налаштуваннях: підпис кожного налаштування -> розділ (з тексту цього файлу, один раз)."""
    global _INDEX
    if _INDEX is None:
        import inspect
        import re as _re

        _INDEX = []
        for sec, fn in RENDER.items():
            src, todo, seen = "", [fn.__name__], set()
            while todo:  # разом із допоміжними картками, які викликає розділ (і вони самі)
                name = todo.pop()
                if name in seen or name not in globals():
                    continue
                seen.add(name)
                try:
                    part = inspect.getsource(globals()[name])
                except (OSError, TypeError):
                    continue
                src += part
                todo += _re.findall(r"\b(_\w+_card|section_\w+)\(", part)
            for label in _re.findall(r'bind\(\s*[\w.]+(?:\s+if[^,]+else[^,]+)?,\s*"([^"]+)"', src):
                _INDEX.append((label, sec))
            for title in _re.findall(r'_card\(\s*"([^"]+)"', src):
                _INDEX.append((title, sec))
    return _INDEX


_INDEX = None


def _go_section(sec):
    st.session_state["set_section"] = sec
    st.session_state["set_q"] = ""


def _search_box():
    q = st.text_input("Пошук налаштування", key="set_q", placeholder="🔎 Знайти налаштування: 8D, ключ, тихі години…",
                      label_visibility="collapsed").strip().lower()
    if len(q) < 2:
        return
    hits, seen = [], set()
    for label, sec in _search_index():
        if all(w in label.lower() for w in q.split()) and (label, sec) not in seen:
            seen.add((label, sec))
            hits.append((label, sec))
    if not hits:
        st.caption("Нічого не знайдено — спробуй інше слово.")
        return
    for n, (label, sec) in enumerate(hits[:8]):
        a, b = st.columns([4, 1.3])
        a.markdown(f'<div class="np-file">{ui.esc(label)} <small>{ui.esc(SECTIONS[sec])}</small></div>',
                   unsafe_allow_html=True)
        b.button("Перейти", key=f"set_go_{n}", on_click=_go_section, args=(sec,), use_container_width=True)


def _reset_one(key):
    fresh = A._defaults()
    theme.sync_streamlit_theme(A.put(**{key: fresh[key]}))
    st.session_state["settings_msg"] = ("ok", f"«{LABELS.get(key, key)}» — як було спочатку.")


def _changed_marks(keys):
    """Позначка «змінено» біля налаштувань, що відрізняються від стандартних (крапка біля підпису)."""
    changed = [k for k in keys if k in A.DEFAULTS and k not in NO_RESET and _S.get(k) != A.DEFAULTS[k]]
    if changed:
        sel = ", ".join(f".st-key-cfg_{k} [data-testid='stWidgetLabel'] p::after, .st-key-cfg_{k} label p::after"
                        for k in changed)
        st.markdown(f"<style>{sel} {{ content: ' • змінено'; color: var(--accent-ink); font-size: .72rem; "
                    "font-weight: 600; }</style><div class=\"css-only\"></div>", unsafe_allow_html=True)
    return changed


def render(settings):
    global _S
    _S = settings
    if st.session_state.get("set_section") in SECTION_ALIAS:
        st.session_state["set_section"] = SECTION_ALIAS[st.session_state["set_section"]]
    if st.session_state.get("set_section") not in SECTIONS:
        st.session_state.pop("set_section", None)
    _search_box()
    left, right = st.columns([1, 3.6])
    with left:
        st.markdown('<div class="list-anchor"></div>', unsafe_allow_html=True)
        kw = dict(format_func=SECTIONS.get, key="set_section", label_visibility="collapsed")
        try:
            section = st.radio("Розділ", list(SECTIONS), width="stretch", **kw)
        except TypeError:  # старіша версія Streamlit
            section = st.radio("Розділ", list(SECTIONS), **kw)
        st.caption("Зміни зберігаються одразу.")
        bind(st.toggle if hasattr(st, "toggle") else st.checkbox, "Усі налаштування", "set_all",
             help="Вимкнено — «Прості»: видно головне, а додаткові картки згорнуті в один рядок.")
    with right:
        _flash()
        st.markdown(f'<div class="set-path">Налаштування <b>›</b> {ui.esc(SECTIONS[section])}</div>',
                    unsafe_allow_html=True)
        if section in FULL_RERUN or not hasattr(st, "fragment"):
            _section_body(section)
        else:
            _fragment(section)


FULL_RERUN = {"look", "ui"}  # ці розділи міняють вигляд усієї панелі — тут потрібне повне оновлення


def _section_body(section):
    _BOUND.clear()
    RENDER[section]()
    _reset_section(section)


def _fragment(section):
    """Розділ налаштувань як «фрагмент»: зміна галочки перемальовує лише цей розділ, а не всю сторінку."""
    def body():
        global _S
        _S = A.load()  # під час перемальовування фрагмента — свіжі значення
        _section_body(section)

    st.fragment(body)()


def _reset_section(section):
    """«Змінено в цьому розділі»: кожне змінене налаштування можна повернути окремо («↺»), або весь розділ."""
    keys = list(_BOUND) + (LOOK_KEYS if section == "look" else [])
    keys = [k for k in dict.fromkeys(keys) if k in A.DEFAULTS and k not in NO_RESET and k != "set_all"]
    changed = _changed_marks(keys)
    if not changed:
        return
    with st.expander(f"• Змінено в цьому розділі: {len(changed)} — повернути як було"):
        for k in changed:
            a, b = st.columns([5, 1])
            a.markdown(f'<div class="np-file">{ui.esc(LABELS.get(k, k))}</div>', unsafe_allow_html=True)
            b.button("↺", key=f"rs1_{k}", on_click=_reset_one, args=(k,), help="Повернути стандартне значення",
                     use_container_width=True)
        st.caption(f"Або весь розділ одразу ({len(changed)}) — інші розділи не зміняться:")
        if st.button("↺ Скинути цей розділ", key=f"sec_reset_{section}"):
            fresh = A._defaults()
            theme.sync_streamlit_theme(A.put(**{k: fresh[k] for k in changed}))
            st.session_state["settings_msg"] = ("ok", f"Розділ «{SECTIONS[section]}» скинуто до стандартних.")
            st.rerun()
