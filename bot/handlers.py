"""
Обработчики команд и callback-запросов Telegram бота.

Реализует взаимодействие с пользователем: регистрация, выбор группы,
получение расписания, управление подпиской.
"""
import logging
from typing import TYPE_CHECKING, Optional

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from bot.parser import ScheduleParser

if TYPE_CHECKING:
    from bot.database import Database

logger = logging.getLogger(__name__)

# Callback data prefixes
CALLBACK_COURSE = "course_"
CALLBACK_GROUP = "group_"
CALLBACK_SCHEDULE = "schedule"
CALLBACK_SCHEDULE_DATE = "schedule_date_"
CALLBACK_TEACHER = "teacher"
CALLBACK_TEACHER_SELECT = "teacher_select_"
CALLBACK_TEACHER_DATE = "teacher_date_"
CALLBACK_CHANGE_GROUP = "change_group"
CALLBACK_UNSUBSCRIBE = "unsubscribe"
CALLBACK_CONFIRM_UNSUBSCRIBE = "confirm_unsubscribe"
CALLBACK_CANCEL_UNSUBSCRIBE = "cancel_unsubscribe"


class BotHandlers:
    """Обработчики команд и callback-запросов бота."""
    
    def __init__(self, db: "Database", parser: ScheduleParser):
        """
        Инициализация обработчиков.
        
        Args:
            db: Экземпляр базы данных
            parser: Экземпляр парсера расписания
        """
        self.db = db
        self.parser = parser
        self._cached_pdf: Optional[bytes] = None
        self._cached_groups: Optional[list[str]] = None
    
    def set_cached_pdf(self, pdf_content: bytes) -> None:
        """
        Устанавливает кешированный PDF для получения списка групп.
        
        Args:
            pdf_content: Содержимое PDF файла
        """
        self._cached_pdf = pdf_content
        self._cached_groups = None  # Сбрасываем кеш групп
    
    def _get_groups(self) -> list[str]:
        """Получает список групп из кешированного PDF."""
        if self._cached_groups is None and self._cached_pdf is not None:
            self._cached_groups = self.parser.get_all_groups(self._cached_pdf)
        return self._cached_groups or []
    
    def _get_groups_by_course(self) -> dict[int, list[str]]:
        """Получает группы, сгруппированные по курсам."""
        groups = self._get_groups()
        return self.parser.get_groups_by_course(groups)

    async def start_command(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """
        Обработка команды /start - показ приветствия и выбора курса.
        
        Requirements: 1.1, 1.4, 1.5
        """
        user = update.effective_user
        if not user:
            return
        
        logger.info(f"User {user.id} started the bot")
        
        # Проверяем, есть ли уже подписка
        subscriber = await self.db.get_subscriber(user.id)
        
        if subscriber:
            # Пользователь уже зарегистрирован - показываем главное меню
            await self._show_main_menu(
                update, 
                f"👋 С возвращением! Ваша группа: {subscriber['group_name']}"
            )
            return
        
        # Новый пользователь - показываем выбор курса
        await self._show_course_selection(update)
    
    async def _show_course_selection(self, update: Update) -> None:
        """
        Показывает выбор курса с inline-кнопками.
        
        Requirements: 1.1, 1.4, 1.5
        """
        groups_by_course = self._get_groups_by_course()
        
        if not groups_by_course:
            # Нет данных о группах
            message = (
                "👋 Добро пожаловать в бот расписания НРТК!\n\n"
                "⚠️ К сожалению, расписание пока недоступно. "
                "Попробуйте позже."
            )
            if update.callback_query:
                await update.callback_query.edit_message_text(message)
            elif update.message:
                await update.message.reply_text(message)
            return
        
        # Создаём кнопки для каждого курса
        keyboard = []
        for course in sorted(groups_by_course.keys()):
            count = len(groups_by_course[course])
            button = InlineKeyboardButton(
                text=f"📚 {course} курс ({count} групп)",
                callback_data=f"{CALLBACK_COURSE}{course}"
            )
            keyboard.append([button])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        message = (
            "👋 Добро пожаловать в бот расписания НРТК!\n\n"
            "📋 Выберите ваш курс:"
        )
        
        if update.callback_query:
            await update.callback_query.edit_message_text(
                message, 
                reply_markup=reply_markup
            )
        elif update.message:
            await update.message.reply_text(message, reply_markup=reply_markup)
    
    async def course_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """
        Обработка выбора курса - показ групп этого курса.
        
        Requirements: 1.2, 1.4, 1.5
        """
        query = update.callback_query
        if not query or not query.data:
            return
        
        await query.answer()
        
        # Извлекаем номер курса из callback_data
        course_str = query.data.replace(CALLBACK_COURSE, "")
        try:
            course = int(course_str)
        except ValueError:
            logger.error(f"Invalid course number: {course_str}")
            return
        
        groups_by_course = self._get_groups_by_course()
        groups = groups_by_course.get(course, [])
        
        if not groups:
            await query.edit_message_text(
                f"⚠️ Группы {course} курса не найдены в расписании."
            )
            return
        
        # Создаём кнопки для каждой группы (по 2 в ряд)
        keyboard = []
        row = []
        for group in groups:
            button = InlineKeyboardButton(
                text=group,
                callback_data=f"{CALLBACK_GROUP}{group}"
            )
            row.append(button)
            if len(row) == 2:
                keyboard.append(row)
                row = []
        
        if row:  # Добавляем оставшиеся кнопки
            keyboard.append(row)
        
        # Кнопка "Назад"
        keyboard.append([
            InlineKeyboardButton(
                text="⬅️ Назад к выбору курса",
                callback_data=f"{CALLBACK_COURSE}back"
            )
        ])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            f"📚 Группы {course} курса:\n\nВыберите вашу группу:",
            reply_markup=reply_markup
        )

    async def course_back_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Обработка кнопки 'Назад' при выборе курса."""
        query = update.callback_query
        if not query:
            return
        
        await query.answer()
        await self._show_course_selection(update)
    
    async def group_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """
        Обработка выбора группы - сохранение и показ главного меню.
        
        Requirements: 1.3, 1.6
        """
        query = update.callback_query
        if not query or not query.data:
            return
        
        await query.answer()
        
        user = update.effective_user
        if not user:
            return
        
        # Извлекаем название группы из callback_data
        group = query.data.replace(CALLBACK_GROUP, "")
        
        # Сохраняем подписчика в базу данных (с username)
        username = user.username  # Может быть None если у пользователя нет username
        await self.db.add_subscriber(user.id, group, username)
        
        logger.info(f"User {user.id} (@{username}) subscribed to group {group}")
        
        # Показываем главное меню с подтверждением
        await self._show_main_menu(
            update,
            f"✅ Отлично! Вы выбрали группу: {group}\n\n"
            f"Теперь вы будете получать уведомления об изменениях расписания."
        )
    
    async def _show_main_menu(
        self, 
        update: Update, 
        message: str
    ) -> None:
        """
        Показывает главное меню с кнопками.
        
        Requirements: 2.1, 2.2, 2.3, 2.4
        """
        keyboard = [
            [InlineKeyboardButton(
                text="📅 Получить расписание",
                callback_data=CALLBACK_SCHEDULE
            )],
            [InlineKeyboardButton(
                text="👨‍🏫 Расписание преподавателя",
                callback_data=CALLBACK_TEACHER
            )],
            [InlineKeyboardButton(
                text="🔄 Изменить группу",
                callback_data=CALLBACK_CHANGE_GROUP
            )],
            [InlineKeyboardButton(
                text="🔕 Отписаться от уведомлений",
                callback_data=CALLBACK_UNSUBSCRIBE
            )]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        full_message = f"{message}\n\n📋 Главное меню:"
        
        try:
            if update.callback_query:
                await update.callback_query.edit_message_text(
                    full_message, 
                    reply_markup=reply_markup
                )
            elif update.message:
                await update.message.reply_text(
                    full_message, 
                    reply_markup=reply_markup
                )
        except Exception as e:
            # Игнорируем ошибку "Message is not modified"
            if "Message is not modified" not in str(e):
                logger.error(f"Error showing main menu: {e}")

    async def schedule_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """
        Обработка кнопки 'Получить расписание' - показ выбора дня.
        
        Requirements: 7.1, 7.2, 7.3, 7.4
        """
        query = update.callback_query
        if not query:
            return
        
        await query.answer()
        
        user = update.effective_user
        if not user:
            return
        
        # Получаем информацию о подписчике
        subscriber = await self.db.get_subscriber(user.id)
        
        if not subscriber:
            await query.edit_message_text(
                "⚠️ Вы не зарегистрированы. Используйте /start для регистрации."
            )
            return
        
        # Проверяем наличие PDF
        if self._cached_pdf is None:
            await self._show_main_menu(
                update,
                "⚠️ Расписание пока недоступно. Попробуйте позже."
            )
            return
        
        # Получаем доступные даты
        dates = self.parser.get_available_dates(self._cached_pdf)
        
        if not dates:
            # Если даты не найдены, показываем всё расписание
            await self._show_full_schedule(update, subscriber["group_name"])
            return
        
        # Показываем выбор дня
        keyboard = []
        for date, weekday in dates:
            weekday_display = weekday.capitalize() if weekday else ""
            button_text = f"📅 {date} {weekday_display}"
            keyboard.append([
                InlineKeyboardButton(
                    text=button_text,
                    callback_data=f"{CALLBACK_SCHEDULE_DATE}{date}"
                )
            ])
        
        # Кнопка "Назад"
        keyboard.append([
            InlineKeyboardButton(
                text="⬅️ Назад в меню",
                callback_data="back_to_menu"
            )
        ])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        group = subscriber["group_name"]
        await query.edit_message_text(
            f"📚 Группа: {group}\n\n📅 Выберите день:",
            reply_markup=reply_markup
        )
    
    async def schedule_date_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """
        Обработка выбора конкретной даты расписания.
        """
        query = update.callback_query
        if not query or not query.data:
            return
        
        await query.answer()
        
        user = update.effective_user
        if not user:
            return
        
        subscriber = await self.db.get_subscriber(user.id)
        if not subscriber:
            return
        
        group = subscriber["group_name"]
        
        # Извлекаем дату из callback_data
        date = query.data.replace(CALLBACK_SCHEDULE_DATE, "")
        await self._show_schedule_for_date(update, group, date)
    
    async def _show_full_schedule(self, update: Update, group: str) -> None:
        """Показывает полное расписание для группы."""
        if self._cached_pdf is None:
            await self._show_main_menu(update, "⚠️ Расписание недоступно.")
            return
        
        schedule = self.parser.parse_pdf(self._cached_pdf)
        entries = schedule.get(group.upper(), [])
        
        if not entries:
            await self._show_main_menu(
                update,
                f"⚠️ Группа {group} не найдена в текущем расписании."
            )
            return
        
        # Группируем по датам
        by_date: dict[str, list] = {}
        for entry in entries:
            date_key = entry.date or "Без даты"
            if date_key not in by_date:
                by_date[date_key] = []
            by_date[date_key].append(entry)
        
        # Форматируем
        lines = [f"📚 Полное расписание для группы {group}:", ""]
        
        for date, date_entries in sorted(by_date.items()):
            if date_entries:
                weekday = date_entries[0].weekday
                if weekday:
                    lines.append(f"📅 {date} ({weekday})")
                else:
                    lines.append(f"📅 {date}")
                lines.append("")
                
                for entry in sorted(date_entries, key=lambda e: e.pair_number):
                    lines.append(f"  🕐 {entry.pair_number} пара ({entry.time})")
                    lines.append(f"     📖 {entry.subject}")
                    if entry.teacher:
                        lines.append(f"     👨‍🏫 {entry.teacher}")
                    if entry.room:
                        lines.append(f"     🚪 Ауд. {entry.room}")
                    lines.append("")
        
        formatted = "\n".join(lines).strip()
        
        # Ограничиваем длину сообщения
        if len(formatted) > 4000:
            formatted = formatted[:4000] + "\n\n... (сообщение обрезано)"
        
        keyboard = [[
            InlineKeyboardButton(
                text="⬅️ Назад к выбору дня",
                callback_data=CALLBACK_SCHEDULE
            )
        ]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        try:
            await update.callback_query.edit_message_text(
                formatted,
                reply_markup=reply_markup
            )
        except Exception as e:
            if "Message is not modified" not in str(e):
                logger.error(f"Error showing schedule: {e}")
    
    async def _show_schedule_for_date(
        self, 
        update: Update, 
        group: str, 
        target_date: str
    ) -> None:
        """Показывает расписание для конкретной даты."""
        if self._cached_pdf is None:
            await self._show_main_menu(update, "⚠️ Расписание недоступно.")
            return
        
        entries = self.parser.get_schedule_for_date(
            self._cached_pdf, 
            group, 
            target_date
        )
        
        if not entries:
            keyboard = [[
                InlineKeyboardButton(
                    text="⬅️ Назад к выбору дня",
                    callback_data=CALLBACK_SCHEDULE
                )
            ]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.callback_query.edit_message_text(
                f"📭 Расписание для группы {group} на {target_date} не найдено.\n\n"
                f"Возможно, в этот день нет занятий.",
                reply_markup=reply_markup
            )
            return
        
        formatted = self.parser.format_schedule(entries)
        
        keyboard = [[
            InlineKeyboardButton(
                text="⬅️ Назад к выбору дня",
                callback_data=CALLBACK_SCHEDULE
            )
        ]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        try:
            await update.callback_query.edit_message_text(
                formatted,
                reply_markup=reply_markup
            )
        except Exception as e:
            if "Message is not modified" not in str(e):
                logger.error(f"Error showing schedule for date: {e}")
    
    async def back_to_menu_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Обработка кнопки 'Вернуться в меню'."""
        query = update.callback_query
        if not query:
            return
        
        await query.answer()
        
        user = update.effective_user
        if not user:
            return
        
        subscriber = await self.db.get_subscriber(user.id)
        
        if subscriber:
            await self._show_main_menu(
                update,
                f"👤 Ваша группа: {subscriber['group_name']}"
            )
        else:
            await self._show_course_selection(update)
    
    async def change_group_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """
        Обработка кнопки 'Изменить группу'.
        
        Requirements: 8.1
        """
        query = update.callback_query
        if not query:
            return
        
        await query.answer()
        
        # Показываем выбор курса заново
        await self._show_course_selection(update)

    async def unsubscribe_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """
        Обработка кнопки 'Отписаться от уведомлений' - показ подтверждения.
        
        Requirements: 8.2
        """
        query = update.callback_query
        if not query:
            return
        
        await query.answer()
        
        # Показываем подтверждение
        keyboard = [
            [
                InlineKeyboardButton(
                    text="✅ Да, отписаться",
                    callback_data=CALLBACK_CONFIRM_UNSUBSCRIBE
                ),
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data=CALLBACK_CANCEL_UNSUBSCRIBE
                )
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            "⚠️ Вы уверены, что хотите отписаться от уведомлений?\n\n"
            "Вы перестанете получать обновления расписания.",
            reply_markup=reply_markup
        )
    
    async def confirm_unsubscribe_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """
        Подтверждение отписки - удаление подписчика.
        
        Requirements: 8.2, 8.3
        """
        query = update.callback_query
        if not query:
            return
        
        await query.answer()
        
        user = update.effective_user
        if not user:
            return
        
        # Удаляем подписчика из базы данных
        await self.db.remove_subscriber(user.id)
        
        logger.info(f"User {user.id} unsubscribed")
        
        await query.edit_message_text(
            "✅ Вы успешно отписались от уведомлений.\n\n"
            "Чтобы подписаться снова, используйте команду /start"
        )
    
    async def cancel_unsubscribe_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Отмена отписки - возврат в главное меню."""
        query = update.callback_query
        if not query:
            return
        
        await query.answer()
        
        user = update.effective_user
        if not user:
            return
        
        subscriber = await self.db.get_subscriber(user.id)
        
        if subscriber:
            await self._show_main_menu(
                update,
                f"👤 Ваша группа: {subscriber['group_name']}"
            )
        else:
            await self._show_course_selection(update)

    async def teacher_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """
        Обработка кнопки 'Расписание преподавателя' - показ списка преподавателей.
        """
        query = update.callback_query
        if not query:
            return
        
        await query.answer()
        
        if self._cached_pdf is None:
            await self._show_main_menu(
                update,
                "⚠️ Расписание пока недоступно. Попробуйте позже."
            )
            return
        
        teachers = self.parser.get_all_teachers(self._cached_pdf)
        
        if not teachers:
            await self._show_main_menu(
                update,
                "⚠️ Преподаватели не найдены в расписании."
            )
            return
        
        # Создаём кнопки для каждого преподавателя (по 2 в ряд)
        keyboard = []
        row = []
        for i, teacher in enumerate(teachers):
            button = InlineKeyboardButton(
                text=teacher,
                callback_data=f"{CALLBACK_TEACHER_SELECT}{i}"
            )
            row.append(button)
            if len(row) == 2:
                keyboard.append(row)
                row = []
        
        if row:
            keyboard.append(row)
        
        # Кнопка "Назад"
        keyboard.append([
            InlineKeyboardButton(
                text="⬅️ Назад в меню",
                callback_data="back_to_menu"
            )
        ])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Сохраняем список преподавателей в контексте
        context.user_data["teachers"] = teachers
        
        await query.edit_message_text(
            "👨‍🏫 Выберите преподавателя:",
            reply_markup=reply_markup
        )
    
    async def teacher_select_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """
        Обработка выбора преподавателя - показ выбора даты.
        """
        query = update.callback_query
        if not query or not query.data:
            return
        
        await query.answer()
        
        # Извлекаем индекс преподавателя
        teacher_idx_str = query.data.replace(CALLBACK_TEACHER_SELECT, "")
        try:
            teacher_idx = int(teacher_idx_str)
        except ValueError:
            return
        
        teachers = context.user_data.get("teachers", [])
        if teacher_idx >= len(teachers):
            return
        
        teacher_name = teachers[teacher_idx]
        context.user_data["selected_teacher"] = teacher_name
        
        if self._cached_pdf is None:
            return
        
        # Получаем доступные даты
        dates = self.parser.get_available_dates(self._cached_pdf)
        
        if not dates:
            # Показываем всё расписание преподавателя
            await self._show_teacher_schedule(update, teacher_name, "")
            return
        
        # Показываем выбор дня
        keyboard = []
        for date, weekday in dates:
            weekday_display = weekday.capitalize() if weekday else ""
            button_text = f"📅 {date} {weekday_display}"
            keyboard.append([
                InlineKeyboardButton(
                    text=button_text,
                    callback_data=f"{CALLBACK_TEACHER_DATE}{date}"
                )
            ])
        
        # Кнопка "Назад"
        keyboard.append([
            InlineKeyboardButton(
                text="⬅️ Назад к преподавателям",
                callback_data=CALLBACK_TEACHER
            )
        ])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            f"👨‍🏫 Преподаватель: {teacher_name}\n\n📅 Выберите день:",
            reply_markup=reply_markup
        )
    
    async def teacher_date_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """
        Обработка выбора даты для преподавателя.
        """
        query = update.callback_query
        if not query or not query.data:
            return
        
        await query.answer()
        
        teacher_name = context.user_data.get("selected_teacher", "")
        if not teacher_name:
            return
        
        # Извлекаем дату
        date = query.data.replace(CALLBACK_TEACHER_DATE, "")
        await self._show_teacher_schedule(update, teacher_name, date)
    
    async def _show_teacher_schedule(
        self, 
        update: Update, 
        teacher_name: str, 
        target_date: str
    ) -> None:
        """Показывает расписание преподавателя."""
        if self._cached_pdf is None:
            return
        
        entries = self.parser.get_schedule_for_teacher(
            self._cached_pdf, 
            teacher_name, 
            target_date
        )
        
        # Получаем индекс преподавателя для кнопки "Назад"
        teachers = self.parser.get_all_teachers(self._cached_pdf)
        teacher_idx = 0
        for i, t in enumerate(teachers):
            if t == teacher_name:
                teacher_idx = i
                break
        
        if not entries:
            keyboard = [[
                InlineKeyboardButton(
                    text="⬅️ Назад к выбору дня",
                    callback_data=f"{CALLBACK_TEACHER_SELECT}{teacher_idx}"
                )
            ]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            date_info = f" на {target_date}" if target_date else ""
            await update.callback_query.edit_message_text(
                f"📭 Расписание для {teacher_name}{date_info} не найдено.",
                reply_markup=reply_markup
            )
            return
        
        formatted = self.parser.format_teacher_schedule(entries, teacher_name)
        
        # Ограничиваем длину сообщения
        if len(formatted) > 4000:
            formatted = formatted[:4000] + "\n\n... (сообщение обрезано)"
        
        keyboard = [[
            InlineKeyboardButton(
                text="⬅️ Назад к выбору дня",
                callback_data=f"{CALLBACK_TEACHER_SELECT}{teacher_idx}"
            )
        ]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        try:
            await update.callback_query.edit_message_text(
                formatted,
                reply_markup=reply_markup
            )
        except Exception as e:
            if "Message is not modified" not in str(e):
                logger.error(f"Error showing teacher schedule: {e}")


def create_handlers(db: "Database", parser: ScheduleParser) -> BotHandlers:
    """
    Создаёт экземпляр обработчиков бота.
    
    Args:
        db: Экземпляр базы данных
        parser: Экземпляр парсера расписания
        
    Returns:
        Экземпляр BotHandlers
    """
    return BotHandlers(db, parser)
