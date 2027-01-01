"""Інструменти відео поста: обкладинка з кадру (32), обрізання (33), довжина під пісню (34),
логотип у кутку (35), вертикальне відео з піснею для Reels/TikTok/Shorts (92).

Перед зміною відео оригінал лишається поруч як .video.orig.mp4 — «↩ Повернути як було» відновлює його.
"""
import io
import shutil
from pathlib import Path

from applog import get_logger
from poster import BASE

log = get_logger()
ORIG = ".video.orig.mp4"  # оригінал до першої зміни (для «повернути як було»)
LOGO_MARK = ".logo"  # логотип уже стоїть
LOGO_FILES = ("logo.png", "logo.jpg", "logo.webp")
REELS_DIR = BASE / "reels"
POSITIONS = {"br": "праворуч унизу", "bl": "ліворуч унизу", "tr": "праворуч угорі", "tl": "ліворуч угорі"}


def _ff():
    import media

    ff = media.ffmpeg_path()
    if not ff:
        raise RuntimeError("потрібен ffmpeg (winget install ffmpeg)")
    return ff


def video_info(video):
    """(тривалість, ширина, висота, чи є звук) або None."""
    import audiofix

    data = audiofix.probe(video)
    if not data:
        return None
    streams = data.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    try:
        dur = float((data.get("format") or {}).get("duration") or v.get("duration") or 0)
    except (TypeError, ValueError):
        dur = 0.0
    w, h = int(v.get("width") or 0), int(v.get("height") or 0)
    rot = str((v.get("tags") or {}).get("rotate") or "")
    if rot in ("90", "270", "-90"):
        w, h = h, w
    return dur, w, h, any(s.get("codec_type") == "audio" for s in streams)


def _run(cmd, what, timeout=1800, heavy=True):
    import media

    r = media.run_ff(cmd, timeout, heavy=heavy)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg не зміг {what}: " + (r.stderr or "")[-220:])
    return r


def _swap(folder, tmp):
    """Нове відео на місце старого; оригінал (лише перший раз) — у .video.orig.mp4."""
    import media

    video = Path(folder) / "video.mp4"
    if not tmp.exists() or tmp.stat().st_size < 1024:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg не створив файл")
    orig = Path(folder) / ORIG
    if not orig.exists():
        shutil.copy2(video, orig)
    media.replace_retry(tmp, video)


def has_original(folder):
    return (Path(folder) / ORIG).exists()


def restore(folder):
    """↩ Повернути відео як було до змін."""
    import media

    folder = Path(folder)
    orig = folder / ORIG
    if not orig.exists():
        raise ValueError("оригіналу немає — відео не змінювали")
    media.replace_retry(orig, folder / "video.mp4")
    (folder / LOGO_MARK).unlink(missing_ok=True)
    _note(folder, "відео повернуто як було")
    return "відео повернуто як було"


def _note(folder, text):
    try:
        import passport

        passport.add(folder, text)
    except Exception:
        pass


def _fmt(sec):
    m, s = divmod(max(0, int(round(sec))), 60)
    return f"{m}:{s:02d}"


# ---------------------------------------------------------------------
#  32. Обкладинка з кадру
# ---------------------------------------------------------------------
def frame(video, at=None, width=1080):
    """JPEG-кадр із відео на секунді `at` (стандартно — третина тривалості)."""
    import media

    if at is None:
        got = video_info(video)
        at = (got[0] / 3) if got and got[0] else 1.0
    cmd = [_ff(), "-v", "error", "-filter_threads", "1", "-threads", "1", "-ss", f"{max(0.0, at):.2f}", "-i", str(video), "-frames:v", "1",
           "-vf", f"scale={width}:-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-threads", "1", "-q:v", "3", "pipe:1"]
    import subprocess

    with media._FF_SLOTS:
        r = subprocess.run(cmd, capture_output=True, timeout=60, creationflags=media.FF_FLAGS)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError("не вдалося взяти кадр із відео")
    return r.stdout


