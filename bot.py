import asyncio
import scripts.schedule as sc
from scripts.main import sender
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
    asyncio.run(create_db())
    asyncio.run(main())
    
    
# Доробити усе до кінця, щоб бот міг працювати, а також додайте функціонал для отримання даних про черги та відключення.