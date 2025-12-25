"""
Тесты парсинга реального PDF файла расписания НРТК.

Проверяет корректность парсинга для всех групп на субботу 27 декабря.
"""
import pytest
import os
from pathlib import Path

from bot.parser import ScheduleParser


# Путь к тестовому PDF файлу
PDF_PATH = Path(__file__).parent.parent / "сайт zameny2022-2023dist.pdf"


@pytest.fixture
def parser():
    """Фикстура парсера."""
    return ScheduleParser()


@pytest.fixture
def pdf_content():
    """Фикстура с содержимым PDF файла."""
    if not PDF_PATH.exists():
        pytest.skip(f"PDF file not found: {PDF_PATH}")
    
    with open(PDF_PATH, 'rb') as f:
        return f.read()


@pytest.fixture
def schedule(parser, pdf_content):
    """Фикстура с распарсенным расписанием."""
    return parser.parse_pdf(pdf_content)


class TestRealPDFParsing:
    """Тесты парсинга реального PDF файла."""
    
    def test_pdf_loads_successfully(self, pdf_content):
        """PDF файл загружается успешно."""
        assert pdf_content is not None
        assert len(pdf_content) > 0
    
    def test_schedule_not_empty(self, schedule):
        """Расписание не пустое."""
        assert schedule is not None
        assert len(schedule) > 0
    
    def test_all_groups_found(self, schedule):
        """Все ожидаемые группы найдены."""
        expected_groups = [
            '1ИБАС-25-1', '1ИСИП-25-1', '1ИСИП-25-2С', '1ИСИП-25-3К', '1ИСИП-25-4К',
            '1МРЭП-25-1', '1РЭУС-25-1', '1РЭУС-25-2', '1РЭУС-25-3С', '1ССА-25-1',
            '2ИСИП-24-1', '2ИСИП-24-2С', '2ИСИП-24-3К', '2ИСИП-24-4К', '2КСК-24-1',
            '2МРЭП-24-1', '2РЭУС-24-1', '2РЭУС-24-2', '2РЭУС-24-3С', '2ССА-24-1',
            '3ИБАС-23-1', '3ИСИП-23-1', '3ИСИП-23-2С', '3ИСИП-23-3К', '3МРЭП-23-1',
            '3РЭУС-23-1', '3РЭУС-23-2', '3ССА-23-1', '3ССА-23-2К',
            '4ИБАС-22-1К', '4ИСИП-22-1', '4ИСИП-22-2', '4ИСИП-22-4К', '4МРЭП-22-1',
            '4РА-22-1УП', '4РА-22-2', '4ССА-22-1',
            '5МРЭП-21-1', '5РА-21-1УП'
        ]
        
        found_groups = set(schedule.keys())
        
        for group in expected_groups:
            assert group in found_groups, f"Группа {group} не найдена"
    
    def test_saturday_date_extracted(self, schedule):
        """Дата субботы (27.12) корректно извлечена."""
        # Проверяем что есть записи на субботу
        saturday_entries = []
        for group, entries in schedule.items():
            for entry in entries:
                if entry.date == '27.12':
                    saturday_entries.append((group, entry))
        
        assert len(saturday_entries) > 0, "Нет записей на субботу 27.12"
        
        # Проверяем день недели
        for group, entry in saturday_entries[:5]:
            assert entry.weekday == 'суббота', f"День недели должен быть 'суббота', получено '{entry.weekday}'"


