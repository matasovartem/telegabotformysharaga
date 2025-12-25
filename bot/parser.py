"""
Модуль парсинга PDF-файлов с расписанием колледжа НРТК.

Извлекает расписание по группам из PDF-файла и форматирует его
в читаемый текстовый формат.
"""
import io
import re
import logging
from dataclasses import dataclass
from datetime import datetime

import pdfplumber

logger = logging.getLogger(__name__)

# Паттерн для названий групп: 2ИСИП-24-1, 3РЭУС-23-1, 5МРЭП-21-1с, 4РА-22-1уп и т.д.
# Суффиксы: с (сокращённая), к (коммерческая), уп (учебная практика), п (практика)
GROUP_PATTERN = re.compile(
    r'\b([1-5](?:ИСИП|РЭУС|МРЭП|ССА|ИБАС|КСК|РА)-2[1-5]-[1-4](?:уп|УП|ск|СК|с|С|к|К|п|П)?)\b',
    re.IGNORECASE
)

# Паттерн для даты: "суббота 27 декабря" или "понедельник 24 декабря"
DATE_PATTERN = re.compile(
    r'(понедельник|вторник|среда|четверг|пятница|суббота|воскресенье)\s+(\d{1,2})\s+(января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)',
    re.IGNORECASE
)

# Альтернативный паттерн: "24 декабря среда"
DATE_PATTERN_ALT = re.compile(
    r'(\d{1,2})\s+(января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\s+(понедельник|вторник|среда|четверг|пятница|суббота|воскресенье)',
    re.IGNORECASE
)

# Дни недели
WEEKDAYS = {
    'понедельник': 0, 'вторник': 1, 'среда': 2, 'четверг': 3,
    'пятница': 4, 'суббота': 5, 'воскресенье': 6
}

WEEKDAY_NAMES = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']

MONTH_NAMES = {
    'января': 1, 'февраля': 2, 'марта': 3, 'апреля': 4,
    'мая': 5, 'июня': 6, 'июля': 7, 'августа': 8,
    'сентября': 9, 'октября': 10, 'ноября': 11, 'декабря': 12
}

# Времена пар
PAIR_TIMES = {
    1: "08:10 - 09:40",
    2: "09:50 - 11:20",
    3: "12:00 - 13:30",
    4: "13:40 - 15:10",
    5: "15:20 - 16:50",
}


@dataclass
class ScheduleEntry:
    """Запись расписания для одной пары."""
    group: str           # "2ИСИП-24-1"
    pair_number: int     # 1, 2, 3, 4, 5
    subject: str         # "МДК 04.02"
    teacher: str         # "Токарев Н.М."
    room: str            # "408"
    time: str            # "08:10 - 09:40"
    date: str = ""       # "24.12" - дата
    weekday: str = ""    # "среда" - день недели


