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
from com.loader import OWNER_ID


router = Router()
logger = logging.getLogger(__name__)

@router.callback_query(F.data.startswith('q'))
async def queue_selection(callback: CallbackQuery):
    queue = callback.data[1:]
    if queue not in kb.queue_codes:
        logger.warning(
            "Rejected invalid queue selection from user %s",
            callback.from_user.id,
        )
        await callback.answer("Невідома черга.", show_alert=True)
        return
    data = await db.get_user(callback.from_user.id)
    if data is None:
        await db.add_user(callback.from_user.id, queue)
        logger.info(
            "User %s registered with queue %s",
            callback.from_user.id,
            queue,
        )
    else:
        previous_queue = data[1]
        await db.set_user(callback.from_user.id, queue)
        if previous_queue != queue:
            logger.info(
                "User %s changed queue from %s to %s",
                callback.from_user.id,
                previous_queue,
                queue,
            )
        else:
            logger.debug(
                "User %s reselected queue %s",
                callback.from_user.id,
                queue,
            )
    await callback.message.answer(f'Відтепер я буду сповіщати про відключення світла для черги {queue}')
    await callback.answer()

@router.message(CommandStart())
async def start_command(message: Message):
    user_id = message.from_user.id
    is_owner = OWNER_ID is not None and user_id == OWNER_ID
    logger.info(
        "User %s used /start%s",
        user_id,
        " (owner)" if is_owner else "",
    )
    await message.answer(start, reply_markup=kb.get_main_menu(is_owner))
    await message.answer('Обери свою чергу та будь в курсі 💡', reply_markup=kb.queue)
    
    
@router.message(F.text == '👥 Змінити чергу')
async def show_schedule(message: Message):
    logger.info("User %s requested to change queue", message.from_user.id)
    await message.answer('Обери свою чергу та будь в курсі 💡', reply_markup=kb.queue)

@router.message(F.text == '⚡ Графік відключення світла')
async def schedule_info(message: Message, bot: Bot):
    id = message.from_user.id
    logger.info("User %s requested their outage schedule", id)
    data = await db.get_user(id)
    if data is None:
        logger.info("User %s requested a schedule before selecting a queue", id)
        await message.answer('Спочатку обери свою чергу 👥', reply_markup=kb.queue)
        return
    else:
        queue = data[1]
        if queue not in kb.queue_codes:
            logger.warning(
                "User %s has unsupported saved queue %r",
                id,
                queue,
            )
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
                logger.info(
                    "Refreshing legacy or empty schedule cache for queue %s",
                    queue,
                )
                schedule_data = await sc.update_schedule(queue)
                await db.set_queue_schedule(queue, schedule_data)
                source = "API"
            else:
                source = "cache"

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
            logger.info(
                "Served schedule for queue %s to user %s from %s",
                queue,
                id,
                source,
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
        logger.info("User %s opened the reminders feature", message.from_user.id)
        await message.answer('Ця функція ще в розробці 🔧\nСлідкуйте за оновленнями!')


@router.message(F.text == '🛠 Панель розробника')
async def developer_panel(message: Message):
    user_id = message.from_user.id
    if OWNER_ID is None or user_id != OWNER_ID:
        logger.warning(
            "User %s attempted to open the developer panel without authorization",
            user_id,
        )
        return
    else: 
        pass

    logger.info("Owner %s opened the developer panel", user_id)
    await message.answer("Панель розробника поки в розробці 🛠")


@router.message()
async def log_unhandled_message(message: Message):
    user_id = message.from_user.id if message.from_user else "unknown"
    logger.debug(
        "Ignored unhandled message from user %s (content_type=%s)",
        user_id,
        message.content_type,
    )


@router.callback_query()
async def log_unhandled_callback(callback: CallbackQuery):
    logger.debug(
        "Ignored unhandled callback from user %s",
        callback.from_user.id,
    )