# Viva / Demonstration Preparation

Answers written the way you would actually say them out loud — short first,
detail second. Every claim maps to a file and a line of code.

---

## A. "Explain the working of any implemented algorithm"

### A1. Explain merge sort in this project.

"Merge sort splits the parcel list in half repeatedly until each piece holds
one parcel, then merges the pieces back in order. The merge step is the whole
trick: both halves are already sorted, so I only compare the front of each and
take the smaller one. That comparison happens n times per level and there are
log₂n levels, so it's O(n log n). It's in `courier/sorting.py`, and the reason
I chose it over quicksort is that it's **stable** — two parcels with the same
deadline keep their original order, so the route doesn't shuffle between runs."

### A2. Explain the knapsack DP.

"The van holds 40 kg. Each parcel has a weight and a revenue, and I can't
split a parcel, so it's 0/1 knapsack. `dp[c]` stores the best revenue
achievable with capacity `c`. For each parcel I ask: is it better to skip it
(keep `dp[c]`) or take it (`dp[c - w] + v`)? I fill the table capacity
**downwards**, which is what stops the same parcel being counted twice. At the
end `dp[40]` is the optimum, and I walk a separate boolean table backwards to
name the parcels. O(n·C) time, and it beat greedy by Rs. 74 on the demo data."

### A3. Explain Dijkstra.

"Start at the depot with distance 0 and everything else at infinity. Repeatedly
pop the closest unfinished node, then relax its neighbours: if going through
this node is shorter than the stored distance, update it and push it on the
heap. Because travel times are never negative, once a node is popped its
distance is final. The heap keeps it at O((V+E) log V). In this project I run
it once per stop to build the travel matrix, and I reuse the parent pointers to
print the actual road — for example the fastest way to C15 is
D0 → C8 → C3 → C11 → C19 → C15, four roads, not one."

### A4. Explain nearest neighbour + 2-opt.

"Nearest neighbour is the greedy tour: from where I am, drive to the closest
stop I haven't visited, repeat, then come home. It's O(n²) but it strands a
far-away stop for last. 2-opt fixes that: I look at two edges of the tour,
check whether reconnecting them the other way — which means reversing the
segment between them — makes the tour shorter. If it does, keep the change.
Repeat until no pair improves. Each move only shortens the tour, so it always
terminates."

---

## B. "Trace the algorithm using a given input"

Use `data/tiny_6_*.csv` — 6 points, 8 parcels, small enough to trace on paper.
Print it first so you are tracing the real thing:

```bash
cat data/tiny_6_parcels.csv
python main.py --dataset data --tag tiny_6 --capacity 20
```

**Sorting trace** — take the first three parcels in the CSV, apply
(deadline ↑, priority ↓, id ↑) and show the order. Say the key out loud:
"deadline first because the promise matters most; priority only breaks a tie."

**Knapsack trace** — `tiny_6` with capacity 20 kg = 200 units. The parcels in
sorted order are P008 (10.7 kg, Rs.615), P004 (5.3, Rs.324), P002 (11.6,
Rs.661), P007 (10.3, Rs.491), P003 (6.9, Rs.293), P006 (4.0, Rs.255),
P005 (1.9, Rs.143), P001 (0.8, Rs.49). Draw 3 parcels × 4 capacity columns on
the board and fill them live with `dp[c] = max(dp[c], dp[c-w] + v)`. The DP
picks **P008 + P004 + P006 = 20.0 kg, Rs.1194**, against greedy's 5 parcels
worth Rs.1064 — a Rs.130 gap on eight parcels. Then reconstruct by walking the
choice table backwards. This is the single most likely "trace it for me"
request, so rehearse it once.

**Dijkstra trace (same dataset).** From D0 the direct roads are D0–C3 = 2,
D0–C4 = 14, D0–C1 = 21, D0–C2 = 15. Dijkstra gives C3 = 2, C5 = 26 *via C3*
(`D0 → C3 → C5`), and C1 = 21 direct. The interesting case is **C1 → C3 = 23
via D0** — there is no direct road between C1 and C3, so the shortest path
doubles back through the depot. That is the multi-hop point examiners like.

**Dijkstra trace** — pick the depot and two stops, list `dist` after each pop,
and show one node whose distance *improves* after being set (that is the
relaxation step examiners look for).

**Route trace** — write the NN tour out, then hand-check one pair of edges for
a 2-opt improvement. If none improves on that instance, say so — and then run
`large_60` where it does (301 → 263 min).

---

## C. "Modify the code to handle a different input"

