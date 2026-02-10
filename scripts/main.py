import requests
from datetime import datetime

BASE_URL = "https://be-svitlo.oe.if.ua"


def get_queues():
    url = f"{BASE_URL}/gpv-queue-list"
    r = requests.post(url, timeout=10)
    r.raise_for_status()
    return r.json()


def get_schedule(queue_code: str):
    url = f"{BASE_URL}/schedule-by-queue"
    params = {"queue": queue_code}
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    return r.json()


def print_schedule(queue_code: str):
    data = get_schedule(queue_code)

    print(f"\n⚡ Черга {queue_code}")
    print("=" * 30)

    today = datetime.now().strftime("%d.%m.%Y")

    for day in data:
        date = day["eventDate"]
        queues = day["queues"].get(queue_code, [])

        label = "СЬОГОДНІ" if date == today else "ЗАВТРА"

        print(f"\n📅 {date} ({label})")

        if not queues:
            print("  ✅ Відключень немає")
            continue

        for item in queues:
            print(f"  ⛔ {item['shutdownHours']}")


if __name__ == "__main__":
    queues = get_queues()

    print("Доступні черги:")
    for q in queues:
        print(f" - {q['code']} ({q['label']})")

    queue_code = input("\nВведи код черги (наприклад 6.2): ").strip()

    print_schedule(queue_code)
