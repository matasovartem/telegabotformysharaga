"""
Сервис отправки уведомлений подписчикам.

Отправляет расписание пользователям при обнаружении изменений,
фильтруя по группам подписчиков.
"""
import logging
from typing import TYPE_CHECKING

from telegram import Bot
from telegram.error import TelegramError

from bot.parser import ScheduleEntry, ScheduleParser

if TYPE_CHECKING:
    from bot.database import Database

logger = logging.getLogger(__name__)


class NotificationService:
    """Сервис отправки уведомлений о расписании."""
    
    def __init__(self, bot: Bot, db: "Database"):
        """
        Инициализация сервиса уведомлений.
        
        Args:
            bot: Экземпляр Telegram бота
            db: Экземпляр базы данных
        """
        self.bot = bot
        self.db = db
        self.parser = ScheduleParser()
    
    async def notify_subscribers(
        self, 
        schedule: dict[str, list[ScheduleEntry]]
    ) -> dict[str, int]:
        """
        Отправляет уведомления всем подписчикам, чьи группы есть в расписании.
        
        Args:
            schedule: Словарь {название_группы: [ScheduleEntry, ...]}
            
        Returns:
            Словарь со статистикой: {"sent": N, "failed": M, "skipped": K}
        """
        stats = {"sent": 0, "failed": 0, "skipped": 0}
        
        # Получаем все группы с подписчиками
        subscribed_groups = await self.db.get_all_groups()
        
        for group in subscribed_groups:
            # Проверяем, есть ли группа в расписании
            if group not in schedule:
                logger.debug(f"Group {group} not in schedule, skipping")
                stats["skipped"] += await self._count_subscribers_in_group(group)
                continue
            
            entries = schedule[group]
            if not entries:
                logger.debug(f"No entries for group {group}, skipping")
                stats["skipped"] += await self._count_subscribers_in_group(group)
                continue
            
            # Получаем подписчиков группы
            user_ids = await self.db.get_subscribers_by_group(group)
            
            for user_id in user_ids:
                success = await self.send_schedule_to_user(user_id, group, entries)
                if success:
                    stats["sent"] += 1
                else:
                    stats["failed"] += 1
        
        logger.info(
            f"Notification complete: sent={stats['sent']}, "
            f"failed={stats['failed']}, skipped={stats['skipped']}"
        )
        return stats

    async def _count_subscribers_in_group(self, group: str) -> int:
        """Подсчитывает количество подписчиков в группе."""
        user_ids = await self.db.get_subscribers_by_group(group)
        return len(user_ids)
    
    async def send_schedule_to_user(
        self, 
        user_id: int, 
        group: str, 
        entries: list[ScheduleEntry]
    ) -> bool:
        """
        Отправляет расписание конкретному пользователю.
        
        Args:
            user_id: Telegram user ID
            group: Название группы
            entries: Список записей расписания
            
        Returns:
            True если отправка успешна, False в случае ошибки
        """
        try:
            # Форматируем расписание
            formatted = self.parser.format_schedule(entries)
            
            # Добавляем заголовок об обновлении
            message = f"🔔 Расписание обновлено!\n\n{formatted}"
            
            # Отправляем сообщение
            await self.bot.send_message(
                chat_id=user_id,
                text=message,
                parse_mode=None  # Используем plain text
            )
            
            logger.info(f"Schedule sent to user {user_id} for group {group}")
            return True
            
        except TelegramError as e:
            logger.error(f"Failed to send schedule to user {user_id}: {e}")
            return False
    
    def filter_subscribers_by_schedule(
        self,
        subscribers: dict[int, str],
        schedule: dict[str, list[ScheduleEntry]]
    ) -> dict[int, str]:
        """
        Фильтрует подписчиков, оставляя только тех, чьи группы есть в расписании.
        
        Это чистая функция для тестирования логики фильтрации.
        
        Args:
            subscribers: Словарь {user_id: group_name}
            schedule: Словарь {group_name: [ScheduleEntry, ...]}
            
        Returns:
            Отфильтрованный словарь подписчиков
        """
        return {
            user_id: group
            for user_id, group in subscribers.items()
            if group in schedule and len(schedule[group]) > 0
        }
    
    def get_schedule_for_subscriber(
        self,
        subscriber_group: str,
        schedule: dict[str, list[ScheduleEntry]]
    ) -> list[ScheduleEntry]:
        """
        Получает расписание для группы подписчика.
        
        Это чистая функция для тестирования соответствия расписания.
        
        Args:
            subscriber_group: Название группы подписчика
            schedule: Полное расписание
            
        Returns:
            Список записей расписания для группы или пустой список
        """
        return schedule.get(subscriber_group, [])
