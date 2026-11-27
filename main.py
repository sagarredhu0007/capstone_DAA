#!/usr/bin/env python3
"""
main.py -- Mini-Courier Planner command line entry point.

Quick start
-----------
    python main.py                        # 20-point demo city, default trip
    python main.py --points 40 --parcels 80 --capacity 55 --seed 7
    python main.py --save-demo            # regenerate the files in data/
    python main.py --no-2opt              # compare raw nearest neighbour

Every run prints four blocks that map 1:1 to the capstone phases:
    PHASE 2a  sorting      -> prioritised parcel list
    PHASE 2b  knapsack     -> loaded parcels + DP table + greedy comparison
    PHASE 3   routing      -> shortest paths, tour, leg-by-leg route
    PHASE 4   timings      -> per-stage runtime for this run
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from courier.data_gen import generate_city, load_dataset, save_dataset
from courier.pipeline import run_pipeline, stop_distance_table

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

BAR = "=" * 78
THIN = "-" * 78


# --------------------------------------------------------------------------
# pretty printing helpers
# --------------------------------------------------------------------------
def header(title: str) -> None:
    print(f"\n{BAR}\n  {title}\n{BAR}")


def section(title: str) -> None:
    print(f"\n{title}\n{THIN}")


def table(rows, headers, widths=None) -> None:
    """Tiny fixed-width table printer (no external dependency)."""
    cols = list(zip(*([headers] + rows)))
    if widths is None:
        widths = [max(len(str(c)) for c in col) for col in cols]
    line = "  ".join(str(h).ljust(w) for h, w in zip(headers, widths))
    print(line)
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print("  ".join(str(c).ljust(w) for c, w in zip(r, widths)))


# --------------------------------------------------------------------------
# report
# --------------------------------------------------------------------------
def print_report(plan, graph, depot: str, show_dp: bool = True) -> None:
    print(f"  City graph   : {plan.city_points} points, {plan.edge_count} roads")
    print(f"  Parcels      : {plan.total_parcels} waiting at the depot")
    print(f"  Van capacity : {plan.capacity_kg:.1f} kg")

    # ---------------- PHASE 2a ----------------
    section("PHASE 2a  PARCEL PRIORITISATION  (merge sort, O(n log n))")
    head = plan.sorted_parcels[:10]
    rows = [
        (
            i + 1,
            p.id,
            p.destination,
            f"{p.deadline:.1f}h",
            p.priority,
            f"{p.weight:.1f}",
            p.value,
        )
        for i, p in enumerate(head)
    ]
    table(rows, ["#", "Parcel", "Dest", "Deadline", "Prio", "Weight", "Value"])
    if len(plan.sorted_parcels) > 10:
        print(f"  ... {len(plan.sorted_parcels) - 10} more parcels, same order")

    # ---------------- PHASE 2b ----------------
    section("PHASE 2b  TRIP PACKING  (0/1 knapsack DP, O(n*C))")
    pk = plan.packing
    print(f"  DP optimum   : {pk.summary()}")
    print(f"  Greedy (v/w) : {plan.greedy_packing.summary()}")
    gain = plan.dp_gain_over_greedy()
    verdict = "DP is better" if gain > 0 else "greedy matched DP here"
    print(f"  -> {verdict} by Rs.{gain}")
    print(f"  Capacity use : {pk.total_weight / pk.capacity * 100:5.1f}%")

    if show_dp:
        from courier.knapsack import knapsack_01

        _, preview = knapsack_01(plan.sorted_parcels, plan.capacity_kg)
        print("\n  DP table evidence (first parcels x first capacities):")
        for row in preview:
            print("   " + "  ".join(str(c)[:14].rjust(14) for c in row))

    # ---------------- PHASE 3 ----------------
    section("PHASE 3  ROUTE MAKER  (Dijkstra + nearest neighbour + 2-opt)")
    stops = sorted({p.destination for p in pk.chosen})
    print(f"  Stops to visit ({len(stops)}): {', '.join(stops)}")

    print("\n  Dijkstra: fastest road from depot to each stop")
    dist_rows = []
    for a, b, path, d in stop_distance_table(graph, depot, stops)[:8]:
        dist_rows.append((b, f"{d:.0f} min", "->".join(path or [])))
    table(dist_rows, ["Stop", "Time", "Shortest road"])

    r = plan.route
    print(f"\n  Delivery route ({r.stops} stops, {r.total_length} min total):")
    print("   " + " -> ".join(r.order))
    print("\n  Leg-by-leg:")
    leg_rows = []
    for i, (a, b, minutes, path) in enumerate(plan.road_detail, 1):
        leg_rows.append((i, f"{a}->{b}", f"{minutes} min", " -> ".join(path)))
    table(leg_rows, ["Leg", "Hop", "Travel", "Road taken"])

    # ---------------- ETA ----------------
    section("DELIVERY FEASIBILITY  (ETA vs promised deadline)")
    rows = [
        (
            x["parcel"],
            x["stop"],
            f"P{x['priority']}",
            f"{x['deadline_h']:.1f}h",
            f"{x['eta_h']:.2f}h",
            x["clock"],
            "on time" if x["on_time"] else "LATE",
        )
        for x in plan.eta_check
    ]
    table(rows, ["Parcel", "Stop", "Prio", "Deadline", "ETA", "Clock", "Status"])
    print(f"\n  {plan.on_time} on time / {plan.late} late")

    # ---------------- PHASE 4 ----------------
    section("PHASE 4  RUNTIME FOR THIS RUN")
    rows = [
        (k.replace("_", " "), f"{v * 1000:8.3f} ms")
        for k, v in plan.timings.items()
    ]
    table(rows, ["Stage", "Time"])
    print(f"  total pipeline: {sum(plan.timings.values()) * 1000:.3f} ms")


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Mini-Courier Planner -- sorting + knapsack + Dijkstra + TSP",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--points", type=int, default=20, help="city points (depot included)")
    ap.add_argument("--parcels", type=int, default=0, help="parcels (0 = auto)")
    ap.add_argument("--capacity", type=float, default=40.0, help="van capacity in kg")
    ap.add_argument("--seed", type=int, default=42, help="random seed")
    ap.add_argument("--depot", default="D0", help="depot node id")
    ap.add_argument("--no-2opt", action="store_true", help="skip 2-opt improvement")
    ap.add_argument("--no-dp-table", action="store_true", help="hide DP table")
    ap.add_argument(
        "--dataset", type=str, default="", help="load a CSV dataset folder instead"
    )
    ap.add_argument("--tag", type=str, default="city", help="dataset file prefix")
    ap.add_argument(
        "--save-demo", action="store_true", help="write data/ CSVs for this config"
    )
    ap.add_argument(
        "--quiet", action="store_true", help="only print the headline result"
    )
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.dataset:
        graph, parcels = load_dataset(args.dataset, args.tag)
        source_desc = f"dataset '{args.tag}' from {args.dataset}/"
    else:
        graph, parcels = generate_city(
            n_points=args.points,
            n_parcels=args.parcels or None,
            seed=args.seed,
        )
        source_desc = f"generated city, points={args.points} seed={args.seed}"

    if args.save_demo:
        out = save_dataset(graph, parcels, DATA, tag=f"demo_{args.points}")
        print(f"dataset written to {out}/")

    plan = run_pipeline(
        graph,
        parcels,
        capacity_kg=args.capacity,
        depot=args.depot,
        use_two_opt=not args.no_2opt,
    )

    if args.quiet:
        print(
            f"{plan.packing.summary()} | route={plan.route.total_length} min "
            f"over {plan.route.stops} stops | {plan.on_time} on time, "
            f"{plan.late} late"
        )
        return 0

    header("MINI-COURIER PLANNER  --  K.R. Mangalam University, DAA Capstone")
    print(f"  source : {source_desc}")
    print(f"  config : capacity={args.capacity}kg  "
          f"2opt={'off' if args.no_2opt else 'on'}  "
          f"depot={args.depot}")
    print_report(plan, graph, args.depot, show_dp=not args.no_dp_table)
    print(f"\n{BAR}\n  done. Run `python performance.py` for the full benchmark.\n{BAR}")
    return 0


if __name__ == "__main__":
    start = time.perf_counter()
    rc = main()
    print(f"[finished in {time.perf_counter() - start:.2f}s]")
    sys.exit(rc)