| They ask | Do this | Say this |
|---|---|---|
| Bigger van | `--capacity 60` | "capacity is the DP's C, so more parcels fit" |
| More parcels | `--parcels 100` | "sorting is O(n log n) so this is cheap" |
| Different city | `--points 50 --seed 99` | "graph regenerates, still connected" |
| Own CSV data | `--dataset my_folder --tag mycity` | "the loader is separate from the algorithms" |
| Skip 2-opt | `--no-2opt` | "shows the raw NN tour for comparison" |
| Tie-break by value | edit `by_deadline_then_priority` | "only the comparator changes, sort is untouched" |
| Add a new sort | add a function in `sorting.py` | "same signature, so the pipeline needs no edit" |

**The one-line edit most likely to be asked for** — change the tie-breaker
from priority to value, in `courier/sorting.py`:

```python
# before
if a.priority != b.priority:
    return -1 if a.priority > b.priority else 1
# after
if a.value != b.value:
    return -1 if a.value > b.value else 1
```

Then re-run any command and the Phase 2a table changes order within deadline
groups. Nothing else needs touching — that separation is the point of the
package layout.

---

## D. "Identify the time and space complexity"

| Algorithm | Time | Space |
|---|---|---|
| Merge sort | Θ(n log n) | Θ(n) |
| Insertion sort | Θ(n²) worst, Θ(n) best | Θ(1) |
| 0/1 knapsack DP | Θ(n·C) — **pseudo-polynomial** | Θ(C) values, Θ(n·C) with reconstruction |
| Greedy knapsack | Θ(n log n) | Θ(n) |
| Dijkstra (binary heap) | O((V+E) log V) | O(V) |
| All-pairs matrix (n × Dijkstra) | O(n(V+E) log V) | O(V + n²) |
| Nearest neighbour TSP | O(n²) | O(n²) matrix |
| 2-opt | O(n²) per pass | O(n) |
| Full pipeline | dominated by the matrix + TSP for large stop counts | O(V + n² + n·C) |

**If they push on knapsack:** be ready with *"it's pseudo-polynomial — the
runtime depends on the numeric value of the capacity, not just the number of
items. Doubling the van capacity doubles the table width for the same parcel
list."* That answer is the difference between a pass and a distinction.

---

## E. "Explain why one algorithm performs differently from another"

**Merge sort vs insertion sort.**
"On 16 parcels insertion sort is actually faster — 0.017 ms versus 0.025 ms —
because its inner loop is a tight in-place shift with no allocation. But it's
Θ(n²): when I grew the input 12.5× to 200 parcels its runtime grew 106×, while
merge sort grew only 10×. The crossover is around 25–30 parcels, and that is
exactly why real libraries use hybrid sorts — Timsort runs insertion sort on
small runs. So the results match theory, including the part of the theory
where the 'slower' algorithm wins."

**DP vs greedy knapsack.**
"Greedy sorts by value/weight and takes whatever fits. On the demo data it
loads 14 parcels worth Rs. 2610 while the DP loads 12 worth Rs. 2684. Greedy
packs more parcels and still earns less, because a high-ratio parcel it took
early leaves a gap too small for anything else. The DP doesn't have that
failure mode because it explores every capacity/parcel combination."

**Dijkstra matrix vs Floyd–Warshall.**
"I only need the depot and the loaded stops — maybe 25 nodes out of 100. n ×
Dijkstra costs O(n(V+E) log V); Floyd–Warshall is O(V³) and fills thousands of
cells I'd never read. The road graph is sparse (133 roads for 100 nodes), which
is exactly where the heap version wins."

**NN vs 2-opt.**
"Nearest neighbour commits to a cheap edge early and is then forced into a
long return leg. 2-opt looks at the finished tour as a whole and can undo those
decisions. On 80 points it cut 310 minutes to 253 — 18%. On the 20-point demo
it finds nothing to fix, which is honest: some greedy tours are already
2-opt-optimal."

---

## F. "Run the program using an unseen dataset"

The examiner will hand you numbers. Fastest safe route — generate on the spot:

```bash
python main.py --points 35 --parcels 70 --capacity 45 --seed 2024
```

Then narrate in this order: parcel count → sorted list → DP result and how it
compares to greedy → stops → route and its length → on-time/late → timings.

If they hand you a CSV folder instead:

```bash
python main.py --dataset that_folder --tag whatever_prefix --capacity 50
```

The loader in `data_gen.py` only needs the four columns per file, so as long
as the headers match (`id,weight,value,deadline,priority,destination` and
`source,destination,minutes`) it will run. If a customer is unreachable, the
route builder prints a warning instead of crashing.

