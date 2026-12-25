"""Прибирання й підготовка у фоні (раз при запуску і далі раз на кілька годин):

* кошик: те, що пролежало понад 7 днів, видаляється назавжди;
* тимчасові файли (недороблені 8D, перекодування, завантаження), старші за добу;
* архів опублікованих постів — якщо в налаштуваннях задано «зберігати N днів»;
* пісні постів, що вийдуть протягом доби, перевіряються наперед (справжній MP3?),
  щоб у момент публікації нічого не перекодовувалось і пост ішов вчасно.
"""
import json
import shutil
import time
from datetime import datetime, timedelta
from pathlib import Path

from applog import get_logger
from poster import BASE, DONE, list_queue

log = get_logger()

EVERY = 6 * 3600
_LAST = {"t": 0.0}
TEMP_GLOBS = ["temp_8d/*", "queue/*/*.tmp", "queue/*/*.tmp.mp3", "queue/*/*.fix.tmp.mp3", "queue/*/*.clean.tmp",
              "video/**/*.part", "music/**/*.part", "spotify/*.part",
              # недороблене після закриття посеред роботи (стиснення, перетворення в inbox)
              "video/**/*.tmp.*", "music/**/*.tmp.*", "video/**/*.tmp", "music/**/*.tmp", "queue/*/*.compressing.tmp.*", "done/*/*.compressing.tmp.*"]


def clean_temp(now=None):
    now = now or time.time()
    n = 0
    for pattern in TEMP_GLOBS:
        for p in BASE.glob(pattern):
            try:
                if p.is_file() and now - p.stat().st_mtime > 86400:
                    p.unlink()
                    n += 1
            except OSError:
                pass
    return n


def clean_archive(days, now=None):
    """Видаляє з архіву done пости, старші за days днів (0 — нічого не видаляти)."""
    if not days or not DONE.is_dir():
        return 0
    edge = (now or datetime.now()) - timedelta(days=days)
    n = 0
    for d in DONE.iterdir():
        try:
            if d.is_dir() and datetime.fromtimestamp(d.stat().st_mtime) < edge:
                shutil.rmtree(d)
                n += 1
        except OSError:
            pass
    return n


LOG_ARCHIVE = BASE / "logs"


def pack_logs(now=None):
    """9. Старі копії журналу (panel.log.1, launcher.log.2…), старші за годину, — у zip за місяць
    (logs/logs-РРРР-ММ.zip): займають у 10 разів менше, а прочитати можна будь-коли. -> скільки."""
    import zipfile

    now = now or time.time()
    n = 0
    for p in sorted(BASE.glob("*.log.*")):
        try:
            st = p.stat()
            if now - st.st_mtime < 3600 or p.suffix == ".zip":
                continue
            LOG_ARCHIVE.mkdir(exist_ok=True)
            month = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m")
            arc = f"{datetime.fromtimestamp(st.st_mtime):%Y-%m-%d_%H%M%S}_{p.name}"
            with zipfile.ZipFile(LOG_ARCHIVE / f"logs-{month}.zip", "a", compression=zipfile.ZIP_DEFLATED) as z:
                if arc not in z.namelist():
                    z.write(p, arc)
            p.unlink()
            n += 1
        except (OSError, zipfile.BadZipFile) as e:
            log.warning("Журнал у zip (%s): %s", p.name, e)
    return n


def clean_logs(days, now=None):
    """Старі журнали: копії (panel.log.1…) і місячні zip, старші за days днів, — геть. -> скільки."""
    now = now or time.time()
    n = 0
    for p in list(BASE.glob("*.log.*")) + list(LOG_ARCHIVE.glob("logs-*.zip")):
        try:
            if now - p.stat().st_mtime > days * 86400:
                p.unlink()
                n += 1
        except OSError:
            pass
    return n


def drop_archive_videos(days, now=None):
    """10. Великі відео опублікованих постів, старших за days днів, — геть (пісні, підпис, паспорт і
    статистика лишаються). 0 — ніколи. -> скільки МБ звільнено."""
    if not days:
        return 0
    now = now or datetime.now()
    freed = 0
    for f in (DONE.iterdir() if DONE.exists() else []):
        try:
            dt = datetime.strptime(f.name[:19], "%Y-%m-%d_%H-%M-%S")
        except ValueError:
            continue
        if now - dt < timedelta(days=days):
            continue
        here = 0
        for v in list(f.glob("*.mp4")) + list(f.glob(".*.mp4")):
            try:
                size = v.stat().st_size
                v.unlink()
                here += size
            except OSError:
                pass
        if here:
            (f / ".video_dropped").write_text(now.strftime("%Y-%m-%d"), encoding="utf-8")
            freed += here
    return round(freed / 1024 ** 2)


def thumbs_ahead(limit=40):
    """3. Мініатюри обкладинок для карток черги — наперед, у фоні (сторінка «Черга» відкривається швидше)."""
    import tagger

    n = 0
    for f in list_queue()[:limit]:
        songs = sorted(f.glob("*.mp3"))
        if songs and tagger.thumb_file(songs[0]) is not None:
            n += 1
    try:
        import queue_extras

        for f in list_queue()[:limit]:
            queue_extras.cover_uri(f)  # і маленькі копії для карток — у пам'ять
    except Exception:
        pass
    return 0  # у звіт не пишемо: це тихе підготування


