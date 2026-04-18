"""
DormWise Flask REST API
Serves graph data, MST results, centrality, clusters, and occupancy predictions.
"""

import json
import os
import sys
from flask import Flask, jsonify, request
from flask_cors import CORS

# Allow imports from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from backend.core.graph_builder import HostelGraph, CampusGraph
from backend.core.mst_engine import MSTEngine
from backend.core.centrality_analysis import CentralityAnalyzer
from backend.core.thermal_clustering import ThermalClusterer
from backend.models.occupancy_predictor import OccupancyPredictor

app = Flask(__name__)
CORS(app)

# ─── Global Instances (loaded once on startup) ────────────────────────────────

_cache = {}

def get_hostel_resources(hostel_id: str):
    """Load and cache hostel graph + derived data."""
    if hostel_id in _cache:
        return _cache[hostel_id]

    try:
        hg = HostelGraph(hostel_id)
        G = hg.get_graph()
        mst_engine = MSTEngine(G, hostel_id)
        mst = mst_engine.compute_kruskal()
        centrality = CentralityAnalyzer(G, hostel_id)
        centrality.compute_all()
        clusterer = ThermalClusterer(G, mst, hostel_id)
        clusterer.cluster_by_mst_components()

        _cache[hostel_id] = {
            "graph": hg,
            "mst_engine": mst_engine,
            "centrality": centrality,
            "clusterer": clusterer,
        }
        return _cache[hostel_id]
    except FileNotFoundError as e:
        return None


predictor = OccupancyPredictor()
predictor.train()


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return jsonify({
        "system": "DormWise HVAC Optimization API",
        "version": "1.0.0",
        "hostels": ["H1", "H2", "H3"],
        "endpoints": [
            "/api/graph/<hostel_id>",
            "/api/mst/<hostel_id>",
            "/api/centrality/<hostel_id>",
            "/api/clusters/<hostel_id>",
            "/api/occupancy/<hostel_id>",
            "/api/energy/summary",
            "/api/campus/overview"
        ]
    })


@app.route("/api/graph/<hostel_id>")
def get_graph(hostel_id: str):
    res = get_hostel_resources(hostel_id.upper())
    if not res:
        return jsonify({"error": f"Data for {hostel_id} not found. Run data_generator.py first."}), 404
    return jsonify(res["graph"].to_json())


@app.route("/api/mst/<hostel_id>")
def get_mst(hostel_id: str):
    res = get_hostel_resources(hostel_id.upper())
    if not res:
        return jsonify({"error": "Data not found"}), 404
    return jsonify(res["mst_engine"].to_json())


@app.route("/api/centrality/<hostel_id>")
def get_centrality(hostel_id: str):
    res = get_hostel_resources(hostel_id.upper())
    if not res:
        return jsonify({"error": "Data not found"}), 404
    return jsonify(res["centrality"].to_json())


@app.route("/api/clusters/<hostel_id>")
def get_clusters(hostel_id: str):
    res = get_hostel_resources(hostel_id.upper())
    if not res:
        return jsonify({"error": "Data not found"}), 404
    return jsonify(res["clusterer"].to_json())


@app.route("/api/occupancy/<hostel_id>")
def get_occupancy(hostel_id: str):
    day = request.args.get("day", "Monday")
    forecast = predictor.get_energy_forecast(hostel_id.upper(), day)
    return jsonify({
        "hostel": hostel_id.upper(),
        "day": day,
        "forecast": forecast,
        "model_metrics": predictor.metrics
    })


@app.route("/api/energy/summary")
def get_energy_summary():
    day = request.args.get("day", "Monday")
    summary = {}
    total_kwh = 0
    total_waste = 0

    for hostel_id in ["H1", "H2", "H3"]:
        forecast = predictor.get_energy_forecast(hostel_id, day)
        kwh = round(sum(f["energy_kwh"] for f in forecast), 3)
        waste = round(sum(f["waste_kwh"] for f in forecast), 3)
        total_kwh += kwh
        total_waste += waste

        summary[hostel_id] = {
            "total_kwh": kwh,
            "wasted_kwh": waste,
            "efficiency_pct": round((1 - waste / kwh) * 100, 1) if kwh > 0 else 0,
            "peak_hour": max(forecast, key=lambda x: x["energy_kwh"])["label"],
        }

    summary["campus_total"] = {
        "total_kwh": round(total_kwh, 3),
        "total_waste_kwh": round(total_waste, 3),
        "campus_efficiency_pct": round((1 - total_waste / total_kwh) * 100, 1) if total_kwh > 0 else 0
    }
    return jsonify(summary)


@app.route("/api/campus/overview")
def get_campus_overview():
    overview = {
        "hostels": {},
        "total_rooms": 0,
        "total_fans": 0,
        "total_students": 0
    }
    for hostel_id in ["H1", "H2", "H3"]:
        res = get_hostel_resources(hostel_id)
        if res:
            stats = res["graph"].get_stats()
            hotspots = res["centrality"].get_top_hotspots(3)
            overview["hostels"][hostel_id] = {
                "graph_stats": stats,
                "mst_stats": res["mst_engine"].get_mst_stats(),
                "top_hotspots": hotspots[:3],
            }
            overview["total_rooms"] += stats["nodes"]
            overview["total_fans"] += sum(
                res["graph"].G.nodes[n].get("fans", 0)
                for n in res["graph"].G.nodes
            )
    return jsonify(overview)


# ─── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
