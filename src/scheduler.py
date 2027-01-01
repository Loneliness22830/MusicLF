"""Планувальник публікацій.

Час публікації кожного поста зберігається у файлі schedule.txt всередині
його папки (queue/001/schedule.txt). Фоновий потік раз на 30 секунд
перевіряє чергу й публікує пости, час яких настав.

Працює, поки відкрита панель (чорне вікно) і ноутбук не спить.
Налаштування (пауза, сповіщення, «не давати засинати») читає з settings.json.
"""
import asyncio
import os
import shutil
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import appsettings as A
import botconfig
from applog import get_logger
from fsutil import atomic_write_text
from poster import BASE, QUEUE, list_queue
from queueutil import QUEUE_LOCK, claim, next_free_name, release
from sender import post_folder
import frame

log = get_logger()

SCHEDULE_FILE = "schedule.txt"
ERROR_FILE = "last_error.txt"
FMT = "%Y-%m-%d %H:%M"

CHECK_EVERY = 30  # секунд між перевірками черги
THREAD_NAME = "mlf-scheduler"
ADS_EVERY = 15  # секунд між перевірками реклами
ADS_THREAD = "mlf-ads"


class SendError(Exception):
    def __init__(self, message, folder=None):
        super().__init__(message)
        self.folder = folder  # папка, у яку повернули пост після помилки


# ---------- налаштування з settings.json ----------
def read_settings():
    return A.load()


# ---------- сповіщення в Telegram (через бота) ----------
def notify(text, force=False, buttons=None):
    """Надсилає повідомлення власнику. Повертає (успіх, пояснення).
    У «тихі години» повідомлення приходить без звуку."""
    s = read_settings()
    chat = s["notify_chat_id"].strip()
    if not chat:
        return False, "не вказано Chat ID"
    if not (force or s["notify"]):
        return False, "сповіщення вимкнені"
    silent = (not force) and A.in_quiet_hours(s)
    if silent and s.get("night_digest"):  # уночі — не будимо, а збираємо до ранку
        with A._LOCK:  # кілька потоків можуть писати одночасно — жодне повідомлення не має загубитись
            night = list(A.load_state().get("night_msgs") or [])
            night.append(f"{datetime.now():%H:%M} {text}")
            A.put_state(night_msgs=night[-40:])
        return True, "відкладено до ранку"
    if not botconfig.is_configured():
        return False, f"{botconfig.problem()} (Налаштування -> Бот і канал)"
    try:
        import tgrun

        target = int(chat) if chat.lstrip("-").isdigit() else chat

        async def _go():
            bot = tgrun.bot()
            try:
                kw = {}
                if buttons:  # кнопки під повідомленням: [[(текст, callback)]]
                    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

                    kw["reply_markup"] = InlineKeyboardMarkup(inline_keyboard=[
                        [InlineKeyboardButton(text=t, callback_data=d) for t, d in row] for row in buttons])
                await bot.send_message(target, text, disable_notification=silent, **kw)
            finally:
                await bot.session.close()

        tgrun.run(_go)
        return True, "надіслано"
    except Exception as e:
        log.warning("Не вдалося надіслати сповіщення: %s", e)
        return False, str(e) or type(e).__name__


def flush_night(settings=None):
    """Щойно тихі години закінчились — одне повідомлення з усім, що зібралось за ніч."""
    s = settings or read_settings()
    msgs = A.load_state().get("night_msgs") or []
    if not msgs or A.in_quiet_hours(s):
        return False
    text = "🌙 Поки ти спав(ла):\n\n" + "\n\n".join(msgs[-20:])
    if len(msgs) > 20:
        text += f"\n\n…і ще {len(msgs) - 20} старіших."
    ok, _ = notify(text[:3900], force=True)
    if ok:
        with A._LOCK:  # прибираємо лише надіслане: те, що додалось за цей час, лишається
            rest = list(A.load_state().get("night_msgs") or [])[len(msgs):]
            A.put_state(night_msgs=rest)
    return ok


def notify_test():
    return notify("🔔 Тестове сповіщення від Music L.F.: усе працює.", force=True)


# ---------- не давати Windows засинати ----------
def _keep_awake(on):
    if os.name != "nt":
        return
    try:
        import ctypes

        ES_CONTINUOUS = 0x80000000
        ES_SYSTEM_REQUIRED = 0x00000001
        flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0)
        ctypes.windll.kernel32.SetThreadExecutionState(flags)
    except Exception:
        pass


# ---------- розклад окремого поста ----------
_SCHED_CACHE = {}  # 4. шлях -> (mtime_ns, розмір, дата): файл розкладу читається раз, далі лише stat


