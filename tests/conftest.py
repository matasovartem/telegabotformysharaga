"""
Фикстуры для тестов Telegram Schedule Bot.
"""
import pytest
import pytest_asyncio
import aiosqlite
import tempfile
import os


@pytest_asyncio.fixture
async def temp_db():
    """Создаёт временную in-memory базу данных для тестов."""
    db = await aiosqlite.connect(":memory:")
    yield db
    await db.close()


@pytest.fixture
def temp_db_path():
    """Создаёт путь к временному файлу базы данных."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    if os.path.exists(path):
        os.remove(path)
