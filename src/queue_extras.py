"""Допоміжне для сторінки «Черга»: «що варто зробити», обкладинки в картках,
прев'ю поста «як у Telegram», пошук і фільтри."""
import base64
import functools
import html
import io
import re
from datetime import datetime, timedelta
from pathlib import Path
import frame

FILTERS = {
    "all": "Усі пости",
    "today": "Сьогодні",
    "notime": "Без часу",
    "errors": "З помилкою",
    "test": "У тестовий канал",
    "8d": "З 8D",
}


# =====================================================================
#  Пошук і фільтри
# =====================================================================
def song_names(folder):
    import spotify

    return [spotify.nice_name(p) for p in frame.glob(folder, "*.mp3")]


def has_8d(folder):
    import spotify

    return any(spotify._is_8d(p) for p in frame.glob(folder, "*.mp3"))


def can_add_8d(folder):
    """72. Пост з однією піснею без 8D — можна додати 8D-версію."""
    songs = list(folder.glob("*.mp3"))
    return len(songs) == 1 and not has_8d(folder)


def add_8d(folder, settings=None):
    """72. Робить 8D-версію єдиної пісні поста й кладе її в пост другою. -> текст для повідомлення."""
    import os
    import shutil
    import time

    import appsettings as A
    import media
    from poster import BASE

    songs = frame.glob(folder, "*.mp3")
    if len(songs) != 1 or has_8d(folder):
        raise ValueError("8D додається до поста з однією піснею")
    name = (song_names(folder) or [songs[0].stem])[0]
    tmp_dir = BASE / "temp_8d"
    tmp_dir.mkdir(exist_ok=True)
    tmp = tmp_dir / f"{os.getpid()}_{time.time_ns()}.mp3"
    media.make_8d(songs[0], tmp, media.opts_8d(settings or A.load()))
    if not folder.is_dir():  # пост за цей час вийшов або його прибрали
        tmp.unlink(missing_ok=True)
        raise ValueError("пост уже не в черзі")
    dest = folder / "song2.mp3"
    n = 2
    while dest.exists():
        n += 1
        dest = folder / f"song{n}.mp3"
    shutil.move(str(tmp), str(dest))
    import passport

    passport.add(folder, "додано 8D-версію")
    try:
        import tagger

        tagger.process(dest, f"{name} (8D).mp3")
    except Exception:
        pass
    return f"у пості {folder.name} тепер є 8D-версія «{name}»"


def matches(folder, query, flt, now=None):
    from queueutil import get_target
    from scheduler import get_error, get_schedule

    now = now or datetime.now()
    if flt == "today":
        dt = get_schedule(folder)
        if not dt or dt.date() != now.date():
            return False
    elif flt == "notime" and get_schedule(folder):
        return False
    elif flt == "errors" and not get_error(folder):
        return False
    elif flt == "test" and get_target(folder) != "test":
        return False
    elif flt == "8d" and not has_8d(folder):
        return False
    q = (query or "").strip().lower()
    if not q:
        return True
    hay = " ".join([folder.name, *song_names(folder)]).lower()
    try:
        hay += " " + (folder / "caption.txt").read_text(encoding="utf-8").lower()
    except OSError:
        pass
    return all(word in hay for word in q.split())


# =====================================================================
#  Обкладинки
# =====================================================================
@functools.lru_cache(maxsize=256)
def _small_uri(path, mtime, side):
    try:
        from PIL import Image

        img = Image.open(path)
        img.thumbnail((side, side))
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=80)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return ""


def cover_uri(folder, side=96):
    """Мініатюра обкладинки першої пісні поста (data URI) або ""."""
    try:
        import tagger

        songs = frame.glob(folder, "*.mp3")
        if not songs:
            return ""
        thumb = tagger.thumb_file(songs[0])
        if not thumb:
            return ""
        thumb = Path(thumb)
        return _small_uri(str(thumb), thumb.stat().st_mtime_ns, side)
    except Exception:
        return ""


