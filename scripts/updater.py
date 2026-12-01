import database.db as db
import asyncio
import logging
import scripts.schedule as sc
from com.loader import bot
from aiogram.types import InputRichMessage, InputRichBlockSectionHeading, InputRichBlockPullQuotation, InputRichBlockDivider
from collections import defaultdict


logger = logging.getLogger(__name__)


async def sender():
    while True:
        try:
            users = await db.get_all_users()

            # групуємо користувачів по чергах
            queues = defaultdict(list)
            for user_id, queue_code in users:
                if queue_code:
                    queues[queue_code].append(user_id)

            for queue_code, user_ids in queues.items():
                # отримуємо новий графік
                try:
                    new_schedule = await sc.update_schedule(queue_code)
                    if not new_schedule:
                        continue
                except Exception:
                    logger.exception(
                        "Failed to fetch schedule for queue %s",
                        queue_code,
                    )
                    continue

                # отримуємо старий графік
                old_schedule_data = await db.get_schedule(queue_code)
                old_schedule = old_schedule_data[0] if old_schedule_data else None
                changes = sc.get_schedule_changes(
                    queue_code,
                    old_schedule,
                    new_schedule,
                )
                await db.set_queue_schedule(queue_code, new_schedule)

                if changes:
                    changed_dates = ", ".join(sorted(changes))
                    logger.info(
                        "Schedule changed for queue %s: %s",
                        queue_code,
                        changed_dates,
                    )
                    change_lines = []
                    for event_date in sorted(changes):
                        change = changes[event_date]
                        change_lines.append(f"{event_date}:")
                        if change["added"]:
                            change_lines.append(
                                "Додано — " + ", ".join(change["added"])
                            )
                        if change["removed"]:
                            change_lines.append(
                                "Забрано — " + ", ".join(change["removed"])
                            )
                    change_summary = "\n".join(change_lines)
                    for user_id in user_ids:
                        try:
                            table = await sc.get_text_schedule(
                                queue_code,
                                new_schedule,
                            )
                            rich_message = InputRichMessage(
                                blocks=[
                                    InputRichBlockSectionHeading(
                                        text="⚡ ГРАФІК ВІДКЛЮЧЕНЬ",
                                        size=2,
                                    ),
                                    InputRichBlockPullQuotation(
                                        text=(
                                            f"Черга {queue_code} — графік успішно оновлено:\n"
                                            f"{change_summary}"
                                        ),
                                    ),
                                    InputRichBlockDivider(),
                                    table,
                                ]
                            )
                            await bot.send_rich_message(
                                chat_id=user_id,
                                rich_message=rich_message,
                            )
                            await asyncio.sleep(0.5)
                        except Exception:
                            logger.exception(
                                "Failed to send schedule update to user %s",
                                user_id,
                            )
        except Exception:
            logger.exception("Unexpected updater cycle failure")

        await asyncio.sleep(120)
