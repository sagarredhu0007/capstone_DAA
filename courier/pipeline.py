"""
pipeline.py
===========
The glue: one function that runs the whole Mini-Courier Planner, and a
pluggable timing layer so Phase 4 can measure each stage.

    parcels + graph
          |
          v
    [1] SORT          merge sort by (deadline asc, priority desc)
          |
          v
    [2] KNAPACK      0/1 knapsack DP -> parcels for this trip
          |
          v
    [3] ROUTE         Dijkstra matrix -> nearest neighbour -> 2-opt
          |
          v
    [4] REPORT        route, ETA vs deadline, packing, timings

The timing layer is a plain dict of stage -> seconds. `performance.py`
imports `run_pipeline` and reads those numbers, so the benchmark harness
never has to duplicate any algorithm logic.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .graph_algo import build_route, expand_legs_to_roads
from .knapsack import greedy_by_density, knapsack_01
from .models import Graph, PackingResult, Parcel, RouteResult
from .sorting import (
    by_value_density,
    insertion_sort,
    merge_sort,
    prioritise_parcels,
    verify_sorted,
)


@dataclass
class PlanResult:
    """Everything a demonstration needs, in one object."""

    sorted_parcels: List[Parcel]
    packing: PackingResult
    greedy_packing: PackingResult
    route: RouteResult
    road_detail: List[Tuple[str, str, int, List[str]]]
    eta_check: List[Dict] = field(default_factory=list)
    timings: Dict[str, float] = field(default_factory=dict)
    capacity_kg: float = 0.0
    seed: int = 0
    city_points: int = 0
    edge_count: int = 0
    total_parcels: int = 0

    # -- convenience ------------------------------------------------------
    @property
    def delivered_points(self) -> List[str]:
        return self.route.order[1:-1]

    @property
    def on_time(self) -> int:
        return sum(1 for row in self.eta_check if row["on_time"])

    @property
    def late(self) -> int:
        return len(self.eta_check) - self.on_time

    def dp_gain_over_greedy(self) -> int:
        return self.packing.total_value - self.greedy_packing.total_value


# --------------------------------------------------------------------------
# ETA feasibility check
# --------------------------------------------------------------------------
def check_deadlines(
    packing: PackingResult, route: RouteResult, start_hour: float = 9.0
) -> List[Dict]:
    """Walk the route and compare running travel time to parcel deadlines.

    Travel minutes are converted to hours so they can be compared with the
    `deadline` field (hours from trip start). One row per delivered parcel.
    """
    rows: List[Dict] = []
    running_minutes = 0
    parcels_at: Dict[str, List[Parcel]] = {}
    for p in packing.chosen:
        parcels_at.setdefault(p.destination, []).append(p)

    for a, b, minutes in route.legs:
        running_minutes += minutes
        for p in parcels_at.get(b, []):
            eta_hours = running_minutes / 60.0
            rows.append(
                {
                    "parcel": p.id,
                    "stop": b,
                    "priority": p.priority,
                    "deadline_h": p.deadline,
                    "eta_h": round(eta_hours, 2),
                    "clock": _clock(start_hour + eta_hours),
                    "on_time": eta_hours <= p.deadline + 1e-9,
                }
            )
    return rows


def _clock(hours: float) -> str:
    h = int(hours) % 24
    m = int(round((hours - int(hours)) * 60))
    if m == 60:
        h, m = (h + 1) % 24, 0
    return f"{h:02d}:{m:02d}"


# --------------------------------------------------------------------------
# Main pipeline
# --------------------------------------------------------------------------
def run_pipeline(
    graph: Graph,
    parcels: List[Parcel],
    capacity_kg: float = 40.0,
    depot: str = "D0",
    use_two_opt: bool = True,
    measure_sort_baseline: bool = False,
) -> PlanResult:
    """Run sort -> pack -> route and return every intermediate artefact."""
    timings: Dict[str, float] = {}

    # ---- Phase 2a: sorting ---------------------------------------------
    t0 = time.perf_counter()
    ordered = prioritise_parcels(parcels)
    timings["sort"] = time.perf_counter() - t0

    if measure_sort_baseline:
        t0 = time.perf_counter()
        insertion_sort(parcels)
        timings["sort_baseline"] = time.perf_counter() - t0

    assert verify_sorted(ordered), "merge sort produced an unsorted list!"

    # ---- Phase 2b: knapsack DP -----------------------------------------
    t0 = time.perf_counter()
    packing, _ = knapsack_01(ordered, capacity_kg)
    timings["knapsack"] = time.perf_counter() - t0

    t0 = time.perf_counter()
    greedy = greedy_by_density(ordered, capacity_kg)
    timings["knapsack_greedy"] = time.perf_counter() - t0

    # ---- Phase 3: routing ----------------------------------------------
    stops = sorted({p.destination for p in packing.chosen})
    t0 = time.perf_counter()
    route, _matrix = build_route(graph, depot, stops, use_two_opt=use_two_opt)
    timings["route"] = time.perf_counter() - t0

    t0 = time.perf_counter()
    details = expand_legs_to_roads(graph, route)
    timings["road_expansion"] = time.perf_counter() - t0

    # ---- ETA feasibility -----------------------------------------------
    eta = check_deadlines(packing, route)

    return PlanResult(
        sorted_parcels=ordered,
        packing=packing,
        greedy_packing=greedy,
        route=route,
        road_detail=details,
        eta_check=eta,
        timings=timings,
        capacity_kg=capacity_kg,
        city_points=len(graph.points),
        edge_count=graph.edge_count(),
        total_parcels=len(parcels),
    )


# --------------------------------------------------------------------------
# Stop-level distances for the "shortest path evidence" table
# --------------------------------------------------------------------------
def stop_distance_table(
    graph: Graph, depot: str, stops: List[str]
) -> List[Tuple[str, str, Optional[List[str]], float]]:
    """For each stop: the fastest road from the depot, per Dijkstra."""
    from .graph_algo import shortest_path

    rows = []
    for s in stops:
        path, d = shortest_path(graph, depot, s)
        rows.append((depot, s, path, d))
    return rows
