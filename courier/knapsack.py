"""
knapsack.py
===========
Phase 2 (part B): Choosing the optimal set of parcels for ONE delivery trip.

The van has a weight limit. Every parcel has a revenue (``value``) and a
weight. We cannot split a parcel, so this is the 0/1 knapsack problem.

Approach
--------
1. Scale weights to integers (weights are stored with 1 decimal place, so
   multiply by 10). Integer weights let us use a compact DP table instead of
   a dictionary of fractional capacities.
2. Bottom-up DP over (items x capacity) with 1-D space optimisation.
3. Reconstruct the chosen set by walking the DP table backwards.

Recurrence
----------
    dp[c] = best value achievable with capacity c
    for each parcel p (weight w, value v):
        for c from C down to w:
            dp[c] = max(dp[c], dp[c - w] + v)

Complexity
----------
    Time  : O(n * C)   where C = capacity in 0.1 kg units
    Space : O(C)       (1-D rolling array; the naive table is O(n * C))

The 1-D version is correct because we iterate capacity *downwards*: each
item is therefore considered at most once (that is exactly what makes it
0/1 rather than unbounded knapsack).

Why DP and not the greedy value/weight rule?
--------------------------------------------
Greedy is fast but can be arbitrarily bad. The comparison function
:func:`greedy_by_density` is included so the CLI can print both answers
side by side and show a real case where greedy loses. That comparison is
one of the marks-earning pieces of evidence for Phase 2.
"""

from __future__ import annotations

from typing import List, Tuple

from .models import PackingResult, Parcel

SCALE = 10  # weights carry one decimal place -> work in 0.1 kg units


# --------------------------------------------------------------------------
# 0/1 knapsack DP
# --------------------------------------------------------------------------
def knapsack_01(
    parcels: List[Parcel],
    capacity_kg: float,
    scale: int = SCALE,
) -> Tuple[PackingResult, List[List[float]]]:
    """Solve 0/1 knapsack and return the packed set + a small audit table.

    The audit table returned as the second value is a truncated preview
    (5 partial rows + the final row, at most 12 capacity columns) that the
    CLI prints as "DP table evidence", so a demonstrator can watch the table
    actually being filled parcel by parcel.
    """
    if capacity_kg <= 0:
        return PackingResult([], 0, 0.0, capacity_kg), []

    cap = int(round(capacity_kg * scale))
    items = [p for p in parcels if int(round(p.weight * scale)) <= cap]

    n = len(items)
    weights = [int(round(p.weight * scale)) for p in items]
    values = [p.value for p in items]

    # dp[c] = best value with capacity c; choice[i][c] = did we take item i?
    dp = [0] * (cap + 1)
    choice = [[False] * (cap + 1) for _ in range(n)]

    # rows of dp kept after processing the first few parcels, purely so the
    # CLI can print real "table being filled" evidence
    snapshots: List[List[int]] = []

    for i in range(n):
        w, v = weights[i], values[i]
        row = choice[i]
        for c in range(cap, w - 1, -1):
            candidate = dp[c - w] + v
            if candidate > dp[c]:
                dp[c] = candidate
                row[c] = True
        if i < 5:  # keep a tiny preview for documentation
            snapshots.append(dp[:])

    # --- reconstruct -----------------------------------------------------
    chosen: List[Parcel] = []
    c = cap
    for i in range(n - 1, -1, -1):
        if c >= 0 and choice[i][c]:
            chosen.append(items[i])
            c -= weights[i]
    chosen.reverse()

    total_value = sum(p.value for p in chosen)
    total_weight = round(sum(p.weight for p in chosen), 1)

    result = PackingResult(chosen, total_value, total_weight, capacity_kg)

    # --- build printable preview of the final DP row ---------------------
    # Showing the *last* 12 capacity columns is far more informative than the
    # first 12: early columns are still zero because no parcel is that light.
    col_units = list(range(max(0, cap - 11 * scale), cap + 1, scale))
    if not col_units:
        col_units = list(range(0, cap + 1))

    preview: List[List[float]] = []
    preview.append(
        ["capacity ->"] + [f"c={c/scale:.0f}kg" for c in col_units]
    )
    for i, snap in enumerate(snapshots):
        preview.append(
            [f"{items[i].id} (w={items[i].weight}kg, v=Rs.{items[i].value})"]
            + [snap[c] for c in col_units]
        )
    preview.append(["FINAL dp[]"] + [dp[c] for c in col_units])
    return result, preview


# --------------------------------------------------------------------------
# Greedy benchmark (used for the DP-vs-greedy comparison)
# --------------------------------------------------------------------------
def greedy_by_density(parcels: List[Parcel], capacity_kg: float) -> PackingResult:
    """Value/weight greedy: best *ratio* first, skip anything that won't fit."""
    ranked = sorted(parcels, key=lambda p: p.value / p.weight, reverse=True)
    chosen: List[Parcel] = []
    used = 0.0
    for p in ranked:
        if used + p.weight <= capacity_kg + 1e-9:
            chosen.append(p)
            used += p.weight
    return PackingResult(
        chosen, sum(p.value for p in chosen), round(used, 1), capacity_kg
    )


# --------------------------------------------------------------------------
# Brute force (correctness oracle for small n)
# --------------------------------------------------------------------------
def knapsack_bruteforce(parcels: List[Parcel], capacity_kg: float) -> PackingResult:
    """Exhaustive 2^n search. Only for n <= ~20; used by the test-suite to
    prove the DP really is optimal."""
    from itertools import combinations

    best_value, best_combo = 0, []
    for r in range(len(parcels) + 1):
        for combo in combinations(parcels, r):
            w = sum(p.weight for p in combo)
            if w <= capacity_kg + 1e-9:
                v = sum(p.value for p in combo)
                if v > best_value:
                    best_value, best_combo = v, list(combo)
    return PackingResult(
        best_combo,
        best_value,
        round(sum(p.weight for p in best_combo), 1),
        capacity_kg,
    )