@frame.once()
def get_schedule(folder):
    p = Path(folder) / SCHEDULE_FILE
    if frame.has(folder, SCHEDULE_FILE) is False:
        return None
    try:
        st = p.stat()
    except OSError:
        _SCHED_CACHE.pop(str(p), None)
        return None
    key = (st.st_mtime_ns, st.st_size, st.st_ino)
    hit = _SCHED_CACHE.get(str(p))
    if hit and hit[0] == key:
        return hit[1]
    try:
        dt = datetime.strptime(p.read_text(encoding="utf-8").strip(), FMT)
    except Exception:
        dt = None
    if len(_SCHED_CACHE) > 5000:
        _SCHED_CACHE.clear()
    _SCHED_CACHE[str(p)] = (key, dt)
    return dt


ATTEMPTS_FILE = "attempts.txt"
BACKOFF = [1, 5, 15, 30, 60]  # хв: перший повтор швидко (зв'язок міг зникнути на мить), далі рідше


def retry_delay(tries, retry_minutes):
    """Через скільки хвилин повторити: 1 → 5 → 15 → 30 → 60, але не довше за «Повтор після помилки»
    (якщо там більше 15 хв — тоді й до нього)."""
    step = BACKOFF[min(max(tries, 1), len(BACKOFF)) - 1]
    return min(step, max(int(retry_minutes or 15), 1))


def _bump_attempts(folder):
    try:
        return int((folder / ATTEMPTS_FILE).read_text(encoding="utf-8").strip() or 0) + 1
    except (OSError, ValueError):
        return 1


def _set_attempts(folder, n):
    try:
        atomic_write_text(folder / ATTEMPTS_FILE, str(int(n)))
    except OSError:
        pass


def _note_token(err):
    """Telegram перестав приймати токен — панель покаже це червоним (і скаже, що робити)."""
    bad = "Unauthorized" in err or "401" in err
    try:
        if bool(A.load_state().get("token_bad")) != bad:
            A.put_state(token_bad=bad)
    except Exception:
        pass


def set_schedule(folder, dt):
    """Повертає False, якщо папки вже немає (раніше тут створювалась порожня
    папка-«привид», яка потім вічно падала з помилкою)."""
    if not folder.is_dir():
        return False
    atomic_write_text(folder / SCHEDULE_FILE, dt.strftime(FMT))
    try:  # одразу в кеш: два записи за ту саму мить годинника файлової системи не сплутаються
        st_ = (Path(folder) / SCHEDULE_FILE).stat()
        _SCHED_CACHE[str(Path(folder) / SCHEDULE_FILE)] = ((st_.st_mtime_ns, st_.st_size, st_.st_ino),
                                                           datetime.strptime(dt.strftime(FMT), FMT))
    except OSError:
        pass
    (folder / ERROR_FILE).unlink(missing_ok=True)
    (folder / ATTEMPTS_FILE).unlink(missing_ok=True)
    import passport

    passport.add(folder, f"час публікації: {dt:%d.%m %H:%M}")
    _WAKE.set()  # цикл перевірить чергу одразу
    return True


def clear_schedule(folder):
    (folder / SCHEDULE_FILE).unlink(missing_ok=True)
    (folder / ERROR_FILE).unlink(missing_ok=True)


def get_error(folder):
    if frame.has(folder, ERROR_FILE) is False:
        return None
    try:
        return (folder / ERROR_FILE).read_text(encoding="utf-8").strip() or None
    except Exception:
        return None


def scheduled_times(include_tg=True):
    """Зайнятий час: пости черги, а також відкладені прямо в Telegram (щоб нові пости
    не ставали на той самий час)."""
    result = set()
    for f in list_queue():
        dt = get_schedule(f)
        if dt:
            result.add(dt)
    if include_tg:
        try:
            import tg_schedule

            result |= {dt for _, dt, _ in tg_schedule.list_scheduled() if dt}
        except Exception:
            pass
    return result


# ---------- спільні дії над чергою (панель і чат з ботом) ----------
def swap_posts(a, b):
    """Міняє два пости місцями. Часові слоти лишаються на місці: новий сусід
    отримує час попереднього. Повертає False, якщо черга вже змінилась."""
    from queueutil import QUEUE_LOCK

    with QUEUE_LOCK:
        if not (a.is_dir() and b.is_dir()):
            return False
        sa, sb = get_schedule(a), get_schedule(b)
        for folder, new in ((a, sb), (b, sa)):
            if new:
                set_schedule(folder, new)
            else:
                clear_schedule(folder)
        tmp = a.with_name("tmp_swap")
        a.rename(tmp)
        b.rename(a)
        tmp.rename(b)
        return True


