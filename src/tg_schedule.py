"""Планування через відкладені повідомлення Telegram (Telethon).

Пост завантажується в Telegram одразу, а публікує його сам Telegram у
вказаний час, навіть коли ноутбук вимкнений. Потрібен вхід від особистого
акаунта (див. tg_config.py та login.py).
"""
import asyncio
import html
import importlib
import importlib.util
import json
import re
import shutil
import sys
import threading
from datetime import datetime, timedelta
from pathlib import Path

from applog import get_logger
from fsutil import atomic_write_text
import botconfig
from poster import BASE, DONE
from queueutil import QUEUE_LOCK, claim, get_target, next_free_name, release, renumber_queue
from scheduler import FMT, set_schedule
from sender import extra_caption
import frame

def _lazy(module, name):
    """Клас Telethon, який завантажується аж при першому використанні: бібліотека велика (десятки МБ пам'яті),
    а потрібна лише тоді, коли програма справді звертається до Telegram від твого акаунта."""

    def make(*args, **kw):
        return getattr(importlib.import_module(module), name)(*args, **kw)

    return make


def _has_telethon():
    try:
        return "telethon" in sys.modules or importlib.util.find_spec("telethon") is not None
    except (ImportError, ValueError):
        return False


TELETHON_OK = _has_telethon()
TelegramClient = _lazy("telethon", "TelegramClient")
DeleteScheduledMessagesRequest = _lazy("telethon.tl.functions.messages", "DeleteScheduledMessagesRequest")
EditMessageRequest = _lazy("telethon.tl.functions.messages", "EditMessageRequest")
GetScheduledHistoryRequest = _lazy("telethon.tl.functions.messages", "GetScheduledHistoryRequest")
DocumentAttributeAudio = _lazy("telethon.tl.types", "DocumentAttributeAudio")

try:
    import tg_config
except ImportError:
    tg_config = None

log = get_logger()

SCHEDULED_DIR = BASE / "scheduled"
INFO_FILE = "tg_info.json"
MIN_AHEAD = timedelta(minutes=2)  # Telegram не приймає час «щойно»
LIMIT = 100  # максимум відкладених повідомлень в одному чаті
STEP = 2  # секунд між повідомленнями одного поста, щоб зберегти порядок

_LOCK = threading.Lock()


class TgError(Exception):
    pass


def status():
    """(готово?, пояснення)"""
    if not TELETHON_OK:
        return False, "Не встановлено Telethon. У терміналі виконай: python -m pip install telethon hachoir"
    if tg_config is None or not tg_config.API_ID or not tg_config.API_HASH:
        return False, "Вхід ще не виконано."
    if not Path(str(BASE / tg_config.SESSION) + ".session").exists():
        return False, "Вхід ще не виконано."
    return True, "Telegram-планувальник готовий."


def _channel_of(folder):
    try:
        return botconfig.target_channel(get_target(folder))
    except ValueError as e:
        raise TgError(str(e)) from e


class _Session:
    def __init__(self, channel=None):
        self.channel = channel

    async def __aenter__(self):
        self.client = TelegramClient(
            str(BASE / tg_config.SESSION), tg_config.API_ID, tg_config.API_HASH,
            timeout=30, connection_retries=3, retry_delay=2,  # без зв'язку — помилка за хвилину, а не нескінченне очікування
        )
        await self.client.connect()
        if not await self.client.is_user_authorized():
            await self.client.disconnect()
            raise TgError("Telegram завершив цей вхід. Увійди ще раз: Налаштування → Канал і бот.")
        try:
            try:
                self.entity = await self.client.get_entity(self.channel or botconfig.channel())
            except ValueError:
                await self.client.get_dialogs()
                self.entity = await self.client.get_entity(self.channel or botconfig.channel())
        except Exception:
            await self.client.disconnect()
            raise
        return self

    async def __aexit__(self, *exc):
        await self.client.disconnect()


async def _remote_ids(client, entity):
    res = await client(GetScheduledHistoryRequest(peer=entity, hash=0))
    return [m.id for m in getattr(res, "messages", [])]


def _default_artist():
    import appsettings

    return appsettings.load()["tag_artist"] or "Music L.F."


