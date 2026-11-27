#!/usr/bin/env python3
"""
performance.py -- Phase 4: Performance Testing and Optimisation.

Runs the whole planner over a range of input sizes and records, for each size:

  * merge sort vs insertion sort              (Phase 2a)
  * 0/1 knapsack DP vs greedy by density      (Phase 2b)
  * Dijkstra all-pairs matrix                 (Phase 3)
  * nearest-neighbour TSP vs NN + 2-opt       (Phase 3)
  * end-to-end pipeline

Every measurement is the median of `--repeats` runs (default 3) because a
single timing on a shared laptop is mostly noise. Results are written to
docs/results/runtime.csv and three charts are saved as PNGs.

Usage
-----
    python performance.py                 # default sweep, 3 repeats
    python performance.py --max-points 120 --repeats 5
    python performance.py --no-plots      # CSV only (headless machines)
"""

from __future__ import annotations

import argparse
import csv
import statistics
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no display needed -> works over SSH / in the sandbox
import matplotlib.pyplot as plt  # noqa: E402

from courier.data_gen import generate_city  # noqa: E402
from courier.graph_algo import (  # noqa: E402
    all_pairs_matrix,
    build_route,
)
from courier.knapsack import greedy_by_density, knapsack_01  # noqa: E402
from courier.models import Graph, Parcel  # noqa: E402
from courier.pipeline import run_pipeline  # noqa: E402
from courier.sorting import (  # noqa: E402
    by_deadline_then_priority,
    insertion_sort,
    merge_sort,
)

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs" / "results"
OUT.mkdir(parents=True, exist_ok=True)

SIZES = [8, 12, 16, 20, 30, 40, 60, 80, 100]


# --------------------------------------------------------------------------
# timing helper
# --------------------------------------------------------------------------
def timed(fn, repeats: int = 3) -> float:
    """Median wall-clock seconds over `repeats` runs (best-effort stable)."""
    samples = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - t0)
    return statistics.median(samples)


def ms(x: float) -> float:
    return round(x * 1000, 3)


# --------------------------------------------------------------------------
# one measurement row
# --------------------------------------------------------------------------
def measure(n_points: int, repeats: int) -> dict:
    graph, parcels = generate_city(n_points=n_points, seed=100 + n_points)
    capacity = 40.0

    # ---- Phase 2a: sorting ---------------------------------------------
    t_merge = timed(lambda: merge_sort(parcels, by_deadline_then_priority), repeats)
    t_ins = timed(lambda: insertion_sort(parcels, by_deadline_then_priority), repeats)

    ordered = merge_sort(parcels, by_deadline_then_priority)

    # ---- Phase 2b: knapsack --------------------------------------------
    t_dp = timed(lambda: knapsack_01(ordered, capacity), repeats)
    t_greedy = timed(lambda: greedy_by_density(ordered, capacity), repeats)

    dp_result, _ = knapsack_01(ordered, capacity)
    greedy_result = greedy_by_density(ordered, capacity)

    # ---- Phase 3: routing ----------------------------------------------
    stops = sorted({p.destination for p in dp_result.chosen})

    def run_nn_only():
        build_route(graph, "D0", stops, use_two_opt=False)

    def run_with_2opt():
        build_route(graph, "D0", stops, use_two_opt=True)

    t_nn = timed(run_nn_only, repeats)
    t_2opt = timed(run_with_2opt, repeats)

    route_nn, _ = build_route(graph, "D0", stops, use_two_opt=False)
    route_2opt, _ = build_route(graph, "D0", stops, use_two_opt=True)

    t_matrix = timed(lambda: all_pairs_matrix(graph, ["D0"] + stops), repeats)

    # ---- end-to-end -----------------------------------------------------
    t_pipeline = timed(
        lambda: run_pipeline(graph, parcels, capacity_kg=capacity), repeats
    )

    return {
        "points": n_points,
        "roads": graph.edge_count(),
        "parcels": len(parcels),
        "stops": len(stops),
        "sort_merge_ms": ms(t_merge),
        "sort_insertion_ms": ms(t_ins),
        "knapsack_dp_ms": ms(t_dp),
        "knapsack_greedy_ms": ms(t_greedy),
        "dijkstra_matrix_ms": ms(t_matrix),
        "tsp_nn_ms": ms(t_nn),
        "tsp_nn_2opt_ms": ms(t_2opt),
        "pipeline_ms": ms(t_pipeline),
        "route_nn_min": route_nn.total_length,
        "route_2opt_min": route_2opt.total_length,
        "route_saving_pct": round(
            (route_nn.total_length - route_2opt.total_length)
            / max(1, route_nn.total_length)
            * 100,
            2,
        ),
        "dp_value": dp_result.total_value,
        "greedy_value": greedy_result.total_value,
        "dp_gain": dp_result.total_value - greedy_result.total_value,
    }


