"""Вхід у Telegram-акаунт просто в програмі (раніше — login.py у терміналі): телефон → код → пароль, якщо він є.

Телефон, код і пароль ніде не зберігаються й не потрапляють у журнали. Після входу лишається лише файл сесії.
"""
import asyncio
import re
import threading

import account

_LOCK = threading.Lock()
_S = {"loop": None, "client": None, "step": "", "phone": "", "hash": "", "api": None}


def _run(coro, timeout=60):
    if _S["loop"] is None:
        loop = asyncio.new_event_loop()
        threading.Thread(target=loop.run_forever, name="tg-login", daemon=True).start()
        _S["loop"] = loop
    fut = asyncio.run_coroutine_threadsafe(coro, _S["loop"])
    try:
        return fut.result(timeout)
    except TimeoutError:
        fut.cancel()
        raise


def _human(e):
    n, s = type(e).__name__, getattr(e, "seconds", 0)
    known = {
        "ApiIdInvalidError": "API ID чи API hash не підійшли. Скопіюй їх ще раз із my.telegram.org.",
        "PhoneNumberInvalidError": "Telegram не знає такого номера. Впиши його з кодом країни: +380…",
        "PhoneNumberBannedError": "Цей номер заблоковано в Telegram.", "PhoneNumberUnoccupiedError": "На цей номер немає акаунта Telegram.",
        "PhoneNumberFloodError": "Забагато спроб із цим номером. Спробуй завтра.",
        "PhoneCodeInvalidError": "Код не підійшов. Перевір і впиши ще раз.", "PhoneCodeEmptyError": "Впиши код із Telegram.",
        "PhoneCodeExpiredError": "Код застарів. Надішли новий.", "PasswordHashInvalidError": "Пароль не підійшов.",
    }
    if n in known:
        return known[n]
    if n in ("FloodWaitError", "FloodError") or s:
        return f"Telegram просить зачекати {max(1, int(s or 60) // 60)} хв і спробувати знову."
    if isinstance(e, (TimeoutError, ConnectionError, OSError, asyncio.TimeoutError)):
        return "Telegram не відповідає. Перевір інтернет і спробуй ще раз."
    return f"Не вдалося ({n}). Спробуй ще раз."


def step():
    """"" — не почато, "code" — чекаємо код, "password" — потрібен пароль."""
    return _S["step"]


async def _close():
    c, _S["client"] = _S["client"], None
    if c is not None:
        try:
            await c.disconnect()
        except Exception:
            pass


def cancel():
    with _LOCK:
        _S.update(step="", phone="", hash="", api=None)
        if _S["loop"] is not None:
            try:
                _run(_close(), 10)
            except Exception:
                pass


def _client(api_id, api_hash):
    from telethon import TelegramClient
    from telethon.sessions import StringSession

    return TelegramClient(StringSession(), api_id, api_hash, device_model="Music L.F.", timeout=20, connection_retries=2, retry_delay=1)


def start(api_id, api_hash, phone):
    """Надсилає код. -> (ок, текст)"""
    api_id, api_hash, phone = str(api_id or "").strip(), str(api_hash or "").strip(), re.sub(r"[^\d+]", "", str(phone or ""))
    if not re.fullmatch(r"\d{3,12}", api_id):
        return False, "API ID — це число з my.telegram.org."
    if not re.fullmatch(r"[0-9a-fA-F]{32}", api_hash):
        return False, "API hash — це 32 символи з my.telegram.org."
    phone = "+" + phone.lstrip("+")
    if not re.fullmatch(r"\+\d{9,15}", phone):
        return False, "Впиши номер із кодом країни: +380…"
    cancel()

    async def go():
        c = _client(int(api_id), api_hash)
        _S["client"] = c
        await c.connect()
        return (await c.send_code_request(phone)).phone_code_hash

    with _LOCK:
        try:
            _S.update(hash=_run(go()), phone=phone, api=(int(api_id), api_hash), step="code")
            return True, "Код надіслано в Telegram."
        except Exception as e:
            text = _human(e)
    cancel()
    return False, text


async def _done():
    from telethon.sessions import StringSession

    c = _S["client"]
    me = await c.get_me()
    name = " ".join(x for x in (getattr(me, "first_name", ""), getattr(me, "last_name", "")) if x) or getattr(me, "username", "") or "акаунт"
    text = StringSession.save(c.session)
    await _close()
    return name, text


def _finish():
    name, text = _run(_done())
    account.write_tg(*_S["api"], text)
    _S.update(step="", phone="", hash="", api=None)
    return name


def code(value):
    """-> (ок, текст, далі): далі — "" (увійшли, текст = ім'я), "code" або "password"."""
    value = re.sub(r"\D", "", str(value or ""))
    if _S["step"] != "code" or _S["client"] is None:
        return False, "Спершу надішли код.", ""
    if not value:
        return False, "Впиши код із Telegram.", "code"
    with _LOCK:
        try:
            _run(_S["client"].sign_in(phone=_S["phone"], code=value, phone_code_hash=_S["hash"]))
            return True, _finish(), ""
        except Exception as e:
            if type(e).__name__ == "SessionPasswordNeededError":
                _S["step"] = "password"
                return True, "Потрібен ще пароль двоетапної перевірки.", "password"
            return False, _human(e), "code"


def password(value):
    """Пароль двоетапної перевірки. -> (ок, текст, далі)"""
    if _S["step"] != "password" or _S["client"] is None:
        return False, "Спершу впиши код.", ""
    if not value:
        return False, "Впиши пароль.", "password"
    with _LOCK:
        try:
            _run(_S["client"].sign_in(password=str(value)))
            return True, _finish(), ""
        except Exception as e:
            return False, _human(e), "password"