def delete_post(folder, forever=False, renumber=True, fallback_forever=True):
    """Прибирає пост із черги (у кошик на 7 днів; forever=True — назавжди) і перенумеровує чергу
    (renumber=False — якщо постів багато: тоді один раз у кінці)."""
    from queueutil import QUEUE_LOCK, renumber_queue

    with QUEUE_LOCK:
        if not folder.is_dir():
            return False
        if forever:
            shutil.rmtree(folder)
        else:
            try:
                import trash

                slot = trash.put_post(folder)
            except Exception as e:  # для підтвердженої дії з бота не видаляємо назавжди без згоди
                if not fallback_forever:
                    log.warning("Кошик недоступний, пост %s не видалено: %s",folder.name,e)
                    return False
                log.warning("Кошик: %s; пост %s видалено назавжди", e, folder.name)
                shutil.rmtree(folder, ignore_errors=True)
                slot = None
            if renumber:
                renumber_queue()
            return slot or True  # місце в кошику — щоб можна було «Скасувати»
        renumber_queue()
        return True


def shift_schedules(minutes, now=None):
    """Зсуває час усіх запланованих постів черги на minutes (може бути від'ємним).
    Пости, які після зсуву опинилися б у минулому, не чіпає (інакше вони одразу
    вийшли б у канал). Повертає (скільки зсунуто, скільки пропущено)."""
    now = now or datetime.now()
    moved = skipped = 0
    for f in list_queue():
        dt = get_schedule(f)
        if not dt:
            continue
        new = dt + timedelta(minutes=minutes)
        if new <= now:
            skipped += 1
            continue
        if set_schedule(f, new):
            moved += 1
    return moved, skipped


# ---------- безпечна відправка ----------
_next_free_name = next_free_name  # стара назва, щоб нічого не зламати


def send_folder(folder, due_before=None, on_step=None, expected_uid=None, expected_target=None):
    """Публікує пост. Спочатку папка перейменовується в sending_*, щоб її не
    зачепила перенумерація й щоб її не взяв удруге інший процес.

    due_before: якщо задано, пост публікується лише тоді, коли його час
    (перевірений уже під блокуванням) не пізніший за due_before. Так
    планувальник не опублікує інший пост, якщо черга щойно перенумерувалась."""
    with QUEUE_LOCK:
        if not folder.exists():
            raise SendError("пост змінив номер або вже опублікований, онови сторінку")
        if expected_uid is not None:
            from queueutil import post_uid
            # Під тим самим замком, що claim(): номер міг змінитись після натискання.
            if post_uid(folder) != expected_uid:
                raise SendError("пост змінився, відкрий його картку повторно")
        if expected_target is not None:
            from queueutil import get_target
            if get_target(folder) != expected_target:
                raise SendError("канал поста змінився, відкрий його картку повторно")
        if due_before is not None:
            dt = get_schedule(folder)
            if dt is None or dt > due_before:
                raise SendError("час цього поста змінився")
        try:
            claimed = claim(folder)
        except OSError as e:
            raise SendError(f"не вдалося почати відправку ({e})")

    try:
        asyncio.run(post_folder(claimed, on_step=on_step))
    except Exception as e:
        if not claimed.exists():
            # папка вже в done/: пост вийшов, збій стався на останньому кроці
            log.warning("Пост %s опубліковано, але з попередженням: %s", folder.name, e)
            return
        raise SendError(str(e), release(claimed)) from e


def recover_stuck():
    """Якщо програму закрили посеред відправки, повертає такі пости в чергу."""
    with QUEUE_LOCK:
        for p in sorted(QUEUE.glob("sending_*")):
            if p.is_dir():
                release(p)


# ---------- нагадування, що пости закінчуються ----------
LOW_STOCK_REPEAT = timedelta(hours=12)
_last_low_notice = None


def coverage_end():
    """Час останнього запланованого поста (локально + Telegram) або None."""
    times = scheduled_times()  # уже разом із відкладеними в Telegram
    return max(times) if times else None


def _check_low_stock(settings):
    global _last_low_notice
    hours = settings["low_stock_hours"]
    if hours <= 0 or not settings["notify"]:
        return
    now = datetime.now()
    if _last_low_notice and now - _last_low_notice < LOW_STOCK_REPEAT:
        return
    end = coverage_end()
    if end is not None and end - now >= timedelta(hours=hours):
        return
    if end is None:
        text = "⚠️ Запланованих постів немає. Додай нові пости й призначи їм час."
    else:
        text = f"⚠️ Запас постів закінчується: останній вийде {end:%d.%m %H:%M}. Час додати нові."
    try:  # 42: одразу підказати, що з папок ще можна скласти
        import library

        n = len(library.week_plan(settings, days=7))
        if n:
            text += f"\nЗ файлів у папках можна скласти {n} пост(ів) на тиждень — /plan."
    except Exception:
        pass
    ok, _ = notify(text)
    if ok:
        _last_low_notice = now


# ---------- місце на диску ----------
_last_disk_notice = None


