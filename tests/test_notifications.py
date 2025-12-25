"""
Property-based тесты для модуля уведомлений.

**Feature: telegram-schedule-bot, Property 4: Фильтрация уведомлений по группам**
**Validates: Requirements 5.1, 5.2**
"""
import pytest
from hypothesis import given, strategies as st, settings, assume

from bot.notifications import NotificationService
from bot.parser import ScheduleEntry, PAIR_TIMES


# Стратегии для генерации тестовых данных
group_name_strategy = st.from_regex(
    r'[1-5](ИСИП|РЭУС|МРЭП|ССА|ИБАС|КСК|РА)-2[1-5]-[1-4][скуп]?',
    fullmatch=True
).map(str.upper)

user_id_strategy = st.integers(min_value=1, max_value=2**31)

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


# Стратегия для генерации подписчиков (user_id -> group)
def subscribers_strategy():
    """Генерирует словарь подписчиков."""
    return st.dictionaries(
        keys=user_id_strategy,
        values=group_name_strategy,
        min_size=1,
        max_size=20
    )


# Стратегия для генерации расписания (group -> [entries])
def schedule_strategy():
    """Генерирует словарь расписания по группам."""
    return st.dictionaries(
        keys=group_name_strategy,
        values=st.lists(schedule_entry_strategy, min_size=1, max_size=5),
        min_size=1,
        max_size=10
    )


class TestNotificationFiltering:
    """Property-based тесты для фильтрации уведомлений по группам."""

    @given(
        subscribers=subscribers_strategy(),
        schedule=schedule_strategy()
    )
    @settings(max_examples=100)
    def test_filtered_subscribers_have_groups_in_schedule(
        self, 
        subscribers: dict[int, str],
        schedule: dict[str, list[ScheduleEntry]]
    ):
        """
        Property 4.1: Уведомление должно отправляться только тем подписчикам,
        чья группа присутствует в расписании.
        
        **Feature: telegram-schedule-bot, Property 4: Фильтрация уведомлений по группам**
        **Validates: Requirements 5.1**
        """
        # Создаём сервис без реального бота и БД (используем чистую функцию)
        service = NotificationService(bot=None, db=None)
        
        # Фильтруем подписчиков
        filtered = service.filter_subscribers_by_schedule(subscribers, schedule)
        
        # Проверяем: все отфильтрованные подписчики имеют группу в расписании
        for user_id, group in filtered.items():
            assert group in schedule, \
                f"Filtered subscriber {user_id} has group {group} not in schedule"
            assert len(schedule[group]) > 0, \
                f"Filtered subscriber {user_id} has group {group} with empty schedule"

    @given(
        subscribers=subscribers_strategy(),
        schedule=schedule_strategy()
    )
    @settings(max_examples=100)
    def test_subscribers_without_schedule_are_excluded(
        self, 
        subscribers: dict[int, str],
        schedule: dict[str, list[ScheduleEntry]]
    ):
        """
        Property 4.2: Подписчики, чьих групп нет в расписании, не должны получать уведомления.
        
        **Feature: telegram-schedule-bot, Property 4: Фильтрация уведомлений по группам**
        **Validates: Requirements 5.1**
        """
        service = NotificationService(bot=None, db=None)
        
        # Фильтруем подписчиков
        filtered = service.filter_subscribers_by_schedule(subscribers, schedule)
        
        # Проверяем: подписчики без группы в расписании исключены
        for user_id, group in subscribers.items():
            if group not in schedule or len(schedule.get(group, [])) == 0:
                assert user_id not in filtered, \
                    f"Subscriber {user_id} with group {group} should be excluded"

    @given(
        subscribers=subscribers_strategy(),
        schedule=schedule_strategy()
    )
    @settings(max_examples=100)
    def test_schedule_content_matches_subscriber_group(
        self, 
        subscribers: dict[int, str],
        schedule: dict[str, list[ScheduleEntry]]
    ):
        """
        Property 4.3: Содержимое уведомления должно соответствовать расписанию группы подписчика.
        
        **Feature: telegram-schedule-bot, Property 4: Фильтрация уведомлений по группам**
        **Validates: Requirements 5.2**
        """
        service = NotificationService(bot=None, db=None)
        
        # Для каждого подписчика проверяем соответствие расписания
        for user_id, group in subscribers.items():
            entries = service.get_schedule_for_subscriber(group, schedule)
            
            if group in schedule:
                # Если группа есть в расписании, записи должны совпадать
                assert entries == schedule[group], \
                    f"Schedule for subscriber {user_id} should match group {group} schedule"
            else:
                # Если группы нет, должен быть пустой список
                assert entries == [], \
                    f"Schedule for subscriber {user_id} with missing group should be empty"

    @given(
        subscribers=subscribers_strategy(),
        schedule=schedule_strategy()
    )
    @settings(max_examples=100)
    def test_all_matching_subscribers_are_included(
        self, 
        subscribers: dict[int, str],
        schedule: dict[str, list[ScheduleEntry]]
    ):
        """
        Property 4.4: Все подписчики с группами в расписании должны быть включены.
        
        **Feature: telegram-schedule-bot, Property 4: Фильтрация уведомлений по группам**
        **Validates: Requirements 5.1**
        """
        service = NotificationService(bot=None, db=None)
        
        # Фильтруем подписчиков
        filtered = service.filter_subscribers_by_schedule(subscribers, schedule)
        
        # Проверяем: все подписчики с группами в расписании включены
        for user_id, group in subscribers.items():
            if group in schedule and len(schedule[group]) > 0:
                assert user_id in filtered, \
                    f"Subscriber {user_id} with group {group} in schedule should be included"
                assert filtered[user_id] == group, \
                    f"Subscriber {user_id} group should be {group}"


