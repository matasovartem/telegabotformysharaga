# Документ проектирования

## Обзор

Телеграм-бот для колледжа НРТК реализуется на Python с использованием библиотеки `python-telegram-bot` для взаимодействия с Telegram API. Бот периодически проверяет облачное хранилище Nextcloud на наличие обновлений PDF-файла с расписанием, парсит его с помощью `pdfplumber` и отправляет уведомления подписчикам.

### Технологический стек

- **Язык**: Python 3.11+
- **Telegram API**: python-telegram-bot (async)
- **PDF парсинг**: pdfplumber
- **HTTP запросы**: httpx (async)
- **Хранение данных**: PostgreSQL (через asyncpg)
- **Планировщик**: APScheduler

## Архитектура

```mermaid
graph TB
    subgraph "Telegram"
        TG[Telegram API]
    end
    
    subgraph "Bot Application"
        BH[Bot Handlers]
        SM[Schedule Monitor]
        SP[Schedule Parser]
        NS[Notification Service]
        DB[(SQLite DB)]
    end
    
    subgraph "External"
        NC[Nextcloud Cloud]
    end
    
    TG <--> BH
    BH --> DB
    SM --> NC
    SM --> SP
    SM --> NS
    SP --> DB
    NS --> TG
    NS --> DB
```

### Поток данных

1. **Мониторинг**: Schedule Monitor каждые 5 минут проверяет Nextcloud
2. **Скачивание**: При обнаружении изменений скачивает PDF
3. **Парсинг**: Schedule Parser извлекает расписание по группам
4. **Уведомление**: Notification Service отправляет расписание подписчикам

## Компоненты и интерфейсы

### 1. Bot Handlers (bot/handlers.py)

Обработчики команд и callback-запросов Telegram.

```python
class BotHandlers:
    async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Обработка /start - показ выбора курса"""
        
    async def course_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Обработка выбора курса - показ групп"""
        
    async def group_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Обработка выбора группы - сохранение и показ меню"""
        
    async def schedule_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Обработка кнопки 'Получить расписание'"""
        
    async def change_group_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Обработка кнопки 'Изменить группу'"""
        
    async def unsubscribe_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Обработка кнопки 'Отписаться'"""
```

### 2. Schedule Monitor (bot/monitor.py)

Компонент для отслеживания изменений расписания.

```python
class ScheduleMonitor:
    def __init__(self, source_url: str, check_interval: int = 300):
        self.source_url = source_url
        self.check_interval = check_interval
        self.last_hash: str | None = None
        
    async def check_for_updates(self) -> tuple[bool, bytes | None]:
        """
        Проверяет наличие обновлений.
        Returns: (has_update, pdf_content)
        """
        
    async def download_pdf(self) -> bytes:
        """Скачивает PDF файл с Nextcloud"""
        
    def calculate_hash(self, content: bytes) -> str:
        """Вычисляет SHA256 хеш содержимого"""
```

### 3. Schedule Parser (bot/parser.py)

Компонент для парсинга PDF и извлечения расписания замен.

```python
@dataclass
class ScheduleEntry:
    group: str           # "2ИСИП-24-1"
    pair_number: int     # 1, 2, 3, 4, 5 (0 если не указан)
    subject: str         # "МДК 04.02", "ПП 04", "Экзамен квалификационный ПМ 01"
    teacher: str         # "Токарев Н.М." или "Маслов В.В., Абрамова В.В." (несколько)
    room: str            # "408", "2 площадка, кабинет 106", "ук км"
    time: str            # "08:10 - 09:40" или "08.10" (время прихода)
    date: str            # "27.12" - дата из заголовка
    weekday: str         # "суббота" - день недели

class ScheduleParser:
    # Паттерн для групп: 1-5 + специальность + год + номер + суффикс
    GROUP_PATTERN = re.compile(
        r'\b([1-5](?:ИСИП|РЭУС|МРЭП|ССА|ИБАС|КСК|РА)-2[1-5]-[1-4][скупСКУП]?)\b',
        re.IGNORECASE
    )
    
    # Паттерн для преподавателей: Фамилия И.О.
    TEACHER_PATTERN = re.compile(r'^[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.[А-ЯЁ]\.?$')
    
    def parse_pdf(self, pdf_content: bytes) -> dict[str, list[ScheduleEntry]]:
        """
        Парсит PDF и возвращает расписание по группам.
        
        Логика парсинга таблицы замен НРТК:
        1. Колонка 1: Группа ИЛИ Преподаватель ИЛИ Предмет
        2. Колонка 2: Дисциплина/МДК (если col1 - преподаватель)
        3. Колонка 3: Номер пары
        4. Колонка 4: Аудитория
        5. Колонка 5: Время прихода
        
        Returns: {group_name: [ScheduleEntry, ...]}
        """
        
    def get_all_groups(self, pdf_content: bytes) -> list[str]:
        """Возвращает список всех групп из расписания"""
        
    def format_schedule(self, entries: list[ScheduleEntry]) -> str:
        """Форматирует расписание в читаемый текст"""
        
    def _extract_group_name(self, text: str) -> str | None:
        """Извлекает название группы из текста (regex)"""
        
    def _extract_date_from_text(self, text: str) -> tuple[str, str]:
        """Извлекает дату и день недели из заголовка страницы"""
        
    def _merge_teachers(self, teachers: list[str]) -> str:
        """Объединяет несколько преподавателей в одну строку"""
```

