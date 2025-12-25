"""
Модуль для мониторинга изменений расписания.
Отслеживает обновления PDF-файла на Nextcloud и определяет изменения через:
- ETag заголовок (если поддерживается сервером)
- Last-Modified заголовок
- SHA256 хеш содержимого файла
"""
import hashlib
import logging
from typing import Optional
from datetime import datetime

import httpx

logger = logging.getLogger(__name__)


class ScheduleMonitor:
    """Компонент для отслеживания изменений расписания."""
    
    def __init__(
        self, 
        source_url: str, 
        download_url: str,
        check_interval: int = 1800
    ):
        """
        Инициализация монитора расписания.
        
        Args:
            source_url: URL страницы с расписанием на Nextcloud
            download_url: URL для прямого скачивания PDF
            check_interval: Интервал проверки в секундах (по умолчанию 30 минут)
        """
        self.source_url = source_url
        self.download_url = download_url
        self.check_interval = check_interval
        self.last_hash: Optional[str] = None
        self.last_etag: Optional[str] = None
        self.last_modified: Optional[str] = None
    
    async def check_headers(self) -> tuple[bool, dict]:
        """
        Проверяет заголовки файла без скачивания (HEAD запрос).
        
        Returns:
            Кортеж (has_changes, headers):
            - has_changes: True если ETag или Last-Modified изменились
            - headers: Словарь с заголовками
        """
        async with httpx.AsyncClient(follow_redirects=True, timeout=30.0) as client:
            try:
                response = await client.head(self.download_url)
                response.raise_for_status()
                
                headers = {
                    'etag': response.headers.get('ETag'),
                    'last_modified': response.headers.get('Last-Modified'),
                    'content_length': response.headers.get('Content-Length'),
                }
                
                # Проверяем изменения по ETag
                if headers['etag'] and self.last_etag:
                    if headers['etag'] != self.last_etag:
                        logger.info(f"ETag changed: {self.last_etag} -> {headers['etag']}")
                        return True, headers
                
                # Проверяем изменения по Last-Modified
                if headers['last_modified'] and self.last_modified:
                    if headers['last_modified'] != self.last_modified:
                        logger.info(f"Last-Modified changed: {self.last_modified} -> {headers['last_modified']}")
                        return True, headers
                
                return False, headers
                
            except Exception as e:
                logger.warning(f"HEAD request failed, will download full file: {e}")
                return True, {}  # При ошибке скачиваем полный файл
    
    async def download_pdf(self) -> bytes:
        """
        Скачивает PDF файл с Nextcloud.
        
        Returns:
            Содержимое PDF файла в байтах
            
        Raises:
            httpx.HTTPStatusError: При ошибке HTTP запроса
            httpx.RequestError: При ошибке соединения
        """
        async with httpx.AsyncClient(follow_redirects=True, timeout=60.0) as client:
            logger.info(f"Downloading PDF from {self.download_url}")
            response = await client.get(self.download_url)
            response.raise_for_status()
            
            # Сохраняем заголовки для следующей проверки
            self.last_etag = response.headers.get('ETag')
            self.last_modified = response.headers.get('Last-Modified')
            
            content = response.content
            logger.info(f"PDF downloaded successfully, size: {len(content)} bytes")
            
            if self.last_etag:
                logger.debug(f"ETag: {self.last_etag}")
            if self.last_modified:
                logger.debug(f"Last-Modified: {self.last_modified}")
            
            return content
    
    def calculate_hash(self, content: bytes) -> str:
        """
        Вычисляет SHA256 хеш содержимого.
        
        Args:
            content: Содержимое файла в байтах
            
        Returns:
            SHA256 хеш в виде hex-строки
        """
        hash_value = hashlib.sha256(content).hexdigest()
        logger.debug(f"Calculated hash: {hash_value[:16]}...")
        return hash_value

    async def check_for_updates(self) -> tuple[bool, Optional[bytes]]:
        """
        Проверяет наличие обновлений расписания.
        
        Сначала проверяет заголовки (HEAD запрос), если изменились -
        скачивает PDF и проверяет хеш.
        
        Returns:
            Кортеж (has_update, pdf_content):
            - has_update: True если расписание изменилось
            - pdf_content: Содержимое PDF если есть обновление, иначе None
            
        Raises:
            httpx.HTTPStatusError: При ошибке HTTP запроса
            httpx.RequestError: При ошибке соединения
        """
        try:
            # Сначала проверяем заголовки (быстрая проверка)
            headers_changed, headers = await self.check_headers()
            
            # Если заголовки не изменились и у нас есть хеш - нет обновлений
            if not headers_changed and self.last_hash is not None:
                logger.debug("No changes detected via headers")
                return False, None
            
            # Скачиваем PDF для проверки хеша
            pdf_content = await self.download_pdf()
            current_hash = self.calculate_hash(pdf_content)
            
            if self.last_hash is None:
                # Первый запуск - сохраняем хеш, но не считаем обновлением
                logger.info("First run, storing initial hash")
                self.last_hash = current_hash
                return False, None
            
            if current_hash != self.last_hash:
                logger.info(f"Schedule updated! Old hash: {self.last_hash[:16]}..., New hash: {current_hash[:16]}...")
                self.last_hash = current_hash
                return True, pdf_content
            
            logger.debug("No changes detected in schedule content")
            return False, None
            
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error while checking for updates: {e.response.status_code}")
            raise
        except httpx.RequestError as e:
            logger.error(f"Request error while checking for updates: {e}")
            raise
    
    def set_last_hash(self, hash_value: Optional[str]) -> None:
        """
        Устанавливает последний известный хеш расписания.
        
        Используется для восстановления состояния из базы данных.
        
        Args:
            hash_value: Хеш расписания или None
        """
        self.last_hash = hash_value
        if hash_value:
            logger.info(f"Last hash restored: {hash_value[:16]}...")
        else:
            logger.info("No previous hash found")