class TestSaturdaySchedule:
    """Тесты расписания на субботу 27 декабря."""
    
    def test_1reus_25_3s_saturday(self, schedule):
        """1РЭУС-25-3С: Экзамен квалификационный ПМ 01 на субботу."""
        entries = [e for e in schedule.get('1РЭУС-25-3С', []) if e.date == '27.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на субботу"
        
        exam_entry = next((e for e in entries if 'Экзамен' in e.subject), None)
        assert exam_entry is not None, "Должен быть экзамен"
        assert 'ПМ 01' in exam_entry.subject
        assert 'Маслов В.В.' in exam_entry.teacher
        assert 'Абрамова В.В.' in exam_entry.teacher
        assert 'Булатова Т.М.' in exam_entry.teacher
    
    def test_3ibas_23_1_saturday(self, schedule):
        """3ИБАС-23-1: Экзамен квалификационный ПМ 04 на субботу."""
        entries = [e for e in schedule.get('3ИБАС-23-1', []) if e.date == '27.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на субботу"
        
        exam_entry = next((e for e in entries if 'Экзамен' in e.subject), None)
        assert exam_entry is not None, "Должен быть экзамен"
        assert 'ПМ 04' in exam_entry.subject
        assert 'Ковыляева С.Г.' in exam_entry.teacher
        assert 'Гречкина М.А.' in exam_entry.teacher
        assert 'Еремеев В.А.' in exam_entry.teacher
        assert exam_entry.room == '301'
        assert exam_entry.time == '08.10'
    
    def test_4ra_22_1up_saturday(self, schedule):
        """4РА-22-1УП: Экзамен по модулю ПМ 02 на субботу."""
        entries = [e for e in schedule.get('4РА-22-1УП', []) if e.date == '27.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на субботу"
        
        exam_entry = next((e for e in entries if 'Экзамен' in e.subject), None)
        assert exam_entry is not None, "Должен быть экзамен"
        assert 'ПМ 02' in exam_entry.subject
        assert 'Пожарников С.С.' in exam_entry.teacher
        assert 'Краснов А.Н.' in exam_entry.teacher
    
    def test_4isip_22_1_saturday(self, schedule):
        """4ИСИП-22-1: метрология на субботу."""
        entries = [e for e in schedule.get('4ИСИП-22-1', []) if e.date == '27.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на субботу"
        
        metro_entry = next((e for e in entries if 'метрология' in e.subject.lower()), None)
        assert metro_entry is not None, "Должна быть метрология"
        assert 'Королева Г.В.' in metro_entry.teacher
        assert metro_entry.pair_number == 1
        assert metro_entry.room == '220'
    
    def test_2reus_24_2_saturday(self, schedule):
        """2РЭУС-24-2: Экзамен Операционные системы на субботу."""
        entries = [e for e in schedule.get('2РЭУС-24-2', []) if e.date == '27.12']
        
        # Проверяем что есть экзамен
        exam_entry = next((e for e in entries if 'Экзамен' in e.subject or 'Операционные' in e.subject), None)
        assert exam_entry is not None, "Должен быть экзамен по ОС"
        assert 'Алексеева З.П.' in exam_entry.teacher


class TestAllGroupsSaturday:
    """Проверка всех групп на субботу."""
    
    def test_all_groups_have_valid_entries(self, schedule):
        """Все записи на субботу имеют валидные данные."""
        errors = []
        
        for group, entries in schedule.items():
            saturday_entries = [e for e in entries if e.date == '27.12']
            
            for entry in saturday_entries:
                # Проверяем что группа совпадает
                if entry.group != group:
                    errors.append(f"{group}: группа в записи '{entry.group}' не совпадает")
                
                # Проверяем что есть хотя бы предмет или преподаватель
                if not entry.subject and not entry.teacher:
                    errors.append(f"{group}: пустая запись без предмета и преподавателя")
                
                # Проверяем что нет "нет" или "большой перерыв"
                if entry.subject.lower() in ('нет', 'большой перерыв'):
                    errors.append(f"{group}: недопустимый предмет '{entry.subject}'")
                
                # Проверяем день недели
                if entry.weekday and entry.weekday != 'суббота':
                    errors.append(f"{group}: неверный день недели '{entry.weekday}' для 27.12")
        
        assert len(errors) == 0, f"Найдены ошибки:\n" + "\n".join(errors)
    
    def test_teachers_format(self, schedule):
        """Преподаватели имеют корректный формат."""
        errors = []
        
        for group, entries in schedule.items():
            for entry in entries:
                if entry.teacher:
                    # Проверяем формат каждого преподавателя
                    teachers = entry.teacher.split(', ')
                    for teacher in teachers:
                        # Должен быть формат "Фамилия И.О." или "Фамилия И.О"
                        if teacher and not (
                            len(teacher) >= 5 and 
                            teacher[0].isupper() and
                            '.' in teacher
                        ):
                            errors.append(f"{group}: некорректный формат преподавателя '{teacher}'")
        
        # Допускаем небольшое количество ошибок (могут быть особые случаи)
        assert len(errors) <= 5, f"Слишком много ошибок формата:\n" + "\n".join(errors[:10])
    
    def test_no_duplicate_entries(self, schedule):
        """Нет дубликатов записей на одну дату и пару."""
        errors = []
        
        for group, entries in schedule.items():
            seen = set()
            for entry in entries:
                key = (entry.date, entry.pair_number, entry.subject.strip()[:30])
                if key in seen:
                    errors.append(f"{group}: дубликат записи {key}")
                seen.add(key)
        
        assert len(errors) == 0, f"Найдены дубликаты:\n" + "\n".join(errors)


class TestFormatting:
    """Тесты форматирования расписания."""
    
    def test_format_saturday_schedule(self, parser, schedule):
        """Форматирование расписания на субботу."""
        entries = [e for e in schedule.get('3ИБАС-23-1', []) if e.date == '27.12']
        
        formatted = parser.format_schedule(entries)
        
        assert '3ИБАС-23-1' in formatted
        assert '27.12' in formatted
        assert 'суббота' in formatted
        assert 'Экзамен' in formatted or 'ПМ 04' in formatted
    
    def test_format_empty_group(self, parser, schedule):
        """Форматирование для группы без записей на субботу."""
        # Находим группу без записей на субботу
        for group, entries in schedule.items():
            saturday_entries = [e for e in entries if e.date == '27.12']
            if len(saturday_entries) == 0 and len(entries) > 0:
                formatted = parser.format_schedule([])
                assert 'не найдено' in formatted.lower()
                break


class TestFridaySchedule:
    """Тесты расписания на пятницу 26 декабря."""
    
    def test_friday_date_extracted(self, schedule):
        """Дата пятницы (26.12) корректно извлечена."""
        friday_entries = []
        for group, entries in schedule.items():
            for entry in entries:
                if entry.date == '26.12':
                    friday_entries.append((group, entry))
        
        assert len(friday_entries) > 0, "Нет записей на пятницу 26.12"
        
        # Проверяем день недели
        for group, entry in friday_entries[:5]:
            assert entry.weekday == 'пятница', f"День недели должен быть 'пятница', получено '{entry.weekday}'"
    
    def test_friday_groups_count(self, schedule):
        """На пятницу должно быть 31 группа."""
        friday_groups = set()
        for group, entries in schedule.items():
            for entry in entries:
                if entry.date == '26.12':
                    friday_groups.add(group)
        
        assert len(friday_groups) == 31, f"Ожидалось 31 группа на пятницу, получено {len(friday_groups)}"
    
    def test_1ibas_25_1_friday(self, schedule):
        """1ИБАС-25-1: Экзамен Русский язык на пятницу."""
        entries = [e for e in schedule.get('1ИБАС-25-1', []) if e.date == '26.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на пятницу"
        
        exam_entry = next((e for e in entries if 'Русский язык' in e.subject), None)
        assert exam_entry is not None, "Должен быть экзамен по русскому языку"
        assert 'Смолина Е.Ю.' in exam_entry.teacher
        assert exam_entry.room == '218'
    
    def test_3isip_23_1_friday(self, schedule):
        """3ИСИП-23-1: Экзамен по модулю ПМ 11 с двумя преподавателями."""
        entries = [e for e in schedule.get('3ИСИП-23-1', []) if e.date == '26.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на пятницу"
        
        exam_entry = next((e for e in entries if 'ПМ 11' in e.subject), None)
        assert exam_entry is not None, "Должен быть экзамен по ПМ 11"
        assert 'Слугин В.Г.' in exam_entry.teacher
        assert 'Гутянская Е.М.' in exam_entry.teacher
        assert exam_entry.room == 'Ук 212'
    
    def test_3ssa_23_1_friday(self, schedule):
        """3ССА-23-1: Экзамен Микропроцессоры с двумя преподавателями."""
        entries = [e for e in schedule.get('3ССА-23-1', []) if e.date == '26.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на пятницу"
        
        exam_entry = next((e for e in entries if 'Микропроцессоры' in e.subject), None)
        assert exam_entry is not None, "Должен быть экзамен по микропроцессорам"
        assert 'Булатова Т.М.' in exam_entry.teacher
        assert 'Созонов А.А.' in exam_entry.teacher
        assert exam_entry.room == '409'
    
    def test_4isip_22_4k_friday(self, schedule):
        """4ИСИП-22-4К: физкультура и МДК на пятницу."""
        entries = [e for e in schedule.get('4ИСИП-22-4К', []) if e.date == '26.12']
        
        assert len(entries) >= 2, "Должно быть минимум 2 записи на пятницу"
        
        # Проверяем физкультуру
        phys_entry = next((e for e in entries if 'физическая культура' in e.subject.lower()), None)
        assert phys_entry is not None, "Должна быть физкультура"
        assert 'Лысенков А.В.' in phys_entry.teacher
        assert phys_entry.pair_number == 2
        assert '402' in phys_entry.room
        
        # Проверяем МДК
        mdk_entry = next((e for e in entries if 'МДК' in e.subject), None)
        assert mdk_entry is not None, "Должен быть МДК"
        assert 'Токарев Н.М.' in mdk_entry.teacher
        assert mdk_entry.pair_number == 3
        assert mdk_entry.room == '408'
    
    def test_4ssa_22_1_friday(self, schedule):
        """4ССА-22-1: Экзамен по модулю ПМ 02 с двумя преподавателями."""
        entries = [e for e in schedule.get('4ССА-22-1', []) if e.date == '26.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на пятницу"
        
        exam_entry = next((e for e in entries if 'ПМ 02' in e.subject), None)
        assert exam_entry is not None, "Должен быть экзамен по ПМ 02"
        assert 'Дарий С.В.' in exam_entry.teacher
        assert 'Ковыляева С.Г.' in exam_entry.teacher
        assert exam_entry.room == '301'
    
    def test_5mrep_21_1_friday(self, schedule):
        """5МРЭП-21-1: МДК 02.02 на пятницу."""
        entries = [e for e in schedule.get('5МРЭП-21-1', []) if e.date == '26.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на пятницу"
        
        mdk_entry = next((e for e in entries if 'МДК 02.02' in e.subject), None)
        assert mdk_entry is not None, "Должен быть МДК 02.02"
        assert 'Маслов В.В.' in mdk_entry.teacher
        assert mdk_entry.pair_number == 1
        assert mdk_entry.room == '208'
    
    def test_practice_groups_friday(self, schedule):
        """Группы с практикой (ПП, УП) на пятницу."""
        # 1РЭУС-25-3С - ПП 01
        entries_1reus = [e for e in schedule.get('1РЭУС-25-3С', []) if e.date == '26.12']
        pp_entry = next((e for e in entries_1reus if 'ПП 01' in e.subject), None)
        assert pp_entry is not None, "1РЭУС-25-3С должна иметь ПП 01"
        
        # 2РЭУС-24-3С - УП 05
        entries_2reus = [e for e in schedule.get('2РЭУС-24-3С', []) if e.date == '26.12']
        up_entry = next((e for e in entries_2reus if 'УП 05' in e.subject), None)
        assert up_entry is not None, "2РЭУС-24-3С должна иметь УП 05"
        assert 'Попцов А.В.' in up_entry.teacher
        assert up_entry.pair_number == 1


class TestAllGroupsFriday:
    """Проверка всех групп на пятницу."""
    
    def test_all_friday_groups_have_valid_entries(self, schedule):
        """Все записи на пятницу имеют валидные данные."""
        errors = []
        
        for group, entries in schedule.items():
            friday_entries = [e for e in entries if e.date == '26.12']
            
            for entry in friday_entries:
                # Проверяем что группа совпадает
                if entry.group != group:
                    errors.append(f"{group}: группа в записи '{entry.group}' не совпадает")
                
                # Проверяем что есть хотя бы предмет или преподаватель
                if not entry.subject and not entry.teacher:
                    errors.append(f"{group}: пустая запись без предмета и преподавателя")
                
                # Проверяем что нет "нет" или "большой перерыв"
                if entry.subject.lower() in ('нет', 'большой перерыв'):
                    errors.append(f"{group}: недопустимый предмет '{entry.subject}'")
                
                # Проверяем день недели
                if entry.weekday and entry.weekday != 'пятница':
                    errors.append(f"{group}: неверный день недели '{entry.weekday}' для 26.12")
        
        assert len(errors) == 0, f"Найдены ошибки:\n" + "\n".join(errors)
    
    def test_friday_teachers_format(self, schedule):
        """Преподаватели на пятницу имеют корректный формат."""
        errors = []
        
        for group, entries in schedule.items():
            friday_entries = [e for e in entries if e.date == '26.12']
            
            for entry in friday_entries:
                if entry.teacher:
                    # Проверяем формат каждого преподавателя
                    teachers = entry.teacher.split(', ')
                    for teacher in teachers:
                        # Должен быть формат "Фамилия И.О." или "Фамилия И.О"
                        if teacher and not (
                            len(teacher) >= 5 and 
                            teacher[0].isupper() and
                            '.' in teacher
                        ):
                            errors.append(f"{group}: некорректный формат преподавателя '{teacher}'")
        
        assert len(errors) == 0, f"Ошибки формата преподавателей:\n" + "\n".join(errors)
    
    def test_friday_no_duplicate_entries(self, schedule):
        """Нет дубликатов записей на пятницу."""
        errors = []
        
        for group, entries in schedule.items():
            friday_entries = [e for e in entries if e.date == '26.12']
            seen = set()
            
            for entry in friday_entries:
                key = (entry.pair_number, entry.subject.strip()[:30])
                if key in seen:
                    errors.append(f"{group}: дубликат записи пара {entry.pair_number}, {entry.subject[:30]}")
                seen.add(key)
        
        assert len(errors) == 0, f"Найдены дубликаты:\n" + "\n".join(errors)


class TestFridayFormatting:
    """Тесты форматирования расписания на пятницу."""
    
    def test_format_friday_schedule_with_multiple_teachers(self, parser, schedule):
        """Форматирование расписания с несколькими преподавателями."""
        entries = [e for e in schedule.get('3ИСИП-23-1', []) if e.date == '26.12']
        
        formatted = parser.format_schedule(entries)
        
        assert '3ИСИП-23-1' in formatted
        assert '26.12' in formatted
        assert 'пятница' in formatted
        # Проверяем что преподаватели на отдельных строках
        assert '👨‍🏫 Слугин В.Г.' in formatted
        assert '👨‍🏫 Гутянская Е.М.' in formatted
    
    def test_format_friday_multiple_pairs(self, parser, schedule):
        """Форматирование расписания с несколькими парами."""
        entries = [e for e in schedule.get('4ИСИП-22-4К', []) if e.date == '26.12']
        
        formatted = parser.format_schedule(entries)
        
        assert '4ИСИП-22-4К' in formatted
        assert '2 пара' in formatted
        assert '3 пара' in formatted
        assert 'физическая культура' in formatted
        assert 'МДК' in formatted


# ============================================
# ТЕСТЫ НА СРЕДУ 24.12
# ============================================

class TestWednesdaySchedule:
    """Тесты расписания на среду 24 декабря."""
    
    def test_wednesday_date_extracted(self, schedule):
        """Дата среды (24.12) корректно извлечена."""
        wednesday_entries = []
        for group, entries in schedule.items():
            for entry in entries:
                if entry.date == '24.12':
                    wednesday_entries.append((group, entry))
        
        assert len(wednesday_entries) > 0, "Нет записей на среду 24.12"
        
        for group, entry in wednesday_entries[:5]:
            assert entry.weekday == 'среда', f"День недели должен быть 'среда', получено '{entry.weekday}'"
    
    def test_wednesday_groups_count(self, schedule):
        """На среду должно быть 30 групп."""
        wednesday_groups = set()
        for group, entries in schedule.items():
            for entry in entries:
                if entry.date == '24.12':
                    wednesday_groups.add(group)
        
        assert len(wednesday_groups) == 30, f"Ожидалось 30 групп на среду, получено {len(wednesday_groups)}"
    
    def test_1ibas_25_1_wednesday(self, schedule):
        """1ИБАС-25-1: математика и биология на среду."""
        entries = [e for e in schedule.get('1ИБАС-25-1', []) if e.date == '24.12']
        
        assert len(entries) >= 2, "Должно быть минимум 2 записи на среду"
        
        # Проверяем математику
        math_entry = next((e for e in entries if 'математика' in e.subject.lower()), None)
        assert math_entry is not None, "Должна быть математика"
        assert 'Базин Е.С.' in math_entry.teacher
        assert math_entry.pair_number == 4
        
        # Проверяем биологию
        bio_entry = next((e for e in entries if 'биология' in e.subject.lower()), None)
        assert bio_entry is not None, "Должна быть биология"
        assert 'Овчинникова Л.А.' in bio_entry.teacher
        assert bio_entry.pair_number == 5
    
    def test_1isip_25_1_wednesday(self, schedule):
        """1ИСИП-25-1: биология, физкультура, ОБЖ на среду."""
        entries = [e for e in schedule.get('1ИСИП-25-1', []) if e.date == '24.12']
        
        assert len(entries) >= 3, "Должно быть минимум 3 записи на среду"
        
        # Проверяем физкультуру с двумя преподавателями
        phys_entry = next((e for e in entries if 'физическая культура' in e.subject.lower()), None)
        assert phys_entry is not None, "Должна быть физкультура"
        assert 'Жиленкова И.Б.' in phys_entry.teacher
        assert 'Лысенков А.В.' in phys_entry.teacher
        assert phys_entry.pair_number == 2
    
    def test_1reus_25_1_wednesday(self, schedule):
        """1РЭУС-25-1: информатика с двумя преподавателями на среду."""
        entries = [e for e in schedule.get('1РЭУС-25-1', []) if e.date == '24.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на среду"
        
        info_entry = next((e for e in entries if 'информатика' in e.subject.lower()), None)
        assert info_entry is not None, "Должна быть информатика"
        assert 'Гречкина М.А.' in info_entry.teacher
        assert 'Худякова С.В.' in info_entry.teacher
        assert info_entry.pair_number == 1
    
    def test_2isip_24_1_wednesday(self, schedule):
        """2ИСИП-24-1: Экзамен Операционные системы на среду."""
        entries = [e for e in schedule.get('2ИСИП-24-1', []) if e.date == '24.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на среду"
        
        exam_entry = next((e for e in entries if 'Операционные' in e.subject), None)
        assert exam_entry is not None, "Должен быть экзамен по ОС"
        assert 'Алексеева З.П.' in exam_entry.teacher


class TestAllGroupsWednesday:
    """Проверка всех групп на среду."""
    
    def test_all_wednesday_groups_have_valid_entries(self, schedule):
        """Все записи на среду имеют валидные данные."""
        errors = []
        
        for group, entries in schedule.items():
            wednesday_entries = [e for e in entries if e.date == '24.12']
            
            for entry in wednesday_entries:
                if entry.group != group:
                    errors.append(f"{group}: группа в записи '{entry.group}' не совпадает")
                
                if not entry.subject and not entry.teacher:
                    errors.append(f"{group}: пустая запись без предмета и преподавателя")
                
                if entry.subject.lower() in ('нет', 'большой перерыв'):
                    errors.append(f"{group}: недопустимый предмет '{entry.subject}'")
                
                if entry.weekday and entry.weekday != 'среда':
                    errors.append(f"{group}: неверный день недели '{entry.weekday}' для 24.12")
        
        assert len(errors) == 0, f"Найдены ошибки:\n" + "\n".join(errors)
    
    def test_wednesday_no_duplicate_entries(self, schedule):
        """Нет дубликатов записей на среду."""
        errors = []
        
        for group, entries in schedule.items():
            wednesday_entries = [e for e in entries if e.date == '24.12']
            seen = set()
            
            for entry in wednesday_entries:
                key = (entry.pair_number, entry.subject.strip()[:30])
                if key in seen:
                    errors.append(f"{group}: дубликат записи пара {entry.pair_number}, {entry.subject[:30]}")
                seen.add(key)
        
        assert len(errors) == 0, f"Найдены дубликаты:\n" + "\n".join(errors)


# ============================================
# ТЕСТЫ НА ЧЕТВЕРГ 25.12
# ============================================

class TestThursdaySchedule:
    """Тесты расписания на четверг 25 декабря."""
    
    def test_thursday_date_extracted(self, schedule):
        """Дата четверга (25.12) корректно извлечена."""
        thursday_entries = []
        for group, entries in schedule.items():
            for entry in entries:
                if entry.date == '25.12':
                    thursday_entries.append((group, entry))
        
        assert len(thursday_entries) > 0, "Нет записей на четверг 25.12"
        
        for group, entry in thursday_entries[:5]:
            assert entry.weekday == 'четверг', f"День недели должен быть 'четверг', получено '{entry.weekday}'"
    
    def test_thursday_groups_count(self, schedule):
        """На четверг должно быть 29 групп."""
        thursday_groups = set()
        for group, entries in schedule.items():
            for entry in entries:
                if entry.date == '25.12':
                    thursday_groups.add(group)
        
        assert len(thursday_groups) == 29, f"Ожидалось 29 групп на четверг, получено {len(thursday_groups)}"
    
    def test_1ibas_25_1_thursday(self, schedule):
        """1ИБАС-25-1: консультация к экзамену Русский язык на четверг."""
        entries = [e for e in schedule.get('1ИБАС-25-1', []) if e.date == '25.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на четверг"
        
        consult_entry = next((e for e in entries if 'консультация' in e.subject.lower()), None)
        assert consult_entry is not None, "Должна быть консультация"
        assert 'Русск' in consult_entry.subject
        assert 'Смолина Е.Ю.' in consult_entry.teacher
    
    def test_1isip_25_1_thursday(self, schedule):
        """1ИСИП-25-1: консультация к экзамену Русский язык на четверг."""
        entries = [e for e in schedule.get('1ИСИП-25-1', []) if e.date == '25.12']
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на четверг"
        
        consult_entry = next((e for e in entries if 'консультация' in e.subject.lower()), None)
        assert consult_entry is not None, "Должна быть консультация"
        assert 'Громова Н.А.' in consult_entry.teacher
    
    def test_practice_groups_thursday(self, schedule):
        """Группы с практикой на четверг."""
        # 1РЭУС-25-3С - ПП 01
        entries = [e for e in schedule.get('1РЭУС-25-3С', []) if e.date == '25.12']
        pp_entry = next((e for e in entries if 'ПП 01' in e.subject), None)
        assert pp_entry is not None, "1РЭУС-25-3С должна иметь ПП 01"


class TestAllGroupsThursday:
    """Проверка всех групп на четверг."""
    
    def test_all_thursday_groups_have_valid_entries(self, schedule):
        """Все записи на четверг имеют валидные данные."""
        errors = []
        
        for group, entries in schedule.items():
            thursday_entries = [e for e in entries if e.date == '25.12']
            
            for entry in thursday_entries:
                if entry.group != group:
                    errors.append(f"{group}: группа в записи '{entry.group}' не совпадает")
                
                if not entry.subject and not entry.teacher:
                    errors.append(f"{group}: пустая запись без предмета и преподавателя")
                
                if entry.subject.lower() in ('нет', 'большой перерыв'):
                    errors.append(f"{group}: недопустимый предмет '{entry.subject}'")
                
                if entry.weekday and entry.weekday != 'четверг':
                    errors.append(f"{group}: неверный день недели '{entry.weekday}' для 25.12")
        
        assert len(errors) == 0, f"Найдены ошибки:\n" + "\n".join(errors)
    
    def test_thursday_no_duplicate_entries(self, schedule):
        """Нет дубликатов записей на четверг."""
        errors = []
        
        for group, entries in schedule.items():
            thursday_entries = [e for e in entries if e.date == '25.12']
            seen = set()
            
            for entry in thursday_entries:
                key = (entry.pair_number, entry.subject.strip()[:30])
                if key in seen:
                    errors.append(f"{group}: дубликат записи пара {entry.pair_number}, {entry.subject[:30]}")
                seen.add(key)
        
        assert len(errors) == 0, f"Найдены дубликаты:\n" + "\n".join(errors)


# ============================================
# ТЕСТЫ ДЛЯ ПРЕПОДАВАТЕЛЕЙ
# ============================================

class TestTeachersList:
    """Тесты списка преподавателей."""
    
    def test_get_all_teachers_returns_individual_teachers(self, parser, pdf_content):
        """get_all_teachers возвращает отдельных преподавателей, не объединённых."""
        teachers = parser.get_all_teachers(pdf_content)
        
        assert len(teachers) > 0, "Список преподавателей не должен быть пустым"
        
        # Проверяем что нет объединённых записей (с запятой)
        for teacher in teachers:
            assert ',' not in teacher, f"Преподаватель '{teacher}' содержит запятую - должны быть разделены"
    
    def test_teachers_format_valid(self, parser, pdf_content):
        """Все преподаватели имеют корректный формат Фамилия И.О."""
        teachers = parser.get_all_teachers(pdf_content)
        
        errors = []
        for teacher in teachers:
            if not (len(teacher) >= 5 and teacher[0].isupper() and '.' in teacher):
                errors.append(f"Некорректный формат: '{teacher}'")
        
        assert len(errors) == 0, f"Ошибки формата:\n" + "\n".join(errors)
    
    def test_known_teachers_present(self, parser, pdf_content):
        """Известные преподаватели присутствуют в списке."""
        teachers = parser.get_all_teachers(pdf_content)
        
        expected_teachers = [
            'Алексеева З.П.',
            'Базин Е.С.',
            'Булатова Т.М.',
            'Гречкина М.А.',
            'Громова Н.А.',
            'Маслов В.В.',
            'Смолина Е.Ю.',
            'Токарев Н.М.',
        ]
        
        for expected in expected_teachers:
            # Ищем с учётом возможных вариаций (с точкой или без в конце)
            found = any(expected.rstrip('.') in t for t in teachers)
            assert found, f"Преподаватель '{expected}' не найден в списке"


class TestTeacherSchedule:
    """Тесты расписания преподавателей."""
    
    def test_alekseeva_schedule_wednesday(self, parser, pdf_content):
        """Алексеева З.П.: расписание на среду."""
        entries = parser.get_schedule_for_teacher(pdf_content, 'Алексеева З.П.', '24.12')
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на среду"
        
        # Проверяем что есть экзамен по ОС
        exam_entry = next((e for e in entries if 'Операционные' in e.subject), None)
        assert exam_entry is not None, "Должен быть экзамен по ОС"
        assert exam_entry.group == '2ИСИП-24-1'
    
    def test_bazin_schedule_wednesday(self, parser, pdf_content):
        """Базин Е.С.: расписание на среду."""
        entries = parser.get_schedule_for_teacher(pdf_content, 'Базин Е.С.', '24.12')
        
        assert len(entries) >= 2, "Должно быть минимум 2 записи на среду"
        
        # Проверяем группы
        groups = {e.group for e in entries}
        assert '1ИБАС-25-1' in groups, "Должна быть группа 1ИБАС-25-1"
        assert '1ИСИП-25-3К' in groups, "Должна быть группа 1ИСИП-25-3К"
    
    def test_grechkina_schedule_wednesday(self, parser, pdf_content):
        """Гречкина М.А.: расписание на среду (информатика с Худяковой)."""
        entries = parser.get_schedule_for_teacher(pdf_content, 'Гречкина М.А.', '24.12')
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на среду"
        
        info_entry = next((e for e in entries if 'информатика' in e.subject.lower()), None)
        assert info_entry is not None, "Должна быть информатика"
        assert info_entry.group == '1РЭУС-25-1'
    
    def test_smolina_schedule_thursday(self, parser, pdf_content):
        """Смолина Е.Ю.: расписание на четверг (консультации)."""
        entries = parser.get_schedule_for_teacher(pdf_content, 'Смолина Е.Ю.', '25.12')
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на четверг"
        
        # Все записи должны быть консультациями
        for entry in entries:
            assert 'консультация' in entry.subject.lower(), f"Ожидалась консультация, получено '{entry.subject}'"
    
    def test_maslov_schedule_saturday(self, parser, pdf_content):
        """Маслов В.В.: расписание на субботу (экзамен ПМ 01)."""
        entries = parser.get_schedule_for_teacher(pdf_content, 'Маслов В.В.', '27.12')
        
        assert len(entries) >= 1, "Должна быть минимум 1 запись на субботу"
        
        exam_entry = next((e for e in entries if 'Экзамен' in e.subject), None)
        assert exam_entry is not None, "Должен быть экзамен"
        assert 'ПМ 01' in exam_entry.subject
        assert exam_entry.group == '1РЭУС-25-3С'
    
    def test_teacher_schedule_multiple_dates(self, parser, pdf_content):
        """Преподаватель может иметь записи на несколько дат."""
        # Громова Н.А. ведёт консультации в четверг и экзамены в пятницу
        entries = parser.get_schedule_for_teacher(pdf_content, 'Громова Н.А.')
        
        dates = {e.date for e in entries}
        assert len(dates) >= 2, f"Должно быть минимум 2 разных даты, получено {dates}"


class TestTeacherFormatting:
    """Тесты форматирования расписания преподавателей."""
    
    def test_format_teacher_schedule(self, parser, pdf_content):
        """Форматирование расписания преподавателя."""
        entries = parser.get_schedule_for_teacher(pdf_content, 'Базин Е.С.', '24.12')
        formatted = parser.format_teacher_schedule(entries, 'Базин Е.С.')
        
        assert 'Базин Е.С.' in formatted
        assert '24.12' in formatted
        assert 'среда' in formatted
        assert 'математика' in formatted.lower()
        assert '1ИБАС-25-1' in formatted or '1ИСИП-25-3К' in formatted
    
    def test_format_teacher_schedule_empty(self, parser, pdf_content):
        """Форматирование пустого расписания преподавателя."""
        entries = parser.get_schedule_for_teacher(pdf_content, 'Несуществующий П.П.', '24.12')
        formatted = parser.format_teacher_schedule(entries, 'Несуществующий П.П.')
        
        assert 'не найдено' in formatted.lower()
    
    def test_format_teacher_schedule_multiple_groups(self, parser, pdf_content):
        """Форматирование расписания с несколькими группами."""
        entries = parser.get_schedule_for_teacher(pdf_content, 'Смолина Е.Ю.', '25.12')
        formatted = parser.format_teacher_schedule(entries, 'Смолина Е.Ю.')
        
        # Должны быть несколько групп
        assert '👥' in formatted, "Должны быть указаны группы"
