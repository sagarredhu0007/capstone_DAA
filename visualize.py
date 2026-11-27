#!/usr/bin/env python3
"""
visualize.py -- draws the city network and the planned delivery route.

Produces screenshots/route_map.png, used as visual evidence in the final
report (Phase 5). No external map/tile service is used; the road graph is
drawn straight from the dataset so the picture always matches the run.

    python visualize.py                          # demo_20 dataset
    python visualize.py --dataset data --tag large_60 --capacity 55
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from courier.data_gen import generate_city, load_dataset  # noqa: E402
from courier.pipeline import run_pipeline  # noqa: E402

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "screenshots"
OUT.mkdir(exist_ok=True)


def draw(graph, plan, title: str, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 8.5))

    # ---- background roads (dotted light grey) ---------------------------
    drawn = set()
    for u, nbrs in graph.adj.items():
        for v in nbrs:
            if (v, u) in drawn:
                continue
            drawn.add((u, v))
            pu, pv = graph.points[u], graph.points[v]
            ax.plot([pu.x, pv.x], [pu.y, pv.y], color="#c9d1d9",
                    lw=1.0, ls=":", zorder=1)

    # ---- all delivery points -------------------------------------------
    delivered = set(plan.delivered_points)
    for pid, pt in graph.points.items():
        if pt.is_depot:
            continue
        ax.scatter(pt.x, pt.y, s=42, color="#8b949e", zorder=2,
                   edgecolors="white", linewidths=0.8)
        if pid not in delivered:  # delivered stops get a bigger, bolder label
            ax.annotate(pid, (pt.x, pt.y), textcoords="offset points",
                        xytext=(5, 5), fontsize=7, color="#57606a")

    # ---- the planned route ---------------------------------------------
    route = plan.route
    for i, (a, b, minutes, road) in enumerate(plan.road_detail):
        pts = [graph.points[n] for n in road]
        ax.plot([p.x for p in pts], [p.y for p in pts],
                color="#1f6feb", lw=2.6, alpha=0.9, zorder=4,
                solid_capstyle="round")
        # a small direction arrow on the first edge of each leg
        if len(pts) >= 2:
            ax.annotate(
                "",
                xy=(pts[1].x, pts[1].y),
                xytext=(pts[0].x, pts[0].y),
                arrowprops=dict(
                    arrowstyle="-|>",
                    color="#1f6feb",
                    lw=1.2,
                    mutation_scale=11,
                    shrinkA=8,
                    shrinkB=8,
                ),
                zorder=5,
            )

    # ---- highlight delivered stops -------------------------------------
    for pid in delivered:
        pt = graph.points[pid]
        ax.scatter(pt.x, pt.y, s=190, color="#2a9d5c", zorder=6,
                   edgecolors="white", linewidths=1.6)
        ax.annotate(pid, (pt.x, pt.y), textcoords="offset points",
                    xytext=(9, -13), fontsize=8.5, fontweight="bold",
                    color="#116329")

    # ---- depot ----------------------------------------------------------
    depot = next(p for p in graph.points.values() if p.is_depot)
    ax.scatter(depot.x, depot.y, s=430, marker="*", color="#d93f3f",
               zorder=7, edgecolors="white", linewidths=1.4)
    ax.annotate("DEPOT", (depot.x, depot.y), textcoords="offset points",
                xytext=(10, 10), fontsize=10, fontweight="bold",
                color="#a02020")

    pk = plan.packing
    ax.set_title(
        f"{title}\n"
        f"{pk.total_value and len(pk.chosen)} parcels loaded "
        f"({pk.total_weight:.1f}/{pk.capacity:.1f} kg, Rs.{pk.total_value})  |  "
        f"{route.stops} stops, {route.total_length} min  |  "
        f"{plan.on_time} on time, {plan.late} late",
        fontsize=12, fontweight="bold",
    )
    ax.set_xlabel("x (city units)")
    ax.set_ylabel("y (city units)")
    ax.grid(alpha=0.2)

    legend = [
        Line2D([0], [0], marker="*", color="w", markerfacecolor="#d93f3f",
               markersize=16, label="Depot"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#2a9d5c",
               markersize=10, label="Delivered stop"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#8b949e",
               markersize=7, label="Other customer"),
        Line2D([0], [0], color="#1f6feb", lw=2.6, label="Planned route"),
        Line2D([0], [0], color="#c9d1d9", lw=1.0, ls=":", label="Road network"),
    ]
    ax.legend(handles=legend, loc="upper left", fontsize=9, framealpha=0.95)

    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"saved {path.relative_to(ROOT)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="")
    ap.add_argument("--tag", default="demo_20")
    ap.add_argument("--points", type=int, default=20)
    ap.add_argument("--capacity", type=float, default=40.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--name", default="route_map.png")
    args = ap.parse_args()

    if args.dataset:
        graph, parcels = load_dataset(args.dataset, args.tag)
    else:
        graph, parcels = generate_city(n_points=args.points, seed=args.seed)

    plan = run_pipeline(graph, parcels, capacity_kg=args.capacity)
    draw(graph, plan, f"Mini-Courier Planner — delivery route ({args.tag})",
         OUT / args.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