def _check_disk(settings):
    global _last_disk_notice
    limit = settings["disk_warn_gb"]
    if limit <= 0 or not settings["notify"]:
        return
    now = datetime.now()
    if _last_disk_notice and now - _last_disk_notice < LOW_STOCK_REPEAT:
        return
    free = shutil.disk_usage(BASE).free / 1024 ** 3
    if free >= limit:
        return
    ok, _ = notify(f"💽 Мало місця на диску: вільно {free:.1f} ГБ (поріг {limit} ГБ).")
    if ok:
        _last_disk_notice = now


# ---------- ранковий дайджест ----------
DIGEST_WINDOW = timedelta(hours=3)  # після цього часу дайджест уже не надсилається


def build_digest(now=None):
    """Текст дайджесту: що вийде сьогодні й на скільки вистачить запасу."""
    now = now or datetime.now()
    today = now.date()
    items = []
    for f in list_queue():
        dt = get_schedule(f)
        if dt and dt.date() == today:
            items.append((dt, "панель" + _digest_what(f)))
    try:
        import tg_schedule

        for _, dt, _ids in tg_schedule.list_scheduled():
            if dt.date() == today:
                items.append((dt, "Telegram"))
    except Exception:
        pass
    items.sort()
    lines = [f"☀️ План на {today:%d.%m}:"]
    if items:
        lines += [f"• {dt:%H:%M} ({via})" for dt, via in items]
    else:
        lines.append("На сьогодні постів не заплановано.")
    end = coverage_end()
    if end is None:
        lines.append("⚠️ Запасу постів немає.")
    else:
        lines.append(f"Запас постів: до {end:%d.%m %H:%M}.")
    lines.append(f"У черзі: {len(list_queue())}.")
    try:  # 63: як зайшли вчорашні пости (якщо перегляди відомі)
        import insights
        import stats as _stats

        y0 = datetime.combine(today - timedelta(days=1), datetime.min.time())
        ys = [(p, v) for p, v in insights.with_views(_stats.published_posts()) if y0 <= p["dt"] < y0 + timedelta(days=1)]
        if ys:
            best = max(ys, key=lambda r: r[1])
            lines.append(f"👁 Учора: {sum(v for _, v in ys)} переглядів, найкращий — {best[0]['dt']:%H:%M} "
                         f"({best[1]}).")
    except Exception:
        pass
    try:
        import queue_extras

        attention = [(icon, text) for icon, text, tone in queue_extras.todo(A.load(), now) if tone in ("bad", "warn")]
    except Exception:
        attention = []
    if attention:
        lines.append("")
        lines.append("Варто глянути:")
        lines += [f"{icon} {text}" for icon, text in attention[:5]]
    return "\n".join(lines)


def _digest_what(folder):
    """« · Виконавець — Назва · 🧪» для рядка дайджесту."""
    bits = []
    try:
        import stats

        what = stats.summary(folder)
        if what:
            bits.append(what if len(what) <= 60 else what[:57] + "…")
    except Exception:
        pass
    try:
        from queueutil import get_target

        if get_target(folder) == "test":
            bits.append("🧪 тест")
    except Exception:
        pass
    return "".join(" · " + b for b in bits)


def send_digest_now():
    """Тестове надсилання дайджесту (з кнопки в налаштуваннях)."""
    return notify(build_digest(), force=True)


def _check_digest(settings):
    if not (settings["digest_enabled"] and settings["notify"]):
        return
    now = datetime.now()
    today = now.date().isoformat()
    if A.load_state().get("digest_day") == today:
        return
    at = datetime.combine(now.date(), A.parse_time(settings["digest_time"]))
    if now < at or now - at > DIGEST_WINDOW:
        return
    A.put_state(digest_day=today)  # позначаємо одразу: помилка не має повторюватись щополовини хвилини
    ok, msg = notify(build_digest())
    if not ok:
        log.warning("Не вдалося надіслати дайджест: %s", msg)


# ---------- денний ліміт ----------
_limit_notified = None


def _limit_reached(settings):
    limit = settings["daily_limit"]
    return limit > 0 and A.today_count() >= limit


def _note_limit(settings):
    global _limit_notified
    today = datetime.now().date()
    if _limit_notified == today:
        return
    _limit_notified = today
    msg = f"Денний ліміт ({settings['daily_limit']}) досягнуто: решта постів вийде завтра."
    log.info(msg)
    if settings["notify_on_error"]:
        notify("⏸ " + msg)


_OFFLINE = {"since": None}


def online(host="api.telegram.org", timeout=4):
    """Чи є зв'язок із Telegram. Без нього публікацію не починаємо — чекаємо, а не падаємо з помилкою."""
    import socket

    try:
        with socket.create_connection((host, 443), timeout=timeout):
            pass
    except OSError:
        return False
    if _OFFLINE["since"]:
        log.info("Зв'язок із Telegram відновився (не було з %s)", _OFFLINE["since"].strftime("%H:%M"))
        _OFFLINE["since"] = None
    return True