def _video_attrs(path):
    """Розмір і тривалість відео — явно (інакше айфон може показати відео квадратом) + мініатюра."""
    try:
        from telethon.tl.types import DocumentAttributeVideo

        import sender

        m = sender.video_meta(path)
        if m["width"] and m["height"]:
            return [DocumentAttributeVideo(duration=m["duration"] or 0, w=m["width"], h=m["height"], supports_streaming=True)], \
                (str(m["thumb"]) if m["thumb"] else None)
    except Exception:
        pass
    return None, None


def _audio_attrs(song):
    from mutagen.easyid3 import EasyID3
    from mutagen.mp3 import MP3

    try:
        tags = EasyID3(str(song))
    except Exception:
        tags = {}
    try:
        duration = int(MP3(str(song)).info.length)
    except Exception:
        duration = 0
    if duration <= 0:  # без тривалості Telegram показує пісню як файл
        try:
            import audiofix

            duration = audiofix.duration(song)
        except Exception:
            duration = 0
    return [
        DocumentAttributeAudio(
            voice=False,
            duration=duration,
            title=tags.get("title", [song.stem])[0],
            performer=tags.get("artist", [_default_artist()])[0],
        )
    ]


def _thumb(song):
    """Обкладинка пісні як окрема JPEG-мініатюра (Telegram показує саме її). None, якщо немає."""
    try:
        import tagger

        path = tagger.prepare_for_send(song)
        return str(path) if path else None
    except Exception:
        return None


def _mid(message):
    if message is None:
        raise TgError("Telegram не підтвердив відкладене повідомлення.")
    return message.id


async def _push(folder, dt):
    video = folder / "video.mp4"
    songs = [p for p in sorted(folder.glob("*.mp3")) if ".tmp." not in p.name]
    import sender

    needed = (len(sender.album_videos(folder)) if video.exists() else 0) + len(songs)
    if needed == 0:
        raise TgError("у пості немає файлів")

    when = dt.astimezone()  # звичайний локальний час -> із часовим поясом
    extra = extra_caption(folder)  # той самий підпис до відео, що й у бота
    signature = botconfig.signature(folder) or None
    ids = []
    async with _Session(_channel_of(folder)) as s:
        used = len(await _remote_ids(s.client, s.entity))
        if used + needed > LIMIT:
            raise TgError(
                f"ліміт Telegram: у каналі вже {used} відкладених із {LIMIT}, "
                f"а цьому посту потрібно ще {needed}"
            )
        try:
            step = 0
            if video.exists():
                vids = sender.album_videos(folder)  # 47: кілька відео — одним альбомом
                vattr, vthumb = _video_attrs(video) if len(vids) <= 1 else (None, None)
                m = await s.client.send_file(
                    s.entity,
                    [str(v) for v in vids] if len(vids) > 1 else str(video),
                    caption=html.escape(extra) if extra else None,
                    parse_mode="html",
                    supports_streaming=True,
                    schedule=when + timedelta(seconds=step),
                    **({"attributes": vattr} if vattr else {}), **({"thumb": vthumb} if vthumb else {}),
                )
                for one in (m if isinstance(m, list) else [m]):
                    ids.append(_mid(one))
                step += STEP
            for song in songs:
                thumb = _thumb(song)
                m = await s.client.send_file(
                    s.entity,
                    str(song),
                    caption=signature,
                    parse_mode="html",
                    attributes=_audio_attrs(song),
                    thumb=thumb,
                    schedule=when + timedelta(seconds=step),
                )
                ids.append(_mid(m))
                step += STEP
        except Exception:
            if ids:  # прибираємо вже завантажені частини поста
                try:
                    await s.client(DeleteScheduledMessagesRequest(peer=s.entity, id=ids))
                except Exception:
                    pass
            raise
    return ids


async def send_now_async(path, caption, kind, thumb=None, channel=None):
    """Надсилає файл одразу (не відкладено) від акаунта: для файлів понад 50 МБ."""
    with _LOCK:
        async with _Session(channel) as s:
            if kind == "audio":
                return await s.client.send_file(
                    s.entity,
                    str(path),
                    caption=caption or None,
                    parse_mode="html",
                    attributes=_audio_attrs(path),
                    thumb=str(thumb) if thumb else _thumb(path),
                )
            vattr, vthumb = (None, None) if isinstance(path, (list, tuple)) else _video_attrs(path)
            return await s.client.send_file(
                s.entity,
                [str(p) for p in path] if isinstance(path, (list, tuple)) else str(path),  # список — альбом
                caption=caption or None,
                parse_mode="html",
                supports_streaming=True,
                **({"attributes": vattr} if vattr else {}), **({"thumb": vthumb} if vthumb else {}),
            )


