"""
data_gen.py
===========
Synthetic dataset generator + CSV/JSON readers for the Mini-Courier Planner.

Everything is seeded, so a given (size, seed) pair always rebuilds the exact
same city and parcel list. That matters for Phase 4: runtime comparisons are
only meaningful if the input is reproducible.

CSV formats produced
--------------------
points.csv : id,name,x,y,is_depot
parcels.csv: id,weight,value,deadline,priority,destination
edges.csv  : source,destination,minutes
"""

from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path
from typing import List, Optional, Tuple

from .models import DeliveryPoint, Graph, Parcel


# --------------------------------------------------------------------------
# Generator
# --------------------------------------------------------------------------
def generate_city(
    n_points: int = 20,
    n_parcels: Optional[int] = None,
    seed: int = 42,
    spread: float = 100.0,
    extra_edges: float = 0.35,
) -> Tuple[Graph, List[Parcel]]:
    """Build a random but *connected* road network plus a parcel list.

    Parameters
    ----------
    n_points    : number of delivery points **including** the depot
    n_parcels   : parcels to create (defaults to ~2 per point)
    seed        : random seed for reproducibility
    spread      : city box size in km-ish units (100 ~ a small city)
    extra_edges : fraction of extra road links added beyond the spanning tree

    How the graph is built
    ----------------------
    1. Place the depot at the centre and the rest at random coordinates.
    2. Randomised nearest-neighbour spanning tree  -> guarantees connectivity.
    3. Add `extra_edges * n` random shortcuts      -> makes the shortest-path
       problem non-trivial (direct road is not always the fastest road).
    """
    if n_points < 4:
        raise ValueError("n_points must be >= 4 (depot + 3 customers)")
    if n_parcels is None:
        n_parcels = max(6, n_points * 2)

    rnd = random.Random(seed)
    graph = Graph()

    # --- 1. points -------------------------------------------------------
    depot = DeliveryPoint("D0", "Central Depot", spread / 2, spread / 2, True)
    graph.add_point(depot)
    for i in range(1, n_points):
        graph.add_point(
            DeliveryPoint(
                f"C{i}",
                f"Customer {i}",
                round(rnd.uniform(0, spread), 2),
                round(rnd.uniform(0, spread), 2),
            )
        )

    ids = graph.nodes()

    def dist(a: str, b: str) -> float:
        pa, pb = graph.points[a], graph.points[b]
        return math.hypot(pa.x - pb.x, pa.y - pb.y)

    def minutes(d: float) -> int:
        """Euclidean distance -> integer travel minutes.

        The box is 100 x 100 units and units are treated as ~0.4 km, so a
        full straight run across town is about 55 minutes at city speed
        (traffic, signals, parking).

        Only a *lower* bound is clamped. An upper clamp was deliberately
        removed: capping long roads makes them artificially cheap, which
        distorts the distance function the TSP heuristic is optimising and
        produced visibly unnatural tours (the solver "preferred" a 40-minute
        capped shortcut over a genuinely closer stop).
        """
        return max(2, int(round(d * 0.42)))

    # --- 2. spanning tree (randomised nearest neighbour) -----------------
    visited = {ids[0]}
    remaining = set(ids[1:])
    while remaining:
        best = None
        for u in visited:
            for v in remaining:
                d = dist(u, v)
                if best is None or d < best[0]:
                    best = (d, u, v)
        d, u, v = best
        graph.add_edge(u, v, minutes(d))
        visited.add(v)
        remaining.discard(v)

    # --- 3. shortcuts ----------------------------------------------------
    target_extra = int(extra_edges * n_points)
    existing = {(u, v) for u in graph.adj for v in graph.adj[u]}
    added = 0
    guard = 0
    while added < target_extra and guard < target_extra * 40:
        guard += 1
        u, v = rnd.sample(ids, 2)
        if (u, v) in existing:
            continue
        graph.add_edge(u, v, minutes(dist(u, v)))
        existing.add((u, v))
        existing.add((v, u))
        added += 1

    # --- 4. parcels ------------------------------------------------------
    parcel_ids = [f"P{i:03d}" for i in range(1, n_parcels + 1)]
    parcels: List[Parcel] = []
    for pid in parcel_ids:
        weight = round(rnd.uniform(0.5, 12.0), 1)
        # Value grows with weight but with noise, so value/weight ratios
        # genuinely differ -> knapsack is not solved by "take the heaviest".
        value = int(weight * rnd.uniform(25, 60)) + rnd.randint(10, 90)
        # Promised windows are tight on purpose: a 2-6 hour window over a
        # ~3-4 hour route means the sequence and the 2-opt pass really matter,
        # and the ETA table ends up with a believable mix of on-time / late.
        deadline = round(rnd.uniform(1.0, 7.5), 1)
        priority = rnd.choices([1, 2, 3, 4, 5], weights=[15, 25, 30, 20, 10])[0]
        parcels.append(
            Parcel(
                id=pid,
                weight=weight,
                value=value,
                deadline=deadline,
                priority=priority,
                destination=rnd.choice(ids[1:]),
            )
        )

    return graph, parcels


# --------------------------------------------------------------------------
# Writers
# --------------------------------------------------------------------------
def save_dataset(
    graph: Graph, parcels: List[Parcel], out_dir: str | Path, tag: str = "city"
) -> Path:
    """Write points.csv / edges.csv / parcels.csv into `out_dir`."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    with open(out / f"{tag}_points.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "x", "y", "is_depot"])
        for p in graph.points.values():
            w.writerow([p.id, p.name, p.x, p.y, int(p.is_depot)])

    with open(out / f"{tag}_edges.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source", "destination", "minutes"])
        seen = set()
        for u, nbrs in graph.adj.items():
            for v, wt in nbrs.items():
                if (v, u) in seen:
                    continue
                w.writerow([u, v, wt])
                seen.add((u, v))

    with open(out / f"{tag}_parcels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "weight", "value", "deadline", "priority", "destination"])
        for p in parcels:
            w.writerow(
                [p.id, p.weight, p.value, p.deadline, p.priority, p.destination]
            )

    meta = {
        "tag": tag,
        "points": len(graph.points),
        "edges": graph.edge_count(),
        "parcels": len(parcels),
    }
    with open(out / f"{tag}_meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    return out


# --------------------------------------------------------------------------
# Readers (so a user can plug in their own real dataset)
# --------------------------------------------------------------------------
def load_dataset(folder: str | Path, tag: str = "city") -> Tuple[Graph, List[Parcel]]:
    """Read back a dataset written by :func:`save_dataset`."""
    src = Path(folder)
    graph = Graph()

    with open(src / f"{tag}_points.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            graph.add_point(
                DeliveryPoint(
                    row["id"],
                    row["name"],
                    float(row["x"]),
                    float(row["y"]),
                    bool(int(row["is_depot"])),
                )
            )

    with open(src / f"{tag}_edges.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            graph.add_edge(row["source"], row["destination"], int(row["minutes"]))

    parcels: List[Parcel] = []
    with open(src / f"{tag}_parcels.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            parcels.append(
                Parcel(
                    row["id"],
                    float(row["weight"]),
                    int(row["value"]),
                    float(row["deadline"]),
                    int(row["priority"]),
                    row["destination"],
                )
            )

    return graph, parcels