class ScheduleParser:
    """Парсер PDF-файлов с расписанием."""
    
    def __init__(self):
        # Паттерн для ФИО преподавателя: Фамилия И.О. или Фамилия И.И.
        # Также поддерживает формат "Фамилия И.О./Фамилия И.О." (два преподавателя через слеш)
        self.teacher_pattern = re.compile(r'^[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.[А-ЯЁ]\.?(?:/[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.[А-ЯЁ]\.?)?$')
        
        # Строки которые нужно пропускать (не предметы)
        self.skip_values = {
            'нет', 'большой перерыв', '1 пара', '2 пара', '3 пара', '4 пара', '5 пара', '6 пара',
            'преподаватель', 'дисциплина', 'мдк', 'пара', 'аудитория', 'время прихода'
        }
    
    def parse_pdf(self, pdf_content: bytes) -> dict[str, list[ScheduleEntry]]:
        """
        Парсит PDF и возвращает расписание по группам.
        
        Args:
            pdf_content: Содержимое PDF-файла в байтах
            
        Returns:
            Словарь {название_группы: [ScheduleEntry, ...]}
        """
        schedule: dict[str, list[ScheduleEntry]] = {}
        last_date = ""
        last_weekday = ""
        
        try:
            with pdfplumber.open(io.BytesIO(pdf_content)) as pdf:
                for page in pdf.pages:
                    # Извлекаем текст страницы для поиска даты
                    page_text = page.extract_text() or ""
                    current_date, current_weekday = self._extract_date_from_text(page_text)
                    
                    # Если на странице есть дата — используем её, иначе предыдущую
                    if current_date:
                        last_date = current_date
                        last_weekday = current_weekday
                    
                    tables = page.extract_tables()
                    for table in tables:
                        self._parse_table_new(table, schedule, last_date, last_weekday)
        except Exception as e:
            logger.error(f"Ошибка парсинга PDF: {e}")
            return {}
        
        # Дедупликация записей
        for group in schedule:
            schedule[group] = self._deduplicate_entries(schedule[group])
        
        return schedule
    
    def _deduplicate_entries(self, entries: list[ScheduleEntry]) -> list[ScheduleEntry]:
        """Удаляет дубликаты записей."""
        seen: set[tuple] = set()
        result: list[ScheduleEntry] = []
        
        for entry in entries:
            # Ключ для дедупликации: дата + пара + предмет
            key = (entry.date, entry.pair_number, entry.subject.strip())
            if key not in seen:
                seen.add(key)
                result.append(entry)
        
        return result
    
    def _parse_table_new(
        self, 
        table: list[list[str | None]], 
        schedule: dict[str, list[ScheduleEntry]],
        current_date: str = "",
        current_weekday: str = ""
    ) -> None:
        """
        Парсит таблицу формата замен НРТК.
        
        Структура таблицы:
        - col0: пустая
        - col1: Группа ИЛИ Преподаватель ИЛИ Предмет
        - col2: Дисциплина/МДК
        - col3: Номер пары
        - col4: Аудитория
        - col5: Время прихода
        
        Логика:
        - Группа → запоминаем, собираем все строки до следующей группы
        - Преподаватель с предметом → создаём запись
        - Преподаватель без предмета → добавляем к предыдущей записи
        - Предмет без преподавателя → создаём запись с пустым преподавателем
        """
        if not table or len(table) < 2:
            return
        
        last_group: str | None = None
        pending_entry: ScheduleEntry | None = None
        pending_teachers: list[str] = []
        
        def save_pending_entry():
            """Сохраняет накопленную запись с объединёнными преподавателями."""
            nonlocal pending_entry, pending_teachers
            if pending_entry and last_group:
                # Убираем дубликаты преподавателей
                unique_teachers = list(dict.fromkeys(pending_teachers))
                if unique_teachers:
                    pending_entry.teacher = ", ".join(unique_teachers)
                # Не сохраняем записи с предметом "нет" или пустым предметом без преподавателя
                if pending_entry.subject and pending_entry.subject.lower() != 'нет':
                    schedule[last_group].append(pending_entry)
                elif pending_entry.teacher:
                    schedule[last_group].append(pending_entry)
            pending_entry = None
            pending_teachers = []
        
        for row in table:
            if not row or len(row) < 2:
                continue
            
            # Колонки
            col1 = str(row[1]).strip() if len(row) > 1 and row[1] else ""
            col2 = str(row[2]).strip() if len(row) > 2 and row[2] else ""
            col3 = str(row[3]).strip() if len(row) > 3 and row[3] else ""
            col4 = str(row[4]).strip() if len(row) > 4 and row[4] else ""
            col5 = str(row[5]).strip() if len(row) > 5 and row[5] else ""
            
            # Пустая строка — пропускаем
            is_empty = not col1 and not col2 and not col3 and not col4 and not col5
            if is_empty:
                continue
            
            # Пропускаем заголовки и даты
            if col1.lower() in self.skip_values:
                continue
            if col1 in ('Преподаватель', 'суббота', 'понедельник', 'вторник', 'среда', 'четверг', 'пятница'):
                continue
            if any(month in col1.lower() for month in ['декабря', 'января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября']):
                continue
            # Пропускаем длинные заголовки
            if 'график прихода' in col1.lower() or 'гбпоу' in col1.lower():
                continue
            
            # Проверяем, это группа?
            group_match = GROUP_PATTERN.search(col1)
            if group_match:
                save_pending_entry()
                group_name = group_match.group(1).upper()
                if group_name not in schedule:
                    schedule[group_name] = []
                last_group = group_name
                continue
            
            # Если нет текущей группы — пропускаем
            if not last_group:
                continue
            
            # Определяем тип строки
            is_teacher = bool(self.teacher_pattern.match(col1))
            has_subject = bool(col2) and col2.lower() != 'none'
            
            if is_teacher and has_subject:
                # Новая запись: преподаватель + предмет
                save_pending_entry()
                
                room = col4.replace('\n', ' ').strip() if col4 else ""
                pair_number, time_str = self._parse_pair_info(col3, col5)
                
                pending_entry = ScheduleEntry(
                    group=last_group,
                    pair_number=pair_number,
                    subject=col2,
                    teacher="",
                    room=room,
                    time=time_str,
                    date=current_date,
                    weekday=current_weekday
                )
                # Разделяем преподавателей через слеш
                if '/' in col1:
                    pending_teachers = [t.strip() for t in col1.split('/')]
                else:
                    pending_teachers = [col1]
                
            elif is_teacher and not has_subject:
                # Преподаватель без предмета
                # Если есть номер пары — это новая запись с тем же предметом
                # Если нет номера пары — добавляем к предыдущей записи
                has_pair_number = bool(col3) and col3.strip().isdigit()
                
                if has_pair_number and pending_entry:
                    # Сохраняем данные из предыдущей записи до её сохранения
                    prev_subject = pending_entry.subject
                    prev_room = pending_entry.room
                    
                    # Новая запись с тем же предметом, но другой парой
                    save_pending_entry()
                    
                    room = col4.replace('\n', ' ').strip() if col4 else prev_room
                    pair_number, time_str = self._parse_pair_info(col3, col5)
                    
                    pending_entry = ScheduleEntry(
                        group=last_group,
                        pair_number=pair_number,
                        subject=prev_subject,  # Используем предмет из предыдущей записи
                        teacher="",
                        room=room if room else prev_room,
                        time=time_str,
                        date=current_date,
                        weekday=current_weekday
                    )
                    if '/' in col1:
                        pending_teachers = [t.strip() for t in col1.split('/')]
                    else:
                        pending_teachers = [col1]
                elif pending_entry:
                    # Дополнительный преподаватель к предыдущей записи
                    if '/' in col1:
                        pending_teachers.extend([t.strip() for t in col1.split('/')])
                    else:
                        pending_teachers.append(col1)
                # Если нет pending_entry — игнорируем (преподаватель без контекста)
                    
            elif col1 and not is_teacher:
                # Предмет без преподавателя (ПП 04, УП 05 и т.д.)
                # Пропускаем "нет" и пустые
                if col1.lower() == 'нет':
                    continue
                    
                save_pending_entry()
                
                room = col4.replace('\n', ' ').strip() if col4 else ""
                pair_number, time_str = self._parse_pair_info(col3, col5)
                
                entry = ScheduleEntry(
                    group=last_group,
                    pair_number=pair_number,
                    subject=col1,
                    teacher="",
                    room=room,
                    time=time_str,
                    date=current_date,
                    weekday=current_weekday
                )
                schedule[last_group].append(entry)
        
        # Сохраняем последнюю накопленную запись
        save_pending_entry()
    
    def _parse_pair_info(self, col3: str, col5: str) -> tuple[int, str]:
        """
        Извлекает номер пары и время из колонок.
        
        Args:
            col3: Колонка с номером пары ("1", "2", "1-3", "1-3 пары")
            col5: Колонка с временем прихода ("08.10", "13.30")
            
        Returns:
            Кортеж (номер_пары, время)
        """
        pair_number = 0
        custom_time = col5.strip() if col5 else ""
        
        if col3:
            # Обрабатываем форматы: "1", "2", "1-3", "1-3 пары"
            pair_match = re.match(r'(\d+)(?:\s*-\s*(\d+))?', col3)
            if pair_match:
                pair_number = int(pair_match.group(1))
        
        # Определяем время: если есть номер пары — стандартное время, иначе из col5
        if pair_number > 0:
            time_str = PAIR_TIMES.get(pair_number, custom_time)
        else:
            time_str = custom_time
        
        return pair_number, time_str
    
    def _extract_date_from_text(self, text: str) -> tuple[str, str]:
        """
        Извлекает дату и день недели из текста страницы.
        
        Returns:
            Кортеж (дата, день_недели)
        """
        # Ищем формат: "суббота 27 декабря"
        match = DATE_PATTERN.search(text)
        if match:
            weekday = match.group(1).lower()
            day = match.group(2)
            month = match.group(3).lower()
            month_num = MONTH_NAMES.get(month, 12)
            return f"{day}.{month_num:02d}", weekday
        
        # Ищем альтернативный формат: "24 декабря среда"
        match = DATE_PATTERN_ALT.search(text)
        if match:
            day = match.group(1)
            month = match.group(2).lower()
            weekday = match.group(3).lower()
            month_num = MONTH_NAMES.get(month, 12)
            return f"{day}.{month_num:02d}", weekday
        
        return "", ""
    
    def get_available_dates(self, pdf_content: bytes) -> list[tuple[str, str]]:
        """
        Возвращает список доступных дат из расписания.
        
        Args:
            pdf_content: Содержимое PDF-файла
            
        Returns:
            Список кортежей (дата, день_недели)
        """
        dates: list[tuple[str, str]] = []
        seen: set[str] = set()
        
        try:
            with pdfplumber.open(io.BytesIO(pdf_content)) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text() or ""
                    date, weekday = self._extract_date_from_text(page_text)
                    if date and date not in seen:
                        seen.add(date)
                        dates.append((date, weekday))
        except Exception as e:
            logger.error(f"Ошибка извлечения дат из PDF: {e}")
        
        return dates
    
    def get_schedule_for_date(
        self, 
        pdf_content: bytes, 
        group: str, 
        target_date: str
    ) -> list[ScheduleEntry]:
        """
        Возвращает расписание для конкретной группы и даты.
        
        Args:
            pdf_content: Содержимое PDF
            group: Название группы
            target_date: Дата в формате "24.12"
            
        Returns:
            Список записей расписания
        """
        schedule = self.parse_pdf(pdf_content)
        entries = schedule.get(group.upper(), [])
        
        # Фильтруем по дате
        if target_date:
            entries = [e for e in entries if e.date == target_date]
        
        return entries

    def _parse_table(
        self, 
        table: list[list[str | None]], 
        schedule: dict[str, list[ScheduleEntry]],
        current_date: str = "",
        current_weekday: str = ""
    ) -> None:
        """
        Парсит одну таблицу из PDF и добавляет записи в расписание.
        
        Args:
            table: Таблица из PDF (список строк, каждая строка - список ячеек)
            schedule: Словарь расписания для заполнения
            current_date: Текущая дата страницы
            current_weekday: Текущий день недели
        """
        if not table or len(table) < 2:
            return
        
        # Первая строка обычно содержит заголовки с названиями групп
        header = table[0] if table else []
        
        # Находим индексы колонок с группами
        group_columns: dict[int, str] = {}
        for col_idx, cell in enumerate(header):
            if cell:
                group_name = self._extract_group_name(str(cell))
                if group_name:
                    group_columns[col_idx] = group_name.upper()
                    if group_name.upper() not in schedule:
                        schedule[group_name.upper()] = []
        
        # Парсим строки с расписанием
        current_pair = 0
        for row in table[1:]:
            if not row:
                continue
            
            # Проверяем, есть ли номер пары в первой колонке
            first_cell = str(row[0]).strip() if row[0] else ""
            if first_cell.isdigit():
                current_pair = int(first_cell)
            
            if current_pair < 1 or current_pair > 5:
                continue
            
            # Извлекаем данные для каждой группы
            for col_idx, group_name in group_columns.items():
                if col_idx < len(row) and row[col_idx]:
                    cell_content = str(row[col_idx]).strip()
                    if cell_content and cell_content != "-":
                        entry = self._parse_cell(
                            cell_content, 
                            group_name, 
                            current_pair,
                            current_date,
                            current_weekday
                        )
                        if entry:
                            schedule[group_name].append(entry)
    
    def _parse_cell(
        self, 
        cell_content: str, 
        group: str, 
        pair_number: int,
        date: str = "",
        weekday: str = ""
    ) -> ScheduleEntry | None:
        """
        Парсит содержимое ячейки расписания.
        
        Args:
            cell_content: Текст ячейки
            group: Название группы
            pair_number: Номер пары
            date: Дата
            weekday: День недели
            
        Returns:
            ScheduleEntry или None если не удалось распарсить
        """
        if not cell_content or cell_content == "-":
            return None
        
        # Разбиваем по переносам строк
        lines = [line.strip() for line in cell_content.split('\n') if line.strip()]
        
        subject = ""
        teacher = ""
        room = ""
        
        if lines:
            subject = lines[0]
        
        # Ищем преподавателя (обычно содержит инициалы: Фамилия И.О.)
        teacher_pattern = re.compile(r'[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.[А-ЯЁ]\.?')
        for line in lines[1:]:
            if teacher_pattern.search(line):
                teacher = line
                break
        
        # Ищем аудиторию (обычно число или число с буквой)
        room_pattern = re.compile(r'\b(\d{1,3}[а-яА-Яa-zA-Z]?)\b')
        for line in reversed(lines):
            match = room_pattern.search(line)
            if match and line != subject:
                room = match.group(1)
                break
        
        return ScheduleEntry(
            group=group,
            pair_number=pair_number,
            subject=subject,
            teacher=teacher,
            room=room,
            time=PAIR_TIMES.get(pair_number, ""),
            date=date,
            weekday=weekday
        )

    def get_all_groups(self, pdf_content: bytes) -> list[str]:
        """
        Возвращает список всех групп из расписания.
        
        Args:
            pdf_content: Содержимое PDF-файла в байтах
            
        Returns:
            Отсортированный список названий групп
        """
        groups: set[str] = set()
        
        try:
            with pdfplumber.open(io.BytesIO(pdf_content)) as pdf:
                for page in pdf.pages:
                    text = page.extract_text() or ""
                    found_groups = GROUP_PATTERN.findall(text)
                    groups.update(g.upper() for g in found_groups)
        except Exception as e:
            logger.error(f"Ошибка извлечения групп из PDF: {e}")
            return []
        
        return sorted(groups)
    
    def format_schedule(self, entries: list[ScheduleEntry], show_date: bool = True) -> str:
        """
        Форматирует расписание в читаемый текст.
        
        Args:
            entries: Список записей расписания
            show_date: Показывать ли дату в заголовке
            
        Returns:
            Отформатированный текст расписания
        """
        if not entries:
            return "📭 Расписание не найдено"
        
        # Сортируем по номеру пары
        sorted_entries = sorted(entries, key=lambda e: e.pair_number)
        
        # Получаем название группы из первой записи
        group = sorted_entries[0].group if sorted_entries else ""
        date_info = ""
        
        if show_date and sorted_entries[0].date:
            date = sorted_entries[0].date
            weekday = sorted_entries[0].weekday
            if weekday:
                date_info = f" на {date} ({weekday})"
            else:
                date_info = f" на {date}"
        
        lines = [f"📚 Расписание для группы {group}{date_info}:", ""]
        
        for entry in sorted_entries:
            # Если есть номер пары — показываем "X пара (время)"
            # Если нет номера пары — показываем только время
            if entry.pair_number > 0:
                if entry.time:
                    pair_line = f"🕐 {entry.pair_number} пара ({entry.time})"
                else:
                    pair_line = f"🕐 {entry.pair_number} пара"
            else:
                if entry.time:
                    pair_line = f"🕐 {entry.time}"
                else:
                    pair_line = "🕐"
            
            lines.append(pair_line)
            
            if entry.subject:
                lines.append(f"   📖 {entry.subject}")
            
            if entry.teacher:
                # Разделяем преподавателей и выводим каждого на отдельной строке
                teachers = [t.strip() for t in entry.teacher.split(',')]
                for teacher in teachers:
                    if teacher:
                        lines.append(f"   👨‍🏫 {teacher}")
            
            if entry.room:
                lines.append(f"   🚪 Ауд. {entry.room}")
            
            lines.append("")
        
        return "\n".join(lines).strip()
    
    def _extract_group_name(self, text: str) -> str | None:
        """
        Извлекает название группы из текста.
        
        Args:
            text: Текст для поиска
            
        Returns:
            Название группы или None если не найдено
        """
        match = GROUP_PATTERN.search(text)
        return match.group(1) if match else None
    
    def get_groups_by_course(self, groups: list[str]) -> dict[int, list[str]]:
        """
        Группирует группы по курсам.
        
        Args:
            groups: Список названий групп
            
        Returns:
            Словарь {номер_курса: [группы]}
        """
        courses: dict[int, list[str]] = {}
        
        for group in groups:
            if group and group[0].isdigit():
                course = int(group[0])
                if course not in courses:
                    courses[course] = []
                courses[course].append(group)
        
        # Сортируем группы внутри каждого курса
        for course in courses:
            courses[course].sort()
        
        return dict(sorted(courses.items()))

    def get_all_teachers(self, pdf_content: bytes) -> list[str]:
        """
        Возвращает список всех преподавателей из расписания.
        
        Args:
            pdf_content: Содержимое PDF-файла
            
        Returns:
            Отсортированный список преподавателей (каждый отдельно)
        """
        schedule = self.parse_pdf(pdf_content)
        teachers: set[str] = set()
        
        for entries in schedule.values():
            for entry in entries:
                if entry.teacher:
                    # Разделяем преподавателей по запятой
                    for teacher in entry.teacher.split(','):
                        teacher = teacher.strip()
                        if teacher:
                            teachers.add(teacher)
        
        return sorted(teachers)
    
    def get_schedule_for_teacher(
        self, 
        pdf_content: bytes, 
        teacher_name: str,
        target_date: str = ""
    ) -> list[ScheduleEntry]:
        """
        Возвращает расписание для конкретного преподавателя.
        
        Args:
            pdf_content: Содержимое PDF
            teacher_name: Имя преподавателя
            target_date: Дата (опционально)
            
        Returns:
            Список записей расписания
        """
        schedule = self.parse_pdf(pdf_content)
        result: list[ScheduleEntry] = []
        
        for entries in schedule.values():
            for entry in entries:
                if entry.teacher and teacher_name.lower() in entry.teacher.lower():
                    if not target_date or entry.date == target_date:
                        result.append(entry)
        
        # Сортируем по дате и номеру пары
        result.sort(key=lambda e: (e.date, e.pair_number))
        return result
    
    def format_teacher_schedule(self, entries: list[ScheduleEntry], teacher_name: str) -> str:
        """
        Форматирует расписание преподавателя.
        
        Args:
            entries: Список записей
            teacher_name: Имя преподавателя
            
        Returns:
            Отформатированный текст
        """
        if not entries:
            return f"📭 Расписание для {teacher_name} не найдено"
        
        lines = [f"👨‍🏫 Расписание преподавателя {teacher_name}:", ""]
        
        # Группируем по датам
        by_date: dict[str, list[ScheduleEntry]] = {}
        for entry in entries:
            date_key = entry.date or "Без даты"
            if date_key not in by_date:
                by_date[date_key] = []
            by_date[date_key].append(entry)
        
        for date, date_entries in sorted(by_date.items()):
            weekday = date_entries[0].weekday if date_entries else ""
            if weekday:
                lines.append(f"📅 {date} ({weekday})")
            else:
                lines.append(f"📅 {date}")
            
            for entry in sorted(date_entries, key=lambda e: e.pair_number):
                # Если есть номер пары — показываем "X пара (время)"
                # Если нет номера пары — показываем только время
                if entry.pair_number > 0:
                    if entry.time:
                        lines.append(f"  🕐 {entry.pair_number} пара ({entry.time})")
                    else:
                        lines.append(f"  🕐 {entry.pair_number} пара")
                else:
                    if entry.time:
                        lines.append(f"  🕐 {entry.time}")
                    else:
                        lines.append(f"  🕐")
                
                if entry.subject:
                    lines.append(f"     📖 {entry.subject}")
                lines.append(f"     👥 {entry.group}")
                if entry.room:
                    lines.append(f"     🚪 Ауд. {entry.room}")
            lines.append("")
        
        return "\n".join(lines).strip()