---

## G. "Identify and correct errors in the code"

Four bugs that genuinely occurred while building this, with the fix — recount
one of them and you look like you debugged your own work rather than
copy-pasted it.

**1. Capped road times distorted the geometry.**
*Symptom:* the planned tour jumped from the depot to a far north stop, then
back to a nearby one — visibly silly.
*Cause:* `minutes()` clamped every road to 40 minutes maximum, which made
distant roads artificially cheap and broke the triangle inequality the TSP
heuristic relies on.
*Fix:* removed the upper clamp (only a lower bound of 2 min remains). The demo
route dropped from 203 to 156 minutes.
*Lesson:* if the distance function is wrong, every algorithm downstream
produces confident nonsense.

**2. Forgetting to skip stale heap entries in Dijkstra.**
*Symptom:* correct distances, but needless re-expansion and slower runs.
*Cause:* improvement-only pushes (no decrease-key) leave outdated tuples in the
heap.
*Fix:* `if u in visited: continue` on pop.

**3. Iterating the knapsack capacity upwards.**
*Symptom:* the answer was too good — a parcel seemed to be counted twice.
*Cause:* going upwards means `dp[c-w]` already includes the current parcel,
which silently converts 0/1 knapsack into unbounded knapsack.
*Fix:* iterate `for c in range(cap, w-1, -1)`.

**4. A stability test that tested nothing.**
*Symptom:* the test failed even though merge sort was correct.
*Cause:* the stability probe sorted with the *production* comparator, which
breaks every tie on priority and id — so no true tie ever reached the merge
step, and "original order preserved" was checking a group of size one.
*Fix:* added `by_deadline_only` and sort with that to prove stability.

---

## H. Rapid-fire questions

**Why not just use Python's `sorted()`?**
"It's Timsort and it's faster, but the assignment asks for an implemented
algorithm and the viva asks me to explain the internals. `sorted()` is used
only as an independent oracle in the test suite."

**Is your merge sort in-place?**
"No — it allocates Θ(n). An in-place merge is possible but O(n log²n) and much
harder to get right; for this data size the allocation is the right trade."

**Why scale the knapsack weights by 10?**
"Capacity has to be an integer index. Weights carry one decimal place, so
working in 0.1 kg units keeps the table exact — no floating-point error and no
rounding of the objective."

**What if two parcels go to the same stop?**
"They share a route stop. `check_deadlines` groups parcels by destination so
both appear in the ETA table with the same arrival time."

**Why does the route end back at the depot?**
"It's a closed tour — the van must return. Without the return leg, the last
stop would be free and the heuristic would deliberately save the farthest stop
for last."

**What happens if a customer is unreachable?**
"`nearest_neighbour_tour` breaks out and prints a warning naming the
unreachable count rather than inventing a leg. The dataset generator builds a
spanning tree first, so in practice all bundled datasets are connected."

**Is the TSP result optimal?**
"No, and it's not claimed to be. Exact TSP is infeasible past ~15 stops.
For metric instances NN is within O(log n) of optimal in the worst case, and
2-opt only ever improves the tour. Measured 17–18% saving at 80–100 points."

**Why merge sort and not heapsort?**
"Same O(n log n) guarantee, but heapsort isn't stable and has worse cache
behaviour — it jumps around the array."

**Where does the money value come from?**
"Synthetic but weighted sensibly: value grows with weight plus noise, so
value/weight ratios genuinely differ and the knapsack problem isn't trivially
solved by taking the heaviest parcels."

**What's the biggest weakness of this design?**
"The knapsack ignores geography. It can load parcels scattered across the city
and hand the router a set of stops that are expensive to serve. The fix is a
combined objective — value minus the marginal route cost — which is listed as
future work in §4.5 of the report."

---

## I. Numbers to memorise

| Fact | Value |
|---|---|
| Demo dataset | 20 points, 26 roads, 40 parcels, 40 kg van |
| Parcels loaded (DP) | 12, Rs. 2684, 40.0/40.0 kg |
| Parcels loaded (greedy) | 14, Rs. 2610 → DP wins by Rs. 74 |
| Route length (demo) | 156 min over 10 stops |
| 2-opt at 80 points | 310 → 253 min (18.4% saved) |
| 2-opt at 60 pts dataset | 301 → 263 min (12.6% saved) |
| Insertion sort growth | 106× for a 12.5× input increase |
| Merge sort growth | 10× for a 12.5× input increase |
| Sort crossover point | ~25–30 parcels |
| Full pipeline, 100 points | 8.0 ms |
| Tests | 40 checks, all passing |
