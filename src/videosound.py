"""Звук для німого відео: програма сама кладе на відео фрагмент пісні з цього ж поста
(з приспіву, з плавною появою й затуханням). Картинка не перекодовується — лише додається звук,
тож це швидко й без втрати якості."""
import json
from pathlib import Path

from applog import get_logger

log = get_logger()
MARK = ".sound_from_song"  # у папці поста: з якої пісні й з якого місця звук
STARTS = {"chorus": "З приспіву (приблизно третина пісні)", "start": "З початку пісні"}


def info(video):
    """(тривалість у с, чи є звук) або None, якщо ffprobe недоступний."""
    import audiofix

    data = audiofix.probe(video)
    if data is None:
        return None
    streams = data.get("streams") or []
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    try:
        dur = float((data.get("format") or {}).get("duration") or 0)
    except (TypeError, ValueError):
        dur = 0.0
    if not dur:
        for s in streams:
            try:
                dur = max(dur, float(s.get("duration") or 0))
            except (TypeError, ValueError):
                pass
    return dur, has_audio


def is_silent(video):
    got = info(video)
    return bool(got) and not got[1]


def pick_song(folder):
    """Пісня для звуку: перша не-8D (8D у відео звучить дивно), інакше просто перша."""
    songs = sorted(Path(folder).glob("*.mp3"))
    for s in songs:
        if "8d" not in s.stem.lower():
            try:
                import spotify

                if spotify._is_8d(s):
                    continue
            except Exception:
                pass
            return s
    return songs[0] if songs else None


def start_at(song_len, video_len, mode="chorus"):
    """З якої секунди пісні брати звук, щоб фрагмент уміщався в пісню."""
    if mode == "start" or song_len <= 0:
        return 0.0
    room = max(0.0, song_len - video_len - 1)
    return round(min(song_len * 0.33, room), 2)


def mark(folder):
    """Що записано про доданий звук: {"song", "start"} або None."""
    try:
        return json.loads((Path(folder) / MARK).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


QUIET_DB = -50.0  # гучніше за це ніде немає — доріжка вважається тихою (звук є лише «для галочки»)


def quiet_track(video, seconds=90):
    """True — звукова доріжка є, але в ній тиша (часто так у записах екрана й відео з TikTok без музики).
    None — не вдалося перевірити (немає ffmpeg). Слухає перші `seconds` секунд, лише звук (швидко)."""
    import re

    import media

    ff = media.ffmpeg_path()
    if not ff:
        return None
    try:
        r = media.run_ff([ff, "-hide_banner", "-nostats", "-v", "info", "-filter_threads", "1", "-threads", "1", "-t", str(seconds), "-i", str(video), "-vn", "-sn", "-dn",
                          "-af", "volumedetect", "-f", "null", "-"], 60)
    except Exception:
        return None
    m = re.search(r"max_volume:\s*(-?[\d.]+|-inf)\s*dB", r.stderr or "")
    if not m:
        return None
    return m.group(1) == "-inf" or float(m.group(1)) <= QUIET_DB


def has_sound(video):
    """(тривалість, чи справді чути звук) або None. Доріжка з тишею = без звуку."""
    got = info(video)
    if got is None:
        return None
    dur, has_audio = got
    if has_audio and quiet_track(video):
        has_audio = False
    return dur, has_audio


def add(folder, mode="chorus", force=False, song=None):
    """Кладе на video.mp4 фрагмент пісні поста (або song — будь-якого аудіофайлу, напр. з папки sounds).
    force — навіть якщо звук уже є (замінити). -> короткий опис зробленого або None (нічого не треба).
    RuntimeError — зрозумілою мовою."""
    folder = Path(folder)
    video = folder / "video.mp4"
    if not video.exists():
        return None
    song = Path(song) if song else pick_song(folder)
    if song is None:
        return None
    got = add_file(video, song, mode, force)
    if got is None:
        return None
    text, start = got
    (folder / MARK).write_text(json.dumps({"song": song.name, "start": start}, ensure_ascii=False), encoding="utf-8")
    log.info("Пост %s: німому відео додано %s", folder.name, text)
    return text


def add_file(video, song, mode="chorus", force=False, start=None, end=None):
    """Кладе фрагмент song на будь-який відеофайл (на місці; картинка не перекодовується).
    start/end (секунди пісні) — свій відрізок: з якого по який момент. Довший за відео обрізається,
    коротший — після нього тиша (з плавним затуханням).
    -> (опис, з якої секунди) або None (звук уже є, а force=False). RuntimeError — зрозумілою мовою."""
    import audiofix
    import media

    video, song = Path(video), Path(song)
    if not song.exists():
        raise RuntimeError(f"файлу «{song.name}» вже немає")
    ff = media.ffmpeg_path()
    got = info(video)
    if not ff or got is None:
        raise RuntimeError("щоб додати звук, потрібен ffmpeg (winget install ffmpeg)")
    vdur, has_audio = got
    if has_audio and not force and not quiet_track(video):
        return None
    if vdur <= 0:
        raise RuntimeError("не вдалося визначити тривалість відео")
    sdur = float(audiofix.duration(song) or 0)
    if start is None:
        start, length = start_at(sdur, vdur, mode), vdur
    else:
        start = max(0.0, min(float(start), max(0.0, sdur - 0.5) if sdur else float(start)))
        stop = float(end) if end is not None else start + vdur
        if sdur:
            stop = min(stop, sdur)
        length = max(0.5, min(vdur, stop - start))
    fade_out = max(0.0, length - 1.2)
    tmp = video.with_name(video.stem + ".sound.tmp" + (video.suffix.lower() or ".mp4"))
    cmd = [ff, "-y", "-v", "error", "-i", str(video), "-ss", f"{start:.2f}", "-i", str(song),
           "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
           "-af", f"atrim=0:{length:.2f},afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out:.2f}:d=1.2,apad",
           "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-t", f"{vdur:.2f}"]
    if tmp.suffix in (".mp4", ".mov", ".m4v"):
        cmd += ["-movflags", "+faststart"]
    r = media.run_ff(cmd + [str(tmp)], 600)
    if r.returncode != 0 or not tmp.exists() or tmp.stat().st_size < 1024:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg не зміг додати звук: " + (r.stderr or "")[-200:])
    media.replace_retry(tmp, video)
    m, sec = divmod(int(start), 60)
    m2, sec2 = divmod(int(start + length), 60)
    return f"звук із «{song.stem}» {m}:{sec:02d}–{m2}:{sec2:02d}", start


def ensure(folder, settings):
    """Якщо ввімкнено «звук для німих відео» і відео без звуку — додає. Помилки лише в журнал. -> опис або None."""
    if not settings.get("video_sound", True):
        return None
    import media

    if not media.ffmpeg_path() or not (Path(folder) / "video.mp4").exists():
        return None  # без ffmpeg тихо пропускаємо (діагностика й так підкаже його встановити)
    got = has_sound(Path(folder) / "video.mp4")
    if got is None or got[1] or got[0] <= 0:
        return None  # звук уже є (і його чути) або файл не читається — не чіпаємо
    try:
        return add(folder, settings.get("video_sound_from", "chorus"))
    except Exception as e:
        log.warning("Пост %s: звук до відео не додано: %s", Path(folder).name, e)
        return None
