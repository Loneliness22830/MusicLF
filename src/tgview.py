"""Пости у вигляді Telegram: стрічка каналу з датами, бульбашки повідомлень, відео й пісні, які можна
переглянути й послухати просто тут (плеєр вантажиться лише для того, що ввімкнули, — сторінка не важчає).

Використовують: Черга (вигляд «💬 Як у Telegram»), Telegram (відкладені), Новий пост (перегляд), Пакетно.
"""
import html
from datetime import date, datetime, timedelta
import threading
from pathlib import Path


class _LazySt:
    """streamlit вантажиться лише під час малювання (тема імпортує цей модуль і поза панеллю)."""

    def __getattr__(self, name):
        import streamlit

        return getattr(streamlit, name)


st = _LazySt()

WD = ["понеділок", "вівторок", "середа", "четвер", "п'ятниця", "субота", "неділя"]
MON = ["", "січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня",
       "листопада", "грудня"]
PLAY = "tg_play"  # session_state: що зараз грає — (ключ бульбашки, "v"/"a", номер)


def day_label(d, today=None):
    today = today or date.today()
    if d == today:
        return "Сьогодні"
    if d == today + timedelta(days=1):
        return "Завтра"
    if d == today - timedelta(days=1):
        return "Учора"
    return f"{d.day} {MON[d.month]}" + ("" if d.year == today.year else f" {d.year}") + f", {WD[d.weekday()]}"


def feed(key):
    """Контейнер-«чат» (фон як у Telegram). Використання: with tgview.feed("q"): ..."""
    return st.container(key=f"tgfeed_{key}")


def date_sep(text):
    st.markdown(f'<div class="tgx-date"><span>{html.escape(text)}</span></div>', unsafe_allow_html=True)


def _channel():
    try:
        import botconfig

        name = str(botconfig.target_channel("main"))
    except Exception:
        name = "Канал"
    return name


def _dur(sec):
    sec = int(sec or 0)
    return f"{sec // 60}:{sec % 60:02d}"


def _song_meta(song):
    """(назва, виконавець, тривалість, обкладинка data-uri або "")."""
    title, artist = song.stem, ""
    try:
        import sender

        title, artist = sender._audio_meta(song)
    except Exception:
        pass
    dur = 0
    try:
        import audiofix

        dur = audiofix.duration(song) or 0
    except Exception:
        pass
    cover = ""
    try:
        import queue_extras
        import tagger

        th = tagger.thumb_file(song)
        if th:
            cover = queue_extras._small_uri(str(th), Path(th).stat().st_mtime_ns, 96)
    except Exception:
        pass
    return title, artist, dur, cover


PLAYABLE = {"h264", "vp8", "vp9", "av1"}  # що вміє вбудований браузер панелі (HEVC з айфонів — ні)
PREVIEW_MAX = 120 * 1024 ** 2


def _preview_out(video):
    import hashlib

    from poster import BASE

    st_ = video.stat()
    tag = hashlib.md5(f"{video.resolve()}|{st_.st_size}|{st_.st_mtime_ns}".encode()).hexdigest()[:16]
    return BASE / ".thumbs" / f"preview_{tag}.mp4"


def _plan(video):
    """Що треба, щоб браузер показав відео: None — нічого (грає як є), "remux" — лише перепакувати
    (H.264 у mkv/avi тощо, секунди), "encode" — легка копія (HEVC з айфона, 10-біт тощо)."""
    import audiofix

    data = audiofix.probe(video) or {}
    vs = next((s for s in data.get("streams") or [] if s.get("codec_type") == "video"), {})
    codec = str(vs.get("codec_name") or "").lower()
    ok_pix = str(vs.get("pix_fmt", "yuv420p")).startswith("yuv420") and "10" not in str(vs.get("pix_fmt", ""))
    if codec in PLAYABLE and ok_pix:
        # розмір не важить: локальний сервер віддає файл шматками, браузер не качає його цілим
        return None if video.suffix.lower() in (".mp4", ".m4v", ".mov", ".webm") else "remux"
    return "encode"


_PREV_LOCK = threading.Lock()  # черга «наперед»
_OUT_LOCKS = {}  # окремий замок на кожну копію: поки у фоні робиться одна, інше відео відкривається одразу


