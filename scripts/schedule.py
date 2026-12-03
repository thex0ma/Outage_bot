import asyncio
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from aiogram.types import (
    InputRichBlockTable,
    RichTextBold,
    RichTextStrikethrough,
    RichTextUnderline,
    RichBlockTableCell,
)


BASE_URL = "https://be-svitlo.oe.if.ua"
KYIV_TZ = ZoneInfo("Europe/Kyiv")


def get_queues_sync():
    url = f"{BASE_URL}/gpv-queue-list"
    response = requests.post(url, timeout=10)
    response.raise_for_status()
    return response.json()


async def get_queues():
    return await asyncio.to_thread(get_queues_sync)


def get_schedule_sync(queue_code: str):
    url = f"{BASE_URL}/schedule-by-queue"
    response = requests.get(url, params={"queue": queue_code}, timeout=10)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, list):
        raise ValueError("API returned an unexpected schedule format")
    return data


async def get_schedule(queue_code: str):
    return await asyncio.to_thread(get_schedule_sync, queue_code)


def get_day_schedule(schedule_data, index: int):
    if not isinstance(schedule_data, list) or index >= len(schedule_data):
        return None
    return schedule_data[index]


def extract_shutdown_hours(day_data, queue_code: str):
    if not isinstance(day_data, dict):
        return []

    queues = day_data.get("queues", {})
    if not isinstance(queues, dict):
        return []

    queue_data = queues.get(queue_code, [])
    if not isinstance(queue_data, list):
        return []

    hours = []
    for item in queue_data:
        if not isinstance(item, dict):
            continue
        shutdown_hours = item.get("shutdownHours")
        if shutdown_hours:
            hours.append(shutdown_hours)
    return hours


def get_interval_duration_minutes(interval: str):
    try:
        start_text, end_text = interval.split("-", 1)
        start = datetime.strptime(start_text.strip(), "%H:%M")
        end = datetime.strptime(end_text.strip(), "%H:%M")
    except (AttributeError, ValueError):
        return None

    start_minutes = start.hour * 60 + start.minute
    end_minutes = end.hour * 60 + end.minute
    duration = end_minutes - start_minutes
    if duration <= 0:
        duration += 24 * 60
    return duration


def format_duration(minutes: int):
    hours = format(minutes / 60, "g").replace(".", ",")
    return f"{hours} год."


def format_shutdown_hours(hours):
    formatted = []
    total_minutes = 0
    for interval in hours:
        duration = get_interval_duration_minutes(interval)
        if duration is None:
            formatted.append(f"🔴 {interval}")
            continue
        total_minutes += duration
        formatted.append(
            f"🔴 {interval} ({format_duration(duration)})"
        )
    return "\n".join(formatted), total_minutes


def format_changed_shutdown_hours(hours, change):
    removed = set(change.get("removed", []))
    added = set(change.get("added", []))
    if not removed and not added:
        return format_shutdown_hours(hours)

    formatted = []
    total_minutes = 0

    for interval in sorted(removed):
        duration = get_interval_duration_minutes(interval)
        text = interval
        if duration is not None:
            text = f"{interval} ({format_duration(duration)})"
        if formatted:
            formatted.append("\n")
        formatted.append(RichTextStrikethrough(text=text))

    for interval in hours:
        duration = get_interval_duration_minutes(interval)
        text = interval
        if duration is not None:
            total_minutes += duration
            text = f"{interval} ({format_duration(duration)})"

        if formatted:
            formatted.append("\n")
        if interval in added:
            formatted.extend([
                "🟢 ",
                RichTextUnderline(text=RichTextBold(text=text)),
            ])
        else:
            formatted.append(f"🔴 {text}")

    return formatted, total_minutes


def normalize_schedule(queue_code: str, schedule_data):
    if isinstance(schedule_data, str):
        try:
            schedule_data = json.loads(schedule_data)
        except json.JSONDecodeError:
            return None

    if not isinstance(schedule_data, list):
        return None

    normalized = []
    for day in schedule_data:
        if isinstance(day, dict):
            event_date = day.get("eventDate")
            if not event_date:
                continue
            normalized.append({
                "eventDate": event_date,
                "scheduleApprovedSince": day.get("scheduleApprovedSince"),
                "snapshotAt": day.get("snapshotAt"),
                "queues": {
                    queue_code: [
                        {"shutdownHours": item["shutdownHours"]}
                        for item in day.get("queues", {}).get(queue_code, [])
                        if isinstance(item, dict)
                        and item.get("shutdownHours")
                    ]
                }
            })

    if not normalized:
        return None
    return normalized


def get_snapshot_timestamp(schedule_data):
    normalized = normalize_schedule("", schedule_data)
    if normalized is None:
        return None

    snapshot_at = next(
        (day.get("snapshotAt") for day in normalized if day.get("snapshotAt")),
        None,
    )
    if not snapshot_at:
        return None

    try:
        timestamp = datetime.fromisoformat(snapshot_at)
    except (TypeError, ValueError):
        return None

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=KYIV_TZ)
    return timestamp.astimezone(KYIV_TZ)


def get_hour_snapshot(queue_code: str, schedule_data):
    normalized = normalize_schedule(queue_code, schedule_data)
    if normalized is None:
        return None

    snapshot = {}
    for day in normalized:
        snapshot[day["eventDate"]] = tuple(sorted(
            extract_shutdown_hours(day, queue_code)
        ))
    return snapshot


def get_schedule_changes(queue_code: str, old_schedule, new_schedule, now=None):
    old_snapshot = get_hour_snapshot(queue_code, old_schedule)
    new_snapshot = get_hour_snapshot(queue_code, new_schedule)
    old_snapshot_at = get_snapshot_timestamp(old_schedule)
    if old_snapshot is None or new_snapshot is None or old_snapshot_at is None:
        return {}

    now = now or datetime.now(KYIV_TZ)
    if now.tzinfo is None:
        now = now.replace(tzinfo=KYIV_TZ)
    now = now.astimezone(KYIV_TZ)

    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    crossed_midnight_during_check = (
        midnight - timedelta(minutes=15)
        <= old_snapshot_at
        < midnight
        and now <= midnight + timedelta(minutes=15)
    )
    relevant_dates = {
        now.strftime("%d.%m.%Y"),
        (now + timedelta(days=1)).strftime("%d.%m.%Y"),
    }

    changes = {}
    for event_date in relevant_dates:
        if crossed_midnight_during_check and event_date == now.strftime("%d.%m.%Y"):
            continue
        if event_date not in old_snapshot or event_date not in new_snapshot:
            continue

        old_hours = set(old_snapshot[event_date])
        new_hours = set(new_snapshot[event_date])
        if old_hours != new_hours:
            changes[event_date] = {
                "removed": sorted(old_hours - new_hours),
                "added": sorted(new_hours - old_hours),
            }
    return changes


async def update_schedule(queue_code: str):
    schedule = await get_schedule(queue_code)
    normalized = []
    for day in schedule:
        if not isinstance(day, dict) or not day.get("eventDate"):
            continue

        raw_queues = day.get("queues", {})
        if not isinstance(raw_queues, dict):
            raw_queues = {}
        queue_items = raw_queues.get(queue_code, [])
        if not isinstance(queue_items, list):
            queue_items = []
        hours = [
            item
            for item in queue_items
            if isinstance(item, dict) and item.get("shutdownHours")
        ]
        normalized.append({
            "eventDate": day["eventDate"],
            "scheduleApprovedSince": day.get("scheduleApprovedSince"),
            "queues": {
                queue_code: [
                    {"shutdownHours": item["shutdownHours"]}
                    for item in hours
                ]
            }
        })
    return normalized


async def get_text_schedule(queue_code: str, schedule_data=None, changes=None):
    if schedule_data is None:
        schedule_data = await update_schedule(queue_code)
    elif isinstance(schedule_data, str):
        schedule_data = json.loads(schedule_data)

    if not isinstance(schedule_data, list):
        schedule_data = []

    normalized_schedule = []
    for day in schedule_data:
        if isinstance(day, dict):
            normalized_schedule.append(day)
            continue

        if isinstance(day, (list, tuple)) and len(day) >= 1:
            normalized_schedule.append({
                "eventDate": day[0],
                "scheduleApprovedSince": day[1] if len(day) > 1 else None,
                "queues": {queue_code: []},
            })
    schedule_data = normalized_schedule

    now = datetime.now(KYIV_TZ)
    today_str = now.strftime("%d.%m.%Y")
    tomorrow_str = (now + timedelta(days=1)).strftime("%d.%m.%Y")

    today_data = next(
        (day for day in schedule_data if day.get("eventDate") == today_str),
        None,
    )
    tomorrow_data = next(
        (day for day in schedule_data if day.get("eventDate") == tomorrow_str),
        None,
    )

    today_hours = extract_shutdown_hours(today_data, queue_code)
    tomorrow_hours = extract_shutdown_hours(tomorrow_data, queue_code)
    changes = changes or {}
    today_text, today_total_minutes = format_changed_shutdown_hours(
        today_hours,
        changes.get(today_str, {}),
    )
    tomorrow_text, tomorrow_total_minutes = format_changed_shutdown_hours(
        tomorrow_hours,
        changes.get(tomorrow_str, {}),
    )

    rows = [
        [
            RichBlockTableCell(
                text="Дата",
                align="center",
                valign="middle",
                is_header=True,
            ),
            RichBlockTableCell(
                text="Відключення",
                align="center",
                valign="middle",
                is_header=True,
            ),
        ],
        [
            RichBlockTableCell(
                text=f"📅 Сьогодні ({format_duration(today_total_minutes)})",
                align="left",
                valign="middle",
            ),
            RichBlockTableCell(
                text=today_text if today_hours else "Немає відключень",
                align="center",
                valign="middle",
            ),
        ],
    ]

    if tomorrow_data is not None:
        rows.append([
            RichBlockTableCell(
                text=f"📅 Завтра ({format_duration(tomorrow_total_minutes)})",
                align="left",
                valign="middle",
            ),
            RichBlockTableCell(
                text=tomorrow_text if tomorrow_hours else "Немає відключень",
                align="center",
                valign="middle",
            ),
        ])

    return InputRichBlockTable(
        cells=rows,
        is_bordered=True,
        is_striped=True,
        is_compact=True,
    )
