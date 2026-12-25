"""Сторінка «Новий пост»: три кроки (Файли → Підпис → Коли), одна зона для всіх файлів, 8D сама,
живий перегляд «як у Telegram», перевірка одним рядком і чернетка, яка не губиться."""
import shutil
from contextlib import nullcontext
from datetime import date, datetime
from datetime import time as dtime

import streamlit as st

import appsettings as A
import library
import newstudio
import queue_extras
import target_ui
import ui
from newstudio import DRAFT, FORMATS, VARS, draft_files
from poster import BASE
from scheduler import scheduled_times

SS = st.session_state
_info, _save_info, _return_video, _short = newstudio.read_info, newstudio.save_info, newstudio.return_video, newstudio.short_when


# ---------------------------------------------------------------------
#  Чернетка (на диску — див. newstudio.py; спільна з новою програмою)
# ---------------------------------------------------------------------
def _take(uploads):
    """Нові файли з поля завантаження — у чернетку: mp4 стає відео, mp3 — піснями (до двох)."""
    info = _info()
    msgs = []
    for f in uploads or []:
        try:
            size = getattr(f, "size", None) or len(f.getbuffer())
        except Exception:
            size = 0
        sig = f"{f.name}:{size}"
        if sig in info["seen"]:
            continue
        info["seen"].append(sig)
        DRAFT.mkdir(exist_ok=True)
        low = f.name.lower()
        if low.endswith(".mp4"):
            _return_video(info)
            (DRAFT / "video.mp4").write_bytes(f.getbuffer())
            info["names"]["video.mp4"] = f.name
        elif low.endswith(".mp3"):
            _, songs = draft_files()
            if len(songs) >= 2:
                msgs.append(f"«{f.name}» не додано: у пості вже 2 пісні.")
                continue
            dest = DRAFT / f"song{len(songs) + 1}.mp3"
            dest.write_bytes(f.getbuffer())
            info["names"][dest.name] = f.name
        else:
            msgs.append(f"«{f.name}»: потрібні mp4 (відео) або mp3 (пісні).")
    _save_info(info)
    return msgs


def _take_library_video(rel):
    """Відео з папки video (кнопка «Пост з цим відео» в «Доборі відео»)."""
    src = BASE / rel
    if not src.exists():
        return
    info = _info()
    _return_video(info)
    DRAFT.mkdir(exist_ok=True)
    shutil.move(str(src), str(DRAFT / "video.mp4"))
    info["names"]["video.mp4"] = src.name
    info["video_from"] = rel
    _save_info(info)
    library.invalidate()


def _remove(name):
    newstudio.remove_file(name)
    SS["np_n"] = SS.get("np_n", 0) + 1


def clear_draft():
    newstudio.clear()
    for k in ("np_caption", "np_when", "np_date", "np_time"):
        SS.pop(k, None)
    SS["np_n"] = SS.get("np_n", 0) + 1


def _save_caption():
    newstudio.save_caption(SS.get("np_caption"))


def _insert_var(var):
    cur = SS.get("np_caption") or ""
    SS["np_caption"] = (cur + (" " if cur and not cur.endswith((" ", "\n")) else "") + var)
    _save_caption()


def _set_when(value):
    SS["np_when"] = value


def _when_value():
    """Обраний час: datetime, None (без часу) або None, поки не обрано власний."""
    w = SS.get("np_when")
    if w == "custom":
        try:
            return datetime.combine(SS["np_date"], SS["np_time"])
        except (KeyError, TypeError):
            return None
    if isinstance(w, str) and w:
        try:
            return datetime.fromisoformat(w)
        except ValueError:
            return None
    return None


# ---------------------------------------------------------------------
#  Створення
# ---------------------------------------------------------------------
def _create(S, now_publish, target, when, add_8d):
    import botconfig
    import progress

    title = f"Публікую в {botconfig.target_name(target)}" if now_publish else ("🌀 Роблю 8D-версію пісні" if add_8d else "")
    with progress.chain(title) if title else nullcontext() as step:
        done = newstudio.create(S, now_publish, target, when, add_8d, SS.get("np_8d_style"), step)
    for k in ("np_caption", "np_when", "np_date", "np_time", "new_now_ask"):
        SS.pop(k, None)
    SS["np_n"] = SS.get("np_n", 0) + 1
    SS["np_done"] = done


def _go_queue(name):
    SS.update(q_search=name, q_filter="all")
    SS["_page"] = SS["nav"] = "queue"


# ---------------------------------------------------------------------
#  Сторінка
# ---------------------------------------------------------------------
def _stepper(has_files, has_caption, when_set):
    steps = [("Файли", has_files, ""), ("Підпис", has_caption, "необов'язково"), ("Коли", when_set, "")]
    parts = []
    for n, (name, done, note) in enumerate(steps, 1):
        cls = "done" if done else ""
        sub = f"<small>{note}</small>" if note and not done else ""
        parts.append(f'<div class="np-st {cls}"><b>{"✓" if done else n}</b><span>{name}{sub}</span></div>')
    st.markdown('<div class="np-steps">' + '<i></i>'.join(parts) + "</div>", unsafe_allow_html=True)


