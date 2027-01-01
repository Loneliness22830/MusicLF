"""Легка заміна бібліотеки aiogram для нової програми (без браузера).

aiogram тримає в пам'яті понад 150 МБ описів усього Telegram, а програмі потрібно менше двадцяти запитів.
Тут — лише вони, на стандартних засобах Python. Решта коду програми не змінюється: install() підставляє
цей файл замість aiogram, з тими самими назвами. Стара програма (panel.py) працює зі справжнім aiogram.
"""
import asyncio
import http.client
import json
import logging
import mimetypes
import os
import secrets
import socket
import ssl
import sys
import types
import urllib.parse
from pathlib import Path

API = os.environ.get("MLF_TG_API", "https://api.telegram.org")
CHUNK = 256 * 1024
POLL = 10  # секунд Telegram тримає запит «чи є щось нове»
log = logging.getLogger("musiclf")


# ---------------------------------------------------------------------
#  Помилки (назви й тексти — як в aiogram: на них спирається решта програми)
# ---------------------------------------------------------------------
class TelegramAPIError(Exception):
    label = "Telegram server says"

    def __init__(self, message, method=None):
        super().__init__(message)
        self.message, self.method = message, method

    def __str__(self):
        return f"{self.label} - {self.message}"


class TelegramNetworkError(TelegramAPIError):
    label = "HTTP Client says"


class TelegramRetryAfter(TelegramAPIError):
    def __init__(self, message, retry_after, method=None):
        super().__init__(message, method)
        self.retry_after = int(retry_after)


class TelegramBadRequest(TelegramAPIError):
    pass


class TelegramNotFound(TelegramAPIError):
    pass


class TelegramConflictError(TelegramAPIError):
    pass


class TelegramUnauthorizedError(TelegramAPIError):
    pass


class TelegramForbiddenError(TelegramAPIError):
    pass


class TelegramServerError(TelegramAPIError):
    pass


class TelegramEntityTooLarge(TelegramNetworkError):
    pass


_BY_CODE = {400: TelegramBadRequest, 401: TelegramUnauthorizedError, 403: TelegramForbiddenError,
            404: TelegramNotFound, 409: TelegramConflictError, 413: TelegramEntityTooLarge}


# ---------------------------------------------------------------------
#  Дані
# ---------------------------------------------------------------------
class Obj:
    """Відповідь Telegram: поля доступні через крапку, відсутнє поле — None."""

    def __init__(self, data):
        self._data = data

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        data = self._data
        key = "from" if name == "from_user" else name
        if key not in data:
            if name.startswith("can_"):  # право, про яке Telegram не сказав, — це не «ні»
                raise AttributeError(name)
            return None
        return data[key]

    def __repr__(self):
        return f"Obj({self._data!r})"


class Message(Obj):
    def answer(self, text, **kw):
        return self._bot.send_message(self.chat.id, text, **kw)

    def edit_text(self, text, **kw):
        return self._bot.edit_message_text(text=text, chat_id=self.chat.id, message_id=self.message_id, **kw)


class CallbackQuery(Obj):
    def answer(self, text=None, **kw):
        return self._bot.answer_callback_query(self.id, text=text, **kw)


def _wrap(data, bot, cls=Obj):
    if isinstance(data, list):
        return [_wrap(x, bot, cls) for x in data]
    if not isinstance(data, dict):
        return data
    if "message_id" in data and "chat" in data:
        cls = Message
    out = cls({k: _wrap(v, bot) for k, v in data.items()})
    out._bot = bot
    return out


class _Type(dict):
    """InlineKeyboardMarkup, BotCommand тощо — звичайні словники; порожні поля не надсилаються."""

    def __init__(self, **kw):
        super().__init__({k: v for k, v in kw.items() if v is not None})


class InlineKeyboardMarkup(_Type):
    pass


class InlineKeyboardButton(_Type):
    pass


class LinkPreviewOptions(_Type):
    pass


class BotCommand(_Type):
    pass


class InputMediaVideo(_Type):
    def __init__(self, **kw):
        super().__init__(type="video", **kw)


class FSInputFile:
    def __init__(self, path, filename=None):
        self.path, self.data = str(path), None
        self.filename = filename or Path(path).name

    def size(self):
        return os.path.getsize(self.path)

    def chunks(self):
        with open(self.path, "rb") as f:
            while True:
                part = f.read(CHUNK)
                if not part:
                    return
                yield part


