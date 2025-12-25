"""
Модуль для работы с PostgreSQL базой данных.
Хранит информацию о подписчиках и метаданные расписания.
"""
import asyncpg
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


class Database:
    """Класс для работы с PostgreSQL базой данных."""
    
    def __init__(self, dsn: str, schema: str = "nrtc"):
        """
        Инициализация подключения к базе данных.
        
        Args:
            dsn: DSN строка подключения к PostgreSQL
            schema: Название схемы в базе данных
        """
        self.dsn = dsn
        self.schema = schema
        self._pool: Optional[asyncpg.Pool] = None
    
    async def init(self) -> None:
        """Инициализация пула соединений и таблиц базы данных."""
        self._pool = await asyncpg.create_pool(self.dsn, min_size=1, max_size=10)
        
        async with self._pool.acquire() as conn:
            # Создание схемы если не существует
            await conn.execute(f"CREATE SCHEMA IF NOT EXISTS {self.schema}")
            
            # Создание таблицы подписчиков
            await conn.execute(f"""
                CREATE TABLE IF NOT EXISTS {self.schema}.subscribers (
                    user_id BIGINT PRIMARY KEY,
                    username TEXT,
                    group_name TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Добавляем колонку username если её нет (для существующих таблиц)
            await conn.execute(f"""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM information_schema.columns 
                        WHERE table_schema = '{self.schema}' 
                        AND table_name = 'subscribers' 
                        AND column_name = 'username'
                    ) THEN
                        ALTER TABLE {self.schema}.subscribers ADD COLUMN username TEXT;
                    END IF;
                END $$;
            """)
            
            # Создание таблицы метаданных
            await conn.execute(f"""
                CREATE TABLE IF NOT EXISTS {self.schema}.metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Индекс для быстрого поиска по группе
            await conn.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_subscribers_group 
                ON {self.schema}.subscribers(group_name)
            """)
        
        logger.info("Database initialized successfully")

    async def close(self) -> None:
        """Закрытие пула соединений."""
        if self._pool:
            await self._pool.close()
            self._pool = None
            logger.info("Database connection pool closed")
    
    async def add_subscriber(self, user_id: int, group_name: str, username: str = None) -> None:
        """
        Добавляет или обновляет подписчика.
        
        Args:
            user_id: Telegram user ID
            group_name: Название группы студента
            username: Telegram username (без @)
        """
        if not self._pool:
            raise RuntimeError("Database not initialized")
        
        async with self._pool.acquire() as conn:
            await conn.execute(f"""
                INSERT INTO {self.schema}.subscribers (user_id, username, group_name, created_at)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (user_id) DO UPDATE SET 
                    username = EXCLUDED.username,
                    group_name = EXCLUDED.group_name,
                    created_at = EXCLUDED.created_at
            """, user_id, username, group_name, datetime.now())
        
        logger.info(f"Subscriber {user_id} (@{username}) added/updated with group {group_name}")
    
    async def remove_subscriber(self, user_id: int) -> None:
        """
        Удаляет подписчика из базы данных.
        
        Args:
            user_id: Telegram user ID
        """
        if not self._pool:
            raise RuntimeError("Database not initialized")
        
        async with self._pool.acquire() as conn:
            await conn.execute(
                f"DELETE FROM {self.schema}.subscribers WHERE user_id = $1",
                user_id
            )
        logger.info(f"Subscriber {user_id} removed")
    
    async def get_subscriber(self, user_id: int) -> Optional[dict]:
        """
        Получает информацию о подписчике.
        
        Args:
            user_id: Telegram user ID
            
        Returns:
            Словарь с данными подписчика или None если не найден
        """
        if not self._pool:
            raise RuntimeError("Database not initialized")
        
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                f"SELECT user_id, username, group_name, created_at FROM {self.schema}.subscribers WHERE user_id = $1",
                user_id
            )
            if row:
                return {
                    "user_id": row["user_id"],
                    "username": row["username"],
                    "group_name": row["group_name"],
                    "created_at": row["created_at"]
                }
            return None

    async def get_subscribers_by_group(self, group_name: str) -> list[int]:
        """
        Получает список user_id подписчиков определённой группы.
        
        Args:
            group_name: Название группы
            
        Returns:
            Список user_id подписчиков группы
        """
        if not self._pool:
            raise RuntimeError("Database not initialized")
        
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                f"SELECT user_id FROM {self.schema}.subscribers WHERE group_name = $1",
                group_name
            )
            return [row["user_id"] for row in rows]
    
    async def get_all_groups(self) -> list[str]:
        """
        Получает список всех уникальных групп с подписчиками.
        
        Returns:
            Список названий групп
        """
        if not self._pool:
            raise RuntimeError("Database not initialized")
        
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                f"SELECT DISTINCT group_name FROM {self.schema}.subscribers ORDER BY group_name"
            )
            return [row["group_name"] for row in rows]
    
    async def update_subscriber_group(self, user_id: int, group_name: str) -> None:
        """
        Обновляет группу подписчика.
        
        Args:
            user_id: Telegram user ID
            group_name: Новое название группы
        """
        if not self._pool:
            raise RuntimeError("Database not initialized")
        
        async with self._pool.acquire() as conn:
            await conn.execute(
                f"UPDATE {self.schema}.subscribers SET group_name = $1 WHERE user_id = $2",
                group_name, user_id
            )
        logger.info(f"Subscriber {user_id} group updated to {group_name}")
    
    async def save_schedule_hash(self, hash_value: str) -> None:
        """
        Сохраняет хеш последнего расписания.
        
        Args:
            hash_value: SHA256 хеш расписания
        """
        if not self._pool:
            raise RuntimeError("Database not initialized")
        
        async with self._pool.acquire() as conn:
            await conn.execute(f"""
                INSERT INTO {self.schema}.metadata (key, value, updated_at)
                VALUES ('schedule_hash', $1, $2)
                ON CONFLICT (key) DO UPDATE SET 
                    value = EXCLUDED.value,
                    updated_at = EXCLUDED.updated_at
            """, hash_value, datetime.now())
        
        logger.info(f"Schedule hash saved: {hash_value[:16]}...")
    
    async def get_schedule_hash(self) -> Optional[str]:
        """
        Получает хеш последнего расписания.
        
        Returns:
            Хеш расписания или None если не сохранён
        """
        if not self._pool:
            raise RuntimeError("Database not initialized")
        
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                f"SELECT value FROM {self.schema}.metadata WHERE key = 'schedule_hash'"
            )
            if row:
                return row["value"]
            return None
