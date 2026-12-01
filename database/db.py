import aiosqlite as sq 
import json
from datetime import datetime
from zoneinfo import ZoneInfo

from scripts.schedule import update_schedule

database = 'database/data.db'
KYIV_TZ = ZoneInfo("Europe/Kyiv")

async def create_db():
    async with sq.connect(database) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                queue_code TEXT DEFAULT NULL,
                subs BOOL DEFAULT FALSE
            )''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS queues (
                q_code TEXT PRIMARY KEY,
                q_schedule TEXT DEFAULT NULL
                )''')
        
        queues = ['1.1', '1.2', '2.1', '2.2', '3.1', '3.2', '4.1', '4.2', '5.1', '5.2', '6.1', '6.2']
        for i in queues:
            await db.execute('INSERT OR IGNORE INTO queues (q_code) VALUES (?)', (i,))
        await db.commit()
        
async def add_user(user_id: int, queue: int):
    async with sq.connect(database) as db:
        await db.execute('INSERT INTO users (id, queue_code) VALUES (?, ?)', (user_id, queue,))
        await db.commit()
        
async def set_user(user_id: int, queue: int):
    async with sq.connect(database) as db:
        await db.execute('UPDATE users SET queue_code = ? WHERE id = ?', (queue, user_id,))
        await db.commit()

async def get_user(user_id: int):
    async with sq.connect(database) as db:
        cursor = await db.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        return await cursor.fetchone()
    
async def get_all_users():
    async with sq.connect(database) as db:
        cursor = await db.execute('SELECT id, queue_code FROM users')
        return await cursor.fetchall() 

async def set_queue():
    async with sq.connect(database) as db:
        list = ['1.1', '1.2', '2.1', '2.2', '3.1', '3.2', '4.1', '4.2', '5.1', '5.2', '6.1', '6.2']
        for i in list:
            schedule = await update_schedule(i)
            string_schedule = json.dumps(
                schedule,
                ensure_ascii=False,
                separators=(',', ':'),
                sort_keys=True,
            )
            await db.execute('UPDATE queues SET q_schedule = ? WHERE q_code = ?', (string_schedule, i,))
        await db.commit()

async def set_queue_schedule(queue_code: str, schedule):
    async with sq.connect(database) as db:
        snapshot_at = datetime.now(KYIV_TZ).isoformat()
        schedule = [
            {**day, 'snapshotAt': snapshot_at}
            if isinstance(day, dict)
            else day
            for day in schedule
        ]
        string_schedule = json.dumps(
            schedule,
            ensure_ascii=False,
            separators=(',', ':'),
            sort_keys=True,
        )
        await db.execute(
            'UPDATE queues SET q_schedule = ? WHERE q_code = ?',
            (string_schedule, queue_code),
        )
        await db.commit()
        
async def get_schedule(queue_code: str):
    async with sq.connect(database) as db:
        cursor = await db.execute('SELECT q_schedule FROM queues WHERE q_code = ?', (queue_code,))
        return await cursor.fetchone()