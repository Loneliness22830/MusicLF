"""Надійна відправка поста в канал.

Що вміє порівняно зі старою відправкою:
  * пам'ятає, що вже надіслано (sent.json), тому після збою не дублює відео;
  * повторює спробу при тимчасових збоях і при «зачекай N секунд» від Telegram;
  * має довгий тайм-аут для великих файлів;
  * файли понад 50 МБ (ліміт бота) надсилає через Telethon, якщо він налаштований;
  * додає підпис до відео (caption.txt поста або підпис за замовчуванням).
"""
import asyncio
import html
import json
import shutil
from datetime import datetime
from pathlib import Path

from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError, TelegramRetryAfter
from aiogram.types import FSInputFile

import appsettings as A
import botconfig
import media
from applog import get_logger
from fsutil import atomic_write_text, read_json_safe
from poster import DONE
from queueutil import get_target, renumber_queue

log = get_logger()


def _short(name):
    """sending_001 -> 001 (для журналу)."""
    return name[len("sending_"):] if name.startswith("sending_") else name

BOT_LIMIT = 49 * 1024 * 1024  # бот не приймає файли більші за ~50 МБ
UPLOAD_TIMEOUT = 3600  # секунд на відправку одного файлу
ATTEMPTS = 3


def _make_bot():
    try:
        from aiogram.client.session.aiohttp import AiohttpSession

        return Bot(botconfig.token(), session=AiohttpSession(timeout=UPLOAD_TIMEOUT))
    except ImportError:
        return Bot(botconfig.token())


AB_FILE = ".caption_ab"


def _ab_caption(folder, s):
    """56. Загальний підпис: якщо задано другий варіант (Б), пости по черзі отримують А і Б.
    Варіант запам'ятовується в пості — потім видно, який збирає більше переглядів."""
    a, b = s["default_caption"].strip(), (s.get("caption_b") or "").strip()
    if not b:
        return a
    mark = Path(folder) / AB_FILE
    try:
        v = mark.read_text(encoding="utf-8").strip()
    except OSError:
        v = ""
    if v not in ("A", "B"):
        st = A.load_state()
        v = "B" if st.get("ab_last") == "A" else "A"
        try:
            mark.write_text(v, encoding="utf-8")
            A.put_state(ab_last=v)
        except OSError:
            pass
    return b if v == "B" else a


def extra_caption(folder, when=None, songs=None):
    """Підпис до відео: caption.txt поста, інакше підпис за замовчуванням. when — на який час (якщо поста ще немає в черзі)."""
    try:
        text = (folder / "caption.txt").read_text(encoding="utf-8").strip()
    except OSError:
        text = ""
    if not text:
        s = A.load()
        try:
            from scheduler import get_schedule

            when = when or get_schedule(folder) or datetime.now()
        except Exception:
            when = when or datetime.now()
        text = ""
        try:  # 49: свій підпис під жанр пісні
            import captions

            g = captions.genre_group(folder)
            text = ((s.get("genre_captions") or {}).get(g) or "").strip() if g else ""
        except Exception:
            text = ""
        day = (s.get("day_captions") or [""] * 7)[when.weekday()].strip()
        text = text or day or _ab_caption(folder, s)  # жанр, інакше день тижня, інакше загальний (А/Б)
    if "{" in text:
        try:
            import captions

            text = captions.render(text, folder, when, songs)
        except Exception as e:
            log.warning("Змінні в підписі: %s", e)
    return text


ALBUM_MAX = 10  # стільки відео Telegram приймає в один альбом


def album_videos(folder):
    """47. Відео поста по порядку: video.mp4, video2.mp4, video3.mp4…"""
    import re

    vids = [p for p in Path(folder).glob("video*.mp4") if re.fullmatch(r"video\d*\.mp4", p.name)]
    return sorted(vids, key=lambda p: int(re.sub(r"\D", "", p.stem) or 1))[:ALBUM_MAX]


def _plan(folder):
    steps = []
    video = folder / "video.mp4"
    if video.exists():
        steps.append(("album" if len(album_videos(folder)) > 1 else "video", video))
    for song in sorted(folder.glob("*.mp3")):
        if ".tmp." in song.name:  # обрубок від перерваної обробки (старі версії програми) — не пісня
            continue
        steps.append(("audio", song))
    return steps


def _default_artist():
    return A.load()["tag_artist"] or "Music L.F."


def _audio_meta(song):
    try:
        from mutagen.easyid3 import EasyID3

        tags = EasyID3(str(song))
    except Exception:
        tags = {}
    import names

    return (
        names.fix_text(tags.get("title", [song.stem])[0]),
        names.fix_text(tags.get("artist", [_default_artist()])[0]),
    )


RETRY_AFTER_MAX = 300  # с


async def _retry(factory, what):
    """Виконує відправку з повторами при тимчасових збоях."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return await factory()
        except TelegramRetryAfter as e:
            if e.retry_after > RETRY_AFTER_MAX:  # годинне очікування не тримаємо: повтор буде за розкладом
                raise RuntimeError(f"Telegram просить зачекати {e.retry_after // 60} хв ({what}) — спробую пізніше") from e
            log.warning("Telegram просить зачекати %s с (%s)", e.retry_after, what)
            await asyncio.sleep(e.retry_after + 1)
        except (TelegramNetworkError, asyncio.TimeoutError, OSError) as e:
            if attempt == ATTEMPTS:
                raise
            log.warning("Збій мережі (%s), спроба %s з %s: %s", what, attempt, ATTEMPTS, e)
            await asyncio.sleep(5 * attempt)
    raise RuntimeError(f"Telegram довго просить зачекати ({what}), спробуй пізніше")


async def _maybe_compress(path):
    """Якщо в налаштуваннях увімкнено автостиснення, стискає завелике відео,
    щоб його міг надіслати бот. Збій не критичний: тоді діє старий шлях (Telethon)."""
    settings = A.load()
    if not settings["auto_compress"] or not media.ffmpeg_path():
        return
    try:
        log.info("Відео %s більше ліміту бота, стискаю (CRF %s)", path.name, settings["compress_crf"])
        # heavy=False: публікація не стає в чергу за довгим фоновим стисненням (архів, папки)
        old, new = await asyncio.to_thread(media.compress_video, path, settings["compress_crf"], 3600, False)
        log.info("Стиснуто: %.1f МБ -> %.1f МБ", old / 1024 ** 2, new / 1024 ** 2)
    except Exception as e:
        log.warning("Не вдалося стиснути %s: %s", path.name, e)


def _prepare_audio(path):
    """Мініатюра обкладинки для пісні (або None). Ніколи не зупиняє публікацію."""
    try:
        import tagger

        return tagger.prepare_for_send(path)
    except Exception as e:
        log.warning("Не вдалося підготувати обкладинку для %s: %s", path.name, e)
        return None


async def _send_big(kind, path, extra, thumb=None, channel=None):
    """Файл більший за ліміт бота: надсилаємо від акаунта через Telethon."""
    try:
        import tg_schedule
    except Exception:
        tg_schedule = None
    if not (tg_schedule and tg_schedule.status()[0]):
        raise RuntimeError(
            f"«{path.name}» більший за 50 МБ, бот його не надішле. Налаштуй Telegram "
            "(вкладка «В Telegram») або стисни відео в черзі."
        )
    caption = botconfig.signature(path.parent) if kind == "audio" else (html.escape(extra) if extra else "")
    log.info("Великий файл %s надсилаю через Telethon", path.name)
    if kind == "album":
        return await tg_schedule.send_now_async(album_videos(path.parent), caption, "video", channel=channel)
    return await tg_schedule.send_now_async(path, caption, kind, thumb, channel=channel)


def channel_for(folder):
    """Канал поста: основний або тестовий (target.txt)."""
    try:
        return botconfig.target_channel(get_target(folder))
    except ValueError as e:
        raise RuntimeError(str(e)) from e


def _markup(buttons):
    """Кнопки-посилання під повідомленням (по дві в ряд) або None."""
    if not buttons:
        return None
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t, url=u) for t, u in row] for row in rows])


def _post_extras(folder):
    """(підпис під піснею, повний підпис з посиланнями, кнопки) для поста."""
    s = A.load()
    full = botconfig.build_signature(s, folder) or None
    buttons = botconfig.link_buttons(s, folder)
    short = (botconfig.build_signature(s, folder, for_buttons=True) or None) if buttons else full
    return short, full, buttons



def video_meta(path):
    """Розмір, тривалість і мініатюра відео для Telegram: {width, height, duration, thumb(Path|None)}.
    Без розміру айфон показує відео квадратом (комп'ютер читає розмір сам із файлу) — тому передаємо явно.
    Відео з телефона часто «повернуте» позначкою — тоді ширину й висоту міняємо місцями."""
    out = {"width": None, "height": None, "duration": None, "thumb": None}
    try:
        import audiofix

        data = audiofix.probe(path) or {}
        vs = next((s for s in data.get("streams") or [] if s.get("codec_type") == "video"), {})
        w, h = int(vs.get("width") or 0), int(vs.get("height") or 0)
        rot = 0
        try:
            rot = int(float((vs.get("tags") or {}).get("rotate") or 0))
        except ValueError:
            rot = 0
        for sd in vs.get("side_data_list") or []:
            if "rotation" in sd:
                try:
                    rot = int(float(sd["rotation"]))
                except (TypeError, ValueError):
                    pass
        if abs(rot) % 180 == 90:
            w, h = h, w
        dur = float(vs.get("duration") or (data.get("format") or {}).get("duration") or 0)
        if w and h:
            out.update(width=w, height=h)
        if dur:
            out["duration"] = max(1, int(round(dur)))
    except Exception:
        pass
    try:  # мініатюра 320 px — те, що видно до натискання ▶
        import hashlib

        import videotools
        from poster import BASE

        st_ = Path(path).stat()
        tp = BASE / ".thumbs" / f"vthumb_{hashlib.md5(f'{Path(path).resolve()}|{st_.st_size}|{st_.st_mtime_ns}'.encode()).hexdigest()[:16]}.jpg"
        if not tp.exists():
            raw = videotools.frame(path, at=min(1.0, (out["duration"] or 3) / 3), width=320)
            if raw:
                tp.parent.mkdir(exist_ok=True)
                tp.write_bytes(raw)
        if tp.exists() and tp.stat().st_size < 200_000:
            out["thumb"] = tp
    except Exception:
        pass
    return out


def _video_kw(path):
    """Параметри для bot.send_video / InputMediaVideo."""
    m = video_meta(path)
    kw = {k: m[k] for k in ("width", "height", "duration") if m[k]}
    if m["thumb"]:
        kw["thumbnail"] = FSInputFile(m["thumb"])
    return kw

async def _send_one(bot, channel, kind, path, extra, signature, buttons=None):
    """Надсилає один файл поста в channel. buttons — кнопки під повідомленням
    (для великих файлів через акаунт кнопок не буває — тоді посилання йдуть текстом)."""
    if kind == "video" and path.stat().st_size > BOT_LIMIT:
        await _maybe_compress(path)

    thumb = None
    if kind == "audio":  # обкладинка: налаштування пісні + окрема мініатюра для Telegram
        thumb = await asyncio.to_thread(_prepare_audio, path)

    markup = _markup(buttons)
    if kind == "album":  # 47: кілька відео одним альбомом, підпис — під першим
        from aiogram.types import InputMediaVideo

        vids = album_videos(path.parent)
        if any(v.stat().st_size > BOT_LIMIT for v in vids):
            return await _send_big("album", path, extra, None, channel)
        cap = html.escape(extra) if extra else None
        metas = [await asyncio.to_thread(_video_kw, v) for v in vids]
        media_ = [InputMediaVideo(media=FSInputFile(v), supports_streaming=True, **metas[i],
                                  **({"caption": cap, "parse_mode": "HTML"} if cap and i == 0 else {}))
                  for i, v in enumerate(vids)]
        return await _retry(lambda: bot.send_media_group(channel, media_), "альбом")
    if kind == "video" and (path.parent / "circle.txt").exists():  # 48: кругле відео
        import videotools

        note, dur = await asyncio.to_thread(videotools.circle_file, path.parent)
        msg = await _retry(lambda: bot.send_video_note(channel, FSInputFile(note), length=640, duration=dur,
                                                       **({"reply_markup": markup} if markup else {})), path.name)
        if extra:  # у круга немає підпису — текст окремим повідомленням
            await _retry(lambda: bot.send_message(channel, html.escape(extra), parse_mode="HTML"), "підпис")
        return msg
    if path.stat().st_size > BOT_LIMIT:
        return await _send_big(kind, path, extra, thumb, channel)
    elif kind == "video":
        cap = html.escape(extra) if extra else None
        kw = {"reply_markup": markup} if markup else {}
        kw.update(await asyncio.to_thread(_video_kw, path))  # розмір і мініатюра: інакше на айфоні — квадрат
        return await _retry(
            lambda: bot.send_video(
                channel,
                FSInputFile(path),
                supports_streaming=True,
                caption=cap,
                parse_mode="HTML" if cap else None,
                **kw,
            ),
            path.name,
        )
    else:
        title, performer = _audio_meta(path)
        import audiofix

        dur = audiofix.duration(path) or None  # явна тривалість: Telegram не покаже «00:00»
        return await _retry(
            lambda: bot.send_audio(
                channel,
                FSInputFile(path),
                title=title,
                performer=performer,
                duration=dur,
                caption=signature,
                parse_mode="HTML" if signature else None,
                thumbnail=FSInputFile(thumb) if thumb else None,
                **({"reply_markup": markup} if markup else {}),
            ),
            path.name,
        )


async def preview_folder(folder: Path, channel, on_step=None):
    """Надсилає КОПІЮ поста в канал (наприклад, тестовий): пост лишається в черзі."""
    steps = _plan(folder)
    if not steps:
        raise RuntimeError("У пості немає файлів")
    extra = extra_caption(folder)
    signature, _, buttons = _post_extras(folder)
    bot = _make_bot()
    try:
        for n, (kind, path) in enumerate(steps, 1):
            _step(on_step, _step_text(kind, path, n, len(steps)))
            await _send_one(bot, channel, kind, path, extra, signature, _buttons_for(kind, steps, buttons))
    finally:
        await bot.session.close()
    log.info("Копію поста %s надіслано в %s", folder.name, channel)


def _buttons_for(kind, steps, buttons):
    """Кнопки — під кожною піснею; якщо пісень немає — під відео."""
    if not buttons:
        return None
    has_audio = any(k == "audio" for k, _ in steps)
    return buttons if (kind == "audio" or not has_audio) else None


def _step(on_step, text):
    """Повідомляє панелі, що зараз відбувається (для смужки прогресу). Збій тут не критичний."""
    if on_step:
        try:
            on_step(text)
        except Exception:
            pass


def _step_text(kind, path, n, total):
    what = {"video": "🎬 Надсилаю відео", "album": "🎞 Надсилаю альбом відео"}.get(kind, "🎵 Надсилаю пісню")
    big = " (великий файл, це довше)" if path.stat().st_size > BOT_LIMIT else ""
    return f"{what} · {n} з {total}{big}"


MSGS_FILE = "msgs.json"


def _remember_msg(folder, channel, kind, msg):
    """17. Які повідомлення в каналі належать посту: щоб потім бачити перегляди й прибрати пост з каналу."""
    if isinstance(msg, (list, tuple)):  # альбом — кілька повідомлень
        for m_ in msg:
            _remember_msg(folder, channel, "video" if kind == "album" else kind, m_)
        return
    mid = getattr(msg, "message_id", None) or getattr(msg, "id", None) or (msg if isinstance(msg, int) else None)
    if not mid:
        return
    path = folder / MSGS_FILE
    data = read_json_safe(path, default={}) or {}
    data["chat"] = str(channel)
    data.setdefault("ids", [])
    data.setdefault("kinds", {})
    if int(mid) not in data["ids"]:
        data["ids"].append(int(mid))
        data["kinds"][str(int(mid))] = kind
    try:
        atomic_write_text(path, json.dumps(data))
    except OSError:
        pass


FALLBACK_WORDS = ("unauthorized", "forbidden", "not enough rights", "chat not found", "bot was kicked",
                  "need administrator", "have no rights", "chat_write_forbidden", "bot is not a member",
                  "токен", "token")


def _can_fallback(e):
    """19. Помилка, яку не виправить повтор ботом (токен, права, бота вигнали), а акаунт — може."""
    text = f"{type(e).__name__} {e}".lower()
    if not any(w in text for w in FALLBACK_WORDS):
        return False
    try:
        if not A.load().get("account_fallback", True):
            return False
        import tg_schedule

        return bool(tg_schedule.status()[0])
    except Exception:
        return False


async def _send_via_account(channel, kind, path, extra, signature):
    """19. Той самий файл — від Telegram-акаунта (без кнопок: кнопки вміє лише бот)."""
    import tagger
    import tg_schedule

    if kind == "audio":
        thumb = await asyncio.to_thread(tagger.thumb_file, path)
        return await tg_schedule.send_now_async(path, signature, "audio", thumb=thumb, channel=channel)
    target = album_videos(path.parent) if kind == "album" else path
    return await tg_schedule.send_now_async(target, html.escape(extra) if extra else "", "video", channel=channel)


def _note_fallback(folder, e):
    log.warning("Пост %s: бот не зміг (%s) — надіслано через акаунт", folder.name, e)
    try:
        import passport

        passport.add(folder, f"бот не зміг ({str(e)[:100]}) — надіслано через Telegram-акаунт")
        A.put_state(fallback_used=datetime.now().strftime("%d.%m %H:%M"), fallback_why=str(e)[:200],
                    fallback_at=datetime.now().isoformat(timespec="seconds"))
    except Exception:
        pass


async def post_folder(folder: Path, on_step=None):
    """Публікує пост, а потім переносить папку в done/. on_step(текст) — що робиться зараз."""
    steps = _plan(folder)
    if not steps:
        raise RuntimeError("У пості немає файлів")
    if not botconfig.is_configured():
        raise RuntimeError(f"{botconfig.problem()}: Налаштування -> Бот і канал")
    channel = channel_for(folder)
    signature, _, buttons = _post_extras(folder)  # підпис і кнопки беремо один раз на весь пост

    sent_file = folder / "sent.json"
    sent = set(read_json_safe(sent_file, default=[]) or [])
    if "video.mp4" not in sent and any(k in ("video", "album") for k, _ in steps):
        import videosound

        if await asyncio.to_thread(videosound.ensure, folder, A.load()):  # німе відео — звук із пісні поста
            _step(on_step, "🔊 Додано звук із пісні до відео")
    extra = extra_caption(folder)

    bot = _make_bot()
    try:
        for kind, path in steps:
            if path.name in sent:
                log.info("Пропускаю %s: уже надіслано раніше", path.name)
                continue

            _step(on_step, _step_text(kind, path, steps.index((kind, path)) + 1, len(steps)))
            try:
                msg = await _send_one(bot, channel, kind, path, extra, signature, _buttons_for(kind, steps, buttons))
            except Exception as e:
                if not _can_fallback(e):
                    raise
                _step(on_step, "🛟 Бот не може — надсилаю через Telegram-акаунт")
                msg = await _send_via_account(channel, kind, path, extra, signature)
                _note_fallback(folder, e)
            _remember_msg(folder, channel, kind, msg)

            sent.add(path.name)
            atomic_write_text(sent_file, json.dumps(sorted(sent)))
            log.info("Надіслано: %s (пост %s)", path.name, _short(folder.name))
    finally:
        await bot.session.close()

    _step(on_step, "📦 Переношу пост в архів")
    # Спершу переносимо в архів, і лише потім прибираємо sent.json.
    # Якщо перенесення не вдасться (Windows тримає файл), пост повернеться в
    # чергу разом із sent.json і повторна спроба нічого не продублює.
    DONE.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    dest = DONE / f"{stamp}_{folder.name}"
    n = 1
    while dest.exists():  # два пости в одну секунду не повинні зливатися
        dest = DONE / f"{stamp}_{folder.name}_{n}"
        n += 1
    try:
        import passport

        passport.add(folder, "опубліковано")
        (folder / ".video.orig.mp4").unlink(missing_ok=True)  # оригінал до обрізання — більше не потрібен
    except Exception:
        pass
    try:
        from queueutil import rename_retry

        rename_retry(folder, dest)  # швидко й атомарно (кілька спроб, якщо Windows на мить тримає папку)
    except OSError:
        shutil.move(str(folder), str(dest))
    try:  # пісні, що вийшли, — копією в папку spotify (для плейлиста)
        import spotify

        spotify.export(dest)
    except Exception as e:
        log.warning("Папка spotify: %s", e)
    try:
        (dest / "sent.json").unlink(missing_ok=True)
        renumber_queue()
    except Exception as e:  # пост уже вийшов, тож це не помилка публікації
        log.warning("Після публікації не вдалося прибрати за собою: %s", e)
    log.info("Пост %s опубліковано повністю", _short(folder.name))