def _done_card():
    d = SS.get("np_done")
    if not d:
        return
    with st.container(border=True):
        if d["kind"] == "ok":
            st.markdown(f'<div class="np-done">✓ {ui.esc(d["text"])}</div>', unsafe_allow_html=True)
        else:
            ui.notify(st, d["kind"], d["text"])
        a, b = st.columns(2)
        if d.get("queue"):
            a.button("Відкрити в черзі", key="np_open", on_click=_go_queue, args=(d["name"],), use_container_width=True)
        b.button("Ще один пост", key="np_again", on_click=lambda: SS.pop("np_done", None), use_container_width=True)


def render(S):
    import tagger

    if SS.get("np_video_from"):  # прийшли з «Добору відео»: «Пост з цим відео»
        _take_library_video(SS.pop("np_video_from"))
    _done_card()
    SS.setdefault("np_n", 0)
    if "np_fmt" not in SS:
        per = A.batch_per(S)
        SS["np_fmt"] = {"8d": "8d", 1: "one", 2: "two"}.get(per, "8d")
    if "np_caption" not in SS:
        try:
            SS["np_caption"] = (DRAFT / "caption.txt").read_text(encoding="utf-8")
        except OSError:
            SS["np_caption"] = ""

    uploads = None
    video, songs = draft_files()
    has_files = bool(video or songs)
    # спершу обрати час за замовчуванням: найближчий вільний (найчастіший вибір)
    slots = library.week_slots(S, 3, date.today(), scheduled_times())
    if "np_when" not in SS:
        SS["np_when"] = slots[0].isoformat() if slots else ""
    _stepper(has_files, bool((SS.get("np_caption") or "").strip()), SS.get("np_when") not in (None, "custom"))

    left, right = st.columns([1.25, 1], gap="large")
    with left:
        # ---- 1. Файли ----
        st.markdown(ui.step(1, "Файли", "Кинь усе разом: відео (mp4) і пісні (mp3) — програма сама розкладе."),
                    unsafe_allow_html=True)
        st.radio("Формат поста", list(FORMATS), format_func=FORMATS.get, key="np_fmt", horizontal=True,
                 label_visibility="collapsed", help="«1 пісня + 8D» — головний формат каналу: 8D-версію зробить програма.")
        uploads = st.file_uploader("Файли поста", type=["mp4", "mp3"], accept_multiple_files=True,
                                   key=f"np_files_{SS['np_n']}", label_visibility="collapsed")
        for m in _take(uploads):
            st.warning(m)
        video, songs = draft_files()
        info = _info()
        if video or songs:
            rows = ([("video.mp4", "🎬", info["names"].get("video.mp4", "відео"))] if video else []) + [
                (s.name, "🌀" if library.is_8d(info["names"].get(s.name, "")) else "🎵", info["names"].get(s.name, s.name))
                for s in songs]
            for fname, icon, orig in rows:
                try:
                    size = (DRAFT / fname).stat().st_size / 1024 ** 2
                except OSError:  # файл щойно прибрали
                    continue
                a, b = st.columns([6, 1])
                a.markdown(f'<div class="np-file">{icon} {ui.esc(orig)} <small>{size:.1f} МБ</small></div>',
                           unsafe_allow_html=True)
                b.button("✕", key=f"np_rm_{fname}", on_click=_remove, args=(fname,), help="Прибрати з поста")
            if not uploads:
                st.caption("Чернетка зберігається, навіть якщо піти зі сторінки чи закрити програму.")
            st.button("Очистити чернетку", key="np_clear", on_click=clear_draft)
        fmt = SS["np_fmt"]
        add_8d = False
        if fmt == "8d":
            if len(songs) == 1:
                import media

                if media.ffmpeg_path():
                    add_8d = getattr(st, "toggle", st.checkbox)("🌀 Додати 8D-версію цієї пісні другою", value=True,
                                                                  key="np_8d")
                    if add_8d:  # 27: стиль 8D саме для цього поста
                        names8 = {k: v[0] for k, v in media.PRESETS_8D.items()}
                        cur = S.get("d8_preset") if S.get("d8_preset") in names8 else next(iter(names8))
                        SS.setdefault("np_8d_style", cur)
                        st.radio("Стиль 8D", list(names8), format_func=names8.get, key="np_8d_style", horizontal=True)
                else:
                    st.caption("⚠ Щоб програма зробила 8D, потрібен ffmpeg (winget install ffmpeg) — або додай 8D-файл сам.")
            elif len(songs) == 2 and not library.is_8d(info["names"].get("song2.mp3", "")):
                st.caption("Друга пісня не схожа на 8D (у назві немає «8D») — пост піде з двома різними піснями.")
        elif fmt == "two" and len(songs) == 1:
            st.caption("Формат «2 пісні»: додай ще одну пісню.")
        elif fmt == "video" and songs:
            st.caption("Формат «Лише відео»: пісні можна прибрати хрестиком.")
        if songs:
            text = tagger.describe(S)
            if text:
                st.caption("🎵 " + text)

        # ---- 2. Підпис ----
        st.markdown(ui.step(2, "Підпис", "Необов'язково. Змінні підставляться самі в момент публікації."),
                    unsafe_allow_html=True)
        st.text_area("Підпис до відео", key="np_caption", height=90, on_change=_save_caption,
                     label_visibility="collapsed", placeholder="напр. {привітання} Сьогодні — {пісні} 🎧 {хештеги}")
        vc = st.columns(4)
        for n, var in enumerate(VARS):
            vc[n % 4].button(var, key=f"np_var_{n}", on_click=_insert_var, args=(var,), use_container_width=True)

    with right:
        # ---- 3. Коли ----
        st.markdown(ui.step(3, "Коли", "Найближчий вільний час уже обрано."), unsafe_allow_html=True)
        target = target_ui.picker("new_target")
        chips = [(s.isoformat(), f"{_short(s)}") for s in slots] + [("", "Без часу"), ("custom", "Свій час")]
        cc = st.columns(len(chips))
        for n, (val, label) in enumerate(chips):
            cc[n].button(label, key=f"np_w_{n}", on_click=_set_when, args=(val,), use_container_width=True)
        sel = [n for n, (val, _) in enumerate(chips) if val == SS.get("np_when")]
        if sel:  # обраний варіант — підсвічений
            k = f".st-key-np_w_{sel[0]} button"
            st.markdown(f"<style>{k} {{ background: var(--accent-soft) !important; border-color: var(--accent) !important; }} "
                        f"{k} p {{ color: var(--accent-ink) !important; font-weight: 600 !important; }}</style>"
                        '<div class="css-only"></div>', unsafe_allow_html=True)
        if SS.get("np_when") == "custom":
            d1, d2 = st.columns(2)
            d1.date_input("Дата", value=date.today(), min_value=date.today(), key="np_date")
            d2.time_input("Час", value=dtime(9, 0), key="np_time", step=300)
        when = _when_value()
        if when and when <= datetime.now():
            st.warning("Цей час уже минув: пост вийде одразу.")

        # ---- перегляд і перевірка ----
        if video or songs:
            st.markdown('<div class="sec-label">Як виглядатиме в каналі</div>', unsafe_allow_html=True)
            try:
                import tgview

                with tgview.feed("draft"):
                    tgview.date_sep(tgview.day_label(when.date()) if when else "Чернетка")
                    tgview.post(DRAFT, key="draft", note="чернетка" + (" · 8D додасться" if add_8d else ""),
                                when=when or "зараз", status="ok" if when else "")
            except Exception:
                st.markdown(queue_extras.preview_html(DRAFT), unsafe_allow_html=True)
            checks = queue_extras.preflight(DRAFT, S)
            if S.get("tag_auto"):  # назву в тегах програма запише сама під час створення — не лякаємо зайвим
                checks = [c for c in checks if "немає назви в тегах" not in c[1]]
            line = []
            if video and video.exists():
                mb = video.stat().st_size / 1024 ** 2
                line.append((f"✓ відео {mb:.0f} МБ", "good") if mb <= 49 else (f"відео {mb:.0f} МБ", "warn"))
            if songs:
                line.append((f"✓ пісень: {len(songs) + (1 if add_8d else 0)}", "good"))
            line += [(("✕ " if lvl == "bad" else "⚠ ") + text, lvl) for lvl, text in checks]
            if not checks:
                line.append(("✓ перевірку пройдено", "good"))
            st.markdown(ui.chips(line), unsafe_allow_html=True)

        # ---- дії ----
        blocked = not (video or songs)
        add = st.button("Додати в чергу", type="primary", use_container_width=True, disabled=blocked)
        now_btn = False
        if SS.get("new_now_ask"):
            import botconfig

            st.warning(f"Опублікувати цей пост просто зараз у {botconfig.target_name(target)}?")
            y1, y2 = st.columns(2)
            now_btn = y1.button("✓ Так, опублікувати", key="new_now_yes", type="primary", use_container_width=True)
            if y2.button("Скасувати", key="new_now_no", use_container_width=True):
                SS.pop("new_now_ask", None)
                st.rerun()
        elif st.button("🧪 Опублікувати зараз у тестовий канал" if target == "test" else "🚀 Опублікувати зараз",
                       key="new_now", use_container_width=True, disabled=blocked,
                       help="Пост одразу піде в обраний канал, без черги й розкладу."):
            if target == "test":
                now_btn = True  # тестовий канал — без зайвого питання
            else:
                SS["new_now_ask"] = True
                st.rerun()
        if add or now_btn:
            SS.pop("new_now_ask", None)
            _create(S, now_btn, target, when, add_8d)
            st.rerun()
