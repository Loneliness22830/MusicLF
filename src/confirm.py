"""Підтвердження з телефону: за N хвилин до поста бот питає «Публікувати о 18:00?»
з кнопками «✅ Так», «⏰ +1 година», «⏭ Пропустити». Не відповів — пост виходить як заплановано."""
from datetime import datetime, timedelta

import botconfig
from applog import get_logger
from fsutil import atomic_write_text
from poster import list_queue
from queueutil import QUEUE_LOCK, find_by_uid, get_target, post_uid

log = get_logger()
FLAG = ".confirm_asked"  # у папці поста: на який час уже питали
LATER_MIN = 60


def _asked(folder):
    try:
        return (folder / FLAG).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def due(settings, now=None):
    """Пости, про які пора спитати: [(папка, час)]."""
    from scheduler import get_error, get_schedule

    if not settings.get("confirm_on"):
        return []
    now = now or datetime.now()
    lead = timedelta(minutes=int(settings.get("confirm_minutes") or 30))
    out = []
    for f in list_queue():
        dt = get_schedule(f)
        if not dt or not (now < dt <= now + lead) or get_error(f) or get_target(f) == "test":
            continue
        if _asked(f) != dt.strftime("%Y-%m-%d %H:%M"):
            out.append((f, dt))
    return out


def _text(folder, dt):
    try:
        import stats

        what = stats.summary(folder)
    except Exception:
        what = ""
    return (f"🕒 Публікувати пост №{folder.name} о {dt:%H:%M}?\n{what}\n\n"
            "Якщо не відповіси — він вийде як заплановано.")


def _rows(uid):
    return [[("✅ Так", f"cf:ok:{uid}"), ("⏰ +1 година", f"cf:later:{uid}")],
            [("⏭ Пропустити", f"cf:skip:{uid}"), ("👁 Картка", f"p:{uid}")]]


def _markup(rows):
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t, callback_data=d) for t, d in row] for row in rows])


def ask(folder, dt, settings):
    """Надсилає питання власнику (Chat ID сповіщень). True — надіслано."""
    chat = str(settings.get("notify_chat_id", "")).strip()
    if not chat or not botconfig.is_configured():
        return False
    import tgrun

    target = int(chat) if chat.lstrip("-").isdigit() else chat

    async def _go():
        bot = tgrun.bot()
        try:
            await bot.send_message(target, _text(folder, dt), reply_markup=_markup(_rows(post_uid(folder))))
        finally:
            await bot.session.close()

    tgrun.run(_go)
    return True


def check(settings, now=None):
    """Викликає фоновий потік: питає про пости, що скоро вийдуть. -> скільки спитано."""
    n = 0
    for folder, dt in due(settings, now):
        try:
            atomic_write_text(folder / FLAG, dt.strftime("%Y-%m-%d %H:%M"))  # спершу позначка: не питати двічі
            if ask(folder, dt, settings):
                n += 1
                log.info("Спитав підтвердження для поста %s (%s)", folder.name, dt.strftime("%H:%M"))
        except Exception as e:
            log.warning("Підтвердження для поста %s: %s", folder.name, e)
    return n


def act(action, uid, now=None):
    """Відповідь із кнопки. -> (текст, кнопки або None)."""
    from scheduler import clear_schedule, get_schedule, set_schedule

    now = now or datetime.now()
    folder = find_by_uid(uid)
    if folder is None:
        return "Цього поста вже немає в черзі (мабуть, уже вийшов або видалений).", None
    dt = get_schedule(folder)
    if action == "ok":
        when = f"о {dt:%H:%M}" if dt else "за чергою"
        return f"✅ Добре, пост №{folder.name} вийде {when}.", None
    if action == "later":
        base = max(dt or now, now)
        new = base + timedelta(minutes=LATER_MIN)
        with QUEUE_LOCK:
            set_schedule(folder, new)
        return f"⏰ Пост №{folder.name} перенесено на {new:%d.%m %H:%M}. Перед ним спитаю ще раз.", None
    if action == "skip":
        with QUEUE_LOCK:
            clear_schedule(folder)
        (folder / FLAG).unlink(missing_ok=True)
        return (f"⏭ Пост №{folder.name} пропущено: він лишився в черзі без часу. "
                "Час можна поставити в панелі або командою /post."), None
    return "Ця кнопка застаріла. Відкрий /menu", None
