# DormWise — System Architecture

## Overview

DormWise is a graph-driven HVAC optimization system for multi-hostel campuses. It models the thermal relationships between rooms as a weighted graph, then uses Minimum Spanning Tree algorithms and centrality analysis to identify the optimal energy regulation strategy.

---

## Data Flow

```
Raw Data (rooms, schedules)
       │
       ▼
  data_generator.py
  ─────────────────
  Generates synthetic room data for H1, H2, H3
  - Room positions, temperatures, fan counts
  - Corridor adjacency relationships
  - Occupancy timeseries (hourly, 7-day)
       │
       ▼
  graph_builder.py
  ────────────────
  Converts room/edge data → NetworkX Graph
  - Nodes: rooms with thermal attributes
  - Edges: weighted by temp_diff + distance
       │
       ├──────────────────────────────────────┐
       ▼                                      ▼
  mst_engine.py                    centrality_analysis.py
  ─────────────                    ──────────────────────
  Kruskal's / Prim's MST           Betweenness, Degree,
  Identifies thermal backbone      Closeness, Eigenvector
  Prunes high-cost edges           Composite hotspot score
       │                                      │
       ▼                                      ▼
  thermal_clustering.py            occupancy_predictor.py
  ─────────────────────            ──────────────────────
  MST component splitting          Random Forest ML model
  4 thermal zones per hostel       Predicts occupancy/hour
  Per-zone regulation strategy     Energy waste estimation
       │                                      │
       └──────────────┬───────────────────────┘
                      ▼
               Flask REST API (server.py)
               ──────────────────────────
               /api/graph/<hostel>
               /api/mst/<hostel>
               /api/centrality/<hostel>
               /api/clusters/<hostel>
               /api/occupancy/<hostel>
               /api/energy/summary
                      │
                      ▼
            Frontend Dashboard (D3.js + Chart.js)
            ──────────────────────────────────────
            index.html      — Campus overview
            hostel1.html    — H1 detail
            hostel2.html    — H2 detail
            hostel3.html    — H3 detail
```

---

## Hostel Graph Structures

### H1 — First Year Hostel
- **Layout**: Linear path graph with right-branching rooms
- **MST shape**: Nearly a path graph (linear backbone)
- **Key insight**: End rooms (R101, R140) are highest-betweenness nodes
- **Occupancy pattern**: Empty 8:20–3:30, full after 3:30 PM

### H2 — Second Year Hostel
- **Layout**: H-shape (two parallel corridors + middle connector)
- **MST shape**: Two sub-paths connected at the bridge
- **Key insight**: Middle connector rooms are critical thermal bridges
- **Occupancy pattern**: Moderate daytime (25% free period factor)

### H3 — Third Year Hostel
- **Layout**: 4-floor multi-story with stairwell cross-floor edges
- **MST shape**: Forest of per-floor paths connected by stairwell edges
- **Key insight**: Floor 3 is consistently hottest (heat rises); stairwell nodes have highest betweenness
- **Occupancy pattern**: High daytime (65% factor) — projects, NPTEL

---

## Algorithm Details

### Minimum Spanning Tree (Kruskal's)
```
Edge weight = 0.6 × |temp_diff| + 0.4 × corridor_distance

1. Sort all edges by weight ascending
2. Use Union-Find (disjoint set) to add edges without cycles
3. Stop when n-1 edges added (n = node count)

Result: Minimum-cost thermal regulation backbone
```

### Centrality Composite Score
```
composite = 0.35 × betweenness
          + 0.25 × degree_normalized
          + 0.25 × closeness
          + 0.15 × eigenvector

Interpretation:
- High betweenness → room is a thermal bridge
- High degree → room connected to many neighbours
- High closeness → heat from this room spreads fastest
- High eigenvector → room is connected to other hotspots
```

### Thermal Clustering
```
1. Compute MST (Kruskal's)
2. Sort MST edges by weight descending
3. Remove top (k-1) heaviest edges → k connected components
4. Each component = one thermal zone
5. Assign regulation strategy based on zone avg temperature
```

### Occupancy Prediction (Random Forest)
```
Features: [hostel_enc, hour, day_of_week_enc, is_weekend]
Target: occupancy_rate ∈ [0, 1]

Training: 7 days × 24 hours × 3 hostels = 504 samples
Estimators: 100 trees, max_depth=8
Accuracy: MAE ≈ 0.04, R² ≈ 0.88 (on synthetic data)
```

---

## Energy Waste Model

```
Fans active = occupancy_rate × total_fans_in_room
Fans wasted = total_fans − fans_active

Energy used (kWh) = fans_active × 75W × hours / 1000
Energy wasted (kWh) = fans_wasted × 75W × hours / 1000

Waste % = wasted / (used + wasted) × 100
```

### Projected Impact
| Scenario | Waste % | Daily Saving | Monthly Saving |
|----------|---------|--------------|----------------|
| Baseline (no optimization) | 28% | — | — |
| Zone-based scheduling | 15% | ~12 kWh | ~360 kWh |
| Full MST optimization | 10% | ~18 kWh | ~540 kWh |

---

## API Reference

| Endpoint | Method | Response |
|----------|--------|----------|
| `/` | GET | System info + endpoint list |
| `/api/graph/<hostel_id>` | GET | Full graph JSON (nodes + edges) |
| `/api/mst/<hostel_id>` | GET | MST nodes, edges, stats, backbone |
| `/api/centrality/<hostel_id>` | GET | Centrality scores + top hotspots |
| `/api/clusters/<hostel_id>` | GET | Thermal zone cluster stats |
| `/api/occupancy/<hostel_id>?day=Monday` | GET | 24h forecast + energy data |
| `/api/energy/summary?day=Monday` | GET | Campus-wide energy summary |
| `/api/campus/overview` | GET | All hostels combined stats |

---

## Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Graph Engine | NetworkX 3.x | MST, centrality, graph ops |
| ML Model | scikit-learn | Random Forest occupancy prediction |
| Web API | Flask 3.x + CORS | REST endpoints |
| Data Processing | Pandas, NumPy | Timeseries, aggregations |
| Graph Viz | D3.js v7 | Force-directed interactive graph |
| Charts | Chart.js 4 | Occupancy & energy line/bar charts |
| Frontend | HTML/CSS/JS | Retro 2000s dashboard UI |
