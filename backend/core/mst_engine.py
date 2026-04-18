"""
DormWise MST Engine
Computes Minimum Spanning Tree using Kruskal's and Prim's algorithms.
Identifies optimal energy distribution backbone for each hostel.
"""

import networkx as nx
import numpy as np
from typing import Optional
from backend.core.graph_builder import HostelGraph, CampusGraph


class MSTEngine:
    """
    Computes MST for a hostel graph and derives energy insights.
    """

    def __init__(self, graph: nx.Graph, hostel_id: str = ""):
        self.G = graph
        self.hostel_id = hostel_id
        self.mst_kruskal: Optional[nx.Graph] = None
        self.mst_prim: Optional[nx.Graph] = None

    def compute_kruskal(self) -> nx.Graph:
        """Kruskal's MST — global minimum weight spanning tree."""
        self.mst_kruskal = nx.minimum_spanning_tree(self.G, algorithm="kruskal", weight="weight")
        return self.mst_kruskal

    def compute_prim(self) -> nx.Graph:
        """Prim's MST — greedy node-by-node expansion."""
        self.mst_prim = nx.minimum_spanning_tree(self.G, algorithm="prim", weight="weight")
        return self.mst_prim

    def get_mst_stats(self, mst: Optional[nx.Graph] = None) -> dict:
        if mst is None:
            mst = self.mst_kruskal or self.compute_kruskal()

        edge_weights = [d["weight"] for _, _, d in mst.edges(data=True)]
        return {
            "hostel": self.hostel_id,
            "mst_nodes": mst.number_of_nodes(),
            "mst_edges": mst.number_of_edges(),
            "total_mst_weight": round(sum(edge_weights), 3),
            "avg_edge_weight": round(np.mean(edge_weights), 3) if edge_weights else 0,
            "max_edge_weight": round(max(edge_weights), 3) if edge_weights else 0,
            "min_edge_weight": round(min(edge_weights), 3) if edge_weights else 0,
            "original_edges": self.G.number_of_edges(),
            "edges_pruned": self.G.number_of_edges() - mst.number_of_edges(),
            "pruning_ratio": round(
                1 - mst.number_of_edges() / max(self.G.number_of_edges(), 1), 3
            )
        }

    def get_thermal_backbone(self) -> list[dict]:
        """
        Returns the MST edges sorted by weight — these represent
        the minimum thermal-resistance connections (ideal energy paths).
        """
        mst = self.mst_kruskal or self.compute_kruskal()
        edges = []
        for u, v, data in sorted(mst.edges(data=True), key=lambda x: x[2]["weight"]):
            edges.append({
                "source": u,
                "target": v,
                "weight": data["weight"],
                "temp_diff": data.get("temp_diff", 0),
                "edge_type": data.get("edge_type", "unknown")
            })
        return edges

    def get_high_cost_edges(self, threshold_percentile: float = 75) -> list[dict]:
        """
        Edges NOT in MST but in original graph = thermally expensive connections.
        Used to identify problem corridors.
        """
        mst = self.mst_kruskal or self.compute_kruskal()
        mst_edge_set = set(mst.edges())

        non_mst = []
        for u, v, data in self.G.edges(data=True):
            if (u, v) not in mst_edge_set and (v, u) not in mst_edge_set:
                non_mst.append({
                    "source": u,
                    "target": v,
                    "weight": data["weight"],
                    "temp_diff": data.get("temp_diff", 0),
                    "classification": "high_cost_thermal_link"
                })

        # Filter by threshold
        if non_mst:
            weights = [e["weight"] for e in non_mst]
            threshold = np.percentile(weights, threshold_percentile)
            return [e for e in non_mst if e["weight"] >= threshold]
        return non_mst

    def to_json(self) -> dict:
        mst = self.mst_kruskal or self.compute_kruskal()
        nodes = [{"id": n, **mst.nodes[n]} for n in mst.nodes]
        edges = [
            {"source": u, "target": v, **mst.edges[u, v]}
            for u, v in mst.edges
        ]
        return {
            "hostel": self.hostel_id,
            "mst_nodes": nodes,
            "mst_edges": edges,
            "stats": self.get_mst_stats(mst),
            "backbone": self.get_thermal_backbone(),
            "high_cost_edges": self.get_high_cost_edges()
        }


def run_all_mst():
    """Run MST for all hostels and print summary."""
    for hostel_id in ["H1", "H2", "H3"]:
        try:
            hg = HostelGraph(hostel_id)
            engine = MSTEngine(hg.get_graph(), hostel_id)
            engine.compute_kruskal()
            stats = engine.get_mst_stats()
            print(f"\n{'='*40}")
            print(f"MST — {hostel_id}")
            for k, v in stats.items():
                print(f"  {k}: {v}")
        except FileNotFoundError:
            print(f"{hostel_id}: Run data_generator.py first")


if __name__ == "__main__":
    run_all_mst()
