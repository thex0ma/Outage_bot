import database.db as db
import asyncio
import json
import scripts.schedule as sc
from com.loader import bot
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

                    text = sc.get_text_schedule(queue_code)

                    for user_id in user_ids:
                        try:
                            await bot.send_message(
                                user_id,
                                f"⚡ Новий графік для черги {queue_code}:\n\n{text}"
                            )
                            await asyncio.sleep(0.5)
                        except Exception as e:
                            print(f"Помилка надсилання {user_id}: {e}")

            # після перевірки оновлюємо всі черги
            await db.set_queue()
            await asyncio.sleep(120)
