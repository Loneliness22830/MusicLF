"""Пісні звучать однаково: вирівнювання гучності (loudnorm) і обрізання тиші на початку й у кінці.
Робиться один раз на файл (пам'ятається в cache.json), теги й обкладинка зберігаються."""
import os
import subprocess
from pathlib import Path

TRIM = ("silenceremove=start_periods=1:start_duration=0:start_threshold=-50dB:detection=peak,"
        "areverse,silenceremove=start_periods=1:start_duration=0:start_threshold=-50dB:detection=peak,areverse")
LOUD = "loudnorm=I=-14:TP=-1.5:LRA=11"  # як у стрімінгових сервісах: голосно, але без перевантаження


def wanted(settings):
    return bool(settings.get("audio_loudnorm") or settings.get("audio_trim"))


def polish(path, settings, timeout=600):
    """-> опис зробленого («гучність вирівняно, тишу обрізано») або "" (нічого не треба / нема ffmpeg).
    Помилки піднімаються (файл при цьому не змінюється)."""
    import media
    import memo

    path = Path(path)
    if not wanted(settings) or not path.exists():
        return ""
    ff = media.ffmpeg_path()
    if not ff:
        return ""
    want = (bool(settings.get("audio_trim")), bool(settings.get("audio_loudnorm")))
    done = memo.get("polish", path)
    if done and tuple(done) == want:
        return ""
    filters = ([TRIM] if want[0] else []) + ([LOUD] if want[1] else [])
    tmp = path.with_name(path.stem + ".polish.mp3.tmp")
    cmd = [ff, "-y", "-v", "error", "-i", str(path), "-map", "0:a:0", "-map", "0:v?", "-c:v", "copy",
           "-disposition:v", "attached_pic", "-af", ",".join(filters), "-c:a", "libmp3lame", "-b:a", "320k",
           "-ar", "44100", "-map_metadata", "0", "-id3v2_version", "3", "-f", "mp3", str(tmp)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0 or not tmp.exists() or tmp.stat().st_size < 1024:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise RuntimeError("ffmpeg: " + (r.stderr or "")[-200:])
    media.replace_retry(tmp, path)
    memo.put("polish", path, list(want))  # новий файл — новий ключ: удруге не оброблятиметься
    return ", ".join(t for t, on in (("тишу обрізано", want[0]), ("гучність вирівняно", want[1])) if on)


def bitrate(path):
    """Бітрейт mp3 у кбіт/с або 0."""
    try:
        from mutagen.mp3 import MP3

        return int((MP3(str(path)).info.bitrate or 0) / 1000)
    except Exception:
        return 0


def size_ok(path):
    try:
        return os.path.getsize(path) > 0
    except OSError:
        return False
