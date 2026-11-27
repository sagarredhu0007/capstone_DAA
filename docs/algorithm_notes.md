# Algorithm Notes — pseudocode, traces and complexity derivations

This is the "study sheet" companion to the code. Everything here mirrors an
actual function in `courier/`, so the notes and the implementation cannot
drift apart.

---

## 1. Merge Sort — `courier/sorting.py : merge_sort`

### Pseudocode

```
MERGE-SORT(A)
    if |A| <= 1: return A
    mid   = |A| / 2
    left  = MERGE-SORT(A[0 .. mid-1])
    right = MERGE-SORT(A[mid .. ])
    return MERGE(left, right)

MERGE(L, R)
    out = []
    i = j = 0
    while i < |L| and j < |R|:
        if compare(L[i], R[j]) <= 0:      # <= keeps it STABLE
            out.append(L[i]); i += 1
        else:
            out.append(R[j]); j += 1
    append the rest of L, then the rest of R
    return out
```

### Trace (deadline-only comparator)

Input order: `P1(2.0h, p3)  P2(2.0h, p5)  P3(1.0h, p1)  P4(4.5h, p4)  P5(3.0h, p2)`

```
split: [P1 P2] [P3 P4 P5]
  [P1] [P2]      -> merge: P1, P2        (tie at 2.0h -> left one first)
  [P3] [P4 P5]
       [P4] [P5] -> merge: P5, P4
                  -> merge [P3] with [P5 P4] -> P3, P5, P4
merge [P1 P2] with [P3 P5 P4]
     P3(1.0) < P1(2.0)  -> P3
     P1(2.0) <= P2(2.0) -> P1
     P2(2.0) < P5(3.0)  -> P2
     P5(3.0) < P4(4.5)  -> P5
     P4                 -> P4
RESULT: P3, P1, P2, P5, P4
```

`P1` stays ahead of `P2` even though they tie — that is stability, and it is
asserted by `tests/test_suite.py`. Under the *production* comparator the same
pair comes out `P2, P1`, because P2's priority is 5 versus P1's 3.

### Complexity derivation

```
T(n) = 2T(n/2) + Θ(n)
```

Divide by n: `T(n)/n = T(n/2)/(n/2) + Θ(1)`. Unrolling k = log₂n times gives
`T(n)/n = T(1)/1 + Θ(log n)`, hence **T(n) = Θ(n log n)**.

Levels: log₂n + 1. Work per level: Θ(n) total merging. Space: Θ(n) for the
merged arrays (the recursion stack is only Θ(log n)).

**Best / average / worst case are all Θ(n log n)** — the merge never looks at
values in a way that lets input order help or hurt. That predictability is
the reason it beats quicksort in a scheduling system.

---

## 2. 0/1 Knapsack DP — `courier/knapsack.py : knapsack_01`

### Pseudocode (rolling 1-D array)

```
KNAPSACK(items, C):
    dp[0..C] = 0
    choice[i][c] = False for all i, c
    for i = 0 .. n-1:
        w = weight[i]; v = value[i]
        for c = C down to w:                 # DOWNWARDS: makes it 0/1
            if dp[c-w] + v > dp[c]:
                dp[c]     = dp[c-w] + v
                choice[i][c] = True
    # reconstruct
    c = C; chosen = []
    for i = n-1 down to 0:
        if choice[i][c]: chosen.append(i); c -= weight[i]
    return dp[C], reversed(chosen)
```

### Small trace (capacity 10, four parcels)

| Parcel | weight | value |
|---|---|---|
| A | 5 | 10 |
| B | 4 | 40 |
| C | 6 | 30 |
| D | 3 | 50 |

After A: `dp = [0,0,0,0,0,10,10,10,10,10,10]`
After B: `dp[9]=50, dp[10]=50`  → `dp = [0,0,0,0,40,40,40,40,40,50,50]`
After C: nothing improves at c ≤ 10 (`dp[10-6]=dp[4]=40`, `40+30=70 > 50`) → `dp[10]=70`
After D: `dp[10-3]=dp[7]=40`, `40+50=90 > 70` → **`dp[10]=90`**

Chosen = {B, C, D}? No — reconstruct: at c=10 with D → c=7; at c=7, C needs
`dp[1]+30` which does not come from c=7, so C is out; B taken → c=3; A does not
fit. **{D, B} = 50 + 40 = 90**, weight 3 + 4 = 7 kg. The greedy ratio order
would have taken D (50/3 = 16.7), B (10), A (2) → weight 12 > 10, so it takes
D and B too here; with tighter capacity greedy starts losing — which is what
the demo dataset shows (Rs. 74 gap).

### Why the loop runs downwards

If capacity increased, `dp[c-w]` would already contain the current parcel, and
the recurrence would take the same parcel repeatedly — that is *unbounded*
knapsack. Downwards iteration guarantees each parcel is considered once.

### Complexity

- Capacity is scaled: `C = capacity_kg × 10` (weights to 1 decimal place).
- **Time: Θ(n·C)** = n parcels × (capacity units). For 200 parcels and a
  400-unit capacity: 80,000 inner steps, ~3.5 ms in Python.
- **Space: Θ(C)** for values + **Θ(n·C)** for the reconstruction bits.
- This is **pseudo-polynomial**: the runtime depends on the numeric magnitude
  of C, not just the number of items. Doubling the van's capacity doubles the
  runtime for the same parcel list. Worth saying out loud in a viva — it is
  the subtle part of the complexity claim.

---

## 3. Dijkstra — `courier/graph_algo.py : dijkstra`

### Pseudocode