async def _download_from_bot(bot_username, size, dest):
    client = TelegramClient(str(BASE / tg_config.SESSION), tg_config.API_ID, tg_config.API_HASH,
                            timeout=30, connection_retries=3, retry_delay=2)
    await client.connect()
    try:
        if not await client.is_user_authorized():
            raise TgError("Telegram завершив цей вхід. Увійди ще раз: Налаштування → Канал і бот.")
        async for m in client.iter_messages(bot_username, limit=40):
            f = getattr(m, "file", None)
            if getattr(m, "out", False) and f is not None and getattr(f, "size", None) == size:
                await client.download_media(m, file=str(dest))
                return
        raise TgError("не знайшов цей файл у чаті з ботом — надішли його ще раз")
    finally:
        await client.disconnect()


def download_from_bot(bot_username, size, dest):
    """Файл понад 20 МБ, який власник надіслав боту: бот такий завантажити не може,
    тож беремо його з того самого чату через акаунт власника (Telethon)."""
    ok, msg = status()
    if not ok:
        raise TgError(msg)
    if not bot_username:
        raise TgError("ще невідоме ім'я бота, спробуй за хвилину")
    with _LOCK:
        asyncio.run(_download_from_bot("@" + bot_username.lstrip("@"), size, dest))


async def _delete(ids, channel=None):
    async with _Session(channel) as s:
        await s.client(DeleteScheduledMessagesRequest(peer=s.entity, id=ids))


async def _delete_sent(ids, channel=None):
    async with _Session(channel) as s:
        await s.client.delete_messages(s.entity, list(ids))


def delete_sent(channel, ids):
    """44. Видаляє вже опубліковані повідомлення від акаунта (бот може лише ті, що молодші за 48 год)."""
    with _LOCK:
        return asyncio.run(_delete_sent(ids, channel))


async def _remote_count():
    async with _Session() as s:
        return len(await _remote_ids(s.client, s.entity))


def remote_count():
    try:
        with _LOCK:
            return asyncio.run(_remote_count())
    except TgError:
        raise
    except Exception as e:
        raise TgError(str(e) or type(e).__name__)


def _claim(folder):
    try:
        return claim(folder)
    except OSError as e:
        raise TgError(f"пост зайнятий або змінив номер, онови сторінку ({e})")


def push_post(folder, dt, renumber=True):
    """Завантажує пост у Telegram як відкладений на час dt і переносить
    папку в scheduled/. При помилці пост повертається в чергу."""
    if dt < datetime.now() + MIN_AHEAD:
        raise TgError("час уже настав або настане менш ніж за 2 хвилини")

    claimed = _claim(folder)
    try:
        with _LOCK:
            ids = asyncio.run(_push(claimed, dt))
    except Exception as e:
        release(claimed)
        if isinstance(e, TgError):
            raise
        raise TgError(str(e) or type(e).__name__)

    SCHEDULED_DIR.mkdir(exist_ok=True)
    dest = SCHEDULED_DIR / f"{dt:%Y-%m-%d_%H-%M}_{folder.name}"
    n = 1
    while dest.exists():
        dest = SCHEDULED_DIR / f"{dt:%Y-%m-%d_%H-%M}_{folder.name}_{n}"
        n += 1
    shutil.move(str(claimed), str(dest))
    atomic_write_text(dest / INFO_FILE, json.dumps({"time": dt.strftime(FMT), "ids": ids}))
    log.info("Пост %s відкладено в Telegram на %s (повідомлень: %s)", folder.name, dt.strftime(FMT), len(ids))
    if renumber:
        renumber_queue()
    return ids


def _read_info(folder):
    try:
        return json.loads((folder / INFO_FILE).read_text(encoding="utf-8"))
    except Exception:
        return None


@frame.once(copy=list)
def list_scheduled():
    """[(папка, час, [id повідомлень])] за зростанням часу."""
    result = []
    if SCHEDULED_DIR.exists():
        for f in SCHEDULED_DIR.iterdir():
            info = _read_info(f) if f.is_dir() else None
            if info:
                try:
                    result.append((f, datetime.strptime(info["time"], FMT), info.get("ids", [])))
                except Exception:
                    pass
    result.sort(key=lambda x: x[1])
    return result