def _out_lock(out):
    with _PREV_LOCK:
        return _OUT_LOCKS.setdefault(str(out), threading.Lock())


def playable(video):
    """Файл, який браузер панелі точно покаже: сам відеофайл (найчастіше — одразу), перепакована копія
    (секунди) або легка копія 480p H.264 (для HEVC) — з кешу, якщо вже робилась."""
    import media

    video = Path(video)
    try:
        plan = _plan(video)
    except Exception:
        return video
    if plan is None:
        return video
    ff = media.ffmpeg_path()
    if not ff:
        return video
    out = _preview_out(video)
    if out.exists():
        return out
    with _out_lock(out):  # та сама копія могла щойно зробитися у фоні
        if out.exists():
            return out
        out.parent.mkdir(exist_ok=True)
        tmp = out.with_suffix(".tmp.mp4")
        if plan == "remux":
            cmd = [ff, "-y", "-v", "error", "-i", str(video), "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "copy", "-c:a", "aac",
                   "-b:a", "160k", "-movflags", "+faststart", str(tmp)]
        else:
            cmd = [ff, "-y", "-v", "error", "-i", str(video), "-t", "120", "-vf", "scale=-2:'min(480,ih)'", "-c:v", "libx264",
                   "-preset", "ultrafast", "-tune", "fastdecode", "-crf", "28", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                   "-movflags", "+faststart", str(tmp)]
        r = media.run_ff(cmd, 600, heavy=False)
        if r.returncode != 0 or not tmp.exists():
            tmp.unlink(missing_ok=True)
            return video
        tmp.replace(out)
        for old in sorted(out.parent.glob("preview_*.mp4"), key=lambda p: p.stat().st_mtime)[:-40]:
            old.unlink(missing_ok=True)  # тримаємо лише останні 40 копій
    return out


_WARM = {"q": [], "t": None}


def warm(paths):
    """Наперед, у фоні й по одному, готує перегляд для відео, які браузер сам не покаже (HEVC тощо):
    коли їх відкриють, вони вже готові."""
    with _PREV_LOCK:
        for p in paths:
            if p not in _WARM["q"]:
                _WARM["q"].append(p)
        if _WARM["t"] is not None or not _WARM["q"]:
            return

        def run():
            while True:
                with _PREV_LOCK:
                    if not _WARM["q"]:
                        _WARM["t"] = None
                        return
                    p = _WARM["q"].pop(0)
                try:
                    if Path(p).is_file() and not _preview_out(Path(p)).exists():
                        playable(p)
                except Exception:
                    pass

        _WARM["t"] = threading.Thread(target=run, name="mlf-preview-warm", daemon=True)
        _WARM["t"].start()


def _open_external(path):
    """Відкрити у звичайному плеєрі Windows."""
    import os
    import subprocess
    import sys

    try:
        if sys.platform == "win32":
            os.startfile(str(path))  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


def _playing(key, kind, i=0):
    return st.session_state.get(PLAY) == (key, kind, i)


def _toggle(key, kind, i=0):
    st.session_state[PLAY] = None if _playing(key, kind, i) else (key, kind, i)


def _player(fn, path, **kw):
    try:
        fn(str(path), autoplay=True, **kw)
    except TypeError:  # старий Streamlit без autoplay
        fn(str(path), **kw)


def video_player(path, autoplay=True):
    """Переглянути відео в панелі (HEVC з айфона й завеликі — через легку копію)."""
    try:
        with st.spinner("Готую відео до перегляду…"):
            src = playable(path)
    except Exception:
        src = path
    _video_frame(src, autoplay)