ARCH_MARK = ".compressed"  # у папці поста в done/: відео вже стиснуте
ARCH_PER_RUN = 3  # за один раз — не більше стількох відео (решта наступного разу)


def compress_archive(days, now=None):
    """Відео постів в архіві done/, старших за days днів, стискаються сильніше (CRF 32): архів займає менше.
    Кожне — один раз; за прохід не більше ARCH_PER_RUN. -> скільки МБ звільнено."""
    if not days:
        return 0
    import media

    if not media.ffmpeg_path():
        return 0
    now = now or time.time()
    freed = 0
    done = 0
    for folder in sorted(DONE.iterdir()) if DONE.exists() else []:
        video = folder / "video.mp4"
        if done >= ARCH_PER_RUN or not folder.is_dir() or not video.exists() or (folder / ARCH_MARK).exists():
            continue
        try:
            if now - folder.stat().st_mtime < days * 86400:
                continue
            old, new = media.compress_video(video, crf=32)
            freed += max(0, old - new)
            (folder / ARCH_MARK).write_text("", encoding="utf-8")
            done += 1
        except Exception as e:
            log.warning("Стиснення архіву %s: %s", folder.name, e)
            (folder / ARCH_MARK).write_text("помилка", encoding="utf-8")
    return round(freed / 1024 ** 2)


def precheck_songs(hours=24, now=None):
    """Наперед перевіряє (і за потреби перекодовує) пісні постів, що вийдуть найближчим часом."""
    import audiofix
    from scheduler import get_schedule

    now = now or datetime.now()
    n = 0
    for f in list_queue():
        dt = get_schedule(f)
        if dt is None or dt > now + timedelta(hours=hours) or dt <= now + timedelta(minutes=15):
            continue  # зовсім близькі пости не чіпаємо: їх перевірить сама відправка, а папка має бути вільна
        for song in f.glob("*.mp3"):
            done, _ = audiofix.ensure(song)
            n += bool(done)
    return n


def daily_check(now=None):
    """Самоперевірка раз на день (без мережі): підсумок у журнал, а якщо щось зламано —
    одне повідомлення адмінам у боті."""
    import appsettings as A

    now = now or datetime.now()
    day = now.strftime("%Y-%m-%d")
    if A.load_state().get("diag_day") == day:
        return None
    A.put_state(diag_day=day)
    import diagnostics

    res = diagnostics.run_checks(check_network=False)
    bad = [(name, text) for level, name, text in res if level == diagnostics.BAD]
    warn = [name for level, name, _ in res if level == diagnostics.WARN]
    log.info("Самоперевірка: усього %s, проблем %s, попереджень %s%s", len(res), len(bad), len(warn),
             (" — " + "; ".join(f"{n}: {t}" for n, t in bad)) if bad else "")
    if bad:
        try:
            from scheduler import notify

            notify("🩺 Щоденна самоперевірка знайшла проблеми:\n" + "\n".join(f"❌ {n}: {t}" for n, t in bad[:6])
                   + "\nДеталі: Налаштування -> Система -> Перевірити все.")
        except Exception as e:
            log.warning("Самоперевірка: не вдалося сповістити: %s", e)
    return res


AUTO_BACKUP_KEEP = 7


def auto_backup_dir():
    return BASE / "backups" / "auto"


def auto_backup(today=None):
    """13. Раз на день — копія налаштувань (без токена: він у credentials.json). Тримаємо останні 7."""
    import appsettings as A

    day = (today or datetime.now()).strftime("%Y-%m-%d")
    d = auto_backup_dir()
    target = d / f"settings_{day}.json"
    if target.exists():
        return 0
    src = BASE / "settings.json"
    if not src.exists():
        return 0
    d.mkdir(parents=True, exist_ok=True)
    data = A.load()  # уже перевірені значення — копія завжди «здорова»
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    for old in sorted(d.glob("settings_*.json"))[:-AUTO_BACKUP_KEEP]:
        old.unlink(missing_ok=True)
    return 1


CLOUD_KEEP = 7


def cloud_dirs():
    """85. Папки хмар, що синхронізуються на цьому ПК: [(назва, шлях)] — OneDrive, Google Диск, Dropbox, iCloud."""
    import os
    from pathlib import Path

    home = Path.home()
    cands = [("OneDrive", os.environ.get("OneDrive")), ("OneDrive", os.environ.get("OneDriveConsumer")),
             ("Google Диск", str(home / "Google Drive")), ("Google Диск", str(home / "My Drive")),
             ("Google Диск", "G:\\My Drive"), ("Google Диск", "G:\\Мій диск"),
             ("Dropbox", str(home / "Dropbox")), ("iCloud", str(home / "iCloudDrive"))]
    out, seen = [], set()
    for name, p in cands:
        if p and Path(p).is_dir() and str(Path(p)) not in seen:
            seen.add(str(Path(p)))
            out.append((name, Path(p)))
    return out


