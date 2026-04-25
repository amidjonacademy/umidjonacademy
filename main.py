import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import Config, load_config
from database import Database
from handlers.admin import router as admin_router
from handlers.channel import router as channel_router
from handlers.user import router as user_router
from middlewares.db import DbMiddleware


def setup_logging(log_file: str) -> None:
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(formatter)
    root.addHandler(ch)
    if log_file:
        try:
            fh = logging.FileHandler(log_file, encoding="utf-8")
            fh.setFormatter(formatter)
            root.addHandler(fh)
        except OSError as e:
            logging.getLogger(__name__).warning("Log fayli: %s", e)


async def run_bot(config: Config) -> None:
    setup_logging(config.log_file)
    db = Database(config.database_url)
    await db.init()

    bot = Bot(token=config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.middleware(DbMiddleware(db))

    dp.include_router(admin_router)
    dp.include_router(channel_router)
    dp.include_router(user_router)

    logging.getLogger(__name__).info("Bot ishga tushdi ✅")
    try:
        await dp.start_polling(bot, config=config)
    finally:
        await bot.session.close()
        await db.close()


def main() -> None:
    asyncio.run(run_bot(load_config()))


if __name__ == "__main__":
    main()
