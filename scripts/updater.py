import database.db as db
import asyncio
import json
import scripts.schedule as sc
from com.loader import bot
from aiogram.types import InputRichMessage, InputRichBlockSectionHeading, InputRichBlockPullQuotation, InputRichBlockDivider
from collections import defaultdict


async def sender():
    while True:
            users = await db.get_all_users()

            # групуємо користувачів по чергах
            queues = defaultdict(list)
            for user_id, queue_code in users:
                if queue_code:
                    queues[queue_code].append(user_id)

            for queue_code, user_ids in queues.items():

                # отримуємо новий графік
                new_schedule = sc.update_schedule(queue_code)
                new_schedule = json.dumps(new_schedule)
                # отримуємо старий графік
                old_schedule_data = await db.get_schedule(queue_code)
                old_schedule = old_schedule_data[0] if old_schedule_data else None
                print(old_schedule, new_schedule)

                if new_schedule != old_schedule:

                    for user_id in user_ids:
                        try:
                            table = sc.get_text_schedule(queue_code)
                            rich_message = InputRichMessage(
                                blocks=[
                                    InputRichBlockSectionHeading(
                                        text=f"⚡ ГРАФІК ВІДКЛЮЧЕНЬ",
                                        size=2
                                    ),
                                    InputRichBlockPullQuotation(
                                        text=f"Черга {queue_code} — графік успішно оновлено."
                                    ),
                                    InputRichBlockDivider(),
                                    table
                                ]
                            )
                            await bot.send_rich_message(
                                        chat_id=user_id,
                                        rich_message=rich_message
                                        )
                            await asyncio.sleep(0.5)
                        except Exception as e:
                            print(f"Помилка надсилання {user_id}: {e}")

            # після перевірки оновлюємо всі черги
            await db.set_queue()
            await asyncio.sleep(120)