def _note_offline():
    if not _OFFLINE["since"]:
        _OFFLINE["since"] = datetime.now()
        log.warning("Немає зв'язку з Telegram — пости чекають, публікація почнеться, щойно з'явиться інтернет")


def _pause_expiry(settings, now=None):
    """«Пауза на сьогодні»: наступного дня публікація вмикається сама."""
    until = settings.get("paused_until") or ""
    if settings.get("paused") and until and (now or datetime.now()).strftime("%Y-%m-%d") > until:
        settings = A.put(paused=False, paused_until="")
        log.info("Пауза на день закінчилась — публікацію відновлено")
        notify("▶️ Пауза на сьогодні закінчилась — публікацію відновлено.")
    return settings


def pause_today(now=None):
    """Пауза до кінця сьогоднішнього дня."""
    return A.put(paused=True, paused_until=(now or datetime.now()).strftime("%Y-%m-%d"))


# ---------- фоновий потік ----------
def _job_busy(folder):
    """Відео поста саме стискається у фоні — почекати, щоб не надіслати півфайлу."""
    try:
        import jobs

        return jobs.busy_prefix(":" + folder.name)
    except Exception:
        return False


def _due_posts(now):
    due = []
    for f in list_queue():
        dt = get_schedule(f)
        if dt and dt <= now and not _job_busy(f):
            due.append((dt, f))
    due.sort(key=lambda x: x[0])
    return due


def _loop():
    log.info("Планувальник запущено")
    recover_stuck()
    try:
        import jobs

        jobs.resume_pending()  # стиснення, перерване закриттям програми, — продовжуємо
    except Exception as e:
        log.warning("Продовження фонових задач: %s", e)
    settings = read_settings()
    while True:
        heartbeat()
        try:
            settings = _pause_expiry(read_settings())
            _keep_awake(settings["keep_awake"])
        except Exception as e:  # жодна помилка не має зупинити планувальник
            log.exception("Планувальник: не вдалося прочитати налаштування: %s", e)
        try:
            # на паузі або без токена нічого не публікуємо
            while not settings["paused"] and botconfig.is_configured():
                due = _due_posts(datetime.now())
                if not due:
                    break
                if _limit_reached(settings):
                    _note_limit(settings)
                    break
                if not online():
                    _note_offline()
                    break
                _, folder = due[0]
                name = folder.name
                from queueutil import get_target

                is_test = get_target(folder) == "test"
                try:
                    send_folder(folder, due_before=datetime.now())
                except SendError as e:
                    if e.folder is None:
                        log.warning("Пост %s не вдалося взяти у відправку: %s", name, e)
                        break
                    log.error("Не вдалося опублікувати пост %s: %s", name, e)
                    tries = _bump_attempts(e.folder)
                    minutes = retry_delay(tries, settings["retry_minutes"])
                    set_schedule(e.folder, datetime.now() + timedelta(minutes=minutes))
                    _set_attempts(e.folder, tries)  # set_schedule їх скидає — записуємо знову
                    atomic_write_text(
                        e.folder / ERROR_FILE, f"{datetime.now():%d.%m %H:%M} — {e}"
                    )
                    import passport

                    passport.add(e.folder, f"не вийшов (спроба {tries}): {str(e)[:160]}")
                    _note_token(str(e))
                    if settings["notify_on_error"]:
                        try:
                            from queueutil import post_uid as _uid

                            _btn = [[("🔁 Спробувати зараз", f"er:now:{_uid(e.folder)}"),
                                     ("🗓 На завтра", f"er:tmr:{_uid(e.folder)}")]]
                        except Exception:
                            _btn = None
                        notify(f"❌ Не вдалося опублікувати пост {name}: {e}. Повтор через {minutes} хв.", buttons=_btn)
                else:
                    _note_token("")
                    if not is_test:  # тестові пости не рахуються в денний ліміт
                        A.bump_today()
                    where = " у тестовий канал" if is_test else ""
                    log.info("Пост %s опубліковано%s за розкладом", name, where)
                    if settings["notify_on_success"]:
                        notify(f"✅ Опубліковано пост {name}{where} за розкладом.")
                    if settings["pause_between"] > 0:
                        time.sleep(settings["pause_between"])
                settings = read_settings()  # пауза чи інтервал могли змінитись, поки йшла відправка
        except Exception as e:
            log.exception("Помилка в циклі планувальника: %s", e)
        for name, task in (("запас постів", _check_low_stock), ("дайджест", _check_digest), ("диск", _check_disk),
                           ("папки", _check_library), ("inbox", _inbox), ("прибирання", _housekeeping),
                           ("неділя: тиждень", _sunday),
                           ("найкращий пост тижня", _pin_weekly), ("перевірка за годину", hour_check),
                           ("старі пости з каналу", _auto_delete),
                           ("опитування", lambda s_: __import__("polls").check(s_) if online() else 0)):
            try:  # кожна перевірка окремо: збій однієї не скасовує інші
                task(settings)
            except Exception as e:
                log.warning("Планувальник (%s): %s", name, e)
        try:  # прибираємо пости, які Telegram уже опублікував
            import tg_schedule

            tg_schedule.archive_past()
        except Exception:
            pass
        time.sleep(CHECK_EVERY)
        try:
            extra = _idle_delay(settings) - CHECK_EVERY  # пост ще не скоро — перевіряємо рідше
        except Exception:
            extra = 0
        if extra > 0 and not _WAKE.is_set():
            _WAKE.wait(extra)  # але зміна розкладу будить одразу
        _WAKE.clear()