def cover_from_video(folder, at=None):
    """Кадр відео -> квадратна обкладинка поста (cover.jpg у папці поста). Її отримають пісні цього поста."""
    from PIL import Image

    folder = Path(folder)
    data = frame(folder / "video.mp4", at)
    img = Image.open(io.BytesIO(data)).convert("RGB")
    w, h = img.size
    side = min(w, h)
    top = max(0, (h - side) // 3) if h > w else 0  # у вертикальному відео обличчя частіше вгорі
    img = img.crop(((w - side) // 2, top, (w - side) // 2 + side, top + side)).resize((1000, 1000))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    (folder / "cover.png").unlink(missing_ok=True)
    tmp = folder / ".cover.part"
    tmp.write_bytes(buf.getvalue())
    tmp.replace(folder / "cover.jpg")
    _note(folder, "обкладинка — з кадру відео" + (f" ({_fmt(at)})" if at is not None else ""))
    return buf.getvalue()


def remove_cover(folder):
    for n in ("cover.jpg", "cover.png"):
        (Path(folder) / n).unlink(missing_ok=True)
    _note(folder, "свою обкладинку поста прибрано")


# ---------------------------------------------------------------------
#  33. Обрізати
# ---------------------------------------------------------------------
def trim(folder, start, end):
    """Лишає шматок відео від start до end (секунди). Точно по кадрах (перекодування)."""
    folder = Path(folder)
    video = folder / "video.mp4"
    got = video_info(video)
    if not got:
        raise RuntimeError("відео не читається")
    dur = got[0]
    start, end = max(0.0, float(start)), min(float(end), dur or float(end))
    if end - start < 1:
        raise ValueError("шматок коротший за секунду")
    if start < 0.05 and dur and end > dur - 0.05:
        return "нічого не обрізано"
    tmp = folder / "video.trim.tmp.mp4"
    _run([_ff(), "-y", "-v", "error", "-ss", f"{start:.2f}", "-i", str(video), "-t", f"{end - start:.2f}",
          "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
          "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)], "обрізати відео")
    _swap(folder, tmp)
    text = f"відео обрізано: {_fmt(start)}–{_fmt(end)} ({_fmt(end - start)})"
    _note(folder, text)
    return text


# ---------------------------------------------------------------------
#  34. Довжина під пісню
# ---------------------------------------------------------------------
def song_length(folder):
    import audiofix
    import videosound

    song = videosound.pick_song(folder)
    return float(audiofix.duration(song) or 0) if song else 0.0


def fit_length(folder, seconds):
    """Робить відео рівно `seconds` секунд: довше — обрізає, коротше — повторює по колу.
    Якщо звук програма брала з пісні — кладе його заново на всю нову довжину."""
    import videosound

    folder = Path(folder)
    video = folder / "video.mp4"
    got = video_info(video)
    if not got or not got[0]:
        raise RuntimeError("відео не читається")
    seconds = max(3.0, min(float(seconds), 600.0))
    dur = got[0]
    if abs(dur - seconds) < 0.5:
        return "довжина вже така"
    sound_mark = videosound.mark(folder)
    tmp = folder / "video.fit.tmp.mp4"
    loop = ["-stream_loop", "-1"] if seconds > dur else []
    _run([_ff(), "-y", "-v", "error", *loop, "-i", str(video), "-t", f"{seconds:.2f}",
          "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
          "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)],
         "змінити довжину відео")
    _swap(folder, tmp)
    how = "повторено по колу" if seconds > dur else "обрізано"
    if sound_mark:  # звук із пісні — заново, щоб не повторювався шматками
        try:
            videosound.add(folder, "start" if not sound_mark.get("start") else "chorus", force=True)
        except Exception as e:
            log.warning("Пост %s: звук після зміни довжини: %s", folder.name, e)
    text = f"довжина відео {_fmt(dur)} → {_fmt(seconds)} ({how})"
    _note(folder, text)
    return text


# ---------------------------------------------------------------------
#  35. Логотип у кутку
# ---------------------------------------------------------------------
def logo_file():
    for n in LOGO_FILES:
        p = BASE / n
        if p.is_file():
            return p
    return None


def save_logo(data):
    """Зберігає логотип (PNG з прозорістю найкраще) як logo.png."""
    from PIL import Image

    img = Image.open(io.BytesIO(data))
    img.load()
    if img.mode not in ("RGBA", "LA"):
        img = img.convert("RGBA")
    img.thumbnail((800, 800))
    for n in LOGO_FILES:
        (BASE / n).unlink(missing_ok=True)
    tmp = BASE / ".logo.part"
    img.save(tmp, "PNG")
    tmp.replace(BASE / "logo.png")


def has_logo(folder):
    return (Path(folder) / LOGO_MARK).exists()


def _logo_filter(w, s):
    size = max(4, min(40, int(s.get("logo_size", 12))))
    op = max(10, min(100, int(s.get("logo_opacity", 85)))) / 100
    lw = max(24, int(w * size / 100)) // 2 * 2
    m = max(8, int(w * 0.035))
    pos = s.get("logo_pos", "br")
    x = f"{m}" if pos in ("bl", "tl") else f"W-w-{m}"
    y = f"{m}" if pos in ("tl", "tr") else f"H-h-{m}"
    return f"[1:v]scale={lw}:-1,format=rgba,colorchannelmixer=aa={op:.2f}[lg];[0:v][lg]overlay={x}:{y}:format=auto"


def add_logo(folder, settings=None, force=False):
    """Ставить логотип каналу в кут відео (раз; позначка .logo). -> опис або None."""
    import appsettings as A

    s = settings or A.load()
    folder = Path(folder)
    video = folder / "video.mp4"
    logo = logo_file()
    if not video.exists() or logo is None:
        return None
    if has_logo(folder) and not force:
        return None
    got = video_info(video)
    if not got or not got[1]:
        raise RuntimeError("відео не читається")
    tmp = folder / "video.logo.tmp.mp4"
    _run([_ff(), "-y", "-v", "error", "-i", str(video), "-i", str(logo),
          "-filter_complex", _logo_filter(got[1], s) + ",format=yuv420p[v]", "-map", "[v]", "-map", "0:a?",
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "copy", "-movflags", "+faststart", str(tmp)],
         "поставити логотип")
    _swap(folder, tmp)
    (folder / LOGO_MARK).write_text("1", encoding="utf-8")
    _note(folder, "логотип у кутку відео")
    return "логотип поставлено"


def logo_ahead(settings=None, hours=48, now=None):
    """Для постів, що вийдуть у найближчі `hours` год, ставить логотип наперед (у фоні). -> скільки."""
    from datetime import datetime, timedelta

    import appsettings as A
    from poster import list_queue
    from scheduler import get_schedule

    s = settings or A.load()
    if not s.get("logo_on") or logo_file() is None:
        return 0
    now = now or datetime.now()
    n = 0
    for f in list_queue():
        dt = get_schedule(f)
        if dt is None or dt > now + timedelta(hours=hours) or dt <= now + timedelta(minutes=15):
            continue
        if (f / "video.mp4").exists() and not has_logo(f):
            try:
                n += bool(add_logo(f, s))
            except Exception as e:
                log.warning("Пост %s: логотип не поставлено: %s", f.name, e)
    return n


# ---------------------------------------------------------------------
#  48. Кругле відео (video note)
# ---------------------------------------------------------------------
CIRCLE_MARK = "circle.txt"  # пост надсилається кругом
CIRCLE_FILE = ".circle.mp4"


def is_circle(folder):
    return (Path(folder) / CIRCLE_MARK).exists()


def set_circle(folder, on):
    p = Path(folder) / CIRCLE_MARK
    if on:
        p.write_text("1", encoding="utf-8")
    else:
        p.unlink(missing_ok=True)
        (Path(folder) / CIRCLE_FILE).unlink(missing_ok=True)
    _note(folder, "відео піде кругом" if on else "відео — звичайне, не круг")


def circle_file(folder):
    """Квадрат 640×640 до 60 с (вимоги Telegram до круглих відео). Готується раз. -> (шлях, тривалість)."""
    folder = Path(folder)
    video, out = folder / "video.mp4", folder / CIRCLE_FILE
    got = video_info(video)
    if not got:
        raise RuntimeError("відео не читається")
    dur = min(59.0, got[0] or 59.0)
    if out.exists() and out.stat().st_mtime >= video.stat().st_mtime:
        return out, int(dur)
    tmp = folder / "circle.tmp.mp4"
    _run([_ff(), "-y", "-v", "error", "-i", str(video), "-t", f"{dur:.2f}",
          "-vf", "crop='min(iw,ih)':'min(iw,ih)',scale=640:640,format=yuv420p", "-map", "0:v:0", "-map", "0:a?",
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "128k",
          "-movflags", "+faststart", str(tmp)], "зробити кругле відео", heavy=False)
    tmp.replace(out)
    return out, int(dur)


# ---------------------------------------------------------------------
#  92. Вертикальне відео з піснею (Reels / TikTok / Shorts)
# ---------------------------------------------------------------------
def _title_png(text, width):
    """Підпис назви пісні — картинкою (без шрифтів ffmpeg)."""
    from PIL import Image, ImageDraw

    import imagecards

    f = imagecards.font(int(width * 0.05), True)
    pad = int(width * 0.05)
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if probe.textlength(test, font=f) > width - 2 * pad and cur:
            lines.append(cur)
            cur = w
        else:
            cur = test
    lines = (lines + [cur])[:3]
    lh = int(width * 0.065)
    img = Image.new("RGBA", (width, lh * len(lines) + pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        tw = d.textlength(line, font=f)
        x, y = (width - tw) / 2, pad // 2 + i * lh
        d.text((x + 3, y + 3), line, font=f, fill=(0, 0, 0, 150))
        d.text((x, y), line, font=f, fill=(255, 255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def reels(folder, seconds=30, settings=None, song=None):
    """1080×1920: відео поста по центру на розмитому тлі з нього ж, звук — фрагмент пісні (з приспіву),
    назва пісні внизу. -> шлях до mp4 у папці reels."""
    import audiofix
    import stats
    import videosound

    folder = Path(folder)
    video = folder / "video.mp4"
    song = Path(song) if song else videosound.pick_song(folder)
    if not video.exists() or song is None:
        raise ValueError("потрібні відео й пісня в пості")
    seconds = max(5, min(int(seconds), 90))
    sdur = float(audiofix.duration(song) or 0)
    start = videosound.start_at(sdur, seconds, "chorus")
    REELS_DIR.mkdir(exist_ok=True)
    title = stats.song_title(str(song)) or song.stem
    tpng = REELS_DIR / f".title_{folder.name}.png"
    tpng.write_bytes(_title_png(" ".join(str(title).split()), 1080))
    out = REELS_DIR / f"reels_{folder.name}_{seconds}s.mp4"
    tmp = out.with_name(out.stem + ".tmp.mp4")
    fade = max(0.0, seconds - 1.5)
    graph = ("[0:v]split[a][b];"
             "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:2,eq=brightness=-0.08[bg];"
             "[b]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
             "[bg][fg]overlay=(W-w)/2:(H-h)/2[v1];"
             "[v1][2:v]overlay=(W-w)/2:H-h-170,format=yuv420p[v]")
    try:
        _run([_ff(), "-y", "-v", "error", "-stream_loop", "-1", "-i", str(video), "-ss", f"{start:.2f}", "-i", str(song),
              "-loop", "1", "-i", str(tpng), "-filter_complex", graph, "-map", "[v]", "-map", "1:a:0",
              "-af", f"afade=t=in:st=0:d=0.8,afade=t=out:st={fade:.2f}:d=1.5", "-t", str(seconds),
              "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "192k",
              "-movflags", "+faststart", str(tmp)], "зробити вертикальне відео")
        tmp.replace(out)
    finally:
        tpng.unlink(missing_ok=True)
        tmp.unlink(missing_ok=True)
    for old in sorted(REELS_DIR.glob("reels_*.mp4"), key=lambda p: p.stat().st_mtime)[:-20]:
        old.unlink(missing_ok=True)
    _note(folder, f"зроблено відео для Reels ({seconds} с)")
    log.info("Reels: %s", out.name)
    return out


def reels_files(folder):
    return sorted(REELS_DIR.glob(f"reels_{Path(folder).name}_*.mp4"))


# ---------------------------------------------------------------------
#  47. Альбом із кількох відео
# ---------------------------------------------------------------------
def album_add(folder, src, move=False):
    """Додає відео в альбом поста як videoN.mp4. src — шлях або байти. -> нова назва."""
    import sender

    folder = Path(folder)
    have = sender.album_videos(folder)
    if len(have) >= sender.ALBUM_MAX:
        raise ValueError(f"в альбомі вже {sender.ALBUM_MAX} відео — більше Telegram не приймає")
    n = 2
    while (folder / f"video{n}.mp4").exists():
        n += 1
    dest = folder / ("video.mp4" if not (folder / "video.mp4").exists() else f"video{n}.mp4")
    if isinstance(src, (bytes, bytearray, memoryview)):
        dest.write_bytes(bytes(src))
    elif move:
        shutil.move(str(src), str(dest))
    else:
        shutil.copy2(src, dest)
    _note(folder, f"в альбом додано відео ({dest.name})")
    return dest.name


def album_remove(folder, name):
    """Прибирає відео з альбому (у кошик); решта перенумеровується без пропусків."""
    import sender
    import trash

    folder = Path(folder)
    p = folder / name
    if not p.exists() or p.name == "video.mp4":
        raise ValueError("перше відео поста прибирається разом із постом")
    trash.put_file(p)
    for i, v in enumerate(sender.album_videos(folder)[1:], 2):
        if v.name != f"video{i}.mp4":
            v.rename(folder / f"video{i}.mp4")
    _note(folder, f"з альбому прибрано відео ({name})")


def state(folder):
    """Коротко для інтерфейсу: {"orig", "logo", "cover"}."""
    folder = Path(folder)
    return {"orig": has_original(folder), "logo": has_logo(folder), "circle": is_circle(folder),
            "cover": any((folder / n).exists() for n in ("cover.jpg", "cover.png"))}
