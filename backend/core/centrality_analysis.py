"""
DormWise Centrality Analysis
Identifies thermal hotspots and key rooms using graph centrality measures.
"""

import networkx as nx
import numpy as np
from backend.core.graph_builder import HostelGraph


class CentralityAnalyzer:
    """
    Computes multiple centrality metrics to identify:
    - Thermal bridges (betweenness)
    - Most-connected rooms (degree)
    - Fastest heat-spreading rooms (closeness)
    - Most influential rooms (eigenvector)
    """

    def __init__(self, graph: nx.Graph, hostel_id: str = ""):
        self.G = graph
        self.hostel_id = hostel_id
        self._scores = {}

    def compute_all(self) -> dict:
        """Compute all centrality metrics."""
        print(f"Computing centrality for {self.hostel_id}...")

        # Betweenness — rooms on most shortest paths (thermal bridges)
        self._scores["betweenness"] = nx.betweenness_centrality(
            self.G, weight="weight", normalized=True
        )

        # Degree — most thermally connected rooms
        deg = dict(self.G.degree())
        max_deg = max(deg.values()) if deg else 1
        self._scores["degree"] = {k: v / max_deg for k, v in deg.items()}

        # Closeness — rooms that can spread heat fastest
        self._scores["closeness"] = nx.closeness_centrality(self.G, distance="weight")

        # Eigenvector — rooms connected to other high-influence rooms
        try:
            self._scores["eigenvector"] = nx.eigenvector_centrality(
                self.G, weight="weight", max_iter=1000
            )
        except nx.PowerIterationFailedConvergence:
            self._scores["eigenvector"] = {n: 0.0 for n in self.G.nodes}

        # Composite score = weighted average
        self._scores["composite"] = {}
        for node in self.G.nodes:
            self._scores["composite"][node] = round(
                0.35 * self._scores["betweenness"].get(node, 0)
                + 0.25 * self._scores["degree"].get(node, 0)
                + 0.25 * self._scores["closeness"].get(node, 0)
                + 0.15 * self._scores["eigenvector"].get(node, 0),
                4
            )

        return self._scores

    def get_top_hotspots(self, n: int = 10) -> list[dict]:
        """Returns top N rooms by composite centrality (thermal hotspots)."""
        if not self._scores:
            self.compute_all()

        composite = self._scores["composite"]
        sorted_rooms = sorted(composite.items(), key=lambda x: x[1], reverse=True)[:n]

        results = []
        for room_id, score in sorted_rooms:
            node_data = self.G.nodes[room_id]
            results.append({
                "room_id": room_id,
                "composite_score": score,
                "betweenness": round(self._scores["betweenness"].get(room_id, 0), 4),
                "degree": round(self._scores["degree"].get(room_id, 0), 4),
                "closeness": round(self._scores["closeness"].get(room_id, 0), 4),
                "eigenvector": round(self._scores["eigenvector"].get(room_id, 0), 4),
                "base_temp": node_data.get("base_temp", 0),
                "thermal_load": node_data.get("thermal_load", 0),
                "floor": node_data.get("floor", 0),
                "recommendation": self._get_recommendation(score, node_data)
            })
        return results

    def _get_recommendation(self, score: float, node_data: dict) -> str:
        temp = node_data.get("base_temp", 28)
        if score > 0.6:
            return "PRIORITY: Install additional ventilation or speed regulator"
        elif score > 0.4:
            return "HIGH: Schedule frequent fan checks; consider exhaust fan"
        elif score > 0.2:
            return "MEDIUM: Monitor temperature; optimise fan scheduling"
        else:
            return "LOW: Standard monitoring sufficient"

    def get_floor_heatmap(self) -> dict:
        """Aggregate centrality by floor for heatmap visualization."""
        if not self._scores:
            self.compute_all()

        by_floor = {}
        for node in self.G.nodes:
            floor = self.G.nodes[node].get("floor", 0)
            score = self._scores["composite"].get(node, 0)
            by_floor.setdefault(floor, []).append(score)

        return {
            floor: {
                "avg_score": round(np.mean(scores), 4),
                "max_score": round(max(scores), 4),
                "room_count": len(scores)
            }
            for floor, scores in by_floor.items()
        }

    def to_json(self) -> dict:
        if not self._scores:
            self.compute_all()
        return {
            "hostel": self.hostel_id,
            "top_hotspots": self.get_top_hotspots(10),
            "floor_heatmap": self.get_floor_heatmap(),
            "all_scores": {
                node: {
                    "composite": self._scores["composite"][node],
                    "betweenness": round(self._scores["betweenness"][node], 4),
                    "degree": round(self._scores["degree"][node], 4),
                    "closeness": round(self._scores["closeness"][node], 4),
                }
                for node in self.G.nodes
            }
        }


if __name__ == "__main__":
    for hostel_id in ["H1", "H2", "H3"]:
        try:
            hg = HostelGraph(hostel_id)
            analyzer = CentralityAnalyzer(hg.get_graph(), hostel_id)
            hotspots = analyzer.get_top_hotspots(5)
            print(f"\n=== {hostel_id} Top 5 Hotspots ===")
            for h in hotspots:
                print(f"  {h['room_id']}: score={h['composite_score']} | {h['recommendation']}")
        except FileNotFoundError:
            print(f"{hostel_id}: Run data_generator.py first")