def _video_frame(path, autoplay=True):
    """Відео через локальний сервер плеєра (з перемотуванням, будь-якого розміру) — st.video віддає файл
    цілком через Streamlit, і великі відео у вікні програми не грали."""
    import json

    import streamlit.components.v1 as components

    import audioserve

    try:
        import lan

        lan_on = lan.is_open(st.get_option("server.address")) and bool(__import__("appsettings").load().get("lan_access"))
    except Exception:
        lan_on = False
    port = audioserve.ensure(lan=lan_on)
    url = f"/f/{audioserve.register(path)}/v{Path(path).suffix.lower() or '.mp4'}"
    tall = True
    try:
        import audiofix

        vs = next((x for x in (audiofix.probe(path) or {}).get("streams") or [] if x.get("codec_type") == "video"), {})
        w, h = int(vs.get("width") or 0), int(vs.get("height") or 0)
        rot = abs(int(((vs.get("tags") or {}).get("rotate")) or 0))
        if rot in (90, 270):
            w, h = h, w
        tall = not (w and h and w > h)
    except Exception:
        pass
    height = 520 if tall else 300
    components.html(
        "<!doctype html><html><head><meta charset='utf-8'><style>html,body{margin:0;height:100%;background:#000;overflow:hidden}"
        "video{width:100%;height:100%;object-fit:contain;background:#000;display:block;border-radius:10px}"
        ".err{color:#ccc;font:13px 'Segoe UI',sans-serif;position:absolute;inset:0;display:none;align-items:center;"
        "justify-content:center;text-align:center;padding:20px}</style></head><body>"
        f"<video id='v' controls {'autoplay' if autoplay else ''} playsinline preload='metadata'></video><div class='err' id='e'>Це відео тут не відкривається — "
        "натисни «↗ У плеєрі Windows».</div><script>"
        f"const P={json.dumps(port)},U={json.dumps(url)};"
        "let h='127.0.0.1';try{h=window.parent.location.hostname||h}catch(e){}"
        "const v=document.getElementById('v');v.src='http://'+(h.includes(':')?'['+h+']':h)+':'+P+U;"
        "v.onerror=()=>{document.getElementById('e').style.display='flex'};"
        "v.onplay=()=>{try{const m=window.parent.__mlf;if(m&&m.au)m.au.pause()}catch(e){}};"
        + ("v.play().catch(()=>{});" if autoplay else "") + "</script></body></html>", height=height)


def bubble(key, video=None, songs=(), caption="", when=None, status="", note="", buttons=(), channel=None,
           extra_videos=()):
    """Один пост як у каналі Telegram. key — унікальний (для кнопок). when — datetime або текст.
    status: "" / "ok" (✓ заплановано) / "warn" / "bad"; note — маленький напис над бульбашкою (№ поста тощо)."""
    import queue_extras

    channel = channel or _channel()
    t = when.strftime("%H:%M") if isinstance(when, datetime) else (when or "")
    tick = {"ok": "✓✓", "warn": "⏳", "bad": "⚠", "sent": "👁"}.get(status, "")
    meta = (f'<span class="tgx-meta">{html.escape(t)}' + (f' <i class="tgx-tick {status}">{tick}</i>' if tick else "")
            + "</span>")
    letter = html.escape(channel.lstrip("@")[:1].upper() or "M")
    with st.container(key=f"tgb_{key}"):
        top = f'<b class="tgx-av">{letter}</b><span class="tgx-ch">{html.escape(channel)}</span>'
        if note:
            top += f'<span class="tgx-note">{html.escape(note)}</span>'
        st.markdown(f'<div class="tgx-top">{top}</div>', unsafe_allow_html=True)
        vids = [v for v in [video, *extra_videos] if v is not None and Path(v).exists()]
        if vids:
            for vi, v in enumerate(vids):
                if _playing(key, "v", vi):
                    with st.spinner("Готую відео до перегляду…"):
                        try:
                            src = playable(v)
                        except Exception:
                            src = v
                    _video_frame(src)
                    with st.container(key=f"tgvbar_{key}_{vi}"):
                        c1, c2 = st.columns(2)
                        c1.button("✕ Згорнути", key=f"tgvx_{key}_{vi}", on_click=_toggle, args=(key, "v", vi),
                                  use_container_width=True)
                        c2.button("↗ У плеєрі Windows", key=f"tgvo_{key}_{vi}", on_click=_open_external, args=(v,),
                                  use_container_width=True, help="Якщо тут не грає — відкриється у звичайному плеєрі")
                    continue
                frame = queue_extras.video_frame_uri(v)
                dur = ""
                try:
                    import videosound

                    got = videosound.info(v)
                    dur = _dur(got[0]) if got else ""
                except Exception:
                    pass
                img = f'<img src="{frame}" alt="">' if frame else ""
                with st.container(key=f"tgv_{key}_{vi}"):
                    st.markdown(f'<div class="tgx-video">{img}<b class="tgx-playbig">▶</b>'
                                f'<span class="tgx-vdur">{dur}</span></div>', unsafe_allow_html=True)
                    st.button("Дивитись відео", key=f"tgvb_{key}_{vi}", on_click=_toggle, args=(key, "v", vi))
            if caption:
                st.markdown(f'<div class="tgx-text">{_caption_html(caption)}</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="tgx-foot">{meta}</div>', unsafe_allow_html=True)
        elif caption and not songs:
            st.markdown(f'<div class="tgx-text">{_caption_html(caption)}</div><div class="tgx-foot">{meta}</div>',
                        unsafe_allow_html=True)
        for i, song in enumerate(songs):
            song = Path(song)
            if not song.exists():
                continue
            title, artist, dur, cover = _song_meta(song)
            on = _playing(key, "a", i)
            art = (f'<img src="{cover}" alt="">' if cover else "")
            with st.container(key=f"tga_{key}_{i}"):
                st.markdown(
                    f'<div class="tgx-audio{" on" if on else ""}"><div class="tgx-art">{art}<b>{"❚❚" if on else "▶"}</b></div>'
                    f'<div class="tgx-ai"><b>{html.escape(title)}</b><span>{html.escape(artist)}'
                    f'{" · " if artist and dur else ""}{_dur(dur) if dur else ""}</span></div>'
                    f'{meta if i == len(songs) - 1 and not vids else ""}</div>', unsafe_allow_html=True)
                if on:  # смужка перемотування — поверх рядка пісні, на місці виконавця
                    _player(st.audio, song)
                st.button("Слухати", key=f"tgab_{key}_{i}", on_click=_toggle, args=(key, "a", i))
        if buttons:
            st.markdown('<div class="tgx-btns">' + "".join(
                f'<a href="{html.escape(u, quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(b)}</a>'
                for b, u in buttons) + "</div>", unsafe_allow_html=True)


