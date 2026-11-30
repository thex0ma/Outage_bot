import asyncio
import com.keyboard as kb
import scripts.schedule as sc
import database.db as db
from aiogram import F 
from aiogram.types import *
from aiogram import Router, Bot
from aiogram.filters import Command, CommandStart
from com.utills import *


router = Router()

@router.callback_query(F.data.startswith('q'))
async def queue_selection(callback: CallbackQuery):
    queue = callback.data[1:]
    data = await db.get_user(callback.from_user.id)
    if data is None:
        await db.add_user(callback.from_user.id, queue)
    else:
        await db.set_user(callback.from_user.id, queue)
    await callback.message.answer(f'Відтепер я буду сповіщати про відключення світла для черги {queue}')
    await callback.answer()

@router.message(CommandStart())
async def start_command(message: Message):
    await message.answer(start, reply_markup=kb.main_menu)
    await message.answer('Обери свою чергу та будь в курсі 💡', reply_markup=kb.queue)
    
    
@router.message(F.text == '👥 Змінити чергу')
async def show_schedule(message: Message):
    await message.answer('Обери свою чергу та будь в курсі 💡', reply_markup=kb.queue)

@router.message(F.text == '⚡ Графік відключення світла')
async def schedule_info(message: Message, bot: Bot):
    id = message.from_user.id
    data = await db.get_user(id)
    if data is None:
        await message.answer('Спочатку обери свою чергу 👥', reply_markup=kb.queue)
        return
    else:
        queue = data[1]
        # await message.answer(f'Графік відключення для {queue}:\n{schedule}')
        table = sc.get_text_schedule(queue)
        rich_message = InputRichMessage(
            blocks=[
                InputRichBlockSectionHeading(
                    text=f"⚡ ГРАФІК ВІДКЛЮЧЕНЬ",
                    size=2
                ),
                InputRichBlockPullQuotation(
                    text=f"За чергою {queue} — графік відключень світла."
                ),
                InputRichBlockDivider(),
                table
            ]
        )

        
        print(InputRichBlockSectionHeading.model_json_schema()["properties"])
        await bot.send_rich_message(
            chat_id=id,
            rich_message=rich_message
            )
        
@router.message(F.text == '🔔 Нагадування')
async def remind(message: Message):
        await message.answer('Ця функція ще в розробці 🔧\nСлідкуйте за оновленнями!')