#### Алгоритм парсинга таблицы замен

```
ДЛЯ КАЖДОЙ строки в таблице:
    1. Если col1 содержит название группы → запомнить как текущую группу
    2. Если col1 содержит ФИО преподавателя (Фамилия И.О.):
       - Если есть предмет в col2 → создать новую запись
       - Если нет предмета → добавить преподавателя к предыдущей записи
    3. Если col1 содержит только предмет (ПП 04, УП 05) → создать запись без преподавателя
    4. Извлечь номер пары из col3, аудиторию из col4, время из col5
```

### 4. Notification Service (bot/notifications.py)

Сервис отправки уведомлений подписчикам.

```python
class NotificationService:
    def __init__(self, bot: Bot, db: Database):
        self.bot = bot
        self.db = db
        
    async def notify_subscribers(self, schedule: dict[str, list[ScheduleEntry]]) -> None:
        """Отправляет уведомления всем подписчикам"""
        
    async def send_schedule_to_user(self, user_id: int, group: str, entries: list[ScheduleEntry]) -> bool:
        """Отправляет расписание конкретному пользователю"""
```

### 5. Database (bot/database.py)

Работа с PostgreSQL базой данных.

```python
class Database:
    def __init__(self, dsn: str, schema: str = "nrtc"):
        """Инициализация с DSN и схемой"""
        
    async def init(self) -> None:
        """Инициализация пула соединений и таблиц"""
        
    async def add_subscriber(self, user_id: int, group: str) -> None:
        """Добавляет подписчика"""
        
    async def remove_subscriber(self, user_id: int) -> None:
        """Удаляет подписчика"""
        
    async def get_subscriber(self, user_id: int) -> dict | None:
        """Получает информацию о подписчике"""
        
    async def get_subscribers_by_group(self, group: str) -> list[int]:
        """Получает список user_id подписчиков группы"""
        
    async def get_all_groups(self) -> list[str]:
        """Получает список всех групп с подписчиками"""
        
    async def update_subscriber_group(self, user_id: int, group: str) -> None:
        """Обновляет группу подписчика"""
        
    async def save_schedule_hash(self, hash: str) -> None:
        """Сохраняет хеш последнего расписания"""
        
    async def get_schedule_hash(self) -> str | None:
        """Получает хеш последнего расписания"""
```

## Модели данных

### PostgreSQL схема

```sql
-- Схема
CREATE SCHEMA IF NOT EXISTS nrtc;

-- Таблица подписчиков
CREATE TABLE nrtc.subscribers (
    user_id BIGINT PRIMARY KEY,
    group_name TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Таблица метаданных (хеш расписания)
CREATE TABLE nrtc.metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Индекс для быстрого поиска по группе
CREATE INDEX idx_subscribers_group ON nrtc.subscribers(group_name);
```

### Dataclasses

```python
@dataclass
class ScheduleEntry:
    group: str           # "2ИСИП-24-1"
    pair_number: int     # 1, 2, 3, 4, 5 (0 если не указан)
    subject: str         # "МДК 04.02", "ПП 04"
    teacher: str         # "Токарев Н.М." или несколько через запятую
    room: str            # "408", "2 площадка, кабинет 106"
    time: str            # "08:10 - 09:40" или "08.10"
    date: str = ""       # "27.12"
    weekday: str = ""    # "суббота"

@dataclass  
class Subscriber:
    user_id: int
    group_name: str
    created_at: datetime
```

## Обработка ошибок

### Стратегии обработки

1. **Недоступность Nextcloud**: 
   - Логирование ошибки
   - Повторная попытка через интервал
   - Не отправлять уведомления об ошибке пользователям

2. **Ошибка парсинга PDF**:
   - Логирование с деталями
   - Сохранение проблемного PDF для анализа
   - Продолжение работы с предыдущей версией

3. **Ошибка отправки сообщения**:
   - Retry с экспоненциальной задержкой (3 попытки)
   - Логирование неудачных отправок
   - Пропуск заблокировавших бота пользователей

