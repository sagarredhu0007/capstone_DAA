"""Mini-Courier Planner -- Design & Analysis of Algorithms capstone package."""

from .models import DeliveryPoint, Graph, PackingResult, Parcel, RouteResult
from .sorting import insertion_sort, merge_sort, prioritise_parcels, verify_sorted
from .knapsack import greedy_by_density, knapsack_01
from .graph_algo import (
    all_pairs_matrix,
    build_route,
    dijkstra,
    nearest_neighbour_tour,
    shortest_path,
    two_opt,
)
from .pipeline import PlanResult, run_pipeline

__all__ = [
    "Parcel",
    "DeliveryPoint",
    "Graph",
    "PackingResult",
    "RouteResult",
    "merge_sort",
    "insertion_sort",
    "prioritise_parcels",
    "verify_sorted",
    "knapsack_01",
    "greedy_by_density",
    "dijkstra",
    "shortest_path",
    "all_pairs_matrix",
    "nearest_neighbour_tour",
    "two_opt",
    "build_route",
    "run_pipeline",
    "PlanResult",
]

__version__ = "1.0.0"