class BufferedInputFile(FSInputFile):
    def __init__(self, file, filename):
        self.path, self.data, self.filename = "", bytes(file), filename

    def size(self):
        return len(self.data)

    def chunks(self):
        yield self.data


# ---------------------------------------------------------------------
#  Запити
# ---------------------------------------------------------------------
_CTX = {"ssl": None}


def _ssl():
    if _CTX["ssl"] is None:
        ctx = ssl.create_default_context()
        try:  # на «чистому» Windows потрібного сертифіката може ще не бути в системі
            import certifi

            ctx.load_verify_locations(certifi.where())
        except Exception:
            pass
        _CTX["ssl"] = ctx
    return _CTX["ssl"]


def _plain(value, files):
    """Значення для форми: файли відкладаються у files, решта — текст."""
    if isinstance(value, FSInputFile):
        name = secrets.token_urlsafe(8)
        files.append((name, value))
        return f"attach://{name}"
    if isinstance(value, dict):
        return {k: _plain(v, files) for k, v in value.items() if v is not None}
    if isinstance(value, (list, tuple)):
        return [_plain(v, files) for v in value]
    return value


def _form(params):
    """-> (поля [(назва, текст)], файли [(назва, файл)])."""
    fields, files = [], []
    for key, value in params.items():
        if value is None:
            continue
        if isinstance(value, FSInputFile):
            files.append((key, value))
            continue
        value = _plain(value, files)
        if isinstance(value, bool):
            value = "true" if value else "false"
        elif isinstance(value, (dict, list)):
            value = json.dumps(value, ensure_ascii=False)
        fields.append((key, str(value)))
    return fields, files


