import database.db as db
import asyncio

async def sender():
    while True:
        data = await db.get_all_users()
        for user in data:
            user = user[0]