def _caption_html(text):
    out = html.escape(text).replace("\n", "<br>")
    import re

    return re.sub(r"(https?://[^\s<]+)", r'<a href="\1" target="_blank" rel="noopener noreferrer">\1</a>', out)


def post(folder, key=None, note="", status="", when=None):
    """Пост із папки (черга, відкладені, чернетка) як у каналі."""
    import appsettings as A
    import botconfig
    import sender
    from scheduler import get_schedule

    folder = Path(folder)
    vids = sender.album_videos(folder) if (folder / "video.mp4").exists() else []
    try:
        caption = sender.extra_caption(folder) if vids else ""
    except Exception:
        caption = ""
    try:
        btns = botconfig.link_buttons(A.load(), folder)
    except Exception:
        btns = []
    when = when or get_schedule(folder)
    bubble(key or folder.name, vids[0] if vids else None, sorted(folder.glob("*.mp3")), caption,
           when or "без часу", status, note, btns, extra_videos=vids[1:])


# ---------------------------------------------------------------------
#  Вигляд (додається до CSS теми)
# ---------------------------------------------------------------------
VARS = {
    "light": "--tg-bg: #c8d6b9; --tg-pat: rgba(80, 110, 60, .10); --tg-bub: #ffffff; --tg-text: #000000; --tg-meta: #8a9aa8;"
             "--tg-link: #168acd; --tg-name: #3390ec; --tg-play: #3390ec; --tg-date: rgba(40, 60, 30, .38);"
             "--tg-btn: rgba(40, 60, 80, .34);",
    "dark": "--tg-bg: #0e1621; --tg-pat: rgba(255, 255, 255, .025); --tg-bub: #182533; --tg-text: #f5f5f5; --tg-meta: #6d7f8f;"
            "--tg-link: #6ab3f3; --tg-name: #6ab3f3; --tg-play: #5288c1; --tg-date: rgba(0, 0, 0, .35);"
            "--tg-btn: rgba(24, 37, 51, .75);",
}


def css(mode):
    dark = mode == "dark"
    return (":root {" + VARS["dark" if dark else "light"] + "}" + CSS
            + ('[class*="st-key-tga_"] audio { color-scheme: dark; }' if dark else ""))


