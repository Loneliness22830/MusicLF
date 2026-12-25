"""Робота з медіа через ffmpeg: стиснення відео (якщо файл понад 50 МБ) і 8D-версії пісень."""
import os
import shutil
import subprocess
import re
import threading
from pathlib import Path

# Не більше двох ffmpeg одночасно (стиснення, 8D, перекодування): ПК не «задихається».
FF_PARALLEL = max(1, min(4, (os.cpu_count() or 2) // 2))  # 8. скільки ffmpeg разом — за ядрами ПК (1–4)
_FF_SLOTS = threading.BoundedSemaphore(FF_PARALLEL)
# Windows: без вікна консолі і з нижчим пріоритетом — панель і музика не гальмують.
FF_FLAGS = (subprocess.CREATE_NO_WINDOW | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)) if os.name == "nt" else 0


_FF_HEAVY = threading.BoundedSemaphore(1)  # довгі задачі (стиснення, перетворення відео) — по одній


def run_ff(cmd, timeout, heavy=False):
    """subprocess.run для ffmpeg/ffprobe з низьким пріоритетом. Довгі задачі (heavy) мають свою чергу
    й займають лише одне місце: тоді 8D чи виправлення пісні перед публікацією не чекають годинного стиснення."""
    with (_FF_HEAVY if heavy else _FF_SLOTS):
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, creationflags=FF_FLAGS)


def ffmpeg_path():
    return shutil.which("ffmpeg")


def need_space(folder, size, factor=2.0, reserve=300 * 1024 ** 2):
    """Помилка зрозумілою мовою, якщо на диску замало місця для нового файлу."""
    import shutil

    try:
        free = shutil.disk_usage(folder).free
    except OSError:
        return
    need = int(size * factor) + reserve
    if free < need:
        raise RuntimeError(
            f"замало місця на диску: вільно {free / 1024 ** 3:.1f} ГБ, а треба приблизно "
            f"{need / 1024 ** 3:.1f} ГБ. Звільни місце (Налаштування -> Система -> Прибирання) і спробуй ще раз."
        )


HW_NAMES = {"h264_nvenc": "NVIDIA", "h264_qsv": "Intel Quick Sync", "h264_amf": "AMD"}
_HW = {"checked": False, "enc": None}


def hw_encoder(force_check=False):
    """7. Кодек відеокарти, що справді працює на цьому ПК (пробне кодування 0,2 с), або None. Перевіряється раз."""
    if _HW["checked"] and not force_check:
        return _HW["enc"]
    _HW.update(checked=True, enc=None)
    ff = ffmpeg_path()
    if not ff:
        return None
    for enc in HW_NAMES:
        try:
            r = subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "color=black:s=320x240:d=0.2", "-c:v", enc,
                                "-f", "null", "-"], capture_output=True, timeout=20, creationflags=FF_FLAGS)
        except Exception:
            continue
        if r.returncode == 0:
            _HW["enc"] = enc
            break
    return _HW["enc"]


def _hw_args(enc, crf):
    if enc == "h264_nvenc":
        return ["-c:v", enc, "-preset", "p5", "-rc", "vbr", "-cq", str(crf), "-b:v", "0"]
    if enc == "h264_qsv":
        return ["-c:v", enc, "-preset", "medium", "-global_quality", str(crf)]
    return ["-c:v", enc, "-rc", "cqp", "-qp_i", str(crf), "-qp_p", str(crf + 2), "-qp_b", str(crf + 4)]


def _use_gpu():
    try:
        import appsettings as A

        return bool(A.load().get("gpu_encode", True))
    except Exception:
        return True