def video_frame_uri(video):
    """Кадр із відео для прев'ю. Через ffmpeg у байтовому режимі; кешується."""
    try:
        import subprocess

        import media

        ff = media.ffmpeg_path()
        if not ff or not Path(video).exists():
            return ""
        st = Path(video).stat()
        key = (str(video), st.st_mtime_ns)
        if key in _FRAMES:
            return _FRAMES[key]
        with media._FF_SLOTS:
            r = subprocess.run([ff, "-v", "error", "-filter_threads", "1", "-threads", "1", "-ss", "1", "-i", str(video), "-frames:v", "1",
                                "-vf", "scale=480:-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-threads", "1", "pipe:1"],
                               capture_output=True, timeout=30, creationflags=media.FF_FLAGS)
        uri = "data:image/jpeg;base64," + base64.b64encode(r.stdout).decode() if r.returncode == 0 and r.stdout else ""
        if len(_FRAMES) > 64:
            _FRAMES.clear()
        _FRAMES[key] = uri
        return uri
    except Exception:
        return ""


_FRAMES = {}


# =====================================================================
#  Прев'ю поста «як у Telegram»
# =====================================================================
def _sig_html(sig):
    return re.sub(r'<a href="([^"]*)">', r'<a href="\1" target="_blank" rel="noopener noreferrer">', sig or "")


def _dur(sec):
    return f"{sec // 60}:{sec % 60:02d}" if sec else "0:00"


def preview_html(folder):
    """Пост так, як його побачать у каналі: відео з підписом і пісні з обкладинками й підписом.
    Один рядок HTML (без переносів) — безпечно для st.markdown."""
    import audiofix
    import botconfig
    import sender
    from queueutil import get_target
    from scheduler import get_schedule

    folder = Path(folder)
    target = get_target(folder)
    try:
        name = str(botconfig.target_channel(target))
    except ValueError:
        name = "тестовий канал (не вказано)"
    when = get_schedule(folder) or datetime.now()
    t = when.strftime("%H:%M")
    parts = []
    video = folder / "video.mp4"
    if video.exists():
        shot = video_frame_uri(video)
        media_html = (f'<img class="adp-img" src="{shot}" alt="">' if shot
                      else '<div class="tgq-vid">▶</div>')
        cap = html.escape(sender.extra_caption(folder)).replace("\n", "<br>")
        text = f'<div class="adp-text">{cap}</div>' if cap else ""
        parts.append(f'<div class="adp-msg has-img">{media_html}{text}<div class="adp-meta">👁 1,2K · {t}</div></div>')
    import appsettings as A

    _s = A.load()
    btn_list = botconfig.link_buttons(_s, folder)
    sig = _sig_html(botconfig.build_signature(_s, folder, for_buttons=True) if btn_list else botconfig.signature(folder))
    btns = ('<div class="adp-btns tgq-btns">' + "".join(
        f'<a class="adp-btn" href="{html.escape(u, quote=True)}" target="_blank" rel="noopener noreferrer">'
        f'{html.escape(t)}<i>↗</i></a>' for t, u in btn_list) + "</div>") if btn_list else ""
    for song in frame.glob(folder, "*.mp3"):
        title, artist = sender._audio_meta(song)
        cover = ""
        try:
            import tagger

            th = tagger.thumb_file(song)
            if th:
                cover = _small_uri(str(th), Path(th).stat().st_mtime_ns, 96)
        except Exception:
            pass
        art = f'<img src="{cover}" alt="">' if cover else "<span>♪</span>"
        dur = _dur(audiofix.duration(song))
        sig_div = f'<div class="adp-text tgq-sig">{sig}</div>' if sig else ""
        parts.append(
            f'<div class="adp-msg"><div class="tgq-song"><div class="tgq-art">{art}</div><div class="tgq-info">'
            f'<b>{html.escape(title)}</b><span>{html.escape(artist)}</span><i>{dur}</i></div></div>'
            f'{sig_div}<div class="adp-meta">{t}</div></div>{btns}'
        )
    if not parts:
        parts.append('<div class="adp-msg"><div class="adp-text adp-empty">У пості немає файлів</div></div>')
    letter = html.escape(name.lstrip("@")[:1].upper() or "M")
    return (
        f'<div class="adp"><div class="adp-top"><b class="adp-av">{letter}</b><div><div class="adp-name">'
        f'{html.escape(name)}</div><div class="adp-sub">канал · {when:%d.%m %H:%M}</div></div></div>'
        f'<div class="adp-chat tgq-chat">{"".join(parts)}</div></div>'
    )


