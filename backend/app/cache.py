"""Cache management for session and response caching.

Uses an async-safe in-memory store with TTL support so that the rest of the
application API stays unchanged after removing external cache dependencies.
"""
import asyncio
import logging
import time
from typing import Optional, Any, Dict, Tuple

logger = logging.getLogger(__name__)


class CacheManager:
    """Lightweight async-safe in-memory cache manager"""

    def __init__(self):
        self._store: Dict[str, Tuple[Any, Optional[float]]] = {}
        self._lock = asyncio.Lock()

    def _get_entry(self, key: str) -> Optional[Any]:
        """Return the stored value if present and not expired."""
        entry = self._store.get(key)
        if entry is None:
            return None

        value, expire_at = entry
        if expire_at is not None and expire_at <= time.time():
            self._store.pop(key, None)
            return None
        return value

    def _expiry_timestamp(self, ttl_seconds: int) -> Optional[float]:
        return time.time() + ttl_seconds if ttl_seconds > 0 else None

    async def set(self, key: str, value: Any, expire: int = 3600) -> bool:
        """Set a value in cache with an optional TTL."""
        async with self._lock:
            self._store[key] = (value, self._expiry_timestamp(expire))
        return True

    async def get(self, key: str) -> Optional[Any]:
        """Get a value from cache if it has not expired."""
        async with self._lock:
            return self._get_entry(key)

    async def delete(self, key: str) -> bool:
        """Delete a key from cache."""
        async with self._lock:
            return self._store.pop(key, None) is not None

    async def exists(self, key: str) -> bool:
        """Check if a key exists and has not expired."""
        return await self.get(key) is not None

    async def set_user_session(self, user_id: str, session_data: Dict[str, Any], expire: int = 86400) -> bool:
        key = f"user_session:{user_id}"
        return await self.set(key, session_data, expire)

    async def get_user_session(self, user_id: str) -> Optional[Dict[str, Any]]:
        key = f"user_session:{user_id}"
        stored = await self.get(key)
        return stored if isinstance(stored, dict) else None

    async def delete_user_session(self, user_id: str) -> bool:
        key = f"user_session:{user_id}"
        return await self.delete(key)

    async def set_conversation_context(self, conversation_id: str, context: Dict[str, Any], expire: int = 7200) -> bool:
        key = f"conversation_context:{conversation_id}"
        return await self.set(key, context, expire)

    async def get_conversation_context(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        key = f"conversation_context:{conversation_id}"
        stored = await self.get(key)
        return stored if isinstance(stored, dict) else None

    async def set_agent_response_cache(self, cache_key: str, response: Any, expire: int = 1800) -> bool:
        key = f"agent_response:{cache_key}"
        return await self.set(key, response, expire)

    async def get_agent_response_cache(self, cache_key: str) -> Optional[Any]:
        key = f"agent_response:{cache_key}"
        return await self.get(key)

    async def increment_rate_limit(self, user_id: str, window: int = 3600) -> int:
        """Increment rate limit counter for a user within the given window."""
        key = f"rate_limit:{user_id}"
        async with self._lock:
            current_value = self._get_entry(key)
            current_count = 0
            if current_value is not None:
                try:
                    current_count = int(current_value)
                except (TypeError, ValueError):
                    current_count = 0

            new_count = current_count + 1
            self._store[key] = (new_count, self._expiry_timestamp(window))
            return new_count

    async def get_rate_limit(self, user_id: str) -> int:
        key = f"rate_limit:{user_id}"
        value = await self.get(key)
        if value is None:
            return 0
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    async def health_check(self) -> bool:
        """In-memory cache is always considered healthy."""
        return True


# Global cache manager instance
cache_manager = CacheManager()