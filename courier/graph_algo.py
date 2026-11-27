"""
graph_algo.py
=============
Phase 3 (part A): Shortest paths + route construction.

Two different graph problems live here, and the report explains why both
are needed:

1. **Dijkstra -- single source shortest path.**
   Answers "what is the fastest road from A to B?" for one pair of nodes.
   Used to (a) show the courier the actual road between two consecutive
   stops, and (b) build the *delivery-time matrix* that the TSP heuristic
   needs. On a road network all weights are non-negative, so Dijkstra
   applies; Bellman-Ford would only be needed for negative edges, which
   cannot exist for travel times.

2. **Nearest-Neighbour + 2-opt -- Travelling Salesman approximation.**
   Exact TSP is O(n!) (Held-Karp DP gets it to O(n^2 2^n)) -- both explode
   for a real route with 20+ stops. Nearest neighbour gives a fast tour in
   O(n^2) (O(n^3) with the all-pairs matrix). The classic worst-case bound
   for metric instances is O(log n) times optimal; 2-opt then removes the
   obvious crossing edges and usually lands within a few percent of optimal.

Complexity
----------
Dijkstra (binary heap)   : O((V + E) log V)
Nearest neighbour tour   : O(n^2) given the matrix
2-opt improvement        : O(n^2) per pass, capped at `max_passes`
"""

from __future__ import annotations

import heapq
from typing import Dict, List, Optional, Tuple

from .models import Graph, RouteResult

INF = float("inf")


# --------------------------------------------------------------------------
# Dijkstra
# --------------------------------------------------------------------------
def dijkstra(
    graph: Graph, source: str
) -> Tuple[Dict[str, float], Dict[str, Optional[str]]]:
    """Return (dist, parent) maps for every node reachable from `source`."""
    dist: Dict[str, float] = {node: INF for node in graph.nodes()}
    parent: Dict[str, Optional[str]] = {node: None for node in graph.nodes()}
    if source not in dist:
        raise KeyError(f"unknown source node {source!r}")

    dist[source] = 0
    visited: set = set()
    # heap entries are (distance, node); stale entries are skipped lazily
    heap: List[Tuple[float, str]] = [(0, source)]

    while heap:
        d, u = heapq.heappop(heap)
        if u in visited:            # stale duplicate -> ignore
            continue
        visited.add(u)
        for v, w in graph.neighbours(u).items():
            nd = d + w
            if nd < dist[v]:        # relaxation step
                dist[v] = nd
                parent[v] = u
                heapq.heappush(heap, (nd, v))

    return dist, parent


def shortest_path(graph: Graph, source: str, target: str):
    """Return (path, total_minutes) for a single pair, or (None, inf)."""
    dist, parent = dijkstra(graph, source)
    if dist.get(target, INF) == INF:
        return None, INF

    path: List[str] = []
    cur: Optional[str] = target
    while cur is not None:
        path.append(cur)
        if cur == source:
            break
        cur = parent[cur]
    path.reverse()
    return path, dist[target]


def all_pairs_matrix(
    graph: Graph, nodes: List[str]
) -> Dict[str, Dict[str, float]]:
    """Delivery-time matrix between selected nodes.

    Runs Dijkstra once per node. For n nodes that is O(n (V+E) log V), which
    is far cheaper than Floyd-Warshall's O(V^3) once the city graph gets
    bigger than the stop list -- and it only computes rows we actually use.
    """
    matrix: Dict[str, Dict[str, float]] = {}
    for u in nodes:
        dist, _ = dijkstra(graph, u)
        matrix[u] = {v: dist.get(v, INF) for v in nodes}
    return matrix


