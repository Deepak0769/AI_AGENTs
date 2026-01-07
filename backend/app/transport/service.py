"""High-level service orchestrating geocoding, routing and feedback."""
from __future__ import annotations

import datetime as dt
from typing import Dict, List, Optional, Tuple

from app.config import settings
from app.transport.geocode import GeocodeResult, GeocodeService, get_geocode_service
from app.transport.gtfs_loader import GTFSRepository, get_gtfs_repository
from app.transport.ors import ORSClient, get_ors_client
from app.transport.route_composer import RouteCandidatePayload, RouteComposer
from app.transport.scorer import RouteScorer, ScoringWeights


class TransportService:
    def __init__(
        self,
        geocoder: Optional[GeocodeService] = None,
        ors_client: Optional[ORSClient] = None,
        gtfs_repository: Optional[GTFSRepository] = None,
        scorer: Optional[RouteScorer] = None,
    ) -> None:
        self.geocoder = geocoder or get_geocode_service()
        self.ors_client = ors_client or get_ors_client()
        self.gtfs_repository = gtfs_repository or get_gtfs_repository()
        weights = ScoringWeights(
            time=settings.TRANSPORT_SCORE_WEIGHT_TIME,
            cost=settings.TRANSPORT_SCORE_WEIGHT_COST,
            comfort=settings.TRANSPORT_SCORE_WEIGHT_COMFORT,
        )
        self.scorer = scorer or RouteScorer(weights)
        self.composer = RouteComposer(
            self.ors_client,
            self.gtfs_repository,
            self.scorer,
            default_fare_inr=settings.TRANSPORT_DEFAULT_FARE_INR,
        )
        self._feedback: List[Dict[str, object]] = []

    async def geocode(self, query: str) -> GeocodeResult:
        return await self.geocoder.geocode(query)

    async def routes(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        depart_at: Optional[str],
        preference: str,
    ) -> List[RouteCandidatePayload]:
        dt_obj = self._parse_departure(depart_at)
        return await self.composer.compose_routes(origin, destination, dt_obj, preference=preference)

    def record_feedback(self, payload: Dict[str, object]) -> None:
        payload = dict(payload)
        payload.setdefault("timestamp", dt.datetime.utcnow().isoformat())
        self._feedback.append(payload)
        # Keep only recent entries to avoid unbounded growth
        if len(self._feedback) > settings.TRANSPORT_FEEDBACK_BUFFER:
            self._feedback = self._feedback[-settings.TRANSPORT_FEEDBACK_BUFFER :]

    def _parse_departure(self, depart_at: Optional[str]) -> dt.datetime:
        if not depart_at:
            return dt.datetime.utcnow()
        try:
            return dt.datetime.fromisoformat(depart_at)
        except ValueError:
            return dt.datetime.utcnow()


transport_service = TransportService()
