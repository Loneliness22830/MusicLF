"""Перевірка системи: показує, що налаштовано правильно, а що ні."""
import asyncio
import importlib
import os
import shutil
import sys

import appsettings as A
import botconfig
from poster import BASE, DONE, QUEUE

OK, WARN, BAD = "ok", "warn", "bad"
ICON = {OK: "✅", WARN: "⚠️", BAD: "❌"}


# Усі файли програми. Якщо котрогось бракує (не скопіювався з архіву оновлення) —
# панель одразу про це каже, замість дивних помилок «No module named …» у журналі.
PROGRAM_FILES = ['ads', 'ads_page', 'audioserve', 'player_page', 'playerstudio', 'moving', 'account', 'tglogin', 'onboarding', 'online', 'undo', 'quickpost', 'frame', 'archive', 'songinfo', 'playerbar', 'soundpick', 'batchstudio', 'batchstudio_ui', 'filesview', 'studio_style', 'queuestudio', 'queuestudio_ui', 'adstudio', 'adstudio_ui', 'historystudio', 'historystudio_ui', 'settingsstudio', 'settingsstudio_ui', 'lockscreen', 'coverart', 'space_style', 'standbystudio', 'standbystudio_ui', 'globe_data', 'files_check', 'tgbot_lite', 'applog', 'appsettings', 'audiofp', 'audiopolish', 'audiofix', 'autostart', 'backup', 'botconfig', 'captions', 'chatbot', 'confirm', 'desktop', 'diagnostics', 'fsutil', 'future_style', 'tg_style', 'hotkeys', 'holidays', 'housekeeping', 'humanize', 'imagecards', 'importer', 'insights', 'jobs', 'lan', 'launcher', 'library', 'library_page', 'media', 'memo', 'names', 'new_page', 'nlcmd', 'palette', 'mood', 'panel', 'passport', 'polls', 'poster', 'power', 'progress', 'qrmini', 'questions', 'queue_extras', 'queueutil', 'scheduler', 'secretbox', 'sender', 'settings_page', 'setup_page', 'splash', 'spotify', 'stats', 'tagger', 'target_ui', 'tg_schedule', 'tgrun', 'tgview', 'today_page', 'todaystudio', 'newstudio', 'theme', 'tours', 'trash', 'ui', 'updater', 'vacation', 'videosound', 'videotools', 'weekly', 'whatsnew']


def missing_files():
    """-> список файлів .py програми, яких немає в папці панелі."""
    lost = [f"{m}.py" for m in PROGRAM_FILES if not (BASE / f"{m}.py").exists()]
    return lost if len(lost) <= len(PROGRAM_FILES) // 2 else []  # бракує майже всього — це не та папка, мовчимо


def _package(name, required=True, hint=""):
    try:
        importlib.import_module(name)
        return OK, f"Пакет {name}", "встановлено"
    except Exception:
        level = BAD if required else WARN
        return level, f"Пакет {name}", f"не встановлено. {hint}".strip()


def fix_all():
    """«Виправити все, що можна»: те, що програма здатна виправити сама, без питань. -> [(ok?, що зроблено)]."""
    out = []
    for folder in (QUEUE, DONE):
        if not folder.exists():
            try:
                folder.mkdir(parents=True)
                out.append((True, f"створено папку {folder.name}"))
            except OSError as e:
                out.append((False, f"папку {folder.name} не створено: {e}"))
    try:
        import library

        made = [d.name for d in (library.video_dir(create=False), library.music_dir(create=False)) if not d.exists()]
        library.video_dir(create=True)
        library.music_dir(create=True)
        if made:
            out.append((True, "створено папки: " + ", ".join(made)))
    except Exception as e:
        out.append((False, f"папки video/music: {e}"))
    try:
        import autostart

        removed = autostart.remove_stray()
        if removed:
            out.append((True, "прибрано зайву копію з «Автозавантаження»"))
    except Exception:
        pass
    try:
        import housekeeping

        n = housekeeping.clean_temp()
        if n:
            out.append((True, f"прибрано тимчасових файлів: {n}"))
    except Exception:
        pass
    try:
        import scheduler

        if not scheduler.is_running():
            scheduler.start_background()
            out.append((True, "запущено планувальник"))
    except Exception as e:
        out.append((False, f"планувальник не запустився: {e}"))
    try:
        A.put(**{})  # налаштування перечитуються й зберігаються вже виправленими (зайве — відкидається)
    except Exception:
        pass
    try:
        import media

        if not media.ffmpeg_path():
            out.append((False, "ffmpeg сама програма не встановить: виконай у терміналі winget install ffmpeg"))
    except Exception:
        pass
    if not botconfig.is_configured():
        out.append((False, "токен або канал не вказано: Налаштування → Канал і бот"))
    return out


