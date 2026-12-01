import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher

load_dotenv()

bot = Bot(token=os.getenv("TOKEN"))
dp = Dispatcher()

owner_id = os.getenv("OWNER_ID")
OWNER_ID = int(owner_id) if owner_id else None