def _multipart(fields, files):
    """-> (заголовки, генератор частин). Файли читаються шматками, а не цілком у пам'ять."""
    edge = "mlf" + secrets.token_hex(16)
    head = [(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n').encode("utf-8") for k, v in fields]
    parts = []
    for key, f in files:
        name = f.filename.replace("\\", "\\\\").replace('"', '\\"').replace("\r", " ").replace("\n", " ")
        kind = mimetypes.guess_type(f.filename)[0] or "application/octet-stream"
        parts.append((f'--{edge}\r\nContent-Disposition: form-data; name="{key}"; filename="{name}"\r\n'
                      f"Content-Type: {kind}\r\n\r\n".encode("utf-8"), f))
    tail = f"--{edge}--\r\n".encode()
    total = sum(map(len, head)) + sum(len(h) + f.size() + 2 for h, f in parts) + len(tail)

    def body():
        yield from head
        for h, f in parts:
            yield h
            yield from f.chunks()
            yield b"\r\n"
        yield tail

    return {"Content-Type": f"multipart/form-data; boundary={edge}", "Content-Length": str(total)}, body()


def _connect(timeout):
    u = urllib.parse.urlsplit(API)
    if u.scheme == "http":
        return http.client.HTTPConnection(u.hostname, u.port, timeout=timeout)
    return http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=timeout, context=_ssl())


def _net_error(err, method):
    kind = type(err).__name__
    if isinstance(err, (socket.timeout, TimeoutError)):
        return TelegramNetworkError("Request timeout error", method)
    if isinstance(err, (socket.gaierror, ConnectionError)):
        return TelegramNetworkError(f"ClientConnectorError: Cannot connect to host api.telegram.org:443 [{err}]", method)
    return TelegramNetworkError(f"{kind}: {err}", method)


def _request(token, method, params, timeout):
    fields, files = _form(params)
    if files:
        headers, body = _multipart(fields, files)
    else:
        body = urllib.parse.urlencode(fields).encode()
        headers = {"Content-Type": "application/x-www-form-urlencoded", "Content-Length": str(len(body))}
    con = _connect(timeout)
    try:
        con.request("POST", f"/bot{token}/{method}", body=body, headers=headers)
        resp = con.getresponse()
        raw, code = resp.read(), resp.status
    except (OSError, http.client.HTTPException) as err:
        raise _net_error(err, method) from None  # без ланцюжка: у ньому могла б опинитись адреса з токеном
    finally:
        con.close()
    try:
        data = json.loads(raw)
    except ValueError:
        if code >= 500:
            raise TelegramServerError({502: "Bad Gateway", 503: "Service Unavailable", 504: "Gateway Timeout"}
                                      .get(code, "Internal Server Error"), method) from None
        raise TelegramNetworkError(f"незрозуміла відповідь ({code})", method) from None
    if data.get("ok"):
        return data.get("result")
    text = str(data.get("description") or f"помилка {code}")
    extra = data.get("parameters") or {}
    if extra.get("retry_after"):
        raise TelegramRetryAfter(text, extra["retry_after"], method)
    code = int(data.get("error_code") or code)
    raise (_BY_CODE.get(code) or (TelegramServerError if code >= 500 else TelegramAPIError))(text, method)


def _download(token, file_path, dest, timeout):
    con = _connect(timeout)
    try:
        con.request("GET", f"/file/bot{token}/{urllib.parse.quote(file_path)}")
        resp = con.getresponse()
        if resp.status != 200:
            raise TelegramNetworkError(f"файл не віддається ({resp.status})", "download")
        with open(dest, "wb") as f:
            while True:
                part = resp.read(CHUNK)
                if not part:
                    break
                f.write(part)
    except (OSError, http.client.HTTPException) as err:
        raise _net_error(err, "download") from None
    finally:
        con.close()


class AiohttpSession:
    def __init__(self, timeout=60, **_):
        self.timeout = float(timeout or 60)

    async def close(self):
        pass


class Bot:
    def __init__(self, token, session=None, **_):
        self.token, self.session = token, session or AiohttpSession()

    async def call(self, method, timeout=None, **params):
        got = await asyncio.to_thread(_request, self.token, method, params, timeout or self.session.timeout)
        return _wrap(got, self)

    def get_me(self):
        return self.call("getMe")

    def get_chat(self, chat_id):
        return self.call("getChat", chat_id=chat_id)

    def get_chat_member(self, chat_id, user_id):
        return self.call("getChatMember", chat_id=chat_id, user_id=user_id)

    def get_chat_member_count(self, chat_id):
        return self.call("getChatMemberCount", chat_id=chat_id)

    def send_message(self, chat_id, text, **kw):
        return self.call("sendMessage", chat_id=chat_id, text=text, **kw)

    def edit_message_text(self, text, **kw):
        return self.call("editMessageText", text=text, **kw)

    def answer_callback_query(self, callback_query_id, **kw):
        return self.call("answerCallbackQuery", callback_query_id=callback_query_id, **kw)

    def send_photo(self, chat_id, photo, **kw):
        return self.call("sendPhoto", chat_id=chat_id, photo=photo, **kw)

    def send_animation(self, chat_id, animation, **kw):
        return self.call("sendAnimation", chat_id=chat_id, animation=animation, **kw)

    def send_sticker(self, chat_id, sticker, **kw):
        return self.call("sendSticker", chat_id=chat_id, sticker=sticker, **kw)

    def send_video(self, chat_id, video, **kw):
        return self.call("sendVideo", chat_id=chat_id, video=video, **kw)

    def send_video_note(self, chat_id, video_note, **kw):
        return self.call("sendVideoNote", chat_id=chat_id, video_note=video_note, **kw)

    def send_audio(self, chat_id, audio, **kw):
        return self.call("sendAudio", chat_id=chat_id, audio=audio, **kw)

    def send_media_group(self, chat_id, media, **kw):
        return self.call("sendMediaGroup", chat_id=chat_id, media=media, **kw)

    def send_poll(self, chat_id, question, options, **kw):
        return self.call("sendPoll", chat_id=chat_id, question=question, options=list(options), **kw)

    def send_chat_action(self, chat_id, action, **kw):
        return self.call("sendChatAction", chat_id=chat_id, action=action, **kw)

    def pin_chat_message(self, chat_id, message_id, **kw):
        return self.call("pinChatMessage", chat_id=chat_id, message_id=message_id, **kw)

    def unpin_chat_message(self, chat_id, message_id=None, **kw):
        return self.call("unpinChatMessage", chat_id=chat_id, message_id=message_id, **kw)

    def delete_message(self, chat_id, message_id):
        return self.call("deleteMessage", chat_id=chat_id, message_id=message_id)

    def delete_messages(self, chat_id, message_ids):
        return self.call("deleteMessages", chat_id=chat_id, message_ids=message_ids)

    def set_my_commands(self, commands, **kw):
        return self.call("setMyCommands", commands=commands, **kw)

    def __getattr__(self, name):
        """Решта запитів — за тим самим правилом: edit_message_caption -> editMessageCaption (параметри — лише за назвою)."""
        if name.startswith("_") or "_" not in name:
            raise AttributeError(name)
        head, *rest = name.split("_")
        method = head + "".join(w.capitalize() for w in rest)
        return lambda **kw: self.call(method, **kw)

    async def download(self, file, destination, timeout=60, **_):
        info = await self.call("getFile", file_id=getattr(file, "file_id", None) or file)
        await asyncio.to_thread(_download, self.token, info.file_path, destination, timeout)


# ---------------------------------------------------------------------
#  Читання повідомлень
# ---------------------------------------------------------------------
class Dispatcher:
    def __init__(self, **_):
        self._on, self._stop, self._tasks = {}, None, set()

    def _add(self, kind):
        def deco(fn):
            self._on[kind] = fn
            return fn

        return deco

    def message(self, *_, **__):
        return self._add("message")

    def callback_query(self, *_, **__):
        return self._add("callback_query")

    def chat_member(self, *_, **__):
        return self._add("chat_member")

    async def _run(self, fn, event):
        try:
            await fn(event)
        except Exception as err:
            log.exception("Помилка обробки повідомлення в чаті: %s", err)

    async def start_polling(self, bot, allowed_updates=None, **_):
        self._stop = asyncio.Event()
        offset, wait = None, 1
        while not self._stop.is_set():
            try:
                got = await asyncio.to_thread(_request, bot.token, "getUpdates",
                                              {"offset": offset, "timeout": POLL, "allowed_updates": allowed_updates}, POLL + 25)
                wait = 1
            except asyncio.CancelledError:
                raise
            except TelegramUnauthorizedError:
                raise
            except Exception as err:  # немає зв'язку — тихо пробуємо ще, рідше й рідше
                log.info("Чат з ботом: %s, повтор за %s с", err, wait)
                pause = getattr(err, "retry_after", 0) or wait
                wait = min(30, wait * 2)
                try:
                    await asyncio.wait_for(self._stop.wait(), pause)
                except asyncio.TimeoutError:
                    pass
                continue
            for upd in got or []:
                offset = int(upd["update_id"]) + 1
                for kind, fn in self._on.items():
                    if kind in upd:
                        cls = CallbackQuery if kind == "callback_query" else Obj
                        event = _wrap(upd[kind], bot, cls)
                        t = asyncio.create_task(self._run(fn, event))
                        self._tasks.add(t)
                        t.add_done_callback(self._tasks.discard)
        if self._tasks:  # дати договорити те, що вже почали
            await asyncio.wait(self._tasks, timeout=10)
        if offset:  # прочитане — підтвердити, щоб після перезапуску не прийшло вдруге
            try:
                await asyncio.to_thread(_request, bot.token, "getUpdates", {"offset": offset, "timeout": 0, "limit": 1}, 10)
            except Exception:
                pass

    async def stop_polling(self):
        if self._stop:
            self._stop.set()


# ---------------------------------------------------------------------
#  Підстановка замість aiogram
# ---------------------------------------------------------------------
def install():
    """Викликати до першого імпорту sender / chatbot. Справжній aiogram тоді не завантажується взагалі."""
    here = sys.modules[__name__]

    def mod(name, names):
        m = types.ModuleType(name)
        for n in names:
            setattr(m, n, getattr(here, n))
        sys.modules[name] = m
        return m

    root = mod("aiogram", ["Bot", "Dispatcher"])
    root.__path__ = []
    root.__version__ = "lite"
    root.exceptions = mod("aiogram.exceptions", [n for n in dir(here) if n.startswith("Telegram")])
    root.types = mod("aiogram.types", ["FSInputFile", "BufferedInputFile", "InlineKeyboardMarkup", "InlineKeyboardButton",
                                       "LinkPreviewOptions", "BotCommand", "InputMediaVideo", "Message", "CallbackQuery"])
    for name in ("aiogram.client", "aiogram.client.session"):
        mod(name, []).__path__ = []
    mod("aiogram.client.session.aiohttp", ["AiohttpSession"])
