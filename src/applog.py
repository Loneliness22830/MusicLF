"""Журнал подій (panel.log): що публікувалось і які були помилки."""
import logging
import time
from logging.handlers import RotatingFileHandler

from poster import BASE

LOG_FILE = BASE / "panel.log"


REPEAT_WINDOW = 600  # с: однаковий запис частіше не пишемо, а рахуємо повтори


class _NoRepeats(logging.Filter):
    """Те саме повідомлення раз на 10 хв: замість сотні однакових рядків — один
    і примітка «повторилось N разів», коли воно зміниться."""

    def __init__(self):
        super().__init__()
        self.last = None
        self.since = 0.0
        self.count = 0

    def filter(self, record):
        msg = (record.levelno, record.getMessage())
        now = time.time()
        if msg == self.last and now - self.since < REPEAT_WINDOW:
            self.count += 1
            return False
        if self.count:
            record.msg = f"{record.getMessage()}   (попередній запис повторився ще {self.count} раз(и))"
            record.args = ()
        self.last, self.since, self.count = msg, now, 0
        return True


class _MaskSecrets(logging.Filter):
    """76. Токен бота ніколи не потрапляє в журнал (навіть усередині тексту помилки)."""

    def filter(self, record):
        try:
            import secretbox

            msg = record.getMessage()
            masked = secretbox.mask(msg)
            if masked != msg:
                record.msg, record.args = masked, ()
        except Exception:
            pass
        return True


def get_logger():
    logger = logging.getLogger("mlf")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        try:
            handler = RotatingFileHandler(
                LOG_FILE, maxBytes=500_000, backupCount=2, encoding="utf-8"
            )
            handler.addFilter(_MaskSecrets())
            handler.setFormatter(
                logging.Formatter("%(asctime)s  %(levelname)-7s %(message)s", "%d.%m %H:%M:%S")
            )
            handler.addFilter(_NoRepeats())
            logger.addHandler(handler)
        except OSError:
            logger.addHandler(logging.NullHandler())
        logger.propagate = False
    return logger


def tail(n=80):
    """Останні n рядків журналу (найновіші внизу)."""
    try:
        with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-n:])
    except OSError:
        return ""


# Події дня для «дзвіночка»: що вийшло, що зламалось, що добрано — без службового шуму.
EVENT_WORDS = ("знову працює", "опубліковано", "створено", "прибрано з каналу", "Автодобір відео", "Відео з", "Стиснуто",
               "повернуто", "Пауза", "відновився", "Копію поста")


def today_events(limit=20, today=None):
    """-> [(час «HH:MM», рівень "ok"/"warn"/"bad", текст)], найновіші першими."""
    from datetime import date

    day = (today or date.today()).strftime("%d.%m")
    out = []
    for line in tail(1500).splitlines():
        if not line.startswith(day + " "):
            continue
        parts = line.split(None, 3)  # «11.12», «00:06:01», «WARNING», текст
        if len(parts) < 4:
            continue
        _, hms, level, text = parts
        if level in ("WARNING", "ERROR", "CRITICAL"):
            tone = "bad" if level != "WARNING" else "warn"
        elif any(w in text for w in EVENT_WORDS):
            tone = "ok"
        else:
            continue
        out.append((hms[:5], tone, text.strip()))
    return list(reversed(out))[:limit]
