"""
Property-based тесты для модуля парсинга расписания.

**Feature: telegram-schedule-bot, Property 5: Корректность парсинга расписания**
**Validates: Requirements 6.2, 6.3, 6.4**
"""
import pytest
from hypothesis import given, strategies as st, settings, assume

from bot.parser import ScheduleParser, ScheduleEntry, PAIR_TIMES


# Стратегии для генерации тестовых данных
# Суффиксы: с, к, п, уп, ск (двухбуквенные идут первыми для приоритета)
group_name_strategy = st.from_regex(
    r'[1-5](ИСИП|РЭУС|МРЭП|ССА|ИБАС|КСК|РА)-2[1-5]-[1-4](уп|ск|с|к|п)?',
    fullmatch=True
).map(str.upper)

pair_number_strategy = st.integers(min_value=1, max_value=5)

subject_strategy = st.text(
    alphabet=st.characters(whitelist_categories=('L', 'N', 'P', 'Zs')),
    min_size=3,
    max_size=50
).filter(lambda s: s.strip())

teacher_strategy = st.from_regex(
    r'[А-ЯЁ][а-яё]{2,15} [А-ЯЁ]\.[А-ЯЁ]\.',
    fullmatch=True
)

room_strategy = st.from_regex(r'[1-9][0-9]{0,2}[а-я]?', fullmatch=True)

time_strategy = st.sampled_from(list(PAIR_TIMES.values()))


schedule_entry_strategy = st.builds(
    ScheduleEntry,
    group=group_name_strategy,
    pair_number=pair_number_strategy,
    subject=subject_strategy,
    teacher=teacher_strategy,
    room=room_strategy,
    time=time_strategy
)


class TestScheduleParserFormatting:
    """Property-based тесты для форматирования расписания."""

    @given(entries=st.lists(schedule_entry_strategy, min_size=1, max_size=5))
    @settings(max_examples=100)
    def test_format_schedule_contains_pair_info(self, entries: list[ScheduleEntry]):
        """
        Property 5.1: Форматированное расписание должно содержать информацию о парах.
        
        **Feature: telegram-schedule-bot, Property 5: Корректность парсинга расписания**
        **Validates: Requirements 6.4**
        """
        parser = ScheduleParser()
        
        # Ensure all entries have the same group for consistent formatting
        group = entries[0].group
        normalized_entries = [
            ScheduleEntry(
                group=group,
                pair_number=e.pair_number,
                subject=e.subject,
                teacher=e.teacher,
                room=e.room,
                time=e.time
            )
            for e in entries
        ]
        
        formatted = parser.format_schedule(normalized_entries)
        
        # Проверяем, что форматированное расписание содержит информацию о парах
        assert formatted != "Расписание не найдено", "Schedule should be formatted"
        assert group in formatted, f"Group name {group} should be in formatted output"
        
        for entry in normalized_entries:
            # Номер пары должен присутствовать
            assert str(entry.pair_number) in formatted, \
                f"Pair number {entry.pair_number} should be in formatted output"
            # Предмет должен присутствовать
            assert entry.subject in formatted, \
                f"Subject {entry.subject} should be in formatted output"

    @given(entries=st.lists(schedule_entry_strategy, min_size=1, max_size=5))
    @settings(max_examples=100)
    def test_format_schedule_contains_teacher_when_present(self, entries: list[ScheduleEntry]):
        """
        Property 5.2: Если преподаватель указан, он должен быть в форматированном расписании.
        
        **Feature: telegram-schedule-bot, Property 5: Корректность парсинга расписания**
        **Validates: Requirements 6.4**
        """
        parser = ScheduleParser()
        
        # Filter entries with teachers
        entries_with_teachers = [e for e in entries if e.teacher]
        assume(len(entries_with_teachers) > 0)
        
        # Normalize to same group
        group = entries_with_teachers[0].group
        normalized_entries = [
            ScheduleEntry(
                group=group,
                pair_number=e.pair_number,
                subject=e.subject,
                teacher=e.teacher,
                room=e.room,
                time=e.time
            )
            for e in entries_with_teachers
        ]
        
        formatted = parser.format_schedule(normalized_entries)
        
        for entry in normalized_entries:
            if entry.teacher:
                assert entry.teacher in formatted, \
                    f"Teacher {entry.teacher} should be in formatted output"

    @given(entries=st.lists(schedule_entry_strategy, min_size=1, max_size=5))
    @settings(max_examples=100)
    def test_format_schedule_contains_room_when_present(self, entries: list[ScheduleEntry]):
        """
        Property 5.3: Если аудитория указана, она должна быть в форматированном расписании.
        
        **Feature: telegram-schedule-bot, Property 5: Корректность парсинга расписания**
        **Validates: Requirements 6.4**
        """
        parser = ScheduleParser()
        
        # Filter entries with rooms
        entries_with_rooms = [e for e in entries if e.room]
        assume(len(entries_with_rooms) > 0)
        
        # Normalize to same group
        group = entries_with_rooms[0].group
        normalized_entries = [
            ScheduleEntry(
                group=group,
                pair_number=e.pair_number,
                subject=e.subject,
                teacher=e.teacher,
                room=e.room,
                time=e.time
            )
            for e in entries_with_rooms
        ]
        
        formatted = parser.format_schedule(normalized_entries)
        
        for entry in normalized_entries:
            if entry.room:
                assert entry.room in formatted, \
                    f"Room {entry.room} should be in formatted output"


