import asyncio
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from scripts.updater import sender
from com.utills import *
from aiogram import Bot, Dispatcher
from com.handler import router
from com.dev_handler import router as dev_router
from database.db import create_db
from com.loader import OWNER_ID, bot, dp


logger = logging.getLogger(__name__)


async def main():
    dp.include_router(dev_router)
    dp.include_router(router)
    updater_task = asyncio.create_task(sender(), name="schedule-updater")
    logger.info("Starting Telegram polling and schedule updater")
    try:
        await dp.start_polling(bot)
    finally:
        updater_task.cancel()
        await asyncio.gather(updater_task, return_exceptions=True)
        logger.info("Telegram polling stopped")

if __name__ == "__main__":
    Path("logs").mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        "logs/allbot.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s:%(lineno)d | >. %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            file_handler,
            console_handler,
        ],
        force=True
        )
    logger.info("Bot process starting")
    try:
        asyncio.run(create_db())
        logger.info("Database initialized")
        if OWNER_ID is None:
            logger.warning(
                "OWNER_ID is not configured; developer panel is disabled"
            )
        asyncio.run(main())
    except Exception:
        logger.exception("Bot process stopped because of an unhandled error")
        raise