import sys
sys.path.insert(0, '.')

from bot.parser import ScheduleParser

parser = ScheduleParser()

with open('сайт zameny2022-2023dist.pdf', 'rb') as f:
    pdf_content = f.read()

schedule = parser.parse_pdf(pdf_content)

# Смотрим записи с несколькими преподавателями
print('=== Записи с несколькими преподавателями ===')
for group, entries in schedule.items():
    for e in entries:
        if e.teacher and ',' in e.teacher:
            print(f'{group}: {e.teacher}')
            print(f'  Предмет: {e.subject}')
            print()

# Форматированный вывод
print('\n=== Форматированное расписание 1РЭУС-25-3С на субботу ===')
entries = [e for e in schedule.get('1РЭУС-25-3С', []) if e.date == '27.12']
print(parser.format_schedule(entries))