def _sunday(settings, now=None):
    """43. Щонеділі ввечері: якщо на наступний тиждень заплановано мало, а в папках є файли — нагадати /plan."""
    now = now or datetime.now()
    if now.weekday() != 6 or now.hour < 18 or not settings.get("notify") or not settings.get("sunday_plan", True):
        return
    week = now.strftime("%G-%V")
    if A.load_state().get("sunday_week") == week:
        return
    A.put_state(sunday_week=week)
    end = coverage_end()
    if end and end - now >= timedelta(days=6):
        return
    try:
        import library

        plan = library.week_plan(settings, days=7, now=now)
    except Exception:
        plan = []
    if not plan:
        return
    left = f"заплановано до {end:%d.%m}" if end else "запланованих постів немає"
    notify(f"🗓 Неділя: на наступний тиждень {left}. З файлів у папках можна скласти ще {len(plan)} пост(ів) — "
           "натисни /plan, щоб створити їх одним натиском.")


def _pin_weekly(settings, now=None):
    """46. Неділя після 20:00: закріпити найкращий за переглядами пост тижня (якщо увімкнено)."""
    now = now or datetime.now()
    if not settings.get("pin_weekly") or now.weekday() != 6 or now.hour < 20:
        return
    week = now.strftime("%G-%V")
    if A.load_state().get("pin_week") == week:
        return
    A.put_state(pin_week=week)
    try:
        import insights

        insights.refresh(days=8)
        text = insights.pin_best_of_week(now=now)
        if text:
            log.info(text)
            if settings.get("notify"):
                notify(text)
    except Exception as e:
        log.warning("Найкращий пост тижня: %s", e)


def _inbox(settings):
    """inbox розкладається сам лише тоді, коли це ввімкнено (Налаштування → Папки); інакше —
    тільки після «Розкласти» в «Пакетно»: без питання файли нікуди не переїжджають."""
    if not settings.get("inbox_auto", False):
        return
    import library as _lib

    _lib.sort_inbox_async()


_WAKE = threading.Event()  # будить цикл одразу, коли розклад змінився (не чекати до наступної перевірки)
IDLE_EVERY = 90  # с: перевірка рідше, коли найближчий пост ще не скоро (менше роботи для ПК)


def wake():
    _WAKE.set()


def _idle_delay(settings, now=None):
    """Скільки чекати до наступної перевірки черги: 30 с, якщо пост скоро; 90 с, якщо до нього
    більше години або ПК працює від батареї (а зміни розкладу все одно будять цикл одразу)."""
    now = now or datetime.now()
    try:
        nxt = min((d for d in (get_schedule(f) for f in list_queue()) if d), default=None)
    except Exception:
        nxt = None
    try:
        import power

        battery = power.on_battery()
    except Exception:
        battery = False
    if nxt is not None and nxt - now <= timedelta(hours=1) and not battery:
        return CHECK_EVERY
    if nxt is not None and nxt - now <= timedelta(minutes=5):
        return CHECK_EVERY
    return IDLE_EVERY


def _auto_delete(settings):
    """44. Раз на годину — прибрати з каналу пости, старші за N днів."""
    if not settings.get("channel_delete_days"):
        return
    st = A.load_state()
    if time.time() - float(st.get("autodel_t") or 0) < 3600:
        return
    A.put_state(autodel_t=time.time())
    if not online():
        return
    import insights

    n = insights.auto_delete(settings)
    if n:
        log.info("Прибрано з каналу старих постів: %d", n)


HOUR_MARK = ".hour_checked"


