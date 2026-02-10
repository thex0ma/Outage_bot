import asyncio
import scripts.main as sc
from com.utills import *
from aiogram import Bot, Dispatcher
from com.handler import router


async def main():
    bot = Bot(token=token)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
    
    
# Доробити усе до кінця, щоб бот міг працювати, а також додайте функціонал для отримання даних про черги та відключення.