"""Майстер першого запуску: бот → канал → Telegram-акаунт → чат із ботом → розклад. Показується один раз; введене
запам'ятовується для всього комп'ютера (account.py), тож у новій папці вводити знову не треба."""
import asyncio
import re

import account
import appsettings as A
import botconfig
import tglogin

_BOT = {"token": "", "name": ""}  # @імя бота для кнопок-посилань


def needed():
    """Чи показати майстер: дані ще не введено й людина не натискала «Пізніше»."""
    return not botconfig.is_configured() and not A.load_state().get("setup_skip")


async def _me(token):
    from aiogram import Bot
    from aiogram.client.session.aiohttp import AiohttpSession

    bot = Bot(token, session=AiohttpSession(timeout=15))
    try:
        return (await bot.get_me()).username
    finally:
        await bot.session.close()


def _bot_name(token):
    """@імя бота; "" — немає зв'язку; None — Telegram токен не прийняв."""
    if _BOT["token"] == token and _BOT["name"]:
        return _BOT["name"]
    try:
        name = asyncio.run(_me(token))
    except Exception as e:
        return None if type(e).__name__ == "TelegramUnauthorizedError" else ""
    _BOT.update(token=token, name=name)
    return name


def state():
    import chatbot
    import tg_schedule

    cur, S = botconfig.load(), A.load()
    ch, _ = botconfig.normalize_channel(cur["channel"])
    tok = botconfig.valid_token(cur["token"])
    ok, msg = tg_schedule.status()
    return {"ok": True, "saved": account.saved(), "bot": tok, "name": _BOT["name"] if _BOT["token"] == cur["token"] else "",
            "channel": str(ch) if ch is not None else "", "tg": ok, "tg_msg": msg, "login": tglogin.step(),
            "code": chatbot.pair_code(), "chat": bool(chatbot.admin_ids(S)), "chat_on": bool(S["chat_enabled"]),
            "times": list(S["default_times"]), "per": str(S.get("batch_per", "8d")), "sig": S["sig_text"]}


def _bot(data):
    token = re.sub(r"\s", "", str(data.get("token") or "")) or botconfig.load()["token"]
    if not botconfig.valid_token(token):
        return {"ok": False, "why": "Токен має вигляд 123456789:AAH… Скопіюй його повністю з @BotFather."}
    name = _bot_name(token)
    if name is None:
        return {"ok": False, "why": "Telegram не прийняв цей токен. Скопіюй його ще раз із @BotFather."}
    old = botconfig.load()
    botconfig.write_token(token, old["channel"])
    return {"ok": True, "warn": "" if name else "Telegram зараз не відповідає, тому токен збережено без перевірки."}


def _channel(data):
    value, err = botconfig.normalize_channel(data.get("channel"))
    if err:
        return {"ok": False, "why": err[:1].upper() + err[1:] + "."}
    token = botconfig.load()["token"]
    try:
        rows, tok = asyncio.run(botconfig.check_online(token, value))
    except Exception:
        rows, tok = [], None
    bad = [r for r in rows if r[0] != "ok"]
    if tok and bad and not data.get("force"):
        lost = bad[0][1] == "Канал"
        return {"ok": False, "force": True, "why": "Бот не бачить цього каналу. Перевір назву й додай бота адміністратором." if lost
                else "Бот ще не адміністратор каналу або не має права публікувати. Додай його й перевір ще раз."}
    botconfig.save(token, str(value))
    S = A.load()
    if not S["sig_url"].strip():
        A.put(sig_url=botconfig.suggest_link(value))
    title = next((r[2].split(": ", 1)[-1] for r in rows if r[1] == "Канал" and r[0] == "ok"), "")
    account.remember(bot=_BOT["name"])
    return {"ok": True, "title": title, "warn": "" if tok else "Telegram зараз не відповідає, тому канал збережено без перевірки."}


def _login(res):
    ok, text, nxt = res
    if ok and not nxt:  # увійшли: text — ім'я
        account.remember(tg_name=text)
        return {"ok": True, "who": text}
    return {"ok": ok, "why": text}


def handle(data):
    op, out = data.get("op"), {"ok": True}
    if op == "bot":
        out = _bot(data)
    elif op == "channel":
        out = _channel(data)
    elif op == "use":
        try:
            account.restore()
        except ValueError as e:
            out = {"ok": False, "why": str(e)}
    elif op == "forget":
        account.forget()
    elif op == "tg_start":
        ok, text = tglogin.start(data.get("api_id"), data.get("api_hash"), data.get("phone"))
        out = {"ok": ok, "why": text}
    elif op == "tg_code":
        out = _login(tglogin.code(data.get("code")))
    elif op == "tg_pass":
        out = _login(tglogin.password(data.get("password")))
    elif op == "tg_cancel":
        tglogin.cancel()
    elif op == "finish":
        times = [t for t in data.get("times") or [] if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(t))]
        new = {"default_times": sorted(set(times))} if times else {}
        if str(data.get("per")) in A.BATCH_PER:
            new["batch_per"] = str(data["per"])
        if data.get("sig") is not None:
            new["sig_text"] = str(data["sig"]).strip()[:60]
        A.put(**new)
        account.remember(bot=_BOT["name"])
    elif op == "skip":
        tglogin.cancel()
        A.put_state(setup_skip=True)
    return dict(state(), **out)
