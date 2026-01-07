"""Weighted scoring for transport routes."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ScoringWeights:
    time: float
    cost: float
    comfort: float


class RouteScorer:
    """Compute normalized scores using configurable weights."""

    def __init__(self, weights: ScoringWeights) -> None:
        self.weights = weights

    def score(self, *, total_minutes: float, cost_inr: float, transfers: int) -> float:
        # Normalize metrics to reasonable scales
        time_component = max(0.0, 1.0 - (total_minutes / 90.0))  # assume 90 min worst-case baseline
        cost_component = max(0.0, 1.0 - (cost_inr / 200.0))      # assume 200 INR baseline
        comfort_component = max(0.0, 1.0 - (transfers / 3.0))    # assume 3 transfers worst-case

        weighted = (
            self.weights.time * time_component
            + self.weights.cost * cost_component
            + self.weights.comfort * comfort_component
        )
        total_weight = self.weights.time + self.weights.cost + self.weights.comfort
        if total_weight == 0:
            return 0.0
        return round(weighted / total_weight, 4)
