import requests
from datetime import datetime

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


def get_text_schedule(queue_code: str):
    data = get_schedule(queue_code)

    today = get_day_schedule(data, 1)
    tomorrow = get_day_schedule(data, 0)

    today_hours = extract_shutdown_hours(today, queue_code)
    tomorrow_hours = extract_shutdown_hours(tomorrow, queue_code)

    text = f"Черга {queue_code}\n\n"

    text += "📅 Сьогодні:\n"
    if today_hours:
        text += "\n".join(today_hours)
    else:
        text += "Немає відключень"

    text += "\n\n📅 Завтра:\n"
    if tomorrow_hours:
        text += "\n".join(tomorrow_hours)
    else:
        text += "Немає відключень"

    return text


# if __name__ == "__main__": # Main function to run the program
#     queues = get_queues()

#     print("Доступні черги:")
#     for q in queues:
#         print(f" - {q['code']} ({q['label']})")

#     queue_code = input("\nВведи код черги (наприклад 6.2): ").strip()

#     print_schedule(queue_code)