# --------------------------------------------------------------------------
# Nearest Neighbour TSP
# --------------------------------------------------------------------------
def nearest_neighbour_tour(
    matrix: Dict[str, Dict[str, float]], start: str, stops: List[str]
) -> Tuple[List[str], int]:
    """Greedy TSP: always drive to the closest unvisited stop."""
    unvisited = set(stops)
    tour = [start]
    current = start
    total = 0

    while unvisited:
        nxt = min(unvisited, key=lambda v: (matrix[current][v], v))
        if matrix[current][nxt] == INF:     # disconnected -> give up cleanly
            break
        total += matrix[current][nxt]
        tour.append(nxt)
        unvisited.discard(nxt)
        current = nxt

    # close the tour by driving back to the depot
    if current != start and matrix[current][start] < INF:
        total += matrix[current][start]
        tour.append(start)

    if unvisited:
        # unreachable stops: report them instead of silently inventing a leg
        print(f"  ! warning: {len(unvisited)} stop(s) unreachable from {start}")

    return tour, int(total)


# --------------------------------------------------------------------------
# 2-opt local search
# --------------------------------------------------------------------------
def two_opt(
    tour: List[str],
    matrix: Dict[str, Dict[str, float]],
    max_passes: int = 30,
) -> Tuple[List[str], int]:
    """Improve a closed tour by reversing segments while it keeps shrinking.

    A tour is closed (first == last), so we only compare positions
    1..len-2. For every pair (i, j) we test whether swapping the two edges

        ... -> t[i-1] -> t[i] ... t[j] -> t[j+1] ...
    into
        ... -> t[i-1] -> t[j] ... t[i] -> t[j+1] ...

    shortens the tour. Reversal creates a valid tour for symmetric
    distances, so no feasibility repair is needed. Each accepted move can
    only decrease the length, hence termination is guaranteed.
    """
    if len(tour) <= 4:
        return list(tour), _tour_length(tour, matrix)

    best = list(tour)
    best_len = _tour_length(best, matrix)

    for _ in range(max_passes):
        improved = False
        n = len(best)
        for i in range(1, n - 2):
            for j in range(i + 1, n - 1):
                a, b = best[i - 1], best[i]
                c, d = best[j], best[j + 1]
                if INF in (matrix[a][c], matrix[b][d]):
                    continue
                before = matrix[a][b] + matrix[c][d]
                after = matrix[a][c] + matrix[b][d]
                if after + 1e-9 < before:
                    best[i : j + 1] = reversed(best[i : j + 1])
                    best_len += after - before
                    improved = True
        if not improved:
            break

    return best, int(round(best_len))


def _tour_length(tour: List[str], matrix: Dict[str, Dict[str, float]]) -> int:
    total = 0.0
    for a, b in zip(tour, tour[1:]):
        total += matrix[a][b]
    return int(round(total))


# --------------------------------------------------------------------------
# High level: build the delivery route
# --------------------------------------------------------------------------
def build_route(
    graph: Graph,
    depot: str,
    stops: List[str],
    use_two_opt: bool = True,
) -> Tuple[RouteResult, Dict[str, Dict[str, float]]]:
    """Full Phase-3 pipeline for a given set of delivery points.

    Returns the route plus the travel matrix so the caller can print
    shortest-path evidence without recomputing Dijkstra.
    """
    unique = sorted(set(stops))
    if not unique:
        return RouteResult([depot], 0, []), {}

    matrix = all_pairs_matrix(graph, [depot] + unique)

    nn_tour, nn_len = nearest_neighbour_tour(matrix, depot, unique)
    if use_two_opt:
        tour, length = two_opt(nn_tour, matrix)
    else:
        tour, length = nn_tour, nn_len

    legs: List[Tuple[str, str, int]] = []
    for a, b in zip(tour, tour[1:]):
        legs.append((a, b, int(matrix[a][b])))

    return RouteResult(tour, length, legs), matrix


def expand_legs_to_roads(
    graph: Graph, route: RouteResult
) -> List[Tuple[str, str, int, List[str]]]:
    """Replace each leg by the actual road path Dijkstra found.

    This is the "shortest-path output" evidence: the planner does not assume
    the road between two stops is a single edge.
    """
    detailed = []
    for a, b, minutes in route.legs:
        path, _ = shortest_path(graph, a, b)
        detailed.append((a, b, minutes, path or [a, b]))
    return detailed
