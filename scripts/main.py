import database.db as db
import asyncio
from schedule import update_schedule, get_text_schedule
from bot import bot

async def sender():
    while True:
        try:
            for user in data:
                id = user[0]
                queue = user[1]
                data = await db.get_all_users()
                schedule = await update_schedule(queue)
                old_schedule = await db.get_schedule(queue)
                if schedule != old_schedule:
                    # send message to user with id about new schedule
                    await bot.send_message(id, f"Новий графік для черги {queue}: {get_text_schedule(queue)}")
                    await asyncio.sleep(0.8)
            await db.set_queue()
        except Exception as e:
            print(f"Error in scripts.main: {e}")
        await asyncio.sleep(120)
            
            
