"""
sorting.py
==========
Phase 2 (part A): Parcel prioritisation.

Why merge sort and not Python's built-in ``sorted()``?
------------------------------------------------------
Python's ``sorted()`` uses Timsort -- an *adaptive, hybrid* merge sort with
C-level speed. The capstone asks us to pick "the best sorting algorithm",
so this module implements the two comparison sorts a course normally covers
and compares them on the real dataset:

  * Merge Sort       O(n log n) guaranteed, stable, O(n) extra space  <-- chosen
  * Insertion Sort   O(n^2) worst case, O(n) best case, in-place

Merge sort wins because a courier list can grow large (thousands of parcels
in a hub) and we need a *stable* order: two parcels with the same deadline
must keep their original relative order so that the route stays predictable
and reproducible across runs. Insertion sort is kept as a baseline and as
the fast inner loop for nearly-sorted data (which is exactly what happens
when a sorted list is re-sorted after one new urgent parcel is added).

Complexity summary
------------------
Merge sort   : T(n) = 2T(n/2) + O(n)  =>  O(n log n);  space O(n)
Insertion    : O(n^2) comparisons, O(n) moves when input is almost sorted
"""

from __future__ import annotations

from typing import Callable, List, Tuple

from .models import Parcel


# --------------------------------------------------------------------------
# Comparison rules
# --------------------------------------------------------------------------
def by_deadline_then_priority(a: Parcel, b: Parcel) -> int:
    """Business order for one delivery trip.

    Primary key  : deadline ascending  (most urgent first)
    Tie-breaker  : priority descending (premium customers win)
    Final tie    : parcel id ascending (deterministic, keeps sort stable)

    Returns -1 / 0 / 1 like C's strcmp so the merge step stays tiny.
    """
    if a.deadline != b.deadline:
        return -1 if a.deadline < b.deadline else 1
    if a.priority != b.priority:
        return -1 if a.priority > b.priority else 1
    if a.id != b.id:
        return -1 if a.id < b.id else 1
    return 0


def by_deadline_only(a: Parcel, b: Parcel) -> int:
    """Pure deadline comparison -- used ONLY to *demonstrate stability*.

    The production rule above breaks ties on priority and id, so a true tie
    never reaches the merge step. To prove that merge sort is stable we need
    genuine equal keys, so the test-suite sorts with this comparator and then
    checks that parcels with the same deadline kept their original order.
    """
    if a.deadline == b.deadline:
        return 0
    return -1 if a.deadline < b.deadline else 1


def by_value_density(a: Parcel, b: Parcel) -> int:
    """Greedy benchmark order used to judge the knapsack DP result."""
    ra, rb = a.value / a.weight, b.value / b.weight
    if ra != rb:
        return -1 if ra > rb else 1
    return -1 if a.id < b.id else 1


# --------------------------------------------------------------------------
# Merge sort (recursive, stable)
# --------------------------------------------------------------------------
def merge_sort(
    items: List[Parcel],
    key: Callable[[Parcel, Parcel], int] = by_deadline_then_priority,
) -> List[Parcel]:
    """Stable top-down merge sort. Returns a NEW list; input is untouched."""
    n = len(items)
    if n <= 1:
        return list(items)

    mid = n // 2
    left = merge_sort(items[:mid], key)
    right = merge_sort(items[mid:], key)
    return _merge(left, right, key)


def _merge(
    left: List[Parcel], right: List[Parcel], key: Callable[[Parcel, Parcel], int]
) -> List[Parcel]:
    """Merge two already-sorted halves.

    `<= 0` (not `< 0`) is what makes the sort *stable*: when both halves hold
    an equal-deadline parcel we always take from the left half first, and the
    left half already represents the earlier part of the original list.
    """
    merged: List[Parcel] = []
    i = j = 0

    while i < len(left) and j < len(right):
        if key(left[i], right[j]) <= 0:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1

    if i < len(left):
        merged.extend(left[i:])
    if j < len(right):
        merged.extend(right[j:])
    return merged


# --------------------------------------------------------------------------
# Insertion sort (baseline, in-place, adaptive)
# --------------------------------------------------------------------------
def insertion_sort(
    items: List[Parcel],
    key: Callable[[Parcel, Parcel], int] = by_deadline_then_priority,
) -> List[Parcel]:
    """Classic insertion sort. O(n^2) worst case but O(n) on sorted input."""
    arr = list(items)
    for i in range(1, len(arr)):
        current = arr[i]
        j = i - 1
        while j >= 0 and key(arr[j], current) > 0:
            arr[j + 1] = arr[j]
            j -= 1
        arr[j + 1] = current
    return arr


# --------------------------------------------------------------------------
# Convenience wrapper
# --------------------------------------------------------------------------
def prioritise_parcels(parcels: List[Parcel]) -> List[Parcel]:
    """The function the rest of the system calls."""
    return merge_sort(parcels, by_deadline_then_priority)


def verify_sorted(
    items: List[Parcel],
    key: Callable[[Parcel, Parcel], int] = by_deadline_then_priority,
) -> bool:
    """Self-check used by the test-suite and by the CLI before routing."""
    return all(key(items[i], items[i + 1]) <= 0 for i in range(len(items) - 1))


def is_stable_against(
    original: List[Parcel], sorted_items: List[Parcel], attribute: str
) -> bool:
    """Confirm that parcels sharing `attribute` kept their original order.

    Used in the report/test-suite as evidence that merge sort is stable:
    the parcels with equal deadlines should appear in the same relative
    sequence as they did in the raw CSV.
    """
    original_rank = {p.id: idx for idx, p in enumerate(original)}
    groups: dict = {}
    for p in sorted_items:
        groups.setdefault(getattr(p, attribute), []).append(
            original_rank[p.id]
        )
    return all(g == sorted(g) for g in groups.values())