def hour_check(settings, now=None):
    """14. За годину до виходу: повна перевірка поста й виправлення наперед (пісні, звук до відео, логотип,
    кругле відео), а якщо щось не так — одне повідомлення в боті з кнопками. -> скільки перевірено."""
    if not settings.get("hour_check", True):
        return 0
    import passport
    import queue_extras

    now = now or datetime.now()
    n = 0
    for f in list_queue():
        dt = get_schedule(f)
        if dt is None or not (now + timedelta(minutes=20) <= dt <= now + timedelta(minutes=70)):
            continue
        mark = f / HOUR_MARK
        if mark.exists() and mark.read_text(encoding="utf-8").strip() == dt.strftime(FMT):
            continue
        atomic_write_text(mark, dt.strftime(FMT))
        n += 1
        fixed = []
        try:
            import audiofix

            for song in f.glob("*.mp3"):
                if audiofix.ensure(song)[0]:
                    fixed.append(f"виправлено «{song.stem}»")
        except Exception as e:
            log.warning("Перевірка за годину (%s): пісні: %s", f.name, e)
        try:
            import videosound

            if videosound.ensure(f, settings):
                fixed.append("до німого відео додано звук")
        except Exception:
            pass
        try:
            import videotools

            if settings.get("logo_on") and videotools.add_logo(f, settings):
                fixed.append("поставлено логотип")
            if videotools.is_circle(f):
                videotools.circle_file(f)
        except Exception as e:
            log.warning("Перевірка за годину (%s): відео: %s", f.name, e)
        problems = [t for lvl, t in queue_extras.preflight(f, settings) if lvl == "bad"]
        if not online():
            problems.append("немає інтернету")
        else:
            try:  # бот живий і може писати в канал
                cred = botconfig.load()
                rows = asyncio.run(botconfig.check_online(cred["token"], cred["channel"]))[0]
                problems += [f"{r[1]}: {r[2]}" for r in rows if r[0] == "bad"][:2]
            except Exception as e:
                log.warning("Перевірка за годину (%s): бот: %s", f.name, e)
        passport.add(f, "перевірка за годину: " + ("; ".join(problems) if problems else "усе гаразд")
                     + (" (" + ", ".join(fixed) + ")" if fixed else ""))
        if problems:
            try:
                from queueutil import post_uid as _uid

                btn = [[("🗓 На завтра", f"er:tmr:{_uid(f)}")]]
            except Exception:
                btn = None
            notify(f"⚠ Пост {f.name} о {dt:%H:%M} може не вийти: " + "; ".join(problems[:3])
                   + ". Встигни виправити в панелі.", force=True, buttons=btn)
    return n


def _check_questions(settings):
    """«Питання дня»: у свій час бот надсилає питання (див. questions.py)."""
    import questions

    questions.check(settings)


HOUSE_AFTER = 90  # с після запуску
_BOOT = {"t": 0.0}


def _housekeeping(settings):
    """Кошик, тимчасові файли, архів, перевірка пісень наперед (див. housekeeping.py).
    Окремим потоком: стиснення архіву чи перевірка пісень можуть тривати хвилини, а публікація
    не має їх чекати."""
    if _alive("mlf-housekeeping"):
        return

    def run():
        if _BOOT["t"]:  # щойно запустились: спершу вікно й вкладки, прибирання — за півтори хвилини
            time.sleep(max(0, HOUSE_AFTER - (time.monotonic() - _BOOT["t"])))
        try:
            import housekeeping

            housekeeping.run(settings)
        except Exception as e:
            log.warning("Прибирання: %s", e)

    threading.Thread(target=run, name="mlf-housekeeping", daemon=True).start()


_LIB = {"known": None, "pending": set()}


def _check_library(settings):
    """Нові файли в папках video/music -> одне сповіщення з пропозицією скласти пости.
    Чекаємо, поки набір нових файлів не перестане змінюватись (копіювання завершилось)."""
    if not (settings["notify"] and settings["notify_chat_id"].strip()):
        _LIB["known"] = None
        return
    import library

    lib = library.scan(fresh=True)
    cur = {i["rel"] for i in lib["videos"] + lib["songs"]}
    if _LIB["known"] is None:
        _LIB["known"] = cur
        return
    new = cur - _LIB["known"] - library.FROM_BOT
    if not new or lib["busy"]:
        if not new:
            _LIB["known"] = cur
            _LIB["pending"] = set()
        return
    if new != _LIB["pending"]:
        _LIB["pending"] = new  # ще перевіримо за 30 с: раптом файли досі докидають
        return
    nv = sum(1 for i in lib["videos"] if i["rel"] in new)
    ns = len(new) - nv
    what = " і ".join(x for x in (f"відео: {nv}" if nv else "", f"пісень: {ns}" if ns else "") if x)
    notify(f"📁 У папках з'явились нові файли ({what}). Можу скласти з них пости: напиши мені /files "
           "або відкрий у панелі «Пакетно → Пропозиції з папок».")
    _LIB["known"] = cur
    _LIB["pending"] = set()