```
DIJKSTRA(G, s):
    dist[v] = ∞ for all v;  dist[s] = 0
    parent[v] = None
    heap = [(0, s)]
    done = ∅
    while heap:
        d, u = POP-MIN(heap)
        if u in done: continue          # stale heap entry
        done.add(u)
        for (v, w) in adj[u]:
            if d + w < dist[v]:         # RELAX
                dist[v] = d + w
                parent[v] = u
                PUSH(heap, (d+w, v))
    return dist, parent
```

### Trace on a 4-node graph

Edges: `D0–A = 4`, `D0–B = 1`, `B–A = 2`, `A–C = 5`, `B–C = 8`

```
init:  dist = D0:0, A:∞, B:∞, C:∞      heap = [(0,D0)]

pop (0,D0)  -> relax A: 4,  B: 1        heap = [(1,B), (4,A)]
pop (1,B)   -> relax A: min(4, 1+2)=3   heap = [(3,A), (4,A), (8,C)]
               relax C: 1+8 = 9
pop (3,A)   -> relax C: min(9, 3+5)=8   heap = [(4,A)stale, (8,C)]
pop (4,A)   -> stale, already done -> skip
pop (8,C)   -> no neighbours

dist = D0:0, B:1, A:3, C:8      (C via B->A->C, not the direct D0->A->C = 9)
```

The stale entry `(4, A)` is exactly what the `done` check discards.

### Correctness sketch (why greedy works)

All weights are non-negative. When a node is popped with distance d, it is
finalised: any alternative route would have to pass through a node still in
the heap whose distance is ≥ d, and non-negative edges can only add to that.
So `dist[u]` can never improve afterwards. This is precisely the argument
that fails for negative edges — the reason Dijkstra is valid here (travel
times) and Bellman–Ford is not needed.

### Complexity

- Each edge causes at most one successful relaxation → at most E pushes.
- Each heap operation is O(log V).
- **T = O((V + E) log V)** with a binary heap.
- With an unsorted array priority queue it becomes O(V² + E) — better only
  for dense graphs.
- We run it once per matrix row (depot + stops), giving
  **O(n(V+E) log V)** for the whole matrix, versus O(V³) for Floyd–Warshall.

---

## 4. Nearest Neighbour TSP — `courier/graph_algo.py : nearest_neighbour_tour`

```
tour = [depot], current = depot, unvisited = stops
while unvisited:
    next = argmin d(current, v)   over v in unvisited
    tour.append(next); unvisited.remove(next); current = next
tour.append(depot)                # close
```

- **Time: O(n²)** given the distance matrix (n rounds × n scans).
- **Quality:** for metric instances, NN is within O(log n) × optimal in the
  worst case; in practice it is usually within 15–25% before improvement.
- **Failure mode:** it takes cheap edges early and strands an isolated stop
  for last, paying a long return leg. That is exactly the defect 2-opt fixes.

---

## 5. 2-opt — `courier/graph_algo.py : two_opt`

```
repeat up to max_passes:
    improved = False
    for i in 1 .. n-3:
        for j in i+1 .. n-2:
            before = d(t[i-1], t[i]) + d(t[j], t[j+1])
            after  = d(t[i-1], t[j]) + d(t[i],   t[j+1])
            if after < before:
                reverse t[i .. j]
                improved = True
    if not improved: break
```

### Why reversal is legal

The tour is closed and distances are symmetric. Removing the edges
`(t[i-1], t[i])` and `(t[j], t[j+1])` splits the cycle into two paths; reversing
one of them and reconnecting yields another valid Hamiltonian cycle covering
exactly the same nodes. No feasibility check is required — only symmetry,
which an undirected road graph provides.

### Why it terminates

Every accepted move strictly decreases total length by at least 1 minute
(integer weights), and the set of possible tours is finite → no infinite loop.
The `max_passes` cap is a safety valve, not a correctness requirement.

### Complexity

- One full pass: **O(n²)** pair evaluations.
- Each accepted reverse is O(n); at most O(n²) moves can be accepted overall
  in a single pass with the standard implementation.
- Practical behaviour: 1–4 passes because the first pass removes nearly all
  crossing edges.

---

## 6. End-to-end complexity

Let n = parcels, s = stops (s ≤ n), V = city nodes, E = roads.

| Stage | Time | Space |
|---|---|---|
| Merge sort | Θ(n log n) | Θ(n) |
| Knapsack DP | Θ(n · C) | Θ(C) + Θ(n·C) |
| Dijkstra matrix (s+1 rows) | O(s(V+E) log V) | O(V + s²) |
| NN tour | O(s²) | O(s²) |
| 2-opt | O(s² · passes) | O(s) |
| **Total** | **dominated by the Dijkstra matrix for large s** | O(V + s² + n·C) |

Measured confirmation of that last row is in
`docs/results/chart2_stages.png`: past ~40 points the Dijkstra matrix and the
TSP sweep together account for most of the pipeline, while merge sort's share
falls below 3%.

---

## 7. One-line answers to the "identify the complexity" viva prompt

| Component | Answer |
|---|---|
| Merge sort | O(n log n) time, O(n) space, stable |
| Insertion sort | O(n²) worst, O(n) best (nearly sorted), O(1) space, stable |
| 0/1 knapsack DP | O(n·C) time, O(C) or O(n·C) space, pseudo-polynomial |
| Greedy knapsack | O(n log n) (dominated by the sort), not optimal |
| Dijkstra (binary heap) | O((V+E) log V) |
| All-pairs via n × Dijkstra | O(n(V+E) log V), beats O(V³) on sparse graphs |
| Nearest neighbour TSP | O(n²), approximate |
| 2-opt | O(n²) per pass, local search |
| Exact TSP | O(n!) brute force, O(n²2ⁿ) Held–Karp |