# =====================================================================
#  «Що варто зробити»
# =====================================================================
FIXES = [  # (шаблон у тексті помилки, дія, напис кнопки)
    (r"too large|too big|entity too large|завелик|50 ?мб|більше ліміту", "compress", "🗜 Стиснути відео й повторити"),
    (r"chat not found|not enough rights|not a member|administrator|write_forbidden|forbidden|unauthorized|"
     r"token|тестовий канал не вказано|канал не вказано", "settings_bot", "⚙ Перевірити бота й канал"),
    (r"audio|mp3|аудіо|пісн|duration|wrong file|document|mpeg", "fix_songs", "🩺 Виправити пісні й повторити"),
]


def fix_actions(err):
    """Що запропонувати кнопкою «Виправити» для цієї помилки: [(дія, напис)]. «Повторити зараз» — завжди."""
    import re

    text = (err or "").lower()
    out = []
    for pattern, action, label in FIXES:
        if re.search(pattern, text) and action not in [a for a, _ in out]:
            out.append((action, label))
    out.append(("retry", "🔁 Спробувати зараз"))
    return out


CAPTION_LIMIT = 1024  # Telegram: підпис до відео/аудіо — не довше


def preflight(folder, settings=None):
    """Перевірка поста перед публікацією: [(рівень "bad"/"warn", текст)]. Порожньо — усе гаразд."""
    import audiofix
    import botconfig

    folder = Path(folder)
    settings = settings or {}
    out = []
    video = folder / "video.mp4"
    songs = frame.glob(folder, "*.mp3")
    if not video.exists() and not songs:
        return [("bad", "у пості немає ні відео, ні пісень")]
    if video.exists():
        size = video.stat().st_size
        if size > 49 * 1024 ** 2:
            tg_ok = False
            try:
                import tg_schedule

                tg_ok = bool(tg_schedule.status()[0])
            except Exception:
                pass
            if not tg_ok and not settings.get("auto_compress"):
                out.append(("bad", f"відео {size / 1024 ** 2:.0f} МБ — бот не надішле більше 50 МБ "
                                   "(стисни відео або налаштуй Telegram-акаунт)"))
        if size < 10 * 1024:
            out.append(("warn", "відео підозріло маленьке — можливо, файл пошкоджений"))
        try:
            import sender

            cap = sender.extra_caption(folder)
            if len(cap) > CAPTION_LIMIT:
                out.append(("bad", f"підпис до відео {len(cap)} символів — Telegram приймає до {CAPTION_LIMIT}"))
            if "{" in cap and "}" in cap:
                out.append(("warn", "у підписі лишилась незнайома змінна в {дужках} — перевір написання"))
        except Exception:
            pass
    for song in songs:
        if frame.active() and frame.LAZY["covers"] and not audiofix.known(song):
            audiofix.check_later(song)  # список уперше: покажемо одразу, а перевірка дійде за мить
            frame.mark("cw")
            why = None
        else:
            why = audiofix.problem(song)
        if why:
            out.append(("warn", f"{song.name}: {why} — програма спробує виправити перед відправкою"))
        try:  # 28: низька якість звуку
            import audiopolish

            kbps = audiopolish.bitrate(song)
            if 0 < kbps < 192:
                out.append(("warn", f"{song.name}: якість {kbps} кбіт/с — звучатиме гірше, краще знайти 320"))
        except Exception:
            pass
        try:
            import stats

            title = stats.song_tags(str(song))[0]
        except Exception:
            title = "x"
        if not title:
            out.append(("warn", f"{song.name}: немає назви в тегах — у Telegram буде назва файлу"))
    out += repeat_warnings(folder, settings)
    try:
        sig = botconfig.signature(folder)
        if len(sig) > CAPTION_LIMIT:
            out.append(("bad", "підпис під піснею задовгий для Telegram"))
    except Exception:
        pass
    return out