def archive_past(grace=timedelta(minutes=2)):
    """Пости, час яких минув, переносить в done/."""
    now = datetime.now()
    for f, dt, _ in list_scheduled():
        if dt + grace < now:
            DONE.mkdir(exist_ok=True)
            dest = DONE / f.name
            n = 1
            while dest.exists():
                dest = DONE / f"{f.name}_{n}"
                n += 1
            try:
                shutil.move(str(f), str(dest))
            except OSError:
                continue
            try:  # пісні, що вийшли, — копією в папку spotify
                import spotify

                spotify.export(dest)
            except Exception:
                pass


def cancel_post(folder):
    """Видаляє відкладені повідомлення з Telegram і повертає пост у чергу."""
    info = _read_info(folder)
    if not info:
        raise TgError("немає даних про цей пост")
    dt = datetime.strptime(info["time"], FMT)
    ids = info.get("ids", [])
    if ids and dt > datetime.now():
        try:
            with _LOCK:
                asyncio.run(_delete(ids, _channel_of(folder)))
        except TgError:
            raise
        except Exception as e:
            raise TgError(str(e) or type(e).__name__)
    (folder / INFO_FILE).unlink(missing_ok=True)
    with QUEUE_LOCK:
        dest = next_free_name()
        shutil.move(str(folder), str(dest))
        if dt > datetime.now():
            set_schedule(dest, dt)
    return dest


async def _reschedule(ids, dt, channel=None):
    when = dt.astimezone()
    async with _Session(channel) as s:
        for k, mid in enumerate(ids):
            await s.client(
                EditMessageRequest(
                    peer=s.entity,
                    id=mid,
                    schedule_date=when + timedelta(seconds=k * STEP),
                )
            )


_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}_(.*)$")


def reschedule_post(folder, new_dt):
    """Змінює час уже відкладеного поста. Спершу пробує змінити час прямо в
    Telegram (швидко, без повторного завантаження). Якщо не вийшло, скасовує
    пост і завантажує його наново."""
    if new_dt < datetime.now() + MIN_AHEAD:
        raise TgError("час уже настав або настане менш ніж за 2 хвилини")
    info = _read_info(folder)
    if not info:
        raise TgError("немає даних про цей пост")
    ids = info.get("ids", [])

    try:
        with _LOCK:
            asyncio.run(_reschedule(ids, new_dt, _channel_of(folder)))
    except Exception:
        # запасний шлях: скасувати й завантажити заново з новим часом
        dest = cancel_post(folder)
        set_schedule(dest, new_dt)
        try:
            push_post(dest, new_dt)
        except TgError as e:
            raise TgError(
                f"не вдалося змінити час у Telegram ({e}); пост повернуто в чергу з новим часом"
            )
        return

    # оновлюємо запис і назву папки (в ній зашитий час публікації)
    m = _PREFIX_RE.match(folder.name)
    orig = m.group(1) if m else folder.name
    dest = SCHEDULED_DIR / f"{new_dt:%Y-%m-%d_%H-%M}_{orig}"
    n = 1
    while dest.exists() and dest != folder:
        dest = SCHEDULED_DIR / f"{new_dt:%Y-%m-%d_%H-%M}_{orig}_{n}"
        n += 1
    if dest != folder:
        shutil.move(str(folder), str(dest))
    atomic_write_text(dest / INFO_FILE, json.dumps({"time": new_dt.strftime(FMT), "ids": ids}))
    log.info("Час поста %s у Telegram змінено на %s", orig, new_dt.strftime(FMT))


# ---------------------------------------------------------------------
#  51. Перегляди опублікованих повідомлень (через акаунт: бот їх не бачить)
# ---------------------------------------------------------------------
async def _views(channel, ids):
    async with _Session(channel) as s:
        msgs = await s.client.get_messages(s.entity, ids=list(ids))
        return {m.id: int(getattr(m, "views", 0) or 0) for m in msgs if m is not None}


def views(channel, ids):
    """-> {id повідомлення: перегляди}. TgError, якщо акаунт не налаштовано чи немає зв'язку."""
    if not ids:
        return {}
    try:
        with _LOCK:
            return asyncio.run(_views(channel, ids))
    except TgError:
        raise
    except Exception as e:
        raise TgError(str(e) or type(e).__name__)

