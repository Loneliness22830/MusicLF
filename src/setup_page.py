"""Перший вхід: просить токен, канал і підпис. Форма токена й каналу та
попередній перегляд підпису використовуються й у «Налаштування -> Бот і канал»."""
import asyncio
import re

import streamlit as st

import appsettings as A
import botconfig
from botconfig import BAD, OK, WARN

ICON = {OK: "✅", WARN: "⚠️", BAD: "❌"}


def show_results(results):
    for level, name, detail in results:
        st.markdown(f"{ICON[level]} **{name}:** {detail}")


def flash():
    """Результат останнього збереження (його кладемо перед st.rerun)."""
    results = st.session_state.pop("cred_flash", None)
    if results:
        show_results(results)


def signature_preview(settings=None):
    sig = botconfig.build_signature(settings or A.load())
    body = sig if sig else "<i>без підпису</i>"
    # посилання в попередньому перегляді не клікабельне: у вікні програми воно б
    # перенесло панель на чужий сайт
    body = re.sub(r"<a\s[^>]*>", '<span class="sig-link">', body).replace("</a>", "</span>")
    st.markdown(
        '<div class="sig-preview"><div class="sig-title">🎵 Назва пісні · Виконавець</div>'
        f"<div>{body}</div></div>",
        unsafe_allow_html=True,
    )


def _submit(prefix, token_in, channel_in, sig_text=None, sig_url=None):
    cur = botconfig.load()
    token = token_in.strip() or cur["token"]
    channel, err = botconfig.normalize_channel(channel_in.strip() or cur["channel"])
    problems = []
    if not botconfig.valid_token(token):
        problems.append("Токен: має вигляд 123456789:AAH... (його видає @BotFather).")
    if err:
        problems.append(f"Канал: {err}.")
    if problems:
        for p in problems:
            st.error(p)
        return

    with st.spinner("Перевіряю в Telegram..."):
        try:
            results, token_ok = asyncio.run(botconfig.check_online(token, channel))
        except Exception as e:
            results, token_ok = [(WARN, "Перевірка Telegram", f"не вдалася: {e}")], None
    if token_ok is False:
        show_results(results)
        st.error("Токен не збережено: Telegram його не прийняв.")
        return

    botconfig.save(token, channel)
    if sig_text is not None:
        A.put(sig_text=sig_text, sig_url=sig_url or "")
    if prefix == "setup":  # майстер першого запуску: далі — папки й розклад
        A.put_state(setup_stage="folders")
    if token_ok is None:  # одним рядком замість трьох суперечливих
        why = results[0][2].replace("не вдалося перевірити: ", "") if results else ""
        why = botconfig.human_net_error(why)
        results = [(WARN, "Збережено, але не перевірено",
                    f"Telegram зараз не відповідає ({why}). Токен і канал записані — бот підхопить їх сам, "
                    "щойно зв'язок з'явиться. Перезапуск не потрібен.")]
    else:
        results.append((OK, "Збережено", "токен і канал записані, перезапуск не потрібен"))
    st.session_state["cred_flash"] = results
    st.rerun()


def credentials_form(prefix, wizard=False):
    """Токен і канал (у режимі wizard ще й підпис). Зберігається кнопкою, після перевірки в Telegram."""
    cur = botconfig.load()
    has_token = botconfig.valid_token(cur["token"])
    ch_value, _ = botconfig.normalize_channel(cur["channel"])
    sig = A.load()
    with st.form(f"{prefix}_creds"):
        token_in = st.text_input(
            "Токен бота",
            type="password",
            key=f"{prefix}_token",
            placeholder=f"залиш порожнім, щоб не змінювати ({botconfig.mask(cur['token'])})" if has_token
            else "123456789:AAH...",
            help="Видає @BotFather у Telegram після команди /newbot. Токен нікому не показуй.",
        )
        channel_in = st.text_input(
            "Канал",
            value=str(ch_value) if ch_value is not None else "",
            key=f"{prefix}_channel",
            placeholder="@my_channel",
            help="Публічний канал: @імя або посилання t.me/імя. Приватний: числовий ID (-100...). "
                 "Бот має бути адміністратором каналу з правом «Публікація повідомлень».",
        )
        sig_text = sig_url = None
        if wizard:
            c1, c2 = st.columns(2)
            sig_text = c1.text_input(
                "Підпис під піснями", value=sig["sig_text"], key=f"{prefix}_sig_text",
                help="Короткий текст під кожною піснею, наприклад назва каналу.",
            )
            sig_url = c2.text_input(
                "Посилання з підпису", key=f"{prefix}_sig_url",
                value=sig["sig_url"] or botconfig.suggest_link(cur["channel"]),
                help="Куди веде натискання на підпис. Порожньо: підпис без посилання.",
            )
        submitted = st.form_submit_button("Перевірити й зберегти", type="primary")
    if submitted:
        _submit(prefix, token_in, channel_in, sig_text, sig_url)