class TestScheduleParserGroupExtraction:
    """Property-based тесты для извлечения групп."""

    @given(group_name=group_name_strategy)
    @settings(max_examples=100)
    def test_extract_group_name_from_valid_text(self, group_name: str):
        """
        Property 5.4: Парсер должен корректно извлекать названия групп из текста.
        
        **Feature: telegram-schedule-bot, Property 5: Корректность парсинга расписания**
        **Validates: Requirements 6.2, 6.3**
        """
        parser = ScheduleParser()
        
        # Create text containing the group name
        text = f"Расписание для группы {group_name} на понедельник"
        
        extracted = parser._extract_group_name(text)
        
        assert extracted is not None, f"Should extract group from text: {text}"
        assert extracted.upper() == group_name.upper(), \
            f"Extracted group {extracted} should match {group_name}"

    @given(groups=st.lists(group_name_strategy, min_size=1, max_size=10, unique=True))
    @settings(max_examples=100)
    def test_groups_by_course_partitions_correctly(self, groups: list[str]):
        """
        Property 5.5: Группировка по курсам должна корректно разделять группы.
        
        **Feature: telegram-schedule-bot, Property 5: Корректность парсинга расписания**
        **Validates: Requirements 6.3**
        """
        parser = ScheduleParser()
        
        courses = parser.get_groups_by_course(groups)
        
        # All groups should be accounted for
        all_grouped = []
        for course_groups in courses.values():
            all_grouped.extend(course_groups)
        
        assert set(all_grouped) == set(groups), \
            "All groups should be present in course grouping"
        
        # Each group should be in the correct course
        for course_num, course_groups in courses.items():
            for group in course_groups:
                assert group[0] == str(course_num), \
                    f"Group {group} should be in course {course_num}"


class TestScheduleParserEmptyInput:
    """Unit-тесты для граничных случаев."""

    def test_format_empty_schedule(self):
        """
        Unit test: Пустой список записей должен возвращать сообщение об отсутствии расписания.
        """
        parser = ScheduleParser()
        
        result = parser.format_schedule([])
        
        assert result == "📭 Расписание не найдено"

    def test_extract_group_from_empty_text(self):
        """
        Unit test: Пустой текст не должен содержать группу.
        """
        parser = ScheduleParser()
        
        result = parser._extract_group_name("")
        
        assert result is None

    def test_extract_group_from_invalid_text(self):
        """
        Unit test: Текст без группы не должен возвращать результат.
        """
        parser = ScheduleParser()
        
        result = parser._extract_group_name("Просто какой-то текст без группы")
        
        assert result is None

    def test_groups_by_course_empty_list(self):
        """
        Unit test: Пустой список групп должен возвращать пустой словарь.
        """
        parser = ScheduleParser()
        
        result = parser.get_groups_by_course([])
        
        assert result == {}
