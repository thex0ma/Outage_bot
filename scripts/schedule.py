import requests
from aiogram import Bot
from aiogram.types import (
    InputRichBlockTable,
    RichBlockTableCell,
    InputRichMessage,
    InputRichBlockParagraph
)
from datetime import datetime, timedelta


BASE_URL = "https://be-svitlo.oe.if.ua"


def get_queues(): # Send GET request to get list of queues
    url = f"{BASE_URL}/gpv-queue-list"
    r = requests.post(url, timeout=10)
    r.raise_for_status()
    return r.json()


def get_schedule(queue_code: str): # Receive schedule list
    url = f"{BASE_URL}/schedule-by-queue"
    params = {"queue": queue_code}
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    return r.json()


def get_day_schedule(schedule_data, index: int):
    if index >= len(schedule_data):
        return None
    return schedule_data[index]

def extract_shutdown_hours(day_data, queue_code: str):
    if not day_data:
        return []
    queues = day_data.get("queues", {})
    queue_data = queues.get(queue_code, [])
    return [item["shutdownHours"] for item in queue_data]

def update_schedule(queue_code: str):
    schedule = get_schedule(queue_code)
    result = []
    for data in schedule:
        data['scheduleApprovedSince']
        result.append((data['eventDate'], data['scheduleApprovedSince']))
    return result


def get_text_schedule(queue_code: str):
    data = get_schedule(queue_code)

    today_str = datetime.now().strftime("%d.%m.%Y")
    tomorrow_str = (datetime.now() + timedelta(days=1)).strftime("%d.%m.%Y")

    today_data = next((d for d in data if d["eventDate"] == today_str), None)
    tomorrow_data = next((d for d in data if d["eventDate"] == tomorrow_str), None)

    today_hours = extract_shutdown_hours(today_data, queue_code)
    tomorrow_hours = extract_shutdown_hours(tomorrow_data, queue_code)

def get_text_schedule(queue_code: str):
    data = get_schedule(queue_code)

    today_str = datetime.now().strftime("%d.%m.%Y")
    tomorrow_str = (datetime.now() + timedelta(days=1)).strftime("%d.%m.%Y")

    today_data = None
    tomorrow_data = None

    for day in data:
        if day["eventDate"] == today_str:
            today_data = day
        elif day["eventDate"] == tomorrow_str:
            tomorrow_data = day

    today_hours = extract_shutdown_hours(today_data, queue_code)
    tomorrow_hours = extract_shutdown_hours(tomorrow_data, queue_code)

    # Формуємо рядки таблиці
    rows = [
        [
            RichBlockTableCell(
                text="Дата",
                align="center",
                valign="middle",
                is_header=True
            ),
            RichBlockTableCell(
                text="Відключення",
                align="center",
                valign="middle",
                is_header=True
            )
        ]
    ]

    # Сьогодні
    rows.append([
        RichBlockTableCell(
            text="📅 Сьогодні",
            align="left",
            valign="middle"
        ),
        RichBlockTableCell(
            text="\n".join(today_hours) if today_hours else "Немає відключень",
            align="center",
            valign="middle"
        )
    ])

    # Завтра
    if tomorrow_hours:
        rows.append([
            RichBlockTableCell(
                text="📅 Завтра",
                align="left",
                valign="middle"
            ),
            RichBlockTableCell(
                text="\n".join(tomorrow_hours),
                align="center",
                valign="middle"
            )
        ])

    table = InputRichBlockTable(
        cells=rows,
        is_bordered=True,
        is_striped=True,
        is_compact=True
    )

    return InputRichMessage(
        blocks=[
            InputRichBlockParagraph(
                text=f"Графік відключень — черга {queue_code}"
            ),
            table
        ]
    )