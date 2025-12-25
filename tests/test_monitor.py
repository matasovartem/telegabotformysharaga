"""
Property-based тесты для модуля мониторинга расписания.

**Feature: telegram-schedule-bot, Property 2: Корректность обнаружения изменений через хеширование**
**Validates: Requirements 4.1, 4.2, 4.3**
"""
import pytest
from hypothesis import given, strategies as st, settings

from bot.monitor import ScheduleMonitor


class TestScheduleMonitorHashing:
    """Property-based тесты для хеширования и обнаружения изменений."""

    @given(content=st.binary(min_size=1, max_size=10000))
    @settings(max_examples=100)
    def test_identical_content_produces_identical_hash(self, content: bytes):
        """
        Property 2.1: Если файлы идентичны (побайтово), их хеши должны совпадать.
        
        **Feature: telegram-schedule-bot, Property 2: Корректность обнаружения изменений**
        **Validates: Requirements 4.1**
        """
        monitor = ScheduleMonitor(
            source_url="https://example.com",
            download_url="https://example.com/download"
        )
        
        hash1 = monitor.calculate_hash(content)
        hash2 = monitor.calculate_hash(content)
        
        assert hash1 == hash2, "Identical content must produce identical hashes"

    @given(
        content1=st.binary(min_size=1, max_size=10000),
        content2=st.binary(min_size=1, max_size=10000)
    )
    @settings(max_examples=100)
    def test_different_content_produces_different_hash(self, content1: bytes, content2: bytes):
        """
        Property 2.2: Если файлы различаются, их хеши должны отличаться.
        
        **Feature: telegram-schedule-bot, Property 2: Корректность обнаружения изменений**
        **Validates: Requirements 4.2**
        """
        # Skip if contents happen to be identical
        if content1 == content2:
            return
        
        monitor = ScheduleMonitor(
            source_url="https://example.com",
            download_url="https://example.com/download"
        )
        
        hash1 = monitor.calculate_hash(content1)
        hash2 = monitor.calculate_hash(content2)
        
        assert hash1 != hash2, "Different content must produce different hashes"

    @given(content=st.binary(min_size=1, max_size=10000))
    @settings(max_examples=100)
    def test_hash_is_deterministic(self, content: bytes):
        """
        Property 2.3: Хеш должен быть детерминированным - 
        повторное вычисление для того же содержимого даёт тот же результат.
        
        **Feature: telegram-schedule-bot, Property 2: Корректность обнаружения изменений**
        **Validates: Requirements 4.3**
        """
        monitor = ScheduleMonitor(
            source_url="https://example.com",
            download_url="https://example.com/download"
        )
        
        # Calculate hash multiple times
        hashes = [monitor.calculate_hash(content) for _ in range(5)]
        
        # All hashes must be identical
        assert all(h == hashes[0] for h in hashes), "Hash must be deterministic"

    @given(content=st.binary(min_size=1, max_size=10000))
    @settings(max_examples=100)
    def test_same_content_not_detected_as_update(self, content: bytes):
        """
        Property 2.4: Повторная проверка того же файла не должна определяться как изменение.
        
        **Feature: telegram-schedule-bot, Property 2: Корректность обнаружения изменений**
        **Validates: Requirements 4.3**
        """
        monitor = ScheduleMonitor(
            source_url="https://example.com",
            download_url="https://example.com/download"
        )
        
        # Set initial hash
        initial_hash = monitor.calculate_hash(content)
        monitor.set_last_hash(initial_hash)
        
        # Calculate hash again for same content
        current_hash = monitor.calculate_hash(content)
        
        # Should not be detected as update
        is_update = current_hash != monitor.last_hash
        assert not is_update, "Same content should not be detected as update"

    @given(
        content1=st.binary(min_size=1, max_size=10000),
        content2=st.binary(min_size=1, max_size=10000)
    )
    @settings(max_examples=100)
    def test_different_content_detected_as_update(self, content1: bytes, content2: bytes):
        """
        Property 2.5: Разное содержимое должно определяться как изменение.
        
        **Feature: telegram-schedule-bot, Property 2: Корректность обнаружения изменений**
        **Validates: Requirements 4.1, 4.2**
        """
        # Skip if contents happen to be identical
        if content1 == content2:
            return
        
        monitor = ScheduleMonitor(
            source_url="https://example.com",
            download_url="https://example.com/download"
        )
        
        # Set initial hash from first content
        initial_hash = monitor.calculate_hash(content1)
        monitor.set_last_hash(initial_hash)
        
        # Calculate hash for different content
        current_hash = monitor.calculate_hash(content2)
        
        # Should be detected as update
        is_update = current_hash != monitor.last_hash
        assert is_update, "Different content should be detected as update"

    def test_hash_format_is_valid_sha256(self):
        """
        Unit test: Хеш должен быть валидной SHA256 hex-строкой (64 символа).
        """
        monitor = ScheduleMonitor(
            source_url="https://example.com",
            download_url="https://example.com/download"
        )
        
        content = b"test content"
        hash_value = monitor.calculate_hash(content)
        
        # SHA256 produces 64 hex characters
        assert len(hash_value) == 64, "SHA256 hash must be 64 characters"
        assert all(c in '0123456789abcdef' for c in hash_value), "Hash must be valid hex"
