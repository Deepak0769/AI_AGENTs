"""Lightweight OpenRouteService client with caching and fallbacks."""
from __future__ import annotations

import asyncio
import math
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import httpx

from app.config import settings

_USER_AGENT = "TransportRecommender/1.0 (+https://example.local)"

_PROFILE_SPEED_KMH = {
    "foot-walking": 5.0,
    "cycling-regular": 15.0,
    "driving-car": 35.0,
}


@dataclass
class RouteGeometry:
    """Simple representation of a line geometry as coordinates."""
    coordinates: List[Tuple[float, float]]


@dataclass
class RouteLeg:
    distance_m: float
    duration_s: float
    geometry: RouteGeometry


class ORSClient:
    """Call OpenRouteService when available, otherwise compute heuristics."""

    def __init__(self, api_key: Optional[str], cache_ttl: int = 900) -> None:
        self.api_key = api_key.strip() if api_key else None
        self.cache_ttl = cache_ttl
        self._cache: Dict[str, Tuple[float, RouteLeg]] = {}
        self._lock = asyncio.Lock()

    @staticmethod
    def _cache_key(profile: str, origin: Tuple[float, float], destination: Tuple[float, float]) -> str:
        return f"{profile}:{origin[0]:.6f},{origin[1]:.6f}->{destination[0]:.6f},{destination[1]:.6f}"

    @staticmethod
    def _haversine_distance_m(origin: Tuple[float, float], destination: Tuple[float, float]) -> float:
        """Compute approximate distance in meters between two lat/lng pairs."""
        lat1, lon1 = origin
        lat2, lon2 = destination
        r = 6371000.0  # Earth radius meters
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlambda = math.radians(lon2 - lon1)
        a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return r * c

    def _fallback_leg(self, profile: str, origin: Tuple[float, float], destination: Tuple[float, float]) -> RouteLeg:
        distance = self._haversine_distance_m(origin, destination)
        speed_kmh = _PROFILE_SPEED_KMH.get(profile, 30.0)
        duration_hours = distance / 1000.0 / max(speed_kmh, 1e-3)
        duration_seconds = duration_hours * 3600.0
        geometry = RouteGeometry(coordinates=[origin, destination])
        return RouteLeg(distance_m=distance, duration_s=duration_seconds, geometry=geometry)

    async def route(self, profile: str, origin: Tuple[float, float], destination: Tuple[float, float]) -> RouteLeg:
        key = self._cache_key(profile, origin, destination)
        async with self._lock:
            cached = self._cache.get(key)
            if cached and time.time() - cached[0] < self.cache_ttl:
                return cached[1]

        if not self.api_key:
            leg = self._fallback_leg(profile, origin, destination)
            async with self._lock:
                self._cache[key] = (time.time(), leg)
            return leg

        url = f"https://api.openrouteservice.org/v2/directions/{profile}"
        payload = {
            "coordinates": [
                [origin[1], origin[0]],
                [destination[1], destination[0]],
            ]
        }
        headers = {
            "Authorization": self.api_key,
            "User-Agent": _USER_AGENT,
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=20.0, headers=headers) as client:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            # Rate limit or other ORS issues -> fallback
            leg = self._fallback_leg(profile, origin, destination)
            async with self._lock:
                self._cache[key] = (time.time(), leg)
            return leg
        except httpx.HTTPError:
            leg = self._fallback_leg(profile, origin, destination)
            async with self._lock:
                self._cache[key] = (time.time(), leg)
            return leg

        features = data.get("features") or []
        if not features:
            leg = self._fallback_leg(profile, origin, destination)
            async with self._lock:
                self._cache[key] = (time.time(), leg)
            return leg

        summary = features[0].get("properties", {}).get("summary") or {}
        geometry = features[0].get("geometry") or {}
        coords = geometry.get("coordinates") or []
        norm_coords = [(latlon[1], latlon[0]) for latlon in coords] if coords else [origin, destination]
        leg = RouteLeg(
            distance_m=float(summary.get("distance", 0.0)),
            duration_s=float(summary.get("duration", 0.0)),
            geometry=RouteGeometry(coordinates=norm_coords),
        )
        async with self._lock:
            self._cache[key] = (time.time(), leg)
        return leg


def get_ors_client() -> ORSClient:
    global _ORS_CLIENT  # type: ignore[name-defined]
    try:
        return _ORS_CLIENT  # type: ignore[name-defined]
    except NameError:
        _ORS_CLIENT = ORSClient(settings.ORS_API_KEY, cache_ttl=settings.TRANSPORT_ROUTE_CACHE_TTL)  # type: ignore
        return _ORS_CLIENT
