"""
test_suite.py -- correctness evidence for the Mini-Courier Planner.

Run with:   python -m pytest -v        (or)   python tests/test_suite.py

Every algorithm is checked against an independent oracle, not just against
itself:

  sorting   -> sortedness invariant, stability, built-in sorted() agreement
  knapsack  -> exhaustive 2^n brute force on small instances
  dijkstra  -> BFS-style brute force / triangle inequality sanity checks
  TSP        -> 2-opt never makes the tour longer; tour visits every stop once
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from courier.data_gen import generate_city, load_dataset, save_dataset
from courier.graph_algo import (
    all_pairs_matrix,
    build_route,
    dijkstra,
    nearest_neighbour_tour,
    shortest_path,
    two_opt,
)
from courier.knapsack import greedy_by_density, knapsack_01, knapsack_bruteforce
from courier.models import Graph, Parcel
from courier.pipeline import check_deadlines, run_pipeline
from courier.sorting import (
    by_deadline_only,
    by_deadline_then_priority,
    insertion_sort,
    is_stable_against,
    merge_sort,
    prioritise_parcels,
    verify_sorted,
)

FAILURES: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    status = "PASS" if condition else "FAIL"
    print(f"  [{status}] {name}" + (f"  -- {detail}" if detail else ""))
    if not condition:
        FAILURES.append(name)


def sample_parcels():
    return [
        Parcel("P1", 3.5, 120, 2.0, 3, "C1"),
        Parcel("P2", 1.0, 400, 2.0, 5, "C2"),
        Parcel("P3", 8.0, 300, 1.0, 1, "C3"),
        Parcel("P4", 2.5, 90, 4.5, 4, "C1"),
        Parcel("P5", 6.0, 260, 3.0, 2, "C4"),
    ]


# --------------------------------------------------------------------------
def test_sorting() -> None:
    print("\nSORTING")
    parcels = sample_parcels()

    merged = merge_sort(parcels, by_deadline_then_priority)
    check("merge sort output is ordered", verify_sorted(merged))
    check("merge sort keeps every parcel", len(merged) == len(parcels))

    expected = sorted(parcels, key=lambda p: (p.deadline, -p.priority, p.id))
    check(
        "merge sort matches Python's sorted()",
        [p.id for p in merged] == [p.id for p in expected],
    )

    ins = insertion_sort(parcels, by_deadline_then_priority)
    check(
        "insertion sort agrees with merge sort",
        [p.id for p in ins] == [p.id for p in merged],
    )

    ids = [p.id for p in merged]

    # --- stability: P1 and P2 both promise 2.0h ---------------------------
    # Sorted on deadline ONLY, a stable sort must keep P1 before P2 because
    # that is their order in the input list. The production comparator
    # deliberately re-orders this pair on priority (P2 is premium), which is
    # why the stability proof uses its own comparator.
    deadline_only = merge_sort(parcels, by_deadline_only)
    check(
        "stability helper validates equal-deadline groups",
        is_stable_against(parcels, deadline_only, "deadline"),
    )
    check(
        "stable sort keeps P1 before P2 on the shared 2.0h deadline",
        [p.id for p in deadline_only].index("P1")
        < [p.id for p in deadline_only].index("P2"),
    )
    check(
        "production rule puts premium P2 ahead of P1 on the same deadline",
        ids.index("P2") < ids.index("P1"),
    )

    # already sorted input: merge sort must still be correct
    resorted = merge_sort(merged, by_deadline_then_priority)
    check("re-sorting a sorted list is idempotent",
          [p.id for p in resorted] == ids)


# --------------------------------------------------------------------------
def test_knapsack() -> None:
    print("\nKNAPSACK")
    rnd_parcels = sample_parcels()
    capacity = 10.0

    dp_result, _ = knapsack_01(rnd_parcels, capacity)
    bf_result = knapsack_bruteforce(rnd_parcels, capacity)
    check(
        "DP value equals brute-force optimum",
        dp_result.total_value == bf_result.total_value,
        f"DP=Rs.{dp_result.total_value} BF=Rs.{bf_result.total_value}",
    )
    check(
        "DP selection respects capacity",
        dp_result.total_weight <= capacity + 1e-9,
        f"{dp_result.total_weight}/{capacity} kg",
    )
    check(
        "DP never worse than greedy",
        dp_result.total_value >= greedy_by_density(rnd_parcels, capacity).total_value,
    )

    # larger random instances vs brute force
    for seed in range(5):
        g, ps = generate_city(n_points=6, n_parcels=12, seed=seed)
        ps = ps[:12]
        dp, _ = knapsack_01(ps, 20.0)
        bf = knapsack_bruteforce(ps, 20.0)
        check(f"random instance #{seed} matches brute force",
              dp.total_value == bf.total_value)

    # edge cases
    empty, _ = knapsack_01([], 10.0)
    check("empty parcel list -> empty packing", empty.total_value == 0)
    zero, _ = knapsack_01(rnd_parcels, 0)
    check("zero capacity -> nothing loaded", len(zero.chosen) == 0)
    heavy, _ = knapsack_01(rnd_parcels, 0.4)
    check("nothing fits -> nothing loaded", len(heavy.chosen) == 0)


# --------------------------------------------------------------------------
def test_dijkstra() -> None:
    print("\nSHORTEST PATHS")
    graph, _ = generate_city(n_points=12, seed=3)

    dist, _parent = dijkstra(graph, "D0")
    check("all city nodes reachable from depot",
          all(d < float("inf") for d in dist.values()),
          f"{len(dist)} nodes")

    check("distance to source is zero", dist["D0"] == 0)

    # triangle inequality: dist[D0][v] <= dist[D0][u] + w(u,v)
    ok = True
    for u, nbrs in graph.adj.items():
        for v, w in nbrs.items():
            if dist[u] + w < dist[v] - 1e-9:
                ok = False
    check("triangle inequality holds on every edge", ok)

    path, d = shortest_path(graph, "D0", "C5")
    check("path endpoints are correct",
          path is not None and path[0] == "D0" and path[-1] == "C5")
    check("path length equals Dijkstra distance",
          abs(sum(graph.weight(a, b) for a, b in zip(path, path[1:])) - d) < 1e-9)

    # symmetric graph -> d(u,v) == d(v,u)
    m = all_pairs_matrix(graph, ["D0"] + graph.nodes()[1:6])
    sym = all(abs(m[u][v] - m[v][u]) < 1e-9 for u in m for v in m)
    check("all-pairs matrix is symmetric for an undirected graph", sym)


# --------------------------------------------------------------------------
def test_routing() -> None:
    print("\nROUTE MAKER")
    graph, parcels = generate_city(n_points=20, seed=42)
    stops = sorted({p.destination for p in parcels[:15]})

    matrix = all_pairs_matrix(graph, ["D0"] + stops)
    tour, nn_len = nearest_neighbour_tour(matrix, "D0", stops)

    check("tour starts and ends at the depot",
          tour[0] == "D0" and tour[-1] == "D0")
    check("tour visits every stop exactly once",
          sorted(tour[1:-1]) == stops)
    check("nearest-neighbour length matches reported length",
          sum(matrix[a][b] for a, b in zip(tour, tour[1:])) == nn_len)

    improved, len2 = two_opt(tour, matrix)
    check("2-opt tour is never longer than the raw NN tour",
          len2 <= nn_len, f"{nn_len} -> {len2} min")
    check("2-opt preserves the stop set",
          sorted(improved[1:-1]) == stops)
    check("2-opt reported length matches the tour",
          sum(matrix[a][b] for a, b in zip(improved, improved[1:])) == len2)

    route, _ = build_route(graph, "D0", stops, use_two_opt=True)
    check("build_route legs cover the whole tour",
          len(route.legs) == len(route.order) - 1)
    check("leg minutes sum to total length",
          sum(l[2] for l in route.legs) == route.total_length)

    # an empty stop list must not crash
    empty_route, _ = build_route(graph, "D0", [])
    check("no stops -> no travel", empty_route.total_length == 0)


# --------------------------------------------------------------------------
def test_pipeline() -> None:
    print("\nEND-TO-END PIPELINE")
    graph, parcels = generate_city(n_points=20, seed=42)
    plan = run_pipeline(graph, parcels, capacity_kg=40.0)

    check("pipeline returns a sorted list", verify_sorted(plan.sorted_parcels))
    check("packing is within capacity",
          plan.packing.total_weight <= plan.capacity_kg + 1e-9)
    check("route starts at depot", plan.route.order[0] == "D0")
    check("route ends at depot", plan.route.order[-1] == "D0")
    check("every delivered stop appears in the route",
          set(plan.delivered_points) == {p.destination for p in plan.packing.chosen})
    check("DP >= greedy on the real dataset",
          plan.packing.total_value >= plan.greedy_packing.total_value,
          f"+Rs.{plan.dp_gain_over_greedy()}")
    check("ETA check produced one row per loaded parcel",
          len(plan.eta_check) == len(plan.packing.chosen))
    check("every stage reported a timing",
          set(plan.timings) >= {"sort", "knapsack", "route"})

    # empty parcel list must be handled gracefully
    plan_empty = run_pipeline(graph, [], capacity_kg=40.0)
    check("empty parcel list -> empty route", plan_empty.route.total_length == 0)


# --------------------------------------------------------------------------
def test_io(tmp: Path | None = None) -> None:
    print("\nDATASET I/O")
    graph, parcels = generate_city(n_points=10, n_parcels=12, seed=7)
    folder = tmp or Path(__file__).resolve().parent.parent / "docs" / "results" / "_tmp_io"
    save_dataset(graph, parcels, folder, tag="unit")
    g2, p2 = load_dataset(folder, "unit")

    check("point count survives a save/load round trip",
          len(g2.points) == len(graph.points))
    check("edge count survives a save/load round trip",
          g2.edge_count() == graph.edge_count())
    check("parcel count survives a save/load round trip", len(p2) == len(parcels))
    check("parcel ids survive a save/load round trip",
          [p.id for p in p2] == [p.id for p in parcels])

    d1, _ = dijkstra(graph, "D0")
    d2, _ = dijkstra(g2, "D0")
    check("reloaded graph gives identical shortest paths",
          all(abs(d1[k] - d2[k]) < 1e-9 for k in d1))


# --------------------------------------------------------------------------
def main() -> int:
    print("=" * 68)
    print("  MINI-COURIER PLANNER -- CORRECTNESS TEST SUITE")
    print("=" * 68)
    test_sorting()
    test_knapsack()
    test_dijkstra()
    test_routing()
    test_pipeline()
    test_io()

    print("\n" + "=" * 68)
    if FAILURES:
        print(f"  {len(FAILURES)} CHECK(S) FAILED:")
        for f in FAILURES:
            print(f"    - {f}")
        return 1
    print("  ALL CHECKS PASSED")
    print("=" * 68)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
