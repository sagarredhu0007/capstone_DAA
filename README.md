# Mini-Courier Planner

**Design & Analysis of Algorithms — Capstone Assignment (ETCCDA302)**
K.R. Mangalam University, Gurugram · B.Tech CSE & Specializations
Faculty: Dr. Shweta Agarwal · Mapped COs: CO1–CO4 · Bloom's Level: L5

---

## What this is

A single Python application that plans a courier's day. Give it a list of
parcels and a city road network and it produces:

1. a **prioritised** parcel list (which parcels matter most),
2. an **optimised packing plan** for one van trip under a weight limit,
3. a **delivery route** with the fastest roads between stops, and
4. a **runtime profile** of every stage as the dataset grows.

Four algorithmic families are stitched into one pipeline:

| Stage | Problem | Algorithm | Complexity |
|---|---|---|---|
| Parcel prioritisation | Sort by deadline, then priority | **Merge sort** (stable) | O(n log n) |
| Trip packing | 0/1 knapsack under a weight limit | **Dynamic programming** | O(n·C) time, O(C) space |
| Shortest roads | Single-source shortest path | **Dijkstra** (binary heap) | O((V+E) log V) |
| Delivery sequence | Travelling salesman (approximate) | **Nearest neighbour + 2-opt** | O(n²) / pass |

Nothing is imported from a solver library — every algorithm is implemented
from scratch, because that is what the viva examines.

---

## Quick start

```bash
# no dependencies beyond the standard library are needed to RUN the planner
python main.py                       # 20-point demo city, 40 parcels

# optional, only for charts and the route map
pip install -r requirements.txt

python performance.py                # Phase 4 benchmark + charts
python visualize.py                  # Phase 5 route map image
python tests/test_suite.py           # 40 correctness checks
```

Requires **Python 3.9+**. Verified on Python 3.13.

---

## Sample output (real run, demo_20 dataset)

```
PHASE 2a  PARCEL PRIORITISATION  (merge sort, O(n log n))
#   Parcel  Dest  Deadline  Prio  Weight  Value
1   P026    C1    1.6h      5     9.8     560
2   P031    C17   1.6h      3     9.0     294
...

PHASE 2b  TRIP PACKING  (0/1 knapsack DP, O(n*C))
  DP optimum   : 12 parcels, value=Rs.2684, weight=40.0/40.0 kg
  Greedy (v/w) : 14 parcels, value=Rs.2610, weight=38.9/40.0 kg
  -> DP is better by Rs.74

PHASE 3  ROUTE MAKER  (Dijkstra + nearest neighbour + 2-opt)
  Delivery route (10 stops, 156 min total):
   D0 -> C9 -> C2 -> C14 -> C7 -> C5 -> C11 -> C19 -> C15 -> C3 -> C17 -> D0

DELIVERY FEASIBILITY
  11 on time / 1 late
```

Full transcripts are in [`docs/results/`](docs/results/).

---

## Project layout

```
mini-courier-planner/
├── main.py                  CLI entry point, prints the phase-by-phase report
├── performance.py           Phase 4 benchmark harness -> CSV + 3 charts
├── visualize.py             draws the city graph and the planned route
├── requirements.txt
├── courier/                 the package (all algorithm code)
│   ├── models.py            Parcel, DeliveryPoint, Graph, result containers
│   ├── data_gen.py          seeded synthetic city + CSV save/load
│   ├── sorting.py           merge sort, insertion sort, stability helpers
│   ├── knapsack.py          0/1 DP, greedy benchmark, brute-force oracle
│   ├── graph_algo.py        Dijkstra, all-pairs matrix, NN TSP, 2-opt
│   └── pipeline.py          sort -> pack -> route orchestration + ETA check
├── data/                    four ready-made datasets (CSV)
├── docs/
│   ├── project_report.md    phase-wise report (Phases 1-5)
│   ├── algorithm_notes.md   pseudocode, traces, complexity derivations
│   ├── viva_qa.md           expected questions + answers
│   └── results/             runtime.csv, 3 charts, console transcripts
├── screenshots/             route_map.png, route_map_large.png
└── tests/test_suite.py      40 checks against independent oracles
```

---

## Datasets

Four reproducible datasets ship in `data/` (each is 4 CSV files:
points, edges, parcels, meta).

| Tag | Points | Roads | Parcels | Use |
|---|---|---|---|---|
| `tiny_6` | 6 | 7 | 8 | hand-trace in the viva |
| `small_12` | 12 | 15 | 20 | quick sanity run |
| `demo_20` | 20 | 26 | 40 | main demonstration |
| `large_60` | 60 | 80 | 140 | performance comparison |

CSV schemas:

```csv
# points.csv
id,name,x,y,is_depot
D0,Central Depot,50.0,50.0,1

# edges.csv  (undirected, travel time in minutes)
source,destination,minutes
D0,C8,12

# parcels.csv
id,weight,value,deadline,priority,destination
P001,3.4,180,2.5,3,C8
```

You can point the planner at your own files:

```bash
python main.py --dataset my_folder --tag mycity --capacity 55
```

---

## Command reference

```bash
python main.py --points 40 --parcels 80 --capacity 55 --seed 7
python main.py --no-2opt              # show raw nearest neighbour instead
python main.py --no-dp-table          # shorter output
python main.py --save-demo            # regenerate the CSVs in data/
python main.py --dataset data --tag large_60 --capacity 60
python performance.py --max-points 120 --repeats 5
python visualize.py --dataset data --tag large_60 --capacity 60 --name big.png
```

---

## Key findings (Phase 4)

Measured on the sandbox CPU, median of 3 runs, sizes 8 → 100 city points:

- **Merge sort vs insertion sort.** Input grew 12.5× (16 → 200 parcels).
  Insertion sort's runtime grew **106×** (clearly quadratic); merge sort's
  grew **10×** (n log n). Crossover is around 25–30 parcels — exactly where
  O(n²) starts to lose.
- **Knapsack DP vs greedy.** DP is never worse and is better by up to
  Rs.74 on the demo dataset. DP costs ~4× more time than greedy but the
  absolute cost is ~3 ms for 200 parcels, which is free in practice.
- **2-opt over nearest neighbour.** Saves **17%** of total route length at
  100 points (310 → 257 min) for roughly 1.3× the runtime. On small
  instances it often finds nothing to fix, which is expected.
- **Where time goes.** The full pipeline is dominated by the Dijkstra
  all-pairs matrix and the TSP heuristic once the stop count passes ~20.
  Merge sort stays under 1% of total runtime throughout.

Charts: `docs/results/chart1_sorting.png`, `chart2_stages.png`,
`chart3_route_quality.png`. Raw numbers: `docs/results/runtime.csv`.

---

## Verification

`python tests/test_suite.py` runs 40 checks, and every algorithm is compared
against an **independent oracle** rather than itself:

- merge sort vs Python's `sorted()`, plus an explicit stability test
- knapsack DP vs exhaustive **2ⁿ brute force** on multiple random instances
- Dijkstra vs path-length arithmetic and the triangle inequality
- 2-opt vs "never longer than the input tour" and stop-set preservation
- end-to-end invariants (capacity respected, route closed, ETA row count)

Current status: **all 40 checks pass**.

---

## Notes on the design decisions

A few choices are deliberate and worth defending in the viva:

- **Merge sort, not `sorted()`.** Timsort is faster in practice, but the
  assignment asks for an implemented algorithm. Merge sort guarantees
  O(n log n) and is stable; insertion sort is kept as the baseline that
  proves the asymptotic claim empirically.
- **Deadline first, priority second.** A courier is judged on promises kept.
  Priority only breaks ties, so a premium parcel cannot jump ahead of one
  that is about to be late.
- **Integer-scaled knapsack.** Weights carry one decimal, so the DP runs on
  units of 0.1 kg. This keeps the table small without losing precision.
- **Dijkstra per source, not Floyd–Warshall.** Only the depot and the loaded
  stops need rows in the matrix, so n × Dijkstra beats O(V³) as soon as the
  city outgrows the stop list.
- **Approximate TSP, deliberately.** Exact TSP is O(n!) (Held–Karp
  O(n²2ⁿ)). A 25-stop route would take longer than the delivery itself, so
  a fast heuristic that lands within a few percent is the right engineering
  trade-off.
- **The road-time clamp bug is fixed, not hidden.** An early version capped
  every road at 40 minutes, which made distant stops artificially cheap and
  produced visibly silly tours. Removing the upper clamp shortened the demo
  route from 203 to 156 minutes. The comment in `data_gen.py` records why.

---

## Submission checklist (Phases 1–5)

| Phase | Requirement | Where |
|---|---|---|
| 1 | Problem design, data model, algorithm selection | `docs/project_report.md` §1, `courier/models.py` |
| 2 | Sorting + DP evidence, selected parcels, packing plan | `docs/project_report.md` §2, CLI output |
| 3 | Graph, shortest paths, route sequence, route length | `docs/project_report.md` §3, `screenshots/route_map.png` |
| 4 | Test cases, runtime chart, optimisation comments | `docs/project_report.md` §4, `docs/results/` |
| 5 | Report, output traces, screenshots, execution steps | `docs/project_report.md` §5, this README |

---

*Built as an individual capstone submission. All algorithm code is original.*
