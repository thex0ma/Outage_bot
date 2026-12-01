import asyncio
import logging
from scripts.updater import sender
from com.utills import *
from aiogram import Bot, Dispatcher
from com.handler import router
from database.db import create_db
from com.loader import bot, dp

async def main():
    dp.include_router(router)
    asyncio.create_task(sender())
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s:%(lineno)d | >. %(message)s",
        filename="logs/allbot.log",
        filemode="w",
        datefmt="%Y-%m-%d %H:%M:%S",
        encoding="utf-8",
        force=True
        )
    logging.getLogger().addHandler(logging.StreamHandler())
    asyncio.run(create_db())
    logging.getLogger(__name__).info("Database created successfully.")
    asyncio.run(main())