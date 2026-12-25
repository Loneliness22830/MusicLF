import asyncio
import os
import shutil
from datetime import datetime
from pathlib import Path
import frame


# ====== ВПИШИ СВОЄ ======
TOKEN = ""  # токен і канал вводяться в програмі (credentials.json), тут порожньо
CHANNEL = ""
SIGNATURE = '<a href="https://t.me/ТВІЙ_КАНАЛ"><b><i>Music L.F.</i></b></a>'
# ========================

BASE = Path(__file__).parent
QUEUE = BASE / "queue"
DONE = BASE / "done"


@frame.once(copy=list)
def list_queue():
    try:
        with os.scandir(QUEUE) as it:  # тип запису вже відомий зі списку — окремо кожну папку не питаємо
            return [QUEUE / n for n in sorted(e.name for e in it if e.name.isdigit() and e.is_dir())]
    except FileNotFoundError:
        QUEUE.mkdir(exist_ok=True)
        return []


def renumber_queue():
    """Перенумеровує чергу: 001, 002, 003... без пропусків."""
    folders = list_queue()
    if [f.name for f in folders] == [f"{i:03d}" for i in range(1, len(folders) + 1)]:
        return
    tmp = []
    for i, f in enumerate(folders):
        t = f.with_name(f"tmp_{i}")
        f.rename(t)
        tmp.append(t)
    for i, t in enumerate(tmp, 1):
        t.rename(QUEUE / f"{i:03d}")


async def post_folder(folder: Path):
    """Публікує одну папку в канал і переносить її в done/."""
    from aiogram import Bot  # важкі бібліотеки — лише тут, а не при кожному імпорті poster
    from aiogram.types import FSInputFile
    from mutagen.easyid3 import EasyID3

    bot = Bot(TOKEN)
    try:
        video = folder / "video.mp4"
        if video.exists():
            await bot.send_video(CHANNEL, FSInputFile(video), supports_streaming=True)

        for song in sorted(folder.glob("*.mp3")):
            try:
                tags = EasyID3(song)
            except Exception:
                tags = {}
            await bot.send_audio(
                CHANNEL,
                FSInputFile(song),
                title=tags.get("title", [song.stem])[0],
                performer=tags.get("artist", ["Music L.F."])[0],
                caption=SIGNATURE,
                parse_mode="HTML",
            )
    finally:
        await bot.session.close()

    DONE.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    shutil.move(str(folder), DONE / f"{stamp}_{folder.name}")
    renumber_queue()


async def post_next():
    folders = list_queue()
    if folders:
        await post_folder(folders[0])


if __name__ == "__main__":
    # для запуску за розкладом (cron / Планувальник завдань)
    asyncio.run(post_next())
