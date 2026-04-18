"""
DormWise Thermal Clustering
Groups thermally similar rooms into zones using MST community detection.
"""

import networkx as nx
import numpy as np
from collections import defaultdict
from backend.core.graph_builder import HostelGraph
from backend.core.mst_engine import MSTEngine


class ThermalClusterer:
    """
    Clusters hostel rooms into thermal zones using:
    1. MST-based community detection (Girvan-Newman on MST)
    2. Temperature-similarity grouping
    """

    def __init__(self, graph: nx.Graph, mst: nx.Graph, hostel_id: str = ""):
        self.G = graph
        self.mst = mst
        self.hostel_id = hostel_id
        self.clusters: dict[str, list[str]] = {}

    def cluster_by_mst_components(self, n_clusters: int = 4) -> dict:
        """
        Remove the heaviest MST edges iteratively to split into n clusters.
        Each connected component = one thermal zone.
        """
        mst_copy = self.mst.copy()

        # Sort MST edges by weight descending
        edges_by_weight = sorted(
            mst_copy.edges(data=True),
            key=lambda x: x[2]["weight"],
            reverse=True
        )

        # Remove top (n_clusters - 1) heaviest edges to get n clusters
        cuts = min(n_clusters - 1, len(edges_by_weight))
        for i in range(cuts):
            u, v, _ = edges_by_weight[i]
            if mst_copy.has_edge(u, v):
                mst_copy.remove_edge(u, v)

        # Each component = a cluster
        components = list(nx.connected_components(mst_copy))
        self.clusters = {
            f"Zone_{i+1}": list(comp)
            for i, comp in enumerate(sorted(components, key=len, reverse=True))
        }
        return self.clusters

    def get_cluster_stats(self) -> list[dict]:
        """Returns stats per cluster."""
        if not self.clusters:
            self.cluster_by_mst_components()

        stats = []
        for zone_id, room_ids in self.clusters.items():
            temps = [self.G.nodes[r].get("base_temp", 28) for r in room_ids if r in self.G.nodes]
            loads = [self.G.nodes[r].get("thermal_load", 0) for r in room_ids if r in self.G.nodes]
            fans = [self.G.nodes[r].get("fans", 0) for r in room_ids if r in self.G.nodes]
            floors = list(set(self.G.nodes[r].get("floor", 0) for r in room_ids if r in self.G.nodes))

            avg_temp = round(np.mean(temps), 2) if temps else 0
            load_variance = round(np.var(loads), 3) if loads else 0
            efficiency = round(max(0, 1 - load_variance / 20), 3)

            stats.append({
                "zone_id": zone_id,
                "room_count": len(room_ids),
                "floors": sorted(floors),
                "avg_temp": avg_temp,
                "max_temp": round(max(temps), 2) if temps else 0,
                "min_temp": round(min(temps), 2) if temps else 0,
                "avg_thermal_load": round(np.mean(loads), 2) if loads else 0,
                "load_variance": load_variance,
                "total_fans": sum(fans),
                "cluster_efficiency": efficiency,
                "regulation_strategy": self._get_strategy(avg_temp, efficiency),
                "rooms": room_ids
            })

        return sorted(stats, key=lambda x: x["avg_temp"], reverse=True)

    def _get_strategy(self, avg_temp: float, efficiency: float) -> str:
        if avg_temp > 31:
            return "MAX_VENTILATION: Run all fans at full speed"
        elif avg_temp > 29.5:
            return "HIGH_VENTILATION: Run fans at 80% + open windows"
        elif avg_temp > 28:
            return "MODERATE: Fan scheduling based on occupancy"
        else:
            return "LOW: Minimal fan usage; natural ventilation preferred"

    def to_json(self) -> dict:
        return {
            "hostel": self.hostel_id,
            "n_clusters": len(self.clusters),
            "cluster_stats": self.get_cluster_stats()
        }


if __name__ == "__main__":
    for hostel_id in ["H1", "H2", "H3"]:
        try:
            hg = HostelGraph(hostel_id)
            G = hg.get_graph()
            engine = MSTEngine(G, hostel_id)
            mst = engine.compute_kruskal()
            clusterer = ThermalClusterer(G, mst, hostel_id)
            stats = clusterer.get_cluster_stats()
            print(f"\n=== {hostel_id} Thermal Clusters ===")
            for s in stats:
                print(f"  {s['zone_id']}: {s['room_count']} rooms | avg_temp={s['avg_temp']}°C | {s['regulation_strategy'][:30]}...")
        except FileNotFoundError:
            print(f"{hostel_id}: Run data_generator.py first")