def run_checks(check_network=True):
    """Повертає список (рівень, назва, пояснення)."""
    res = []

    try:
        import autostart

        stray = autostart.stray_files()
        if stray:
            res.append((BAD, "Автозапуск", "у «Автозавантаженні» лежить копія " + ", ".join(p.name for p in stray)
                        + ": вона не запускається й показує помилку при вході в Windows. "
                        "Натисни «Прибрати копію з автозавантаження» вище."))
        elif autostart.supported():
            res.append((OK, "Автозапуск", "увімкнено" if autostart.is_enabled() else "вимкнено"))
    except Exception:
        pass

    lost = missing_files()
    res.append((BAD, "Файли програми", "бракує: " + ", ".join(lost) + ". Скопіюй їх з останнього архіву оновлення.")
               if lost else (OK, "Файли програми", f"на місці всі {len(PROGRAM_FILES)}"))

    v = sys.version_info
    res.append(
        (OK if v >= (3, 10) else BAD, "Python", f"{v.major}.{v.minor}.{v.micro}"
         + ("" if v >= (3, 10) else " (потрібен 3.10 або новіший)"))
    )
    if "tgbot_lite" not in sys.modules:  # нова програма обходиться без aiogram
        res.append(_package("aiogram", True, "Виконай: python -m pip install aiogram"))
    res.append(_package("mutagen", True, "Виконай: python -m pip install mutagen"))
    res.append(_package("telethon", False, "Потрібен для відкладених постів і файлів понад 50 МБ."))
    res.append(_package("hachoir", False, "Потрібен, щоб відео з Telethon мало правильні розміри."))

    cred = botconfig.load()
    token_ok = botconfig.valid_token(cred["token"])
    channel_value, channel_err = botconfig.normalize_channel(cred["channel"])
    res.append(
        (OK if token_ok else BAD, "Токен бота",
         f"заповнено ({botconfig.mask(cred['token'])})" if token_ok
         else "не заповнено або має неправильний вигляд: Налаштування -> Бот і канал")
    )
    res.append(
        (OK if channel_value is not None else BAD, "Канал",
         f"{channel_value}" if channel_value is not None else f"{channel_err}: Налаштування -> Бот і канал")
    )
    sig = A.load()
    if not sig["sig_text"].strip():
        res.append((WARN, "Підпис під піснями", "порожній: пісні підуть без підпису"))
    elif not sig["sig_url"]:
        res.append((OK, "Підпис під піснями", f"«{sig['sig_text']}» (без посилання)"))
    else:
        res.append((OK, "Підпис під піснями", f"«{sig['sig_text']}» → {sig['sig_url']}"))

    for folder in (QUEUE, DONE):
        try:
            folder.mkdir(exist_ok=True)
            probe = folder / ".write_test"
            probe.write_text("x")
            probe.unlink()
            res.append((OK, f"Папка {folder.name}", "доступна для запису"))
        except OSError as e:
            res.append((BAD, f"Папка {folder.name}", f"немає доступу: {e}"))

    free = shutil.disk_usage(BASE).free
    gb = free / 1024 ** 3
    res.append(
        (OK if gb >= 5 else (WARN if gb >= 1 else BAD), "Місце на диску", f"вільно {gb:.1f} ГБ")
    )

    try:
        import media

        ff = media.ffmpeg_path()
        res.append(
            (OK if ff else WARN, "ffmpeg (стиснення відео)",
             "знайдено" if ff else "не знайдено. Встанови: winget install ffmpeg")
        )
    except Exception:
        pass

    try:
        import tg_schedule

        ok, msg = tg_schedule.status()
        res.append((OK if ok else WARN, "Telegram-акаунт (Telethon)", msg))
    except Exception as e:
        res.append((WARN, "Telegram-акаунт (Telethon)", f"недоступний: {e}"))

    try:
        import scheduler

        res.append(
            (OK if scheduler.is_running() else BAD, "Планувальник",
             "працює" if scheduler.is_running() else "не запущений")
        )
    except Exception as e:
        res.append((BAD, "Планувальник", str(e)))

    configured = token_ok and channel_value is not None
    if check_network and configured:
        try:
            res += asyncio.run(botconfig.check_online(cred["token"], channel_value))[0]
        except Exception as e:
            res.append((BAD, "Перевірка Telegram", f"не вдалася: {e}"))
    elif check_network:
        res.append((WARN, "Перевірка Telegram", "пропущена, поки не заповнені токен і канал"))
    return res