def cloud_backup(settings=None, today=None):
    """85. Раз на день — повна копія (без токена й ключів) у хмарну папку: <хмара>/MusicLF. Останні 7."""
    import appsettings as A
    from pathlib import Path

    s = settings or A.load()
    root = str(s.get("cloud_dir") or "").strip()
    if not s.get("cloud_on") or not root or not Path(root).is_dir():
        return 0
    day = (today or datetime.now()).strftime("%Y-%m-%d")
    d = Path(root) / "MusicLF"
    target = d / f"musiclf-backup-{day}.zip"
    if target.exists():
        return 0
    import backup
    from fsutil import atomic_write_bytes

    data, _ = backup.build(False)  # без токена: хмара — чужий сервер
    d.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(target, data)
    for old in sorted(d.glob("musiclf-backup-*.zip"))[:-CLOUD_KEEP]:
        old.unlink(missing_ok=True)
    A.put_state(cloud_last=day)
    return 1


def auto_backups():
    """[(дата «РРРР-ММ-ДД», шлях)] від найновішої."""
    d = auto_backup_dir()
    if not d.exists():
        return []
    return [(p.stem.split("_", 1)[1], p) for p in sorted(d.glob("settings_*.json"), reverse=True)]


def restore_backup(path):
    import appsettings as A

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    clean = A.sanitize(data)
    return A.put(**{k: v for k, v in clean.items() if k in data})


def _refresh_views():
    """51. Перегляди свіжих постів (через Telegram-акаунт; без нього — нічого)."""
    try:
        import tg_schedule

        if not tg_schedule.status()[0]:
            return 0
    except Exception:
        return 0
    import insights

    done = insights.refresh()[0]
    try:  # 97: вдалі пари — у пам'ять «Пакетно»
        import appsettings as A

        s = A.load()
        insights.learn_pairs(channel_artist=s.get("tag_artist", "") if s.get("tag_artist_on") else "")
    except Exception:
        pass
    return done


def check_clock(fetch=None):
    """22. Годинник ПК: порівнюємо з часом сервера Telegram раз на день. -> розбіжність у секундах або None."""
    import appsettings as A

    st = A.load_state()
    day = datetime.now().strftime("%Y-%m-%d")
    if st.get("clock_day") == day and fetch is None:
        return st.get("clock_drift")
    try:
        if fetch is None:
            import urllib.request

            req = urllib.request.Request("https://api.telegram.org", method="HEAD")
            with urllib.request.urlopen(req, timeout=10) as r:
                header = r.headers.get("Date")
        else:
            header = fetch()
        from email.utils import parsedate_to_datetime

        server = parsedate_to_datetime(header)
        drift = round((datetime.now(server.tzinfo) - server).total_seconds())
    except Exception:
        if fetch is None:
            A.put_state(clock_day=day)  # немає зв'язку — спробуємо завтра, а не щогодини
        return None
    A.put_state(clock_day=day, clock_drift=drift)
    return drift


def run(settings, force=False):
    """Усе прибирання. Викликає планувальник; частіше ніж раз на EVERY секунд нічого не робить."""
    if not force and time.monotonic() - _LAST["t"] < EVERY and _LAST["t"]:
        return None
    _LAST["t"] = time.monotonic()
    report = {}
    try:
        import power

        battery = bool(power.polite_wait())  # від батареї або ПК зайнятий (гра, повний екран) — лише легке
    except Exception:
        battery = False
    heavy = {"пісні наперед", "архів", "стиснення архіву, МБ", "логотип наперед", "настрій файлів"}
    for name, fn in (
        ("кошик", lambda: __import__("trash").purge()),
        ("тимчасові", clean_temp),
        ("архів", lambda: clean_archive(settings["archive_keep_days"])),
        ("пісні наперед", precheck_songs),
        ("журнали в zip", pack_logs),
        ("старі журнали", lambda: clean_logs(int(settings.get("log_keep_days", 30) or 30))),
        ("відео з архіву, МБ", lambda: drop_archive_videos(int(settings.get("archive_video_days", 0) or 0))),
        ("мініатюри", thumbs_ahead),
        ("настрій файлів", lambda: __import__("mood").analyze_ahead() if settings.get("mood_match", True) else 0),
        ("стиснення архіву, МБ", lambda: compress_archive(int(settings.get("archive_compress_days", 0) or 0))),
        ("самоперевірка", lambda: "зроблено" if daily_check() is not None else 0),
        ("копія налаштувань", auto_backup),
        ("копія в хмару", lambda: cloud_backup(settings)),
        ("логотип наперед", lambda: __import__("videotools").logo_ahead(settings)),
        ("перегляди", _refresh_views),
        ("годинник", lambda: 0 if check_clock() is None else 0),
    ):
        if battery and name in heavy and not force:  # від батареї — лише легке; важке зробимо на зарядці
            continue
        try:
            report[name] = fn()
        except Exception as e:
            log.warning("Прибирання (%s): %s", name, e)
    if any(report.values()):
        log.info("Прибирання: %s", ", ".join(f"{k}: {v}" for k, v in report.items() if v))
    return report
