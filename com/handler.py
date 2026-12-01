import json
import logging
import com.keyboard as kb
import scripts.schedule as sc
import database.db as db
from aiogram import F 
from aiogram.types import *
from aiogram import Router, Bot
from aiogram.filters import Command, CommandStart
from com.utills import *


router = Router()
logger = logging.getLogger(__name__)

@router.callback_query(F.data.startswith('q'))
async def queue_selection(callback: CallbackQuery):
    queue = callback.data[1:]
    if queue not in kb.queue_codes:
        await callback.answer("Невідома черга.", show_alert=True)
        return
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
        if queue not in kb.queue_codes:
            await message.answer(
                "Збережена черга більше не підтримується. Обери чергу ще раз 👥",
                reply_markup=kb.queue,
            )
            return
        try:
            cached = await db.get_schedule(queue)
            schedule_data = json.loads(cached[0]) if cached and cached[0] else None

            cache_is_normalized = (
                isinstance(schedule_data, list)
                and bool(schedule_data)
                and all(isinstance(day, dict) for day in schedule_data)
                if schedule_data is not None
                else False
            )
            if not cache_is_normalized:
                schedule_data = await sc.update_schedule(queue)
                await db.set_queue_schedule(queue, schedule_data)

            table = await sc.get_text_schedule(queue, schedule_data)
            rich_message = InputRichMessage(
                blocks=[
                    InputRichBlockSectionHeading(
                        text="⚡ ГРАФІК ВІДКЛЮЧЕНЬ",
                        size=2,
                    ),
                    InputRichBlockPullQuotation(
                        text=f"За чергою {queue} — графік відключень світла.",
                    ),
                    InputRichBlockDivider(),
                    table,
                ]
            )
            await bot.send_rich_message(
                chat_id=id,
                rich_message=rich_message,
            )
        except Exception:
            logger.exception(
                "Failed to show schedule for queue %s to user %s",
                queue,
                id,
            )
            await message.answer(
                "Не вдалося отримати графік. Спробуйте ще раз трохи пізніше ⚙️"
            )
        
@router.message(F.text == '🔔 Нагадування')
async def remind(message: Message):
        await message.answer('Ця функція ще в розробці 🔧\nСлідкуйте за оновленнями!')