"""
Главный модуль Telegram бота расписания НРТК.

Инициализирует все компоненты, регистрирует обработчики и запускает бота.
"""
import asyncio
import logging
from typing import Optional

from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

import config
from bot.database import Database
from bot.monitor import ScheduleMonitor
from bot.parser import ScheduleParser
from bot.notifications import NotificationService
from bot.handlers import (
    BotHandlers,
    CALLBACK_COURSE,
    CALLBACK_GROUP,
    CALLBACK_SCHEDULE,
    CALLBACK_SCHEDULE_DATE,
    CALLBACK_TEACHER,
    CALLBACK_TEACHER_SELECT,
    CALLBACK_TEACHER_DATE,
    CALLBACK_CHANGE_GROUP,
    CALLBACK_UNSUBSCRIBE,
    CALLBACK_CONFIRM_UNSUBSCRIBE,
    CALLBACK_CANCEL_UNSUBSCRIBE,
)

# Настройка логирования
logging.basicConfig(
    format=config.LOG_FORMAT,
    level=getattr(logging, config.LOG_LEVEL)
)
logger = logging.getLogger(__name__)


class ScheduleBot:
    """Главный класс бота расписания."""
    
    def __init__(self):
        """Инициализация компонентов бота."""
        self.db: Optional[Database] = None
        self.monitor: Optional[ScheduleMonitor] = None
        self.parser: Optional[ScheduleParser] = None
        self.notification_service: Optional[NotificationService] = None
        self.handlers: Optional[BotHandlers] = None
        self.scheduler: Optional[AsyncIOScheduler] = None
        self.application: Optional[Application] = None

    async def initialize(self) -> None:
        """Инициализация всех компонентов бота."""
        logger.info("Initializing bot components...")
        
        # Инициализация базы данных
        self.db = Database(config.DATABASE_URL, config.DB_SCHEMA)
        await self.db.init()
        logger.info("Database initialized")
        
        # Инициализация монитора расписания
        self.monitor = ScheduleMonitor(
            source_url=config.SCHEDULE_SOURCE_URL,
            download_url=config.SCHEDULE_DOWNLOAD_URL,
            check_interval=config.CHECK_INTERVAL
        )
        
        # Восстанавливаем последний хеш из БД
        last_hash = await self.db.get_schedule_hash()
        self.monitor.set_last_hash(last_hash)
        logger.info("Schedule monitor initialized")
        
        # Инициализация парсера
        self.parser = ScheduleParser()
        logger.info("Schedule parser initialized")
        
        # Создание приложения Telegram
        self.application = (
            Application.builder()
            .token(config.BOT_TOKEN)
            .build()
        )
        
        # Инициализация сервиса уведомлений
        self.notification_service = NotificationService(
            bot=self.application.bot,
            db=self.db
        )
        logger.info("Notification service initialized")
        
        # Инициализация обработчиков
        self.handlers = BotHandlers(db=self.db, parser=self.parser)
        logger.info("Bot handlers initialized")
        
        # Регистрация обработчиков
        self._register_handlers()
        logger.info("Handlers registered")
        
        # Инициализация планировщика
        self.scheduler = AsyncIOScheduler()
        self.scheduler.add_job(
            self._check_schedule_updates,
            'interval',
            seconds=config.CHECK_INTERVAL,
            id='schedule_check',
            name='Check schedule updates'
        )
        interval_minutes = config.CHECK_INTERVAL // 60
        logger.info(f"Scheduler configured: checking every {interval_minutes} minutes")

    def _register_handlers(self) -> None:
        """Регистрация всех обработчиков команд и callback-запросов."""
        if not self.application or not self.handlers:
            raise RuntimeError("Application or handlers not initialized")
        
        # Команда /start
        self.application.add_handler(
            CommandHandler("start", self.handlers.start_command)
        )
        
        # Callback для выбора курса
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.course_back_callback,
                pattern=f"^{CALLBACK_COURSE}back$"
            )
        )
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.course_callback,
                pattern=f"^{CALLBACK_COURSE}\\d+$"
            )
        )
        
        # Callback для выбора группы
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.group_callback,
                pattern=f"^{CALLBACK_GROUP}"
            )
        )
        
        # Callback для главного меню
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.schedule_callback,
                pattern=f"^{CALLBACK_SCHEDULE}$"
            )
        )
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.schedule_date_callback,
                pattern=f"^{CALLBACK_SCHEDULE_DATE}"
            )
        )
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.change_group_callback,
                pattern=f"^{CALLBACK_CHANGE_GROUP}$"
            )
        )
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.unsubscribe_callback,
                pattern=f"^{CALLBACK_UNSUBSCRIBE}$"
            )
        )
        
        # Callback для подтверждения отписки
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.confirm_unsubscribe_callback,
                pattern=f"^{CALLBACK_CONFIRM_UNSUBSCRIBE}$"
            )
        )
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.cancel_unsubscribe_callback,
                pattern=f"^{CALLBACK_CANCEL_UNSUBSCRIBE}$"
            )
        )
        
        # Callback для возврата в меню
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.back_to_menu_callback,
                pattern="^back_to_menu$"
            )
        )
        
        # Callback для преподавателей
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.teacher_callback,
                pattern=f"^{CALLBACK_TEACHER}$"
            )
        )
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.teacher_select_callback,
                pattern=f"^{CALLBACK_TEACHER_SELECT}"
            )
        )
        self.application.add_handler(
            CallbackQueryHandler(
                self.handlers.teacher_date_callback,
                pattern=f"^{CALLBACK_TEACHER_DATE}"
            )
        )

    async def _check_schedule_updates(self) -> None:
        """
        Проверяет обновления расписания и отправляет уведомления.
        
        Вызывается планировщиком с заданным интервалом.
        """
        if not self.monitor or not self.notification_service or not self.db:
            logger.error("Components not initialized for schedule check")
            return
        
        logger.info("Checking for schedule updates...")
        
        try:
            has_update, pdf_content = await self.monitor.check_for_updates()
            
            if has_update and pdf_content:
                logger.info("Schedule update detected, processing...")
                
                # Сохраняем хеш в БД
                current_hash = self.monitor.last_hash
                if current_hash:
                    await self.db.save_schedule_hash(current_hash)
                
                # Обновляем кеш в обработчиках
                if self.handlers:
                    self.handlers.set_cached_pdf(pdf_content)
                
                # Парсим расписание
                if self.parser:
                    schedule = self.parser.parse_pdf(pdf_content)
                    
                    if schedule:
                        # Отправляем уведомления
                        stats = await self.notification_service.notify_subscribers(schedule)
                        logger.info(f"Notifications sent: {stats}")
                    else:
                        logger.warning("Failed to parse schedule from PDF")
            else:
                logger.debug("No schedule updates")
                
        except Exception as e:
            logger.error(f"Error checking schedule updates: {e}")
    
    async def _initial_pdf_load(self) -> None:
        """Загружает PDF при первом запуске для кеширования списка групп."""
        if not self.monitor or not self.handlers:
            return
        
        logger.info("Loading initial PDF for group list...")
        
        try:
            pdf_content = await self.monitor.download_pdf()
            self.handlers.set_cached_pdf(pdf_content)
            
            # Вычисляем и сохраняем хеш если его нет
            if self.monitor.last_hash is None:
                current_hash = self.monitor.calculate_hash(pdf_content)
                self.monitor.set_last_hash(current_hash)
                if self.db:
                    await self.db.save_schedule_hash(current_hash)
            
            logger.info("Initial PDF loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load initial PDF: {e}")

    async def run(self) -> None:
        """Запуск бота."""
        try:
            # Инициализация компонентов
            await self.initialize()
            
            # Загрузка начального PDF
            await self._initial_pdf_load()
            
            # Запуск планировщика
            if self.scheduler:
                self.scheduler.start()
                logger.info("Scheduler started")
            
            # Запуск бота
            if self.application:
                logger.info("Starting bot polling...")
                await self.application.initialize()
                await self.application.start()
                await self.application.updater.start_polling(drop_pending_updates=True)
                
                # Ожидание завершения
                logger.info("Bot is running. Press Ctrl+C to stop.")
                
                # Бесконечный цикл для поддержания работы
                while True:
                    await asyncio.sleep(1)
                    
        except asyncio.CancelledError:
            logger.info("Bot shutdown requested")
        except Exception as e:
            logger.error(f"Error running bot: {e}")
            raise
        finally:
            await self.shutdown()
    
    async def shutdown(self) -> None:
        """Корректное завершение работы бота."""
        logger.info("Shutting down bot...")
        
        # Остановка планировщика
        if self.scheduler and self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Scheduler stopped")
        
        # Остановка бота
        if self.application:
            if self.application.updater and self.application.updater.running:
                await self.application.updater.stop()
            await self.application.stop()
            await self.application.shutdown()
            logger.info("Bot stopped")
        
        # Закрытие соединения с БД
        if self.db:
            await self.db.close()
            logger.info("Database connection closed")
        
        logger.info("Shutdown complete")


async def main() -> None:
    """Точка входа в приложение."""
    bot = ScheduleBot()
    
    try:
        await bot.run()
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
