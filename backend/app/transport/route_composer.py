"""Compose multi-modal route options using ORS directions and GTFS data."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from app.transport.geocode import GeocodeResult
from app.transport.gtfs_loader import GTFSRepository, TransitCandidate
from app.transport.ors import ORSClient, RouteLeg
from app.transport.scorer import RouteScorer


@dataclass
class RouteLegPayload:
    mode: str
    distance_m: float
    duration_s: float
    geometry: List[Tuple[float, float]]
    extra: Dict[str, object] = field(default_factory=dict)


@dataclass
class RouteCandidatePayload:
    id: str
    modes: List[str]
    legs: List[RouteLegPayload]
    eta_minutes: float
    cost_inr: float
    transfers: int
    score: float
    explanation: str


class RouteComposer:
    """Combine ORS directions and GTFS results into ranked candidate routes."""

    def __init__(
        self,
        ors_client: ORSClient,
        gtfs_repository: GTFSRepository,
        scorer: RouteScorer,
        default_fare_inr: float = 30.0,
    ) -> None:
        self.ors_client = ors_client
        self.gtfs_repository = gtfs_repository
        self.scorer = scorer
        self.default_fare_inr = default_fare_inr

    async def _simple_profile_route(
        self, profile: str, origin: Tuple[float, float], destination: Tuple[float, float],
        label: str,
    ) -> RouteCandidatePayload:
        leg = await self.ors_client.route(profile, origin, destination)
        eta_minutes = leg.duration_s / 60.0
        cost = 0.0 if profile != "driving-car" else 80.0  # naive heuristic
        score = self.scorer.score(total_minutes=eta_minutes, cost_inr=cost, transfers=0)
        explanation = f"Direct {label} route"
        return RouteCandidatePayload(
            id=f"{label.lower()}-direct",
            modes=[label.lower()],
            legs=[self._map_leg(profile, leg)],
            eta_minutes=eta_minutes,
            cost_inr=cost,
            transfers=0,
            score=score,
            explanation=explanation,
        )

    def _map_leg(self, profile: str, leg: RouteLeg) -> RouteLegPayload:
        mode_map = {
            "foot-walking": "walk",
            "driving-car": "car",
            "cycling-regular": "bike",
        }
        return RouteLegPayload(
            mode=mode_map.get(profile, profile),
            distance_m=leg.distance_m,
            duration_s=leg.duration_s,
            geometry=leg.geometry.coordinates,
            extra={"profile": profile},
        )

    async def _transit_route(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        depart_at: dt.datetime,
    ) -> Optional[RouteCandidatePayload]:
        if not self.gtfs_repository.available:
            return None

        origin_stops = self.gtfs_repository.nearest_stops(origin[0], origin[1], limit=3)
        destination_stops = self.gtfs_repository.nearest_stops(destination[0], destination[1], limit=3)
        if not origin_stops or not destination_stops:
            return None

        service_ids = self.gtfs_repository._service_ids_for_date(depart_at.date())
        depart_seconds = depart_at.hour * 3600 + depart_at.minute * 60 + depart_at.second
        best_candidate: Optional[RouteCandidatePayload] = None

        for origin_stop in origin_stops:
            for destination_stop in destination_stops:
                if origin_stop.stop_id == destination_stop.stop_id:
                    continue
                trips = self.gtfs_repository.upcoming_trips(
                    origin_stop.stop_id,
                    destination_stop.stop_id,
                    depart_seconds,
                    service_ids,
                    limit=1,
                )
                if not trips:
                    continue
                candidate = trips[0]
                route = await self._build_transit_payload(origin, destination, candidate)
                if route and (best_candidate is None or route.score > best_candidate.score):
                    best_candidate = route
        return best_candidate

    async def _build_transit_payload(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        candidate: TransitCandidate,
    ) -> Optional[RouteCandidatePayload]:
        walk_to_stop = await self.ors_client.route(
            "foot-walking", origin, (candidate.origin_stop.lat, candidate.origin_stop.lon)
        )
        walk_from_stop = await self.ors_client.route(
            "foot-walking", (candidate.destination_stop.lat, candidate.destination_stop.lon), destination
        )

        walk_to_stop_seconds = walk_to_stop.duration_s
        wait_seconds = max(0.0, 300.0 - walk_to_stop_seconds)  # assume ~5 minutes buffer if we arrive earlier

        total_duration = walk_to_stop_seconds + wait_seconds + candidate.in_vehicle_seconds + walk_from_stop.duration_s
        eta_minutes = total_duration / 60.0
        transfers = 0
        cost = self.default_fare_inr
        score = self.scorer.score(total_minutes=eta_minutes, cost_inr=cost, transfers=transfers)
        explanation = "Combined walking + transit option"

        legs = [
            self._map_leg("foot-walking", walk_to_stop),
            RouteLegPayload(
                mode="transit",
                distance_m=0.0,
                duration_s=candidate.in_vehicle_seconds,
                geometry=[
                    (candidate.origin_stop.lat, candidate.origin_stop.lon),
                    (candidate.destination_stop.lat, candidate.destination_stop.lon),
                ],
                extra={
                    "route_id": candidate.route_id,
                    "trip_id": candidate.trip_id,
                    "from_stop": candidate.origin_stop.name,
                    "to_stop": candidate.destination_stop.name,
                    "departure_time": candidate.departure_time,
                    "arrival_time": candidate.arrival_time,
                    "in_vehicle_s": candidate.in_vehicle_seconds,
                },
            ),
            self._map_leg("foot-walking", walk_from_stop),
        ]
        return RouteCandidatePayload(
            id=f"transit-{candidate.trip_id}",
            modes=["walk", "transit", "walk"],
            legs=legs,
            eta_minutes=eta_minutes,
            cost_inr=cost,
            transfers=transfers,
            score=score,
            explanation=explanation,
        )

    async def compose_routes(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        depart_at: dt.datetime,
        preference: str = "balanced",
    ) -> List[RouteCandidatePayload]:
        candidates: List[RouteCandidatePayload] = []

        if preference in {"balanced", "fastest"}:
            candidates.append(
                await self._simple_profile_route("driving-car", origin, destination, label="Car")
            )
        candidates.append(
            await self._simple_profile_route("foot-walking", origin, destination, label="Walk")
        )

        transit_candidate = await self._transit_route(origin, destination, depart_at)
        if transit_candidate:
            candidates.append(transit_candidate)

        # Score adjustment per preference
        ranked = sorted(candidates, key=lambda c: c.score, reverse=True)
        for idx, candidate in enumerate(ranked):
            candidate.id = f"route-{idx + 1}"
        return ranked