class TestNotificationServiceEdgeCases:
    """Unit-тесты для граничных случаев."""

    def test_empty_subscribers(self):
        """
        Unit test: Пустой список подписчиков должен возвращать пустой результат.
        """
        service = NotificationService(bot=None, db=None)
        
        schedule = {"2ИСИП-24-1": [
            ScheduleEntry(
                group="2ИСИП-24-1",
                pair_number=1,
                subject="Математика",
                teacher="Иванов И.И.",
                room="101",
                time="08:10 - 09:40"
            )
        ]}
        
        result = service.filter_subscribers_by_schedule({}, schedule)
        
        assert result == {}

    def test_empty_schedule(self):
        """
        Unit test: Пустое расписание должно исключать всех подписчиков.
        """
        service = NotificationService(bot=None, db=None)
        
        subscribers = {123: "2ИСИП-24-1", 456: "3РЭУС-23-1"}
        
        result = service.filter_subscribers_by_schedule(subscribers, {})
        
        assert result == {}

    def test_group_with_empty_entries(self):
        """
        Unit test: Группа с пустым списком записей должна исключаться.
        """
        service = NotificationService(bot=None, db=None)
        
        subscribers = {123: "2ИСИП-24-1"}
        schedule = {"2ИСИП-24-1": []}
        
        result = service.filter_subscribers_by_schedule(subscribers, schedule)
        
        assert result == {}

    def test_get_schedule_for_missing_group(self):
        """
        Unit test: Запрос расписания для отсутствующей группы возвращает пустой список.
        """
        service = NotificationService(bot=None, db=None)
        
        schedule = {"2ИСИП-24-1": [
            ScheduleEntry(
                group="2ИСИП-24-1",
                pair_number=1,
                subject="Математика",
                teacher="Иванов И.И.",
                room="101",
                time="08:10 - 09:40"
            )
        ]}
        
        result = service.get_schedule_for_subscriber("3РЭУС-23-1", schedule)
        
        assert result == []