# --------------------------------------------------------------------------
# charts
# --------------------------------------------------------------------------
def make_plots(rows: list[dict]) -> None:
    xs = [r["points"] for r in rows]

    # ---- chart 1: sorting -----------------------------------------------
    plt.figure(figsize=(8, 4.8))
    plt.plot(xs, [r["sort_merge_ms"] for r in rows], "o-", lw=2,
             color="#1f6feb", label="Merge sort  O(n log n)")
    plt.plot(xs, [r["sort_insertion_ms"] for r in rows], "s--", lw=2,
             color="#d94f4f", label="Insertion sort  O(n$^2$)")
    plt.xlabel("City points (parcels ≈ 2 × points)")
    plt.ylabel("Median runtime (ms)")
    plt.title("Phase 2a — Parcel prioritisation: merge sort vs insertion sort")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(OUT / "chart1_sorting.png", dpi=150)
    plt.close()

    # ---- chart 2: pipeline stages ---------------------------------------
    plt.figure(figsize=(8, 4.8))
    plt.plot(xs, [r["sort_merge_ms"] for r in rows], "o-", label="merge sort")
    plt.plot(xs, [r["knapsack_dp_ms"] for r in rows], "^-", label="knapsack DP")
    plt.plot(xs, [r["dijkstra_matrix_ms"] for r in rows], "v-", label="Dijkstra matrix")
    plt.plot(xs, [r["tsp_nn_2opt_ms"] for r in rows], "d-", label="TSP (NN + 2-opt)")
    plt.plot(xs, [r["pipeline_ms"] for r in rows], "k--", lw=2, label="full pipeline")
    plt.xlabel("City points")
    plt.ylabel("Median runtime (ms)")
    plt.title("Phase 4 — Where the time goes as the dataset grows")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(OUT / "chart2_stages.png", dpi=150)
    plt.close()

    # ---- chart 3: quality vs speed --------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.4))

    ax1.plot(xs, [r["route_nn_min"] for r in rows], "s--",
             color="#d98c1f", label="nearest neighbour only")
    ax1.plot(xs, [r["route_2opt_min"] for r in rows], "o-",
             color="#2a9d5c", label="NN + 2-opt")
    ax1.set_xlabel("City points")
    ax1.set_ylabel("Total route length (minutes)")
    ax1.set_title("Route quality")
    ax1.legend()
    ax1.grid(alpha=0.3)

    ax2.bar(xs, [r["route_saving_pct"] for r in rows],
            color="#2a9d5c", alpha=0.85, width=6)
    ax2.set_xlabel("City points")
    ax2.set_ylabel("% route length saved")
    ax2.set_title("2-opt improvement over raw NN")
    ax2.grid(alpha=0.3, axis="y")

    fig.suptitle("Phase 3/4 — Approximation quality of the TSP heuristic")
    fig.tight_layout()
    fig.savefig(OUT / "chart3_route_quality.png", dpi=150)
    plt.close(fig)


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description="Mini-Courier Planner benchmark")
    ap.add_argument("--max-points", type=int, default=100)
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--no-plots", action="store_true")
    args = ap.parse_args()

    sizes = [s for s in SIZES if s <= args.max_points]
    print(f"benchmarking {len(sizes)} dataset sizes, {args.repeats} repeats each\n")

    header = (
        f"{'pts':>4} {'stops':>5} {'sort_ms':>9} {'ins_ms':>9} "
        f"{'dp_ms':>8} {'dijk_ms':>8} {'nn2opt':>8} {'total_ms':>9} "
        f"{'nn_route':>9} {'2opt':>7} {'saved':>7}"
    )
    print(header)
    print("-" * len(header))

    rows = []
    for n in sizes:
        r = measure(n, args.repeats)
        rows.append(r)
        print(
            f"{r['points']:>4} {r['stops']:>5} {r['sort_merge_ms']:>9.3f} "
            f"{r['sort_insertion_ms']:>9.3f} {r['knapsack_dp_ms']:>8.3f} "
            f"{r['dijkstra_matrix_ms']:>8.3f} {r['tsp_nn_2opt_ms']:>8.3f} "
            f"{r['pipeline_ms']:>9.3f} {r['route_nn_min']:>9} "
            f"{r['route_2opt_min']:>7} {r['route_saving_pct']:>6.1f}%"
        )

    # ---- write CSV ------------------------------------------------------
    csv_path = OUT / "runtime.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\nCSV   -> {csv_path.relative_to(ROOT)}")

    if not args.no_plots:
        make_plots(rows)
        for name in ("chart1_sorting.png", "chart2_stages.png", "chart3_route_quality.png"):
            print(f"chart -> {(OUT / name).relative_to(ROOT)}")

    # ---- headline findings ---------------------------------------------
    big = rows[-1]
    small = rows[0]
    print("\nObservations")
    print("-" * 60)
    growth = big["sort_insertion_ms"] / max(0.001, small["sort_insertion_ms"])
    mgrowth = big["sort_merge_ms"] / max(0.001, small["sort_merge_ms"])
    print(f"  input grew {big['parcels'] / small['parcels']:.1f}x "
          f"({small['parcels']} -> {big['parcels']} parcels)")
    print(f"  insertion sort runtime grew {growth:.0f}x   (quadratic)")
    print(f"  merge sort     runtime grew {mgrowth:.0f}x   (n log n)")
    print(f"  2-opt saved {big['route_saving_pct']:.1f}% of route length at "
          f"{big['points']} points")
    print(f"  DP beat greedy by Rs.{big['dp_gain']} on the largest instance")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