def repeat_warnings(folder, settings, now=None):
    """38–39: пісня вже була в каналі нещодавно; той самий виконавець надто часто. -> [("warn", текст)]."""
    import stats

    now = now or datetime.now()
    out = []
    rep = int(settings.get("repeat_days", 0) or 0)
    gap = int(settings.get("artist_gap_days", 0) or 0)
    if not (rep or gap):
        return out
    chan = settings.get("tag_artist", "") if settings.get("tag_artist_on") else ""
    try:
        songs_idx, artists_idx = stats.published_index(chan)
    except Exception:
        return out
    for song in frame.glob(folder, "*.mp3"):
        title, artist = stats.song_tags(str(song))
        if rep:
            dt = songs_idx.get(stats.loose_key(artist, title or song.stem, chan))
            if dt and now - dt < timedelta(days=rep):
                out.append(("warn", f"«{title or song.stem}» уже була в каналі {dt:%d.%m} ({(now - dt).days} дн. тому)"))
                continue
        if gap:
            a = stats.real_artist(song, chan)
            dt = artists_idx.get(a.lower()) if a else None
            if dt and now - dt < timedelta(days=gap):
                out.append(("warn", f"{a} був(ла) в каналі {dt:%d.%m} — частіше, ніж раз на {gap} дн."))
    return out


def artist_close(folders, sched, settings):
    """39: у черзі той самий виконавець ближче, ніж artist_gap_days. -> [(виконавець, пост, пост)]."""
    import stats

    gap = int(settings.get("artist_gap_days", 0) or 0)
    if not gap:
        return []
    chan = settings.get("tag_artist", "") if settings.get("tag_artist_on") else ""
    timed = sorted((sched[f], f) for f in folders if sched.get(f))
    last, out = {}, []
    for dt, f in timed:
        songs = frame.glob(f, "*.mp3")
        a = stats.real_artist(songs[0], chan).lower() if songs else ""
        if not a:
            continue
        if a in last and dt - last[a][0] < timedelta(days=gap):
            out.append((stats.real_artist(songs[0], chan), last[a][1], f))
        last[a] = (dt, f)
    return out


