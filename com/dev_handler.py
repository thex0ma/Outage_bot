import asyncio
import logging
from database.db import get_all_users
from aiogram import F, Router
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.filters import Command
from com import keyboard as kb
from com.loader import OWNER_ID, bot
from pathlib import Path

router = Router(name="developer")
logger = logging.getLogger(__name__)

router.message.filter(F.from_user.id == OWNER_ID)
router.callback_query.filter(F.from_user.id == OWNER_ID)


@router.message(F.text == "🛠 Панель розробника")
async def developer_panel(message: Message):
    logger.info("Owner %s opened the developer panel", message.from_user.id)
    await message.answer("Вітаємо! оберіть дію з меню розробника 🛠", reply_markup=kb.dev_select)

@router.callback_query(F.data.startswith('d'))
async def queue_selection(callback: CallbackQuery):
    data = callback.data[1:]
    if data == 'logs':
        logger.info("Owner %s requested logs", callback.from_user.id)
        for file in Path("logs").iterdir():
            if file.is_file():
                await callback.message.answer_document(
                    document=FSInputFile(file),
                    caption=f"📄 {file.name}"
                )
    elif data == 'users':
        logger.info("Owner %s requested user list", callback.from_user.id)
        users = await get_all_users()
        if not users:
            await callback.message.answer("Немає зареєстрованих користувачів.")
            return
        user_list = "\n".join(f"ID: {user_id}, Черга: {queue_code or 'не обрана'}" for user_id, queue_code in users)
        await callback.message.answer(f"Сумарна кількість користувачів: {len(users)}\nЧас очікування на сповіщення останньому користувачу: ≈{len(users)*0.5-0.5} секунд \nСписок користувачів:\n{user_list}")
    
    await callback.answer()
    
@router.message(Command("message"))
async def show_schedule(message: Message):
    logger.info("Owner %s send message to everyone", message.from_user.id)
    messages = message.text[8:]
    if messages:
        await message.answer('Кожному користувачу буде надіслано повідомлення:\n' + messages)
        users = await get_all_users()
        for user_id, _ in users:
            try:
                banner = FSInputFile("img/message.png")
                await bot.send_photo(
                    photo=banner,
                    caption=(
                        "📢 <b>Оповіщення від розробників</b>\n\n"
                        f"{messages}\n\n"
                    ),
                    parse_mode="HTML",
                    chat_id=user_id
                )
                await asyncio.sleep(0.5)
            except Exception as e:
                logger.error("Failed to send message to user %s: %s", user_id, e)