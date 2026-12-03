import database.db as db
import asyncio
import logging
import scripts.schedule as sc
import requests
from com.loader import bot
from aiogram.types import InputRichMessage, InputRichBlockSectionHeading, InputRichBlockPullQuotation, InputRichBlockDivider
from aiogram.exceptions import TelegramNetworkError, TelegramRetryAfter, TelegramServerError
from collections import defaultdict


logger = logging.getLogger(__name__)
CHECK_INTERVAL_SECONDS = 120


# Опитує графіки, оновлює кеш і надсилає користувачам сповіщення про зміни.
async def sender():
    logger.info(
        "Schedule updater started; polling interval is %s seconds",
        CHECK_INTERVAL_SECONDS,
    )
    while True:
        try:
            users = await db.get_all_users()

            # групуємо користувачів по чергах
            queues = defaultdict(list)
            for user_id, queue_code in users:
                # Користувачі без вибраної черги не отримують оновлень.
                if queue_code:
                    queues[queue_code].append(user_id)

            logger.debug(
                "Updater cycle found %s users across %s queues",
                len(users),
                len(queues),
            )

            for queue_code, user_ids in queues.items():
                try:
                    new_schedule = await sc.update_schedule(queue_code)
                    # Порожня відповідь API не повинна затирати останній валідний кеш.
                    if not new_schedule:
                        logger.warning(
                            "Schedule API returned no data for queue %s; keeping cached schedule",
                            queue_code,
                        )
                        continue
                    logger.debug(
                        "Fetched schedule for queue %s for %s users",
                        queue_code,
                        len(user_ids),
                    )
                except requests.exceptions.RequestException as error:
                    logger.warning(
                        "Schedule API request failed for queue %s (%s); keeping cached schedule",
                        queue_code,
                        type(error).__name__,
                    )
                    continue
                except Exception:
                    logger.exception("Unexpected schedule parsing failure for queue %s", queue_code)
                    continue

                old_schedule_data = await db.get_schedule(queue_code)
                old_schedule = old_schedule_data[0] if old_schedule_data else None
                had_baseline = sc.get_snapshot_timestamp(old_schedule) is not None
                changes = sc.get_schedule_changes(
                    queue_code,
                    old_schedule,
                    new_schedule,
                )
                await db.set_queue_schedule(queue_code, new_schedule)

                # Перший кеш лише створює базу порівняння, без зайвого сповіщення.
                if not had_baseline:
                    logger.info(
                        "Initialized schedule cache for queue %s without sending notifications",
                        queue_code,
                    )

                # Розсилаємо повідомлення лише коли порівняння знайшло відмінності.
                if changes:
                    change_lines = []
                    notification_lines = []
                    for event_date in sorted(changes):
                        change = changes[event_date]
                        change_lines.append(
                            "%s: added=[%s], removed=[%s]"
                            % (
                                event_date,
                                ", ".join(change["added"]) or "none",
                                ", ".join(change["removed"]) or "none",
                            )
                        )
                        notification_lines.append(f"{event_date}:")
                        # Додає в текст сповіщення тільки наявні нові інтервали.
                        if change["added"]:
                            notification_lines.append(
                                "Додано — " + ", ".join(change["added"])
                            )
                        # Окремо вказує інтервали, які зникли з актуального графіка.
                        if change["removed"]:
                            notification_lines.append(
                                "Забрано — " + ", ".join(change["removed"])
                            )
                    logger.info(
                        "Schedule changed for queue %s: %s",
                        queue_code,
                        "; ".join(change_lines),
                    )
                    change_summary = "\n".join(notification_lines)
                    delivered = 0
                    failed = 0
                    table = await sc.get_text_schedule(
                        queue_code,
                        new_schedule,
                        changes=changes,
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
                    for user_id in user_ids:
                        sent = False
                        # При TelegramRetryAfter чекаємо вказаний час і повторюємо надсилання один раз.
                        for attempt in range(2):
                            try:
                                await bot.send_rich_message(
                                    chat_id=user_id,
                                    rich_message=rich_message,
                                )
                                sent = True
                                break
                            except TelegramRetryAfter as error:
                                if attempt == 1:
                                    logger.warning(
                                        "Telegram rate-limit retry failed for queue %s to user %s",
                                        queue_code,
                                        user_id,
                                    )
                                    break
                                logger.warning(
                                    "Telegram rate limit for queue %s to user %s; retrying after %s seconds",
                                    queue_code,
                                    user_id,
                                    error.retry_after,
                                )
                                await asyncio.sleep(error.retry_after + 0.1)
                            except (TelegramNetworkError, TelegramServerError) as error:
                                logger.warning(
                                    "Temporary Telegram send failure for queue %s to user %s (%s)",
                                    queue_code,
                                    user_id,
                                    type(error).__name__,
                                )
                                break
                            except Exception:
                                logger.exception(
                                    "Failed to send schedule-change notification for queue %s to user %s",
                                    queue_code,
                                    user_id,
                                )
                                break

                        if sent:
                            delivered += 1
                            logger.debug(
                                "Sent schedule-change notification for queue %s to user %s",
                                queue_code,
                                user_id,
                            )
                        else:
                            failed += 1
                        await asyncio.sleep(0.04)
                    logger.info(
                        "Notification delivery for queue %s completed: sent=%s failed=%s",
                        queue_code,
                        delivered,
                        failed,
                    )
                else:
                    logger.debug(
                        "No outage-hour changes for queue %s; cache refreshed",
                        queue_code,
                    )
        except Exception:
            logger.exception("Unexpected updater cycle failure")

        logger.debug(
            "Updater cycle complete; sleeping for %s seconds",
            CHECK_INTERVAL_SECONDS,
        )
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)