def close_pairs(folders, sched, gap_min, now):
    """Сусідні за часом пости (в один канал), між якими менше gap_min хвилин: [(пост, пост, хв)]."""
    from queueutil import get_target

    items = sorted((sched[f], get_target(f), f) for f in folders if sched.get(f) and sched[f] >= now)
    out = []
    last = {}
    for dt, tgt, f in items:
        prev = last.get(tgt)
        if prev is not None and dt - prev[0] < timedelta(minutes=gap_min):
            out.append((prev[1], f, int((dt - prev[0]).total_seconds() // 60)))
        last[tgt] = (dt, f)
    return out


def over_limit(folders, sched, limit, now):
    """Дні, де постів в основний канал більше за денний ліміт: [(дата, скільки)]."""
    from queueutil import get_target

    per = {}
    for f in folders:
        dt = sched.get(f)
        if dt and dt >= now and get_target(f) != "test":
            per[dt.date()] = per.get(dt.date(), 0) + 1
    return sorted((d, n) for d, n in per.items() if n > limit)


def fill_plan(folders, sched, settings, now=None, days=14, taken=()):
    """«Заповнити порожні дні»: пости без часу (по черзі) стають у дні наступних `days`,
    де ще немає жодного поста — у звичні години (у вихідні — свої). [(пост, час)]."""
    from datetime import time as dtime

    now = now or datetime.now()
    free = [f for f in folders if not sched.get(f)]
    busy = {d.date() for d in list(sched.values()) + list(taken) if d}
    std = settings.get("default_times") or ["09:00", "18:00"]
    weekend = settings.get("weekend_times") or std
    plan = []
    for k in range(days):
        if not free:
            break
        day = now.date() + timedelta(days=k)
        if day in busy:
            continue
        for t in sorted(weekend if day.weekday() >= 5 else std):
            hh, mm = map(int, t.split(":"))
            dt = datetime.combine(day, dtime(hh, mm))
            if dt > now and free:
                plan.append((free.pop(0), dt))
    return plan


def timeline_html(folders, sched, day, now=None, extra=()):
    """Смужка доби 00–24 з позначками постів (і відкладених у Telegram — extra: [(час, підпис)]).
    Один рядок HTML."""
    from queueutil import get_target

    now = now or datetime.now()
    marks = [(sched[f], f"№{f.name}", "test" if get_target(f) == "test" else "") for f in folders
             if sched.get(f) and sched[f].date() == day]
    for item in extra:  # (час, підпис) або (час, підпис, клас): tg / ad (реклама) / q (питання дня)
        dt, label, cls = (tuple(item) + ("tg",))[:3]
        if dt and dt.date() == day:
            marks.append((dt, label, cls))
    marks.sort(key=lambda m: m[0])
    pos = lambda dt: (dt.hour * 60 + dt.minute) / 1440 * 100
    ticks = "".join(f'<i class="tl-tick" style="left:{h / 24 * 100:.2f}%"><em>{h:02d}</em></i>' for h in range(0, 25, 3))
    dots = []
    for k, (dt, label, cls) in enumerate(marks):
        up = " up" if k % 2 else ""  # сусідні підписи — по різні боки смужки, щоб не налазили
        dots.append(f'<span class="tl-dot {cls}{up}" style="left:{pos(dt):.2f}%" title="{html.escape(label)} · {dt:%H:%M}">'
                    f'<b>{dt:%H:%M}<small>{html.escape(label)}</small></b></span>')
    now_mark = (f'<i class="tl-now" style="left:{pos(now):.2f}%"></i>' if day == now.date() else "")
    head = "Сьогодні" if day == now.date() else ("Завтра" if day == now.date() + timedelta(days=1) else f"{day:%d.%m}")
    empty = '<span class="tl-empty">постів немає</span>' if not marks else ""
    return (f'<div class="tl"><div class="tl-h">{head} · {len(marks)}</div><div class="tl-bar">{ticks}{now_mark}'
            f'{"".join(dots)}{empty}</div></div>')


WEEK_DAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"]


def week_tg():
    """Пости, вже відкладені в Telegram: [(папка, час)]. Без акаунта — порожньо."""
    try:
        import tg_schedule

        return [(f, dt) for f, dt, _ in tg_schedule.list_scheduled()]
    except Exception:
        return []


def week_html(folders, sched, now=None, days=7, tg=None):
    """Календар на тиждень: колонка на день, у ній час і номер кожного поста
    (і з черги програми, і вже відкладених у Telegram — ☁). Один рядок HTML."""
    from queueutil import get_target
    from scheduler import get_error

    now = now or datetime.now()
    tg = week_tg() if tg is None else tg
    start = now.date()
    cols = []
    for k in range(days):
        d = start + timedelta(days=k)
        posts = [(sched[f], 0, f) for f in folders if sched.get(f) and sched[f].date() == d]
        posts += [(dt, 1, f) for f, dt in tg if dt and dt.date() == d]
        posts.sort(key=lambda x: (x[0], x[1]))
        chips = []
        for dt, is_tg, f in posts:
            cls = "wk-c"
            if is_tg:
                cls += " tg"
                tip = f"Пост {html.escape(f.name)} — уже відкладений у Telegram"
            else:
                tip = f"Пост {html.escape(f.name)} — у черзі програми"
                if get_error(f):
                    cls += " bad"
                elif dt < now:
                    cls += " late"
                if get_target(f) == "test":
                    cls += " test"
            try:
                if has_8d(f):
                    cls += " d8"
            except Exception:
                pass
            chips.append(f'<div class="{cls}" title="{tip}"><b>{dt:%H:%M}</b><span>{html.escape(f.name)}</span></div>')
        if not chips:
            chips.append('<div class="wk-empty">—</div>')
        head = "Сьогодні" if k == 0 else ("Завтра" if k == 1 else WEEK_DAYS[d.weekday()])
        cls = "wk-d" + (" today" if k == 0 else "") + (" off" if not posts else "")
        cols.append(f'<div class="{cls}"><div class="wk-h"><b>{head}</b><span>{d:%d.%m} · {len(posts)}</span></div>'
                    + "".join(chips) + "</div>")
    return '<div class="wk">' + "".join(cols) + "</div>"


def todo(settings, now=None, with_holidays=True):
    """Короткий список того, що потребує уваги: [(іконка, текст, тон)]."""
    import botconfig
    import library
    import media
    from poster import list_queue
    from queueutil import get_target
    from scheduler import get_error, get_schedule

    now = now or datetime.now()
    out = []
    folders = list_queue()
    sched = {f: get_schedule(f) for f in folders}
    no_time = [f for f in folders if not sched[f]]
    errors = [f for f in folders if get_error(f)]
    late = [f for f in folders if sched[f] and sched[f] < now - timedelta(minutes=5)]
    empty = [f for f in folders if not (frame.glob(f, "video.mp4") or frame.glob(f, "*.mp3"))]
    if errors:
        out.append(("⚠", f"Не вийшли через помилку: {len(errors)} (пости {', '.join(f.name for f in errors[:4])}). "
                    "Відкрий картку — там видно причину.", "bad"))
    if late:
        out.append(("⏰", f"Прострочені: {len(late)}. Вони вийдуть найближчим часом, якщо програма запущена "
                    "й пауза вимкнена.", "warn"))
    if empty:
        out.append(("◌", f"Порожні пости без файлів: {', '.join(f.name for f in empty[:4])}.", "warn"))
    if no_time:
        out.append(("🗓", f"Без часу: {len(no_time)}. «🗓 Інструменти черги» розставлять час одним кліком.", ""))
    if any(get_target(f) == "test" for f in folders) and botconfig.test_channel() is None:
        out.append(("🧪", "Є пости в тестовий канал, але сам тестовий канал не вказано (Налаштування → Бот і канал).",
                    "bad"))
    if with_holidays and settings.get("holidays_on", True):  # 50/93: свята — заздалегідь
        try:
            import appsettings as A
            import holidays

            skip = set(A.load_state().get("holiday_skip") or [])
            for h in holidays.upcoming(now.date(), settings.get("holiday_days", 10), skip):
                if not holidays.covered(h, folders, lambda f: sched.get(f)):
                    left = (h[0] - now.date()).days
                    when = "сьогодні" if left == 0 else ("завтра" if left == 1 else f"через {left} дн.")
                    out.append((h[3], f"{when} — {h[2]} ({h[0]:%d.%m}): посту на свято ще немає. "
                                "«Сьогодні» → «Скоро свято» зробить його одним кліком.", "warn" if left <= 5 else ""))
        except Exception:
            pass
    try:  # 19: пост вийшов через акаунт — бот зламаний, треба глянути
        import appsettings as A

        stt = A.load_state()
        at = stt.get("fallback_at")
        if at and (now - datetime.fromisoformat(at)) < timedelta(hours=72):
            out.append(("🛟", f"{stt['fallback_used']} пост вийшов через Telegram-акаунт, бо бот не зміг: "
                        f"{stt.get('fallback_why', '')[:120]}. Перевір бота: Налаштування → Канал і бот.", "warn"))
    except Exception:
        pass
    soon_bad = []
    for f in folders:
        dt = sched.get(f)
        if dt and now <= dt <= now + timedelta(days=2):
            issues = [t for lvl, t in preflight(f, settings) if lvl == "bad"]
            if issues:
                soon_bad.append(f"№{f.name}: {issues[0]}")
    if soon_bad:
        out.append(("🧪", "Перевірка постів, що вийдуть за 2 дні: " + "; ".join(soon_bad[:3])
                    + (f" і ще {len(soon_bad) - 3}" if len(soon_bad) > 3 else ""), "bad"))
    gap = int(settings.get("min_gap", 0) or 0)
    close = close_pairs(folders, sched, gap, now) if gap else []
    if close:
        pairs = ", ".join(f"{a.name} і {b.name}" for a, b, _ in close[:3])
        out.append(("⇄", f"Пости надто близько (менше {gap} хв): {pairs}"
                    + (f" і ще {len(close) - 3}" if len(close) > 3 else "")
                    + ". Підписники бачать два пости поспіль — краще рознести.", "warn"))
    try:
        same = artist_close(folders, sched, settings)
    except Exception:
        same = []
    if same:
        out.append(("♫", "Той самий виконавець надто часто: " + ", ".join(f"{a} (№{x.name} і №{y.name})" for a, x, y in same[:3])
                    + (f" і ще {len(same) - 3}" if len(same) > 3 else "") + ". Поміняй пости місцями або перенеси.", "warn"))
    limit = int(settings.get("daily_limit", 0) or 0)
    over = over_limit(folders, sched, limit, now) if limit else []
    if over:
        days = ", ".join(f"{d:%d.%m} ({n})" for d, n in over[:4])
        out.append(("🚦", f"Денний ліміт {limit}: у ці дні постів більше — {days}. Зайві не вийдуть того ж дня, "
                    "а чекатимуть наступного.", "warn"))
    timed = sorted(d for d in sched.values() if d and d >= now)
    try:
        lib = library.scan()
        n_v, n_s = len(lib["videos"]), len(lib["songs"])
    except Exception:
        n_v = n_s = 0
    horizon = timed[-1] if timed else None
    if horizon is None or horizon < now + timedelta(days=3):
        when = f"після {horizon:%d.%m %H:%M}" if horizon else "уже зараз"
        tail = (f" У папках є відео: {n_v}, пісень: {n_s} — «Пакетно → Пропозиції з папок» складе пости."
                if n_v or n_s else " Закинь файли в папки video і music або надішли їх боту.")
        out.append(("📭", f"Запланованих постів не лишиться {when}.{tail}", "warn"))
    elif n_v or n_s:
        out.append(("📁", f"У папках чекають: відео {n_v}, пісень {n_s}.", ""))
    try:  # 22. годинник ПК збився — пости виходять не вчасно
        import appsettings as _A

        drift = _A.load_state().get("clock_drift")
        if drift is not None and abs(int(drift)) > 120:
            mins = round(abs(int(drift)) / 60)
            out.append(("⏱", f"Годинник комп'ютера {'поспішає' if drift > 0 else 'відстає'} на {mins} хв — пости "
                        "виходитимуть не вчасно. Windows: Параметри → Час і мова → «Синхронізувати зараз».", "bad"))
    except Exception:
        pass
    if not media.ffmpeg_path():
        out.append(("🛠", "ffmpeg не встановлено: не працюватимуть 8D, стиснення відео й виправлення пісень, "
                    "які Telegram показує як файл. Встанови: winget install ffmpeg", "warn"))
    try:
        import ads

        bad_ads = ads.attention()
        if bad_ads:
            out.append(("📣", f"Реклама, що не вийшла: {len(bad_ads)} (сторінка «Реклама»).", "bad"))
    except Exception:
        pass
    return out
