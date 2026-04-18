# 🏠 DormWise — Intelligent HVAC Optimization Using MST & Data Analytics

> A graph-driven energy optimization system that clusters thermally similar hostel rooms using Minimum Spanning Trees, centrality analysis, and predictive analytics to reduce HVAC/fan waste across multi-hostel dormitory campuses.

---

## 📌 Overview

DormWise models an entire hostel campus as a weighted graph where:
- **Nodes** = individual rooms, corridors, common areas
- **Edges** = thermal similarity + physical adjacency between rooms
- **MST** = identifies the minimum-cost energy distribution backbone
- **Centrality Analysis** = detects high-influence thermal nodes (hotspots)
- **Predictive Analytics** = forecasts occupancy & energy demand by time-of-day

The system covers **3 hostels** with distinct layouts and occupancy patterns:
| Hostel | Students | Layout | Floors | Notes |
|--------|----------|--------|--------|-------|
| H1 (1st Year) | ~500 | Linear, right-branching | 1 | Heavily occupied post 3:30 PM |
| H2 (2nd Year) | ~500 | H-shaped dual corridor | 1 | Moderate daytime occupancy |
| H3 (3rd Year) | ~500–700 | Multi-floor mixed | 4 | High daytime, projects/NPTEL |

---

## 🏗️ Architecture

```
DormWise/
├── backend/
│   ├── core/
│   │   ├── graph_builder.py        # Builds hostel graphs
│   │   ├── mst_engine.py           # Kruskal's & Prim's MST
│   │   ├── centrality_analysis.py  # Betweenness, degree, closeness
│   │   └── thermal_clustering.py   # Room cluster grouping
│   ├── api/
│   │   └── server.py               # Flask REST API
│   ├── models/
│   │   ├── occupancy_predictor.py  # ML-based occupancy model
│   │   └── energy_estimator.py     # Energy consumption estimator
│   └── utils/
│       ├── data_generator.py       # Synthetic hostel data generator
│       └── helpers.py              # Utility functions
├── frontend/
│   ├── index.html                  # Main dashboard
│   ├── hostel1.html                # H1 detail view
│   ├── hostel2.html                # H2 detail view
│   ├── hostel3.html                # H3 detail view
│   ├── css/
│   │   └── style.css               # Retro late-2000s styling
│   ├── js/
│   │   ├── dashboard.js            # Dashboard logic
│   │   ├── graph_viz.js            # Graph/MST visualizer
│   │   └── charts.js               # Energy charts
│   └── assets/
├── data/
│   ├── raw/                        # Raw room/sensor data
│   └── processed/                  # Graph JSON, MST results
├── docs/
│   └── architecture.md
├── tests/
│   └── test_graph.py
├── requirements.txt
├── run.py
└── README.md
```

---

## ⚙️ Core Algorithms

### 1. Graph Construction
- Rooms are nodes with attributes: `room_id`, `hostel`, `floor`, `capacity`, `occupancy_rate`, `thermal_load`
- Edges weighted by: `|temp_diff| + distance_factor + shared_wall_bonus`

### 2. Minimum Spanning Tree (MST)
- **Kruskal's Algorithm** for global MST across all rooms
- Identifies optimal energy distribution paths
- Reduces redundant thermal regulation zones

### 3. Centrality Analysis
- **Betweenness Centrality**: Rooms acting as thermal bridges
- **Degree Centrality**: Rooms with most thermal neighbors
- **Closeness Centrality**: Fastest thermal propagation nodes

### 4. Thermal Clustering
- Groups rooms into thermal zones using MST community detection
- Each cluster gets a shared regulation strategy

### 5. Occupancy Prediction
- Time-of-day + day-of-week features
- Per-hostel schedule modeling
- Output: predicted occupancy % per room per hour

---

## 🚀 Getting Started

### Prerequisites
```bash
python >= 3.9
pip install -r requirements.txt
```

### Install & Run
```bash
# If you already have this project locally, skip clone and just cd into it.
# Replace <your-username> with your GitHub username after you create the remote repo.
git clone https://github.com/<your-username>/DormWise-Intelligent-HVAC-Optimization-Using-MST-Data-Analytics.git
cd DormWise-Intelligent-HVAC-Optimization-Using-MST-Data-Analytics

pip install -r requirements.txt

# Generate synthetic data
python backend/utils/data_generator.py

# Start Flask API server
python run.py

# Open frontend
xdg-open frontend/index.html
```

### API Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/graph/<hostel_id>` | Get hostel graph data |
| GET | `/api/mst/<hostel_id>` | Get MST for hostel |
| GET | `/api/centrality/<hostel_id>` | Centrality scores |
| GET | `/api/clusters/<hostel_id>` | Thermal clusters |
| GET | `/api/occupancy/<hostel_id>` | Current occupancy prediction |
| GET | `/api/energy/summary` | Campus-wide energy summary |

---

## 📊 Key Metrics Tracked

- **Fan Utilization Rate** per room and cluster
- **Thermal Load Index** (occupancy × time × external temp)
- **MST Edge Weight** distribution
- **Energy Waste Score** = active fans in unoccupied rooms
- **Cluster Efficiency** = avg load variance within cluster

---

## 🧪 Tech Stack

| Layer | Technology |
|-------|-----------|
| Graph Engine | NetworkX (Python) |
| ML Model | scikit-learn (RandomForest) |
| API | Flask + Flask-CORS |
| Data | Pandas, NumPy |
| Visualization | D3.js (graph), Chart.js (charts) |
| Frontend | Vanilla HTML/CSS/JS (Retro 2000s UI) |

---

## 📈 Results & Impact

- Identified **top 10 thermal hotspot rooms** per hostel using centrality
- MST reduces graph complexity from O(n²) edges to O(n) backbone
- Predicted occupancy achieves **~85% accuracy** on synthetic data
- Estimated **15–30% reduction** in unnecessary fan runtime via zone-based control

---

## 👥 Contributors

Built as an academic project demonstrating real-world applications of:
- Graph Theory (MST, Centrality)
- Data Analytics & ML
- IoT-inspired Energy Systems

---

## 📄 License

MIT License — see `LICENSE` for details.
