"""Пісні, які Telegram показує як файл (іконка документа, 00:00, не грає в самому Telegram).

Чому так буває: файл називається .mp3, але всередині не MP3 (наприклад, AAC/M4A, WAV,
OGG, перейменовані вручну чи скачані «конвертером»), або MP3 з пошкодженим заголовком,
незвичною частотою чи без відомої тривалості. Telegram не розпізнає в ньому музику
й надсилає як звичайний файл.

Що робить програма: перед додаванням у чергу і ще раз перед публікацією перевіряє
кожну пісню (ffprobe). Якщо з нею щось не так — перекодовує в справжній MP3
(44,1 кГц, стерео, висока якість), зберігаючи назву, виконавця й обкладинку.
Для цього потрібен ffmpeg (winget install ffmpeg) — без нього програма лише попередить.
"""
import json
import os
import subprocess
import threading
from pathlib import Path

from applog import get_logger
import frame

log = get_logger()

GOOD_RATES = {32000, 44100, 48000}
_CACHE = {}  # (шлях, розмір, час) -> опис проблеми або ""
_FLAGS = (subprocess.CREATE_NO_WINDOW | getattr(subprocess,"BELOW_NORMAL_PRIORITY_CLASS",0)) if os.name == "nt" else 0
_PROBE_SLOTS = threading.BoundedSemaphore(max(1,min(2,(os.cpu_count() or 2)//2)))
_PROBE_LOCK = threading.Lock()
_PROBE_FLIGHTS = {}


def _tool(name):
    found = frame.which(name)
    if found:
        return found
    ff = frame.which("ffmpeg")  # ffprobe зазвичай лежить поруч з ffmpeg
    if ff:
        cand = Path(ff).with_name(name + (".exe" if os.name == "nt" else ""))
        if cand.exists():
            return str(cand)
    return None


def _id3_size(head):
    if len(head) >= 10 and head[:3] == b"ID3":
        size = (head[6] & 0x7F) << 21 | (head[7] & 0x7F) << 14 | (head[8] & 0x7F) << 7 | (head[9] & 0x7F)
        return 10 + size + (10 if head[5] & 0x10 else 0)
    return 0


def _kind(b):
    if b[4:8] == b"ftyp":
        return "mp4"
    if b[:4] == b"RIFF":
        return "wav"
    if b[:4] == b"OggS":
        return "ogg"
    if b[:4] == b"fLaC":
        return "flac"
    if len(b) >= 2 and b[0] == 0xFF and (b[1] & 0xE0) == 0xE0:
        return "mp3"
    return "?"


def container(path):
    """Що насправді в файлі (за першими байтами, без ffmpeg): mp3, mp4, wav, ogg, flac або ?"""
    try:
        with open(path, "rb") as f:
            skip = _id3_size(f.read(10))
            f.seek(skip)
            chunk = f.read(4096)
    except OSError:
        return "?"
    kind = _kind(chunk[:12])
    if kind == "?" and skip:  # після тегу бувають нулі-доповнення
        i = 0
        while i < len(chunk) and chunk[i] == 0:
            i += 1
        for j in (i, max(0, i - 3)):  # розмір блоку MP4 починається з нулів
            if _kind(chunk[j:j + 12]) != "?":
                return _kind(chunk[j:j + 12])
    return kind


def foreign_id3(path):
    """Тег ID3 приклеєно на початок НЕ-MP3 файлу (наприклад, M4A з YouTube).
    Такий файл ламається: Telegram його не розпізнає, а ffmpeg читає зі збоями.
    -> розмір приклеєного тегу або 0."""
    try:
        with open(path, "rb") as f:
            size = _id3_size(f.read(10))
    except OSError:
        return 0
    return size if size and container(path) in ("mp4", "wav", "ogg", "flac") else 0


def strip_foreign_id3(path, dest=None):
    """Відрізає приклеєний ID3 від не-MP3 файлу. -> шлях до чистого файлу (dest або сам path)."""
    size = foreign_id3(path)
    if not size:
        return Path(path)
    data = Path(path).read_bytes()
    start = size
    while start < len(data) and data[start] == 0:
        start += 1
    if data[start:start + 4] in (b"RIFF", b"OggS", b"fLaC"):
        pass
    elif data[start + 4:start + 8] != b"ftyp":
        start = size
    out = Path(dest) if dest else Path(path)
    tmp = out.with_name(out.name + ".strip.tmp")
    tmp.write_bytes(data[start:])
    os.replace(tmp, out)
    return out


def probe(path):
    """Cached ffprobe with single-flight for concurrent views and a small
    dedicated process budget so metadata cannot flood the machine."""
    fp = _tool("ffprobe")
    if not fp:
        return None
    import memo
    key = memo.key("probe", path)
    if key is None:
        return None
    hit = memo.raw(key)
    if hit is not None:
        return hit
    with _PROBE_LOCK:
        event = _PROBE_FLIGHTS.get(key)
        owner = event is None
        if owner:
            event = _PROBE_FLIGHTS[key] = threading.Event()
    if not owner:
        event.wait(65)
        return memo.raw(key)
    try:
        hit = memo.raw(key)
        if hit is not None:
            return hit
        out = _probe_raw(fp, path)
        if out:
            memo.raw_put(key, out)
        return out
    finally:
        with _PROBE_LOCK:
            _PROBE_FLIGHTS.pop(key, None)
            event.set()


def _probe_raw(fp, path):
    try:
        with _PROBE_SLOTS:
            r = subprocess.run(
                [fp, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=_FLAGS,
            )
        return json.loads(r.stdout or "{}") if r.returncode == 0 else {}
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def _mutagen_length(path):
    """(тривалість, частота) за mutagen; (None, 0), якщо mutagen недоступний."""
    try:
        from mutagen.mp3 import MP3
    except ImportError:
        return None, 0
    try:
        info = MP3(str(path)).info
        return float(info.length or 0), int(getattr(info, "sample_rate", 0) or 0)
    except Exception:
        return 0.0, 0


def duration(path):
    """Тривалість у секундах (для Telegram). 0, якщо не вдалося визначити."""
    import songinfo
    length = songinfo.get(path)["d"]
    if length:
        return int(round(length))
    info = probe(path) or {}
    try:
        return int(round(float(info.get("format", {}).get("duration") or 0)))
    except (TypeError, ValueError):
        return 0


_LATER = {"todo": [], "t": None}
_LATER_LOCK = threading.Lock()


def known(path):
    """Чи пісню вже перевірено (і вона відтоді не змінилась)."""
    import memo

    try:
        st = frame.stat(path)
    except OSError:
        return True
    return (str(Path(path)), st.st_size, st.st_mtime_ns) in _CACHE or memo.get("sound", path) is not None


def check_later(path):
    """Перевірити у фоні: ffprobe на кожну пісню — помітна пауза, вікно її не чекає."""
    def work():
        while True:
            with _LATER_LOCK:
                if not _LATER["todo"]:
                    _LATER["t"] = None
                    return
                p = _LATER["todo"].pop(0)
            try:
                problem(p)
            except Exception:
                log.exception("Перевірка пісні %s", p)

    with _LATER_LOCK:
        if str(path) not in _LATER["todo"]:
            _LATER["todo"].append(str(path))
        if _LATER["t"] is None:
            _LATER["t"] = threading.Thread(target=work, name="mlf-audio-check", daemon=True)
            _LATER["t"].start()


def problem(path):
    """Що не так із піснею для Telegram (текст) або None, якщо все гаразд."""
    p = Path(path)
    try:
        st = frame.stat(p)
    except OSError:
        return "файлу немає"
    key = (str(p), st.st_size, st.st_mtime_ns)
    if key in _CACHE:
        return _CACHE[key] or None
    import memo

    saved = memo.get("sound", p)  # уже перевіряли раніше, і файл не змінився — без ffprobe
    if saved is not None:
        _CACHE[key] = saved
        return saved or None
    result = _check(p)
    if memo.get("probe", p):  # запам'ятовуємо лише повну перевірку (з ffprobe)
        memo.put("sound", p, result or "")
    if len(_CACHE) > 2000:
        _CACHE.clear()
    _CACHE[key] = result or ""
    return result


def _check(p):
    length, rate = _mutagen_length(p)
    info = probe(p)
    if info is None:  # ffprobe нема — перевіряємо самим mutagen
        if length is None:
            return None  # нічим перевірити
        if length <= 0:
            return "файл не схожий на справжній MP3"
        if rate and rate not in GOOD_RATES:
            return f"незвична частота {rate} Гц"
        return None
    streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not streams:
        return "у файлі не знайдено звуку"
    a = streams[0]
    codec = a.get("codec_name", "?")
    fmt = info.get("format", {}).get("format_name", "?")
    if codec != "mp3" or "mp3" not in fmt:
        return f"усередині не MP3, а {codec.upper()} ({fmt})"
    try:
        sr = int(a.get("sample_rate") or 0)
    except ValueError:
        sr = 0
    if sr and sr not in GOOD_RATES:
        return f"незвична частота {sr} Гц"
    if int(a.get("channels") or 2) > 2:
        return f"{a.get('channels')} канали(ів) замість стерео"
    if length is None:  # mutagen нема — тривалість від ffprobe
        try:
            length = float(info.get("format", {}).get("duration") or a.get("duration") or 0)
        except (TypeError, ValueError):
            length = 0
    if length <= 0:
        return "пошкоджений заголовок MP3 (не видно тривалості)"
    return None


def fix(path):
    """Перекодовує пісню в справжній MP3 на місці. -> True, якщо переробила.
    RuntimeError з поясненням, якщо не вийшло (файл лишається як був)."""
    p = Path(path)
    ff = _tool("ffmpeg")
    if not ff:
        raise RuntimeError("щоб виправити, потрібен ffmpeg: winget install ffmpeg")
    old_tags = None
    src = p
    if foreign_id3(p):
        # ID3 (назва, виконавець, обкладинка від програми) зберігаємо, щоб повернути після перекодування,
        # а сам файл перекодовуємо з чистої копії: зі зсунутими даними ffmpeg читає його зі збоями
        try:
            from mutagen.id3 import ID3

            old_tags = ID3(str(p))
        except Exception:
            old_tags = None
        src = strip_foreign_id3(p, p.with_name(p.stem + ".clean.tmp"))
    try:
        return _encode(p, src, ff, old_tags)
    finally:
        if src != p:
            Path(src).unlink(missing_ok=True)


def _encode(p, src, ff, old_tags):
    info = probe(src) or {}
    pics = [s for s in info.get("streams", [])
            if s.get("codec_type") == "video" and s.get("codec_name") in ("mjpeg", "png")]
    tmp = p.with_name(p.stem + ".fix.mp3.tmp")
    audio = [
        "-map_metadata", "0", "-c:a", "libmp3lame", "-q:a", "0", "-ar", "44100", "-ac", "2",
        "-id3v2_version", "3", "-write_xing", "1", "-f", "mp3", str(tmp),  # назва не на .mp3: недороблений файл не має виглядати як пісня
    ]
    cover = (["-map", f"0:{pics[0]['index']}", "-c:v", "copy", "-disposition:v:0", "attached_pic"] if pics else [])

    def run(extra):
        import media

        return media.run_ff([ff, "-y", "-i", str(src), "-map", "0:a:0", *extra, *audio], 900)

    try:
        r = run(cover)
        if (r.returncode != 0 or not tmp.exists()) and cover:  # обкладинка заважає — без неї
            tmp.unlink(missing_ok=True)
            r = run([])
    except subprocess.TimeoutExpired:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("перекодування тривало надто довго")
    if r.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg не зміг перекодувати: " + (r.stderr or "")[-200:])
    still = _check(tmp)
    if still:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"після перекодування все одно {still}")
    if old_tags is not None:
        try:
            old_tags.save(str(tmp), v2_version=3)
        except Exception as e:
            log.warning("Теги після перекодування %s: %s", p.name, e)
    import media

    media.replace_retry(tmp, p)
    return True


def ensure(path):
    """Перевіряє й за потреби виправляє. -> (що зроблено: текст або None, помилка або None)."""
    what = problem(path)
    if not what:
        return None, None
    try:
        fix(path)
    except RuntimeError as e:
        log.warning("Пісня %s: %s; %s", Path(path).name, what, e)
        return None, f"«{Path(path).name}»: {what} — Telegram може показати її як файл ({e})"
    log.info("Пісню %s перекодовано в справжній MP3 (%s)", Path(path).name, what)
    return f"перекодовано в справжній MP3 ({what})", None
