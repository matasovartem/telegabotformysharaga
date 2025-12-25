"""
Конфигурация Telegram бота для расписания НРТК.
"""
import os

# Telegram Bot Token (ОБЯЗАТЕЛЬНО установить в переменных окружения на сервере!)
BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# URL облачного хранилища Nextcloud с расписанием
SCHEDULE_SOURCE_URL = "https://cloud.nntc.nnov.ru/index.php/s/fYpXD39YccFB5gM"

# URL для прямого скачивания PDF
SCHEDULE_DOWNLOAD_URL = f"{SCHEDULE_SOURCE_URL}/download"

# Интервал проверки обновлений расписания (в секундах)
# По умолчанию 30 минут = 1800 секунд
CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "1800"))

# PostgreSQL настройки
DB_HOST = os.getenv("DB_HOST", "2.nntc.nnov.ru")
DB_PORT = os.getenv("DB_PORT", "6543")
DB_NAME = os.getenv("DB_NAME", "postgres_user_32")
DB_USER = os.getenv("DB_USER", "postgres_user_32")
DB_PASSWORD = os.getenv("DB_PASSWORD", "89081503255")
DB_SCHEMA = os.getenv("DB_SCHEMA", "nrtc")

# DSN для asyncpg
DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# Настройки логирования
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