CSS = """
[class*="st-key-tgfeed_"] {
    background-color: var(--tg-bg); border-radius: 18px; padding: 18px 16px 22px !important; gap: 10px !important;
    background-image: radial-gradient(var(--tg-pat) 1.4px, transparent 1.6px), radial-gradient(var(--tg-pat) 1.4px, transparent 1.6px);
    background-size: 26px 26px; background-position: 0 0, 13px 13px;
    box-shadow: inset 0 0 0 1px var(--line);
}
.tgx-date { display: flex; justify-content: center; margin: 6px 0 2px; }
.tgx-date span { background: var(--tg-date); color: #fff; font-size: .78rem; font-weight: 500; padding: 3px 11px; border-radius: 12px;
    backdrop-filter: blur(6px); }
[class*="st-key-tgb_"] {
    background: var(--tg-bub) !important; color: var(--tg-text); max-width: 500px; width: 100%;
    border-radius: 14px 14px 14px 4px; padding: 6px 8px 7px !important; gap: 4px !important; position: relative;
    box-shadow: 0 1px 1.5px rgba(0, 0, 0, .14);
}
[class*="st-key-tgb_"]::before { content: ""; position: absolute; left: -7px; bottom: 0; width: 10px; height: 14px;
    background: radial-gradient(circle at 0 0, transparent 9px, var(--tg-bub) 10px); }
[class*="st-key-tgb_"] p, [class*="st-key-tgb_"] [data-testid="stMarkdownContainer"] { color: var(--tg-text); margin: 0; }
.tgx-top { display: flex; align-items: center; gap: 8px; padding: 2px 4px 2px; }
.tgx-av { width: 22px; height: 22px; border-radius: 50%; background: linear-gradient(135deg, var(--tg-name), var(--accent)); color: #fff;
    font-size: .72rem; display: flex; align-items: center; justify-content: center; font-weight: 600; }
.tgx-ch { color: var(--tg-name); font-weight: 600; font-size: .86rem; }
.tgx-note { margin-left: auto; color: var(--tg-meta); font-size: .72rem; }
.tgx-video { position: relative; border-radius: 10px; overflow: hidden; background: #000; min-height: 120px; max-height: 420px;
    display: flex; align-items: center; justify-content: center; }
.tgx-video img { width: 100%; max-height: 420px; object-fit: cover; display: block; }
.tgx-playbig { position: absolute; width: 54px; height: 54px; border-radius: 50%; background: rgba(0, 0, 0, .45); color: #fff;
    display: flex; align-items: center; justify-content: center; font-size: 1.25rem; padding-left: 4px; backdrop-filter: blur(4px);
    transition: transform .25s cubic-bezier(.16, 1, .3, 1), background .2s; }
.tgx-vdur { position: absolute; left: 8px; top: 8px; background: rgba(0, 0, 0, .45); color: #fff; font-size: .72rem; padding: 1px 7px; border-radius: 9px; }
[class*="st-key-tgv_"]:hover .tgx-playbig { transform: scale(1.1); background: rgba(0, 0, 0, .6); }
.tgx-text { padding: 4px 6px 0; font-size: .93rem; line-height: 1.42; color: var(--tg-text); overflow-wrap: anywhere; }
.tgx-text a { color: var(--tg-link); }
.tgx-foot { display: flex; justify-content: flex-end; padding: 0 6px; }
.tgx-meta { color: var(--tg-meta); font-size: .72rem; white-space: nowrap; margin-left: auto; align-self: flex-end; }
.tgx-tick { font-style: normal; color: var(--tg-link); } .tgx-tick.warn { color: #e2a33b; } .tgx-tick.bad { color: #e5484d; }
.tgx-audio { display: flex; align-items: center; gap: 11px; padding: 6px 6px 4px; border-radius: 10px; transition: background .2s; }
[class*="st-key-tga_"]:hover .tgx-audio { background: rgba(127, 127, 127, .08); }
.tgx-art { position: relative; width: 46px; height: 46px; border-radius: 50%; flex: none; background: var(--tg-play); overflow: hidden;
    display: flex; align-items: center; justify-content: center; }
.tgx-art img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.tgx-art b { position: relative; z-index: 1; color: #fff; font-size: .95rem; padding-left: 2px; text-shadow: 0 1px 3px rgba(0, 0, 0, .5); }
.tgx-art:has(img) b { width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; background: rgba(0, 0, 0, .3); }
.tgx-audio.on .tgx-art { box-shadow: 0 0 0 2px var(--tg-play); }
.tgx-ai { display: flex; flex-direction: column; min-width: 0; flex: 1; line-height: 1.3; }
.tgx-ai b { font-size: .9rem; font-weight: 600; color: var(--tg-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tgx-ai span { font-size: .8rem; color: var(--tg-meta); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tgx-err { max-width: 500px; font-size: .8rem; color: #fff; background: rgba(229, 72, 77, .85); padding: 6px 10px; border-radius: 10px; }
.tgx-btns { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 2px; max-width: 500px; }
.tgx-btns a { flex: 1 1 45%; text-align: center; background: rgba(127, 127, 127, .12); color: var(--tg-link) !important;
    text-decoration: none; padding: 7px 8px; border-radius: 8px; font-size: .84rem; font-weight: 500; transition: background .2s; }
.tgx-btns a:hover { background: rgba(127, 127, 127, .2); }
/* прозора кнопка на всю площу прев'ю/рядка пісні: клік — грати */
[class*="st-key-tgv_"], [class*="st-key-tga_"] { position: relative; gap: 0 !important; cursor: pointer; }
[class*="st-key-tgv_"] > *:has(button), [class*="st-key-tga_"] > *:has(button) { position: absolute !important; inset: 0; z-index: 3; margin: 0 !important; }
[class*="st-key-tgv_"] > *:has(button) *, [class*="st-key-tga_"] > *:has(button) * { width: 100% !important; height: 100% !important; }
.stApp [class*="st-key-tgv_"] button[kind], .stApp [class*="st-key-tga_"] button[kind] { opacity: 0 !important; cursor: pointer; min-height: 0 !important; }
/* граюча пісня: плеєр лягає поверх рядка — на місце «виконавець · тривалість» */
[class*="st-key-tga_"]:has(.tgx-audio.on) .tgx-ai span, [class*="st-key-tga_"]:has(.tgx-audio.on) .tgx-meta { visibility: hidden; }
[class*="st-key-tga_"] > *:has(audio) { position: absolute !important; left: 60px; right: 6px; bottom: 4px; z-index: 4;
    margin: 0 !important; width: auto !important; max-width: calc(100% - 66px) !important; overflow: hidden; }
[class*="st-key-tga_"] > *:has(audio) > *, [class*="st-key-tga_"] [data-testid="stAudio"] { width: 100% !important; max-width: 100% !important; }
[class*="st-key-tga_"] audio { width: 100% !important; max-width: 100%; height: 32px; display: block; border-radius: 16px; }
[class*="st-key-tga_"] audio::-webkit-media-controls-panel { background: var(--tg-bub); padding: 0 2px; }
[class*="st-key-tga_"] audio::-webkit-media-controls-enclosure { background: transparent; border-radius: 15px; }
[class*="st-key-tga_"] audio::-webkit-media-controls-current-time-display,
[class*="st-key-tga_"] audio::-webkit-media-controls-time-remaining-display { color: var(--tg-meta); font-size: 11px; }
[class*="st-key-tga_"]:has(.tgx-audio.on) .tgx-audio { padding-bottom: 14px; align-items: flex-start; }
[class*="st-key-tga_"]:has(.tgx-audio.on) .tgx-ai { padding-top: 2px; }
[class*="st-key-tgvbar_"] { margin-top: 4px; }
[class*="st-key-tgvbar_"] [data-testid="stHorizontalBlock"] { gap: 6px !important; }
[class*="st-key-tgb_"] video { border-radius: 10px; max-height: 480px; }
/* дії під бульбашкою — дрібні й тихі */
[class*="st-key-tgact_"] { max-width: 500px; gap: 4px !important; margin: -2px 0 8px; }
.stApp [class*="st-key-tgact_"] button[kind] { min-height: 30px !important; padding: 2px 8px !important; background: var(--tg-btn) !important;
    border: 0 !important; color: #fff !important; border-radius: 9px !important; box-shadow: none !important; }
.stApp [class*="st-key-tgact_"] button[kind] p { color: #fff !important; font-size: .78rem !important; }
[class*="st-key-tgact_"] [data-testid="stHorizontalBlock"] { gap: 4px !important; }
"""