def _tick_ads(settings):
    """Публікує рекламу, час якої настав, відкріплює й прибирає її з каналу; сповіщає власника."""
    import ads

    for kind, ad, msg in ads.tick():
        name = ads.title(ad, 40)
        if kind == "sent":
            log.info("Рекламу «%s» опубліковано за розкладом", name)
            if settings["notify_on_success"]:
                notify(f"📣 Опубліковано рекламу «{name}» за розкладом." + (f"\n⚠ {msg}" if msg != "Опубліковано." else ""))
        elif kind == "deleted":
            log.info("Рекламу «%s» прибрано з каналу за розкладом", name)
        elif kind == "retry":  # збій мережі: спробує сама ще раз, власника поки не турбуємо
            log.warning("Реклама «%s»: %s — повтор за кілька хвилин", name, msg)
        elif kind in ("error", "missed", "delete_failed"):
            log.error("Реклама «%s»: %s", name, msg)
            if settings["notify_on_error"]:
                head = {"error": "❌ Не вдалося опублікувати рекламу", "missed": "⏰ Пропущено рекламу",
                        "delete_failed": "⚠ Не вдалося прибрати рекламу з каналу"}[kind]
                notify(f"{head} «{name}»: {msg}")


def is_running():
    return any(t.name == THREAD_NAME and t.is_alive() for t in threading.enumerate())


def _ads_loop():
    """Реклама й «Питання дня» — окремим потоком: довге завантаження відео з черги
    не затримує їх, і пауза черги їх не зупиняє."""
    log.info("Планувальник реклами запущено")
    while True:
        try:
            _tick_ads(read_settings())
        except Exception as e:
            log.exception("Помилка під час публікації реклами: %s", e)
        try:  # тут, а не в циклі черги: довга відправка відео не затримує питання
            _check_questions(read_settings())
        except Exception as e:
            log.exception("Помилка «Питання дня»: %s", e)
        try:
            flush_night()
        except Exception as e:
            log.warning("Нічне зведення: %s", e)
        try:
            import weekly

            weekly.check(read_settings())
        except Exception as e:
            log.warning("Підсумок тижня: %s", e)
        try:
            import confirm

            confirm.check(read_settings())
        except Exception as e:
            log.warning("Підтвердження поста: %s", e)
        time.sleep(ADS_EVERY)


def _alive(name):
    return any(t.name == name and t.is_alive() for t in threading.enumerate())


_HEART = {"t": time.time()}  # коли цикл черги востаннє «відмітився»
WATCHDOG = "mlf-watchdog"
STUCK_AFTER = 45 * 60  # с: цикл не відмічався стільки — щось зависло (повідомити)
_PROC_LOCK = {"f": None}


def _single_instance():
    """Лише один планувальник на комп'ютер: якщо програму запустили двічі (exe і start_panel.bat),
    другий не публікує те саме вдруге. Блокування знімає сама система, коли процес закривається."""
    if _PROC_LOCK["f"] is not None:
        return True
    import moving

    if moving.moved_to():
        log.warning("Програму перенесено в іншу папку (%s) — тут не публікую, щоб пости не вийшли двічі", moving.moved_to())
        _PROC_LOCK["other"] = True
        return False
    try:
        f = open(BASE / "scheduler.lock", "a+")
        if os.name == "nt":
            import msvcrt

            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log.warning("Планувальник уже працює в іншому вікні програми — тут не запускаю (щоб пости не вийшли двічі)")
        _PROC_LOCK["other"] = True
        return False
    _PROC_LOCK["f"] = f
    return True


def other_instance():
    """Планувальник не запущено тут, бо він уже працює в іншому вікні програми."""
    return bool(_PROC_LOCK.get("other"))


def heartbeat():
    _HEART["t"] = time.time()


def _watchdog():
    """Сторож: якщо цикл черги впав — запускає знову; якщо завис надовго — пише про це."""
    warned = False
    while True:
        time.sleep(60)
        try:
            if not _alive(THREAD_NAME):
                log.error("Планувальник зупинився — запускаю знову")
                threading.Thread(target=_loop, name=THREAD_NAME, daemon=True).start()
                notify("⚠ Планувальник зупинявся, але вже знову працює.")
            stuck = time.time() - _HEART["t"] > STUCK_AFTER
            if stuck and not warned:
                log.error("Планувальник не відповідає понад %s хв", STUCK_AFTER // 60)
                notify("⚠ Планувальник давно не відповідає. Якщо пости не виходять — перезапусти програму.")
            warned = stuck
            if not _alive(ADS_THREAD):
                threading.Thread(target=_ads_loop, name=ADS_THREAD, daemon=True).start()
        except Exception as e:
            log.warning("Сторож: %s", e)


def start_background():
    if not _single_instance():
        return False
    _BOOT["t"] = _BOOT["t"] or time.monotonic()
    if not _alive(THREAD_NAME):
        threading.Thread(target=_loop, name=THREAD_NAME, daemon=True).start()
    if not _alive(ADS_THREAD):
        threading.Thread(target=_ads_loop, name=ADS_THREAD, daemon=True).start()
    if not _alive(WATCHDOG):
        threading.Thread(target=_watchdog, name=WATCHDOG, daemon=True).start()
    return True