def deep_checks():
    """84. Глибша перевірка «одним кліком»: те, що справді ламається в роботі. -> [(рівень, назва, пояснення)]"""
    import tempfile
    import time
    from datetime import datetime, timedelta
    from pathlib import Path

    res = []
    try:  # ffmpeg справді працює і 8D робиться
        import media

        ff = media.ffmpeg_path()
        if ff:
            with tempfile.TemporaryDirectory() as tmp:
                src, out = Path(tmp) / "t.mp3", Path(tmp) / "t8d.mp3"
                r = media.run_ff([ff, "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-ac", "2",
                                  "-c:a", "libmp3lame", "-b:a", "128k", str(src)], 60)
                if r.returncode != 0 or not src.exists():
                    res.append((BAD, "ffmpeg у роботі", "не зміг створити пробний звук: " + (r.stderr or "")[-120:]))
                else:
                    t0 = time.time()
                    try:
                        media.make_8d(src, out, media.opts_8d(A.load()), timeout=60)
                        res.append((OK, "8D", f"робиться (пробний файл за {time.time() - t0:.1f} с)"))
                    except Exception as e:
                        res.append((BAD, "8D", f"не робиться: {str(e)[:160]}"))
    except Exception as e:
        res.append((WARN, "ffmpeg у роботі", str(e)[:160]))
    try:  # шрифти для картинок (питання дня, розклад тижня)
        import imagecards

        png = imagecards.question_card("Перевірка шрифту: Привіт, світ!", size=300)
        res.append((OK if png else WARN, "Картинки й шрифти", "малюються" if png else "не вдалося"))
    except Exception as e:
        res.append((WARN, "Картинки й шрифти", f"не малюються: {str(e)[:120]}"))
    try:  # черга
        from poster import list_queue
        from scheduler import get_error, get_schedule

        now = datetime.now()
        posts = list_queue()
        empty = [f.name for f in posts if not (f / "video.mp4").exists() and not any(f.glob("*.mp3"))]
        errs = [f.name for f in posts if get_error(f)]
        late = [f.name for f in posts if (get_schedule(f) or now) < now - timedelta(minutes=20)]
        if empty:
            res.append((BAD, "Черга", "пости без відео й пісень: " + ", ".join(empty[:6])))
        if errs:
            res.append((WARN, "Черга", "пости з помилкою відправки: " + ", ".join(errs[:6])))
        if late:
            res.append((WARN, "Черга", "час минув, а пост ще не вийшов: " + ", ".join(late[:6])
                        + " (програма була вимкнена або на паузі?)"))
        if not (empty or errs or late):
            res.append((OK, "Черга", f"постів: {len(posts)}, з ними все гаразд"))
        size = sum(p.stat().st_size for f in posts for p in f.glob("*") if p.is_file())
        free = shutil.disk_usage(BASE).free
        if size and free < size * 1.5:
            res.append((WARN, "Місце для черги", "вільного місця менше, ніж займає черга — стиснення відео може не вдатися"))
    except Exception as e:
        res.append((WARN, "Черга", f"не перевірено: {str(e)[:120]}"))
    try:
        st = A.load_state()
        drift = st.get("clock_drift")
        if drift is not None:
            res.append((OK if abs(drift) <= 120 else WARN, "Годинник ПК",
                        f"відстає/поспішає на {abs(int(drift))} с" + ("" if abs(drift) <= 120 else
                        " — пости вийдуть не вчасно: Параметри Windows → Час → «Синхронізувати»")))
        if st.get("paused") or A.load().get("paused"):
            res.append((WARN, "Пауза", "публікацію поставлено на паузу"))
    except Exception:
        pass
    try:
        import housekeeping

        copies = housekeeping.auto_backups()
        fresh = copies and copies[0][0] >= (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d")
        res.append((OK if fresh else WARN, "Щоденні копії налаштувань",
                    f"остання: {copies[0][0]}" if copies else "ще немає (з'явиться протягом дня)"))
    except Exception:
        pass
    try:
        import scheduler

        beat = scheduler._HEART.get("t")
        if beat and scheduler.is_running():
            age = time.time() - beat
            res.append((OK if age < 600 else BAD, "Планувальник живий",
                        "щойно перевіряв чергу" if age < 600 else f"не відповідає {int(age // 60)} хв"))
    except Exception:
        pass
    try:
        import json

        cred = json.loads((BASE / "credentials.json").read_text(encoding="utf-8"))
        import secretbox

        if secretbox.can_protect() and cred.get("token") and not cred.get("token_enc"):
            res.append((WARN, "Захист токена", "токен лежить відкрито — збережи його ще раз у налаштуваннях"))
        elif cred.get("token_enc"):
            res.append((OK, "Захист токена", "зашифрований"))
    except Exception:
        pass
    return res


def report_text(results):
    """Звіт перевірки текстом — щоб переслати тому, хто допомагає."""
    from datetime import datetime

    lines = [f"Music L.F. — перевірка {datetime.now():%d.%m.%Y %H:%M}", f"Python {sys.version.split()[0]}, {sys.platform}", ""]
    for level, name, detail in results:
        lines.append(f"[{ {OK: 'OK', WARN: 'УВАГА', BAD: 'ПРОБЛЕМА'}.get(level, level)}] {name}: {detail}")
    try:
        import secretbox

        return secretbox.mask("\n".join(lines))
    except Exception:
        return "\n".join(lines)


def _process_ram():
    """Скільки пам'яті займає програма (МБ) або None."""
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

            c = PMC()
            c.cb = ctypes.sizeof(PMC)
            h = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(c), c.cb):
                return c.WorkingSetSize / 1024 ** 2
            return None
        with open("/proc/self/status", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024
    except Exception:
        return None
    return None


def _total_ram():
    try:
        if sys.platform == "win32":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.ullTotalPhys / 1024 ** 3, m.dwMemoryLoad
        with open("/proc/meminfo", encoding="utf-8") as f:
            info = {ln.split(":")[0]: int(ln.split()[1]) for ln in f if ln.split()[1:2]}
        total = info["MemTotal"] / 1024 ** 2
        return total, round(100 - 100 * info.get("MemAvailable", 0) / info["MemTotal"])
    except Exception:
        return None


def _folder_mb(path):
    total = 0
    try:
        for p in path.rglob("*"):
            try:
                if p.is_file():
                    total += p.stat().st_size
            except OSError:
                pass
    except OSError:
        pass
    return total / 1024 ** 2


def resources():
    """12. Пам'ять, процесор, диск, кеші — [(назва, значення, підказка)] для «Системи»."""
    import media

    out = []
    ram = _process_ram()
    tot = _total_ram()
    if ram is not None:
        out.append(("Пам'ять програми", f"{ram:.0f} МБ",
                    f"з {tot[0]:.1f} ГБ; ПК зайнятий на {tot[1]}%" if tot else ""))
    load = None
    try:
        import power

        load = power._cpu_load(0.3) if sys.platform == "win32" else None
    except Exception:
        pass
    if load is None and hasattr(os, "getloadavg"):
        try:
            load = min(100.0, os.getloadavg()[0] * 100 / (os.cpu_count() or 1))
        except OSError:
            pass
    if load is not None:
        out.append(("Процесор зараз", f"{load:.0f}%", f"ядер: {os.cpu_count() or '?'}"))
    du = shutil.disk_usage(BASE)
    out.append(("Вільно на диску", f"{du.free / 1024 ** 3:.1f} ГБ", f"з {du.total / 1024 ** 3:.0f} ГБ"))
    out.append(("ffmpeg одночасно", str(media.FF_PARALLEL), "за кількістю ядер; довгі задачі — по одній"))
    enc = media.hw_encoder() if media.ffmpeg_path() else None
    out.append(("Стиснення відео", media.HW_NAMES.get(enc, "процесором"),
                "відеокарта — у рази швидше" if enc else "відеокарту, що вміє стискати, не знайдено"))
    caches = [("мініатюри", BASE / ".thumbs"), ("відео для Reels", BASE / "reels"), ("архів журналів", BASE / "logs")]
    for name, path in caches:
        if path.exists():
            out.append((f"Кеш: {name}", f"{_folder_mb(path):.0f} МБ", ""))
    cache = BASE / "cache.json"
    if cache.exists():
        out.append(("Кеш: дані файлів", f"{cache.stat().st_size / 1024 ** 2:.1f} МБ", "тривалість, теги, відбитки"))
    return out
