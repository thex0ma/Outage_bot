import asyncio
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.updater import sender
from com.utills import *
from aiogram import Bot, Dispatcher
from com.handler import router
from com.dev_handler import router as dev_router
from database.db import create_db
from com.loader import OWNER_ID, bot, dp


logger = logging.getLogger(__name__)
KYIV_TZ = ZoneInfo("Europe/Kyiv")


class KyivFormatter(logging.Formatter):
    def formatTime(self, record, datefmt=None):
        timestamp = datetime.fromtimestamp(record.created, KYIV_TZ)
        if datefmt:
            return timestamp.strftime(datefmt)
        return timestamp.isoformat()


class TransientTelegramLogFilter(logging.Filter):
    def filter(self, record):
        if record.name != "aiogram.dispatcher":
            return True

        message = record.getMessage()
        if message.startswith("Sleep for ") and "try again" in message:
            return False

        if not message.startswith("Failed to fetch updates - "):
            return True

        error = record.args[0] if record.args else None
        error_type = type(error).__name__ if error is not None else ""
        if error_type == "TelegramRetryAfter":
            record.msg = "Telegram polling rate-limited; automatic retry scheduled"
        elif error_type == "TelegramServerError":
            record.msg = "Telegram API temporarily unavailable; automatic retry scheduled"
        elif error_type == "TelegramNetworkError":
            record.msg = "Network issue while polling Telegram; automatic retry scheduled"
        else:
            record.msg = "Telegram polling failed; automatic retry scheduled"
        record.args = ()
        record.levelno = logging.WARNING
        record.levelname = logging.getLevelName(logging.WARNING)
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None
        return True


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
    file_handler.setLevel(logging.INFO)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    formatter = KyivFormatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s:%(lineno)d | >. %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    transient_telegram_filter = TransientTelegramLogFilter()
    file_handler.addFilter(transient_telegram_filter)
    console_handler.addFilter(transient_telegram_filter)
    logging.basicConfig(
        level=logging.INFO,
        handlers=[
            file_handler,
            console_handler,
        ],
        force=True
        )
    for logger_name in ("aiogram", "aiohttp", "urllib3"):
        logging.getLogger(logger_name).setLevel(logging.INFO)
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