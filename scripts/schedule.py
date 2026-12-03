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


# Синхронно отримує список доступних черг із зовнішнього API.
def get_queues_sync():
    url = f"{BASE_URL}/gpv-queue-list"
    response = requests.post(url, timeout=10)
    response.raise_for_status()
    return response.json()


# Виконує блокувальний HTTP-запит у thread, не зупиняючи event loop бота.
async def get_queues():
    return await asyncio.to_thread(get_queues_sync)


# Синхронно завантажує графік черги та перевіряє базовий формат відповіді.
def get_schedule_sync(queue_code: str):
    url = f"{BASE_URL}/schedule-by-queue"
    response = requests.get(url, params={"queue": queue_code}, timeout=10)
    response.raise_for_status()
    data = response.json()
    # Некоректну відповідь не можна кешувати як справжній графік.
    if not isinstance(data, list):
        raise ValueError("API returned an unexpected schedule format")
    return data


# Асинхронна обгортка для HTTP-запиту конкретної черги.
async def get_schedule(queue_code: str):
    return await asyncio.to_thread(get_schedule_sync, queue_code)


# Дістає день за індексом або повертає None, якщо дані мають інший формат.
def get_day_schedule(schedule_data, index: int):
    # Перевіряє тип і межі перед доступом до елемента списку.
    if not isinstance(schedule_data, list) or index >= len(schedule_data):
        return None
    return schedule_data[index]


# Витягує інтервали потрібної черги, безпечно обробляючи неповні дані API.
def extract_shutdown_hours(day_data, queue_code: str):
    # Кожен наступний рівень перевіряється, щоб некоректна відповідь не ламала бота.
    if not isinstance(day_data, dict):
        return []

    queues = day_data.get("queues", {})
    # У відповіді API поле queues має бути словником.
    if not isinstance(queues, dict):
        return []

    queue_data = queues.get(queue_code, [])
    # Інтервали конкретної черги очікуються списком.
    if not isinstance(queue_data, list):
        return []

    hours = []
    for item in queue_data:
        # Пропускає пошкоджені елементи та порожні значення годин.
        if not isinstance(item, dict):
            continue
        shutdown_hours = item.get("shutdownHours")
        # Додає лише інтервали, які реально повернуло API.
        if shutdown_hours:
            hours.append(shutdown_hours)
    return hours


# Перетворює інтервал HH:MM-HH:MM на хвилини, включно з переходом через північ.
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
    # Нульова або від'ємна різниця означає, що інтервал закінчується наступного дня.
    if duration <= 0:
        duration += 24 * 60
    return duration


# Форматує хвилини у зрозумілий підпис тривалості українською.
def format_duration(minutes: int):
    hours = format(minutes / 60, "g").replace(".", ",")
    return f"{hours} год."


# Готує звичайний список інтервалів і рахує сумарну тривалість відключень.
def format_shutdown_hours(hours):
    formatted = []
    total_minutes = 0
    for interval in hours:
        duration = get_interval_duration_minutes(interval)
        # Якщо API повернув неочікуваний формат часу, показуємо його без тривалості.
        if duration is None:
            formatted.append(f"🔴 {interval}")
            continue
        total_minutes += duration
        formatted.append(
            f"🔴 {interval} ({format_duration(duration)})"
        )
    return "\n".join(formatted), total_minutes


# Оформлює видалені й додані інтервали різними Rich Text стилями.
def format_changed_shutdown_hours(hours, change):
    removed = set(change.get("removed", []))
    added = set(change.get("added", []))
    # Без змін залишаємо стандартне оформлення таблиці.
    if not removed and not added:
        return format_shutdown_hours(hours)

    formatted = []
    total_minutes = 0

    for interval in sorted(removed):
        duration = get_interval_duration_minutes(interval)
        text = interval
        # Тривалість додається лише для інтервалу, який вдалося розібрати.
        if duration is not None:
            text = f"{interval} ({format_duration(duration)})"
        # Кожен інтервал показується з нового рядка в тій самій клітинці.
        if formatted:
            formatted.append("\n")
        formatted.append(RichTextStrikethrough(text=text))

    for interval in hours:
        duration = get_interval_duration_minutes(interval)
        text = interval
        # Суму рахуємо лише за новим актуальним графіком, не за видаленими годинами.
        if duration is not None:
            total_minutes += duration
            text = f"{interval} ({format_duration(duration)})"

        # Розділяє інтервали переносом рядка, а не розділовим знаком.
        if formatted:
            formatted.append("\n")
        # Нові інтервали виділяються зеленим маркером, жирним і підкресленням.
        if interval in added:
            formatted.extend([
                "🟢 ",
                RichTextUnderline(text=RichTextBold(text=text)),
            ])
        else:
            formatted.append(f"🔴 {text}")

    return formatted, total_minutes


# Переводить JSON/список графіків до єдиного формату для порівняння та показу.
def normalize_schedule(queue_code: str, schedule_data):
    # Старий кеш зберігається JSON-рядком, тому спершу розбираємо його.
    if isinstance(schedule_data, str):
        try:
            schedule_data = json.loads(schedule_data)
        except json.JSONDecodeError:
            return None

    # Неправильний верхній рівень означає, що валідної бази для порівняння немає.
    if not isinstance(schedule_data, list):
        return None

    normalized = []
    for day in schedule_data:
        # Беремо тільки об'єкти з датою; старі кеш-пари тут не вважаються графіком.
        if isinstance(day, dict):
            event_date = day.get("eventDate")
            # Запис без дати не можна зіставити з конкретним днем.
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
                        # Не переносимо некоректні записи або порожні інтервали.
                        if isinstance(item, dict)
                        and item.get("shutdownHours")
                    ]
                }
            })

    # Порожній результат не є надійною базою для визначення змін.
    if not normalized:
        return None
    return normalized


# Дістає київський час знімка, який потрібен для виявлення переходу через 00:00.
def get_snapshot_timestamp(schedule_data):
    normalized = normalize_schedule("", schedule_data)
    # Старий або пошкоджений кеш не має часу знімка.
    if normalized is None:
        return None

    # Беремо перший збережений час знімка, щоб визначити момент попереднього опитування.
    snapshot_at = next(
        (day.get("snapshotAt") for day in normalized if day.get("snapshotAt")),
        None,
    )
    # Без timestamp не можна відрізнити зміну від звичайного зміщення дат.
    if not snapshot_at:
        return None

    try:
        timestamp = datetime.fromisoformat(snapshot_at)
    except (TypeError, ValueError):
        return None

    # Час без явного поясу трактуємо як київський для сумісності старих записів.
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=KYIV_TZ)
    return timestamp.astimezone(KYIV_TZ)


# Будує мапу дата -> відсортований набір годин, з яким зручно порівнювати кеші.
def get_hour_snapshot(queue_code: str, schedule_data):
    normalized = normalize_schedule(queue_code, schedule_data)
    # Невалідний кеш не можна трактувати як порожній графік.
    if normalized is None:
        return None

    snapshot = {}
    for day in normalized:
        snapshot[day["eventDate"]] = tuple(sorted(
            extract_shutdown_hours(day, queue_code)
        ))
    return snapshot


# Порівнює графіки сьогодні й завтра та відсікає хибні зміни під час rollover.
def get_schedule_changes(queue_code: str, old_schedule, new_schedule, now=None):
    old_snapshot = get_hour_snapshot(queue_code, old_schedule)
    new_snapshot = get_hour_snapshot(queue_code, new_schedule)
    old_snapshot_at = get_snapshot_timestamp(old_schedule)
    # Без двох коректних графіків і часу старого знімка зміну підтвердити неможливо.
    if old_snapshot is None or new_snapshot is None or old_snapshot_at is None:
        return {}

    now = now or datetime.now(KYIV_TZ)
    # Якщо тест передав час без часового поясу, вважаємо його київським.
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
        # Не сповіщаємо про сьогоднішню дату в короткому вікні звичайного rollover.
        if crossed_midnight_during_check and event_date == now.strftime("%d.%m.%Y"):
            continue
        # Дату, якої API більше не повернув, не порівнюємо з порожнім графіком.
        if event_date not in new_snapshot:
            continue
        # Нову дату графіка поза rollover вважаємо щойно опублікованим розкладом.
        if event_date not in old_snapshot:
            # Поява дати одразу після опівночі може бути лише зсувом горизонту API.
            if crossed_midnight_during_check:
                continue
            changes[event_date] = {
                "removed": [],
                "added": sorted(set(new_snapshot[event_date])),
            }
            continue

        old_hours = set(old_snapshot[event_date])
        new_hours = set(new_snapshot[event_date])
        # Зберігаємо лише інтервали, що фактично додались або зникли.
        if old_hours != new_hours:
            changes[event_date] = {
                "removed": sorted(old_hours - new_hours),
                "added": sorted(new_hours - old_hours),
            }
    return changes


# Перевіряє відповідь API й повертає тільки поля, потрібні для графіка черги.
async def update_schedule(queue_code: str):
    schedule = await get_schedule(queue_code)
    normalized = []
    for day in schedule:
        # Пропускає записи без очікуваного об'єкта дня або дати.
        if not isinstance(day, dict) or not day.get("eventDate"):
            continue

        raw_queues = day.get("queues", {})
        # Пошкоджені вкладені дані замінюються порожньою структурою для цього дня.
        if not isinstance(raw_queues, dict):
            raw_queues = {}
        queue_items = raw_queues.get(queue_code, [])
        # Для обробки інтервалів потрібен список.
        if not isinstance(queue_items, list):
            queue_items = []
        hours = [
            item
            for item in queue_items
            # Відкидає несловникові елементи й порожні інтервали.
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


# Формує Rich Text таблицю на сьогодні й завтра, використовуючи переданий кеш або API.
async def get_text_schedule(queue_code: str, schedule_data=None, changes=None):
    # Якщо кеш не передали, завантажуємо актуальні дані самостійно.
    if schedule_data is None:
        schedule_data = await update_schedule(queue_code)
    # Підтримуємо старий формат кешу, який зберігався JSON-рядком.
    elif isinstance(schedule_data, str):
        schedule_data = json.loads(schedule_data)

    # Захищаємо нижню частину форматування від неочікуваного формату кешу.
    if not isinstance(schedule_data, list):
        schedule_data = []

    normalized_schedule = []
    for day in schedule_data:
        # Нові записи вже мають об'єктний формат і можуть використовуватись напряму.
        if isinstance(day, dict):
            normalized_schedule.append(day)
            continue

        # Конвертуємо старі кеш-пари до мінімального об'єктного формату.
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

    # Знаходимо дані саме на локальну київську дату.
    today_data = next(
        (day for day in schedule_data if day.get("eventDate") == today_str),
        None,
    )
    # Окремо шукаємо завтра; якщо такого дня немає, рядок таблиці не додається.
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

    # Рядок «Завтра» відображаємо лише коли API має дані на цю дату.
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
