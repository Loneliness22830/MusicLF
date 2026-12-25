"""Спільні дрібниці для коротких звернень до Telegram з будь-якого потоку."""
import asyncio
import threading


def bot(timeout=25):
    """Бот із коротким тайм-аутом мережі: сповіщення чи питання не мають «вішати» потік на хвилини."""
    import botconfig
    from aiogram import Bot

    try:
        from aiogram.client.session.aiohttp import AiohttpSession

        return Bot(botconfig.token(), session=AiohttpSession(timeout=timeout))
    except ImportError:
        return Bot(botconfig.token())


def run(make_coro):
    """Виконує корутину й повертає результат — і з звичайного потоку, і зсередини вже запущеного
    asyncio-циклу (тоді — в окремому потоці, бо asyncio.run там заборонений)."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(make_coro())
    box = {}

    def worker():
        try:
            box["r"] = asyncio.run(make_coro())
        except BaseException as e:  # noqa: BLE001 — передаємо помилку назад у викликача
            box["e"] = e

    t = threading.Thread(target=worker, name="mlf-tg-call", daemon=True)
    t.start()
    t.join()
    if "e" in box:
        raise box["e"]
    return box.get("r")
