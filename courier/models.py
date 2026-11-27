"""
models.py
=========
Plain data containers used across the Mini-Courier Planner.

Keeping the data design in one file makes Phase 1 (Courier Problem Design)
easy to explain during the viva: every algorithm downstream receives these
same objects and nothing else.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Dict, List, Tuple


# --------------------------------------------------------------------------
# PARCEL
# --------------------------------------------------------------------------
@dataclass
class Parcel:
    """A single parcel waiting to be loaded on the courier's trip.

    Attributes
    ----------
    id          : unique parcel code shown to the user ("P007")
    weight      : physical weight in kg (fractional, used by knapsack)
    value       : delivery revenue / importance in rupees (knapsack profit)
    deadline    : promised delivery deadline in hours from trip start
                  (smaller number = more urgent -> sorting key)
    priority    : 1..5 business priority score set by the customer tier
                  (5 = premium, 1 = standard)
    destination : node id of the delivery point in the city graph
    """

    id: str
    weight: float
    value: int
    deadline: float
    priority: int
    destination: str

    # --- convenience fields used by the sorting phase ---------------------
    @property
    def urgency_score(self) -> float:
        """Single number that merges priority and deadline.

        We deliberately do NOT use this inside the main sort so that the
        comparison function stays explainable (deadline asc, priority desc).
        It exists only for reporting / tie-breaking evidence.
        """
        return round(self.priority * 10 - self.deadline, 2)

    def to_dict(self) -> Dict:
        return asdict(self)


# --------------------------------------------------------------------------
# DELIVERY POINT / GRAPH
# --------------------------------------------------------------------------
@dataclass
class DeliveryPoint:
    """A node of the city graph (depot + customer locations)."""

    id: str
    name: str
    x: float
    y: float
    is_depot: bool = False

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class Graph:
    """Weighted, undirected adjacency-list graph.

    adj[u] = {v: weight, ...}
    Weights are travel time in minutes (integers), which keeps Dijkstra
    and the TSP heuristic cheap to compute and easy to print.
    """

    points: Dict[str, DeliveryPoint] = field(default_factory=dict)
    adj: Dict[str, Dict[str, int]] = field(default_factory=dict)

    # -- construction -----------------------------------------------------
    def add_point(self, point: DeliveryPoint) -> None:
        self.points[point.id] = point
        self.adj.setdefault(point.id, {})

    def add_edge(self, u: str, v: str, w: int) -> None:
        self.adj[u][v] = w
        self.adj[v][u] = w  # undirected road network

    # -- queries ----------------------------------------------------------
    def nodes(self) -> List[str]:
        return list(self.points.keys())

    def weight(self, u: str, v: str) -> int:
        return self.adj[u][v]

    def edge_count(self) -> int:
        return sum(len(nbrs) for nbrs in self.adj.values()) // 2

    def neighbours(self, u: str) -> Dict[str, int]:
        return self.adj[u]


# --------------------------------------------------------------------------
# TRIP / RESULT CONTAINERS
# --------------------------------------------------------------------------
@dataclass
class PackingResult:
    """Output of the 0/1 knapsack DP for one delivery trip."""

    chosen: List[Parcel]
    total_value: int
    total_weight: float
    capacity: float

    def summary(self) -> str:
        ids = ", ".join(p.id for p in self.chosen) or "(none)"
        return (
            f"Loaded {len(self.chosen)} parcels [{ids}] | "
            f"value=Rs.{self.total_value} | "
            f"weight={self.total_weight:.1f}/{self.capacity:.1f} kg"
        )


@dataclass
class RouteResult:
    """Final delivery route produced by the planner."""

    order: List[str]                  # node ids, depot first and last
    total_length: int                 # total travel minutes
    legs: List[Tuple[str, str, int]]  # (from, to, minutes)

    @property
    def stops(self) -> int:
        return max(0, len(self.order) - 2)