def _wizard_steps(stage):
    """Кроки майстра з галочками: Бот → Канал → Папки → Розклад."""
    cur = botconfig.load()
    token_ok = botconfig.valid_token(cur["token"])
    chan_ok = botconfig.normalize_channel(cur["channel"])[0] is not None
    done = {"Бот": token_ok, "Канал": chan_ok, "Папки": stage == "schedule", "Розклад": False}
    parts = []
    for n, (name, ok) in enumerate(done.items(), 1):
        parts.append(f'<div class="np-st {"done" if ok else ""}"><b>{"✓" if ok else n}</b><span>{name}</span></div>')
    st.markdown('<div class="np-steps">' + "<i></i>".join(parts) + "</div>", unsafe_allow_html=True)


def _folders_step():
    import library

    vdir, mdir = library.video_dir(create=False), library.music_dir(create=False)
    rows = [("🎬 Відео", vdir), ("🎵 Пісні", mdir)]
    st.markdown("**Крок 3. Папки.** Сюди кладеш файли, а програма складає з них пости (вкладка «Пакетно»).")
    for name, d in rows:
        ok = d.exists()
        st.markdown(f"{'✅' if ok else '⬜'} {name}: `{d}`" + ("" if ok else " — ще немає"))
    if st.button("Створити папки й далі", type="primary", key="wz_folders"):
        library.video_dir(create=True)
        library.music_dir(create=True)
        A.put_state(setup_stage="schedule")
        st.rerun()


def _schedule_step(settings):
    st.markdown("**Крок 4. Розклад.** О котрій виходять пости і який у них формат. Змінити можна будь-коли.")
    times = sorted(set(f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 30)) | set(settings["default_times"]))
    pick = st.multiselect("Час публікації щодня", times, default=settings["default_times"], key="wz_times", placeholder="Обери час…")
    fmt = st.radio("Формат поста", list(A.BATCH_PER), format_func=A.BATCH_PER.get, horizontal=True, key="wz_per",
                   index=list(A.BATCH_PER).index(str(settings.get("batch_per", "8d"))))
    if st.button("Готово — до панелі", type="primary", key="wz_done", disabled=not pick):
        A.put(default_times=sorted(pick), batch_per=fmt)
        A.put_state(setup_stage=None)
        st.session_state["settings_msg"] = ("ok", "Усе налаштовано!")
        st.rerun()


def render_wizard(settings):
    st.markdown(
        '<div class="ph"><div class="ph-title">Перше налаштування</div>'
        '<div class="ph-sub">Щоб бот міг публікувати, потрібні токен і канал. '
        "Це робиться один раз, далі панель про це не питатиме.</div></div>",
        unsafe_allow_html=True,
    )
    stage = A.load_state().get("setup_stage")
    _wizard_steps(stage)
    if stage in ("folders", "schedule") and botconfig.is_configured():
        flash()
        with st.container(border=True):
            (_folders_step if stage == "folders" else lambda: _schedule_step(settings))()
        return
    left, right = st.columns([3, 2])
    with left:
        flash()
        credentials_form("setup", wizard=True)
        if st.button("Пропустити, налаштую пізніше"):
            st.session_state["setup_skipped"] = True
            st.rerun()
        st.caption(
            "Якщо пропустити, панель відкриється, але нічого публікувати не буде, "
            "а при наступному запуску запитає знову. Змінити все можна в Налаштування → Бот і канал."
        )
    with right:
        with st.container(border=True):
            st.markdown(
                "**Де це взяти**\n\n"
                "1. У Telegram відкрий **@BotFather**, надішли `/newbot` і скопіюй токен.\n"
                "2. Створи канал (або візьми свій) і додай бота в **адміністратори** "
                "з правом «Публікація повідомлень».\n"
                "3. У полі «Канал» впиши `@імя_каналу`. Для приватного каналу потрібен числовий ID."
            )
            st.caption(
                "Відкладені пости (вони виходять, навіть коли комп'ютер вимкнений) і файли понад "
                "50 МБ потребують окремого входу через my.telegram.org. Це необов'язково, "
                "інструкція є у вкладці «Telegram» (меню зверху)."
            )