def compress_video(src, crf=28, timeout=3600, heavy=True):
    """Стискає відео на місці. Повертає (було, стало) у байтах.
    Якщо стиснення не зменшило файл, оригінал залишається."""
    src = Path(src)
    ff = ffmpeg_path()
    if not ff:
        raise RuntimeError("ffmpeg не знайдено. Встанови його: winget install ffmpeg")
    need_space(src.parent, src.stat().st_size, factor=1.0)
    tmp = src.with_name(src.stem + ".compressing.tmp.mp4")
    tail = ["-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(tmp)]
    r = None
    enc = hw_encoder() if _use_gpu() else None
    if enc:  # 7. відеокартою — у рази швидше й не вантажить процесор
        try:
            r = run_ff([ff, "-y", "-i", str(src), *_hw_args(enc, crf), *tail], timeout, heavy=heavy)
            if r.returncode != 0 or not tmp.exists() or tmp.stat().st_size >= src.stat().st_size:
                tmp.unlink(missing_ok=True)
                r = None  # не вийшло чи не стиснуло — процесором, як завжди
        except subprocess.TimeoutExpired:
            tmp.unlink(missing_ok=True)
            r = None
    if r is None:
        cmd = [ff, "-y", "-i", str(src), "-c:v", "libx264", "-crf", str(crf), "-preset", "veryfast", *tail]
        try:
            r = run_ff(cmd, timeout, heavy=heavy)  # ffmpeg пише UTF-8; cp1251 падав на емодзі в метаданих
        except subprocess.TimeoutExpired:
            tmp.unlink(missing_ok=True)
            raise RuntimeError("стиснення тривало надто довго й було перервано")
    if r.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg не зміг обробити файл: " + (r.stderr or "")[-300:])
    old, new = src.stat().st_size, tmp.stat().st_size
    if new >= old:
        tmp.unlink(missing_ok=True)
        return old, old
    replace_retry(tmp, src)
    return old, new


def replace_retry(tmp, dest, tries=20, delay=0.15):
    """os.replace із повторами: у Windows готовий файл на мить тримає антивірус чи програвач."""
    import time

    for k in range(tries):
        try:
            os.replace(tmp, dest)
            return
        except PermissionError:
            if k == tries - 1:
                Path(tmp).unlink(missing_ok=True)
                raise RuntimeError(f"файл «{Path(dest).name}» зайнятий іншою програмою — закрий її й спробуй ще раз")
            time.sleep(delay)


# =====================================================================
#  8D: звук повільно «кружляє» навколо голови (у навушниках)
# =====================================================================
# (назва, секунд на коло, глибина %, простір 0–3, бас по центру)
PRESETS_8D = {
    "soft": ("🌙 М'яке", 12, 45, 1, True),
    "classic": ("🎧 Класичне", 8, 70, 1, True),
    "space": ("🌌 Простір", 14, 55, 3, True),
    "bright": ("⚡ Яскраве", 6, 90, 1, False),
}
SPACE_8D = {0: "без луни", 1: "трішки", 2: "помірно", 3: "багато"}
_ECHO = {
    0: "",
    1: "aecho=0.8:0.88:60:0.15",
    2: "aecho=0.8:0.86:60|120:0.22|0.12",
    3: "aecho=0.8:0.82:80|160|260:0.28|0.18|0.1",
}


def opts_8d(settings=None, **override):
    """Налаштування 8D з налаштувань програми (або за замовчуванням — «М'яке»)."""
    _, speed, depth, space, bass = PRESETS_8D["soft"]
    o = {"speed": speed, "depth": depth, "space": space, "bass": bass}
    if settings:
        o.update(speed=settings.get("d8_speed", speed), depth=settings.get("d8_depth", depth),
                 space=settings.get("d8_space", space), bass=settings.get("d8_bass", bass))
    o.update(override)
    o["speed"] = min(30, max(3, int(o["speed"])))
    o["depth"] = min(100, max(10, int(o["depth"])))
    o["space"] = min(3, max(0, int(o["space"])))
    o["bass"] = bool(o["bass"])
    return o


def filter_8d(o):
    """Граф фільтрів ffmpeg. Глибина < 100% — звук не йде «до упору» в одне вухо;
    повільніше коло — м'якший перехід; бас по центру — не «гойдає» голову."""
    pan = f"apulsator=hz={1 / o['speed']:.4f}:amount={o['depth'] / 100:.2f}"
    echo = _ECHO[o["space"]]
    if o["bass"]:
        chain = (f"[0:a:0]asplit=2[lo_in][hi_in];[lo_in]lowpass=f=160[lo];[hi_in]highpass=f=160,{pan}[hi];"
                 f"[lo][hi]amix=inputs=2:duration=first:dropout_transition=0,volume=2")
    else:
        chain = f"[0:a:0]{pan}"
    if echo:
        chain += "," + echo
    return chain + ",alimiter=limit=0.95[out]"


def make_8d(src, dest, opts=None, start=None, seconds=None, timeout=900):
    """Робить 8D-версію пісні src у файл dest (mp3). Теги не копіюються — їх ставить tagger.
    start/seconds — лише уривок (для прослуховування зразка)."""
    ff = ffmpeg_path()
    if not ff:
        raise RuntimeError("для 8D потрібен ffmpeg. Встанови його: winget install ffmpeg")
    o = opts or opts_8d()
    try:
        need_space(dest.parent, Path(src).stat().st_size, factor=1.5)
    except OSError:
        pass
    tmp = dest.with_name(dest.stem + ".8d.mp3.tmp")
    cut = (["-ss", str(start)] if start else []) + (["-t", str(seconds)] if seconds else [])
    cmd = [
        ff, "-y", *cut, "-i", str(src), "-filter_complex", filter_8d(o), "-map", "[out]", "-vn",
        "-map_metadata", "-1", "-c:a", "libmp3lame", "-q:a", "2", "-f", "mp3", str(tmp),
    ]
    try:
        r = run_ff(cmd, timeout)
    except subprocess.TimeoutExpired:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("8D-версія робилась надто довго й була перервана")
    if r.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg не зміг зробити 8D: " + (r.stderr or "")[-300:])
    replace_retry(tmp, dest)
    return dest


def waveform_png(path, color="#7c5cff", width=900, height=80):
    """Хвиля звуку пісні (PNG, кешується поруч із мініатюрами) або None без ffmpeg."""
    import hashlib

    ff = ffmpeg_path()
    if not ff:
        return None
    path = Path(path)
    try:
        st_ = path.stat()
    except OSError:
        return None
    from poster import BASE

    key = hashlib.sha1(f"{path.name}|{st_.st_size}|{st_.st_mtime_ns}|{color}|{width}x{height}".encode()).hexdigest()[:20]
    out = BASE / ".thumbs" / f"wave_{key}.png"
    if out.exists():
        return out
    out.parent.mkdir(exist_ok=True)
    tmp = out.with_name(out.stem + ".tmp.png")
    col = color if re.fullmatch(r"#[0-9a-fA-F]{6}", str(color)) else "#7c5cff"
    cmd = [ff, "-y", "-v", "error", "-i", str(path), "-filter_complex",
           f"aformat=channel_layouts=mono,compand=gain=4,showwavespic=s={width}x{height}:colors={col}",
           "-frames:v", "1", str(tmp)]
    try:
        r = run_ff(cmd, 60)
    except Exception:
        return None
    if r.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        return None
    os.replace(tmp, out)
    try:  # старі хвилі не накопичуються: лишаємо 200 найновіших
        waves = sorted(out.parent.glob("wave_*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in waves[200:]:
            old.unlink(missing_ok=True)
    except OSError:
        pass
    return out