4. **Группа не найдена в расписании**:
   - Информирование пользователя
   - Предложение изменить группу

### Логирование

```python
import logging

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)
```


## Свойства корректности

*Свойство корректности — это характеристика или поведение, которое должно выполняться для всех допустимых входных данных системы. Свойства служат мостом между человекочитаемыми спецификациями и машинно-проверяемыми гарантиями корректности.*

### Property 1: Персистентность подписчиков

*Для любого* пользователя и любой группы, если пользователь выбирает группу и сохраняется как подписчик, то при последующем запросе информации о подписчике должна возвращаться та же группа.

**Validates: Requirements 1.3, 8.4**

### Property 2: Корректность обнаружения изменений через хеширование

*Для любых* двух PDF-файлов:
- Если файлы идентичны (побайтово), их хеши должны совпадать
- Если файлы различаются, их хеши должны отличаться с высокой вероятностью
- Повторная проверка того же файла не должна определяться как изменение

**Validates: Requirements 4.1, 4.2, 4.3**

### Property 3: Персистентность хеша расписания

*Для любого* хеша расписания, если он сохранён в базу данных, то при последующем чтении должен возвращаться тот же хеш.

**Validates: Requirements 4.4**

### Property 4: Фильтрация уведомлений по группам

*Для любого* расписания и любого списка подписчиков:
- Уведомление должно отправляться только тем подписчикам, чья группа присутствует в расписании
- Содержимое уведомления должно соответствовать расписанию группы подписчика

**Validates: Requirements 5.1, 5.2**

### Property 5: Корректность парсинга расписания замен

*Для любого* валидного PDF с расписанием замен НРТК:
- Парсер должен извлечь все группы, присутствующие в документе (формат NСПЕЦ-ГГ-Xс)
- Для каждой группы с заменами должен быть список Schedule_Entry
- Каждая Schedule_Entry должна содержать как минимум группу и (предмет ИЛИ преподавателя)
- Если несколько преподавателей указаны для одной пары, они должны быть объединены
- Дата и день недели должны извлекаться из заголовка страницы

**Validates: Requirements 6.2, 6.3, 6.4, 6.6, 6.7, 6.9**

### Property 6: Отписка удаляет подписчика

*Для любого* подписчика, если он отписывается от уведомлений, то при последующем запросе информации о нём должен возвращаться пустой результат (подписчик не найден).

**Validates: Requirements 8.2**

## Стратегия тестирования

### Подход к тестированию

Используется двойной подход:
- **Unit-тесты**: проверка конкретных примеров, edge cases, обработки ошибок
- **Property-based тесты**: проверка универсальных свойств на множестве сгенерированных входных данных

### Инструменты

- **pytest**: основной фреймворк тестирования
- **hypothesis**: библиотека для property-based тестирования
- **pytest-asyncio**: поддержка асинхронных тестов
- **asyncpg**: для тестирования с PostgreSQL

### Конфигурация Property-Based тестов

- Минимум 100 итераций на каждый property-тест
- Каждый тест аннотирован ссылкой на свойство из дизайн-документа
- Формат тега: `**Feature: telegram-schedule-bot, Property N: название**`

### Структура тестов

```
tests/
├── conftest.py              # Фикстуры
├── test_database.py         # Тесты БД (Property 1, 3, 6)
├── test_monitor.py          # Тесты мониторинга (Property 2)
├── test_parser.py           # Тесты парсера (Property 5)
├── test_notifications.py    # Тесты уведомлений (Property 4)
└── test_handlers.py         # Unit-тесты обработчиков
```

### Генераторы для Property-Based тестов

```python
from hypothesis import strategies as st

# Генератор названий групп
group_strategy = st.from_regex(r'[1-5](ИСИП|РЭУС|МРЭП|ССА|ИБАС|КСК|РА)-2[1-5]-[1-4][скуп]?', fullmatch=True)

# Генератор user_id
user_id_strategy = st.integers(min_value=1, max_value=2**31)

# Генератор записей расписания
schedule_entry_strategy = st.builds(
    ScheduleEntry,
    group=group_strategy,
    pair_number=st.integers(min_value=1, max_value=5),
    subject=st.text(min_size=3, max_size=50),
    teacher=st.text(min_size=5, max_size=30),
    room=st.text(min_size=1, max_size=10),
    time=st.from_regex(r'\d{2}\.\d{2}', fullmatch=True)
)
```

### Unit-тесты (примеры и edge cases)

1. **Обработчики команд**:
   - /start показывает выбор курса
   - Выбор курса показывает группы
   - Главное меню содержит все кнопки

2. **Edge cases**:
   - Nextcloud недоступен
   - PDF не парсится
   - Группа не найдена в расписании
   - Пользователь заблокировал бота
