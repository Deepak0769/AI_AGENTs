"""Geocoding utilities backed by Nominatim with simple in-memory caching."""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Dict, Optional

import httpx

from app.config import settings

_USER_AGENT = "TransportRecommender/1.0 (+https://example.local)"


@dataclass
class GeocodeResult:
    """Normalized geocode payload."""
    lat: float
    lng: float
    display_name: str


class _TTLCache:
    """Tiny async-safe TTL cache for geocoding results."""

    def __init__(self, maxsize: int = 256, ttl_seconds: int = 3600) -> None:
        self.maxsize = maxsize
        self.ttl = ttl_seconds
        self._values: Dict[str, GeocodeResult] = {}
        self._timestamps: Dict[str, float] = {}
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Optional[GeocodeResult]:
        async with self._lock:
            ts = self._timestamps.get(key)
            if ts is None:
                return None
            if time.time() - ts > self.ttl:
                # Expired entry
                self._timestamps.pop(key, None)
                self._values.pop(key, None)
                return None
            return self._values.get(key)

    async def set(self, key: str, value: GeocodeResult) -> None:
        async with self._lock:
            if len(self._values) >= self.maxsize:
                # Drop the oldest entry
                oldest_key = min(self._timestamps, key=lambda k: self._timestamps[k])
                self._timestamps.pop(oldest_key, None)
                self._values.pop(oldest_key, None)
            self._values[key] = value
            self._timestamps[key] = time.time()


class GeocodeService:
    """Resolve free-form text queries into coordinates via Nominatim."""

    def __init__(self, base_url: Optional[str] = None, ttl_seconds: int = 3600) -> None:
        self.base_url = (base_url or "https://nominatim.openstreetmap.org").rstrip("/")
        self._cache = _TTLCache(ttl_seconds=ttl_seconds)

    @staticmethod
    def _cache_key(query: str) -> str:
        return query.strip().lower()

    async def geocode(self, query: str) -> GeocodeResult:
        if not query or not query.strip():
            raise ValueError("Query must be a non-empty string")

        cache_key = self._cache_key(query)
        cached = await self._cache.get(cache_key)
        if cached:
            return cached

        params = {
            "q": query,
            "format": "json",
            "limit": 1,
            "addressdetails": 0,
        }
        headers = {"User-Agent": _USER_AGENT}

        async with httpx.AsyncClient(timeout=10.0, headers=headers) as client:
            response = await client.get(f"{self.base_url}/search", params=params)
            response.raise_for_status()
            payload = response.json()

        if not payload:
            raise LookupError(f"No geocode results for query '{query}'")

        top = payload[0]
        result = GeocodeResult(
            lat=float(top["lat"]),
            lng=float(top["lon"]),
            display_name=top.get("display_name", query),
        )
        await self._cache.set(cache_key, result)
        return result


def get_geocode_service() -> GeocodeService:
    """Return a module-level singleton geocoder."""
    global _GEOCODER  # type: ignore[name-defined]
    try:
        return _GEOCODER  # type: ignore[name-defined]
    except NameError:
        _GEOCODER = GeocodeService(settings.NOMINATIM_URL, ttl_seconds=settings.TRANSPORT_GEOCODE_TTL)  # type: ignore
        return _GEOCODER
