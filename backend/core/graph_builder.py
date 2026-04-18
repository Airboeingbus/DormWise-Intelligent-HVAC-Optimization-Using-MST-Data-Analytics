"""
DormWise Graph Builder
Constructs NetworkX graphs from hostel room data.
"""

import json
import networkx as nx
import numpy as np
from pathlib import Path


class HostelGraph:
    """Builds and manages the room graph for a single hostel."""

    def __init__(self, hostel_id: str, data_path: str = "data/processed"):
        self.hostel_id = hostel_id
        self.data_path = Path(data_path)
        self.G = nx.Graph()
        self.raw_data = None
        self._load()

    def _load(self):
        path = self.data_path / f"{self.hostel_id}_graph.json"
        if not path.exists():
            raise FileNotFoundError(
                f"Graph data not found: {path}. Run data_generator.py first."
            )
        with open(path) as f:
            self.raw_data = json.load(f)
        self._build_graph()

    def _build_graph(self):
        # Add nodes
        for room in self.raw_data["rooms"]:
            self.G.add_node(
                room["room_id"],
                hostel=room["hostel"],
                floor=room["floor"],
                capacity=room["capacity"],
                occupants=room["current_occupants"],
                base_temp=room["base_temperature"],
                fans=room["fans"],
                thermal_load=room["thermal_load_index"],
                is_corner=room["is_corner_room"],
                position=room["position_in_corridor"],
            )

        # Add edges
        for edge in self.raw_data["edges"]:
            self.G.add_edge(
                edge["source"],
                edge["target"],
                weight=edge["weight"],
                temp_diff=edge["temp_diff"],
                distance=edge["distance"],
                edge_type=edge["edge_type"]
            )

    def get_graph(self) -> nx.Graph:
        return self.G

    def get_stats(self) -> dict:
        return {
            "nodes": self.G.number_of_nodes(),
            "edges": self.G.number_of_edges(),
            "avg_degree": round(np.mean([d for _, d in self.G.degree()]), 2),
            "density": round(nx.density(self.G), 4),
            "is_connected": nx.is_connected(self.G),
            "components": nx.number_connected_components(self.G)
        }

    def to_json(self) -> dict:
        nodes = [
            {"id": n, **self.G.nodes[n]}
            for n in self.G.nodes
        ]
        edges = [
            {"source": u, "target": v, **self.G.edges[u, v]}
            for u, v in self.G.edges
        ]
        return {"nodes": nodes, "edges": edges, "stats": self.get_stats()}


class CampusGraph:
    """Builds the combined campus-wide graph across all hostels."""

    def __init__(self, data_path: str = "data/processed"):
        self.data_path = Path(data_path)
        self.G = nx.Graph()
        self.hostel_graphs = {}
        self._load_all()

    def _load_all(self):
        for hostel_id in ["H1", "H2", "H3"]:
            try:
                hg = HostelGraph(hostel_id, self.data_path)
                self.hostel_graphs[hostel_id] = hg
                # Compose into campus graph
                self.G = nx.compose(self.G, hg.get_graph())
            except FileNotFoundError as e:
                print(f"Warning: {e}")

    def get_graph(self) -> nx.Graph:
        return self.G

    def get_campus_stats(self) -> dict:
        return {
            "total_nodes": self.G.number_of_nodes(),
            "total_edges": self.G.number_of_edges(),
            "hostels": {
                hid: hg.get_stats()
                for hid, hg in self.hostel_graphs.items()
            }
        }

    def to_json(self) -> dict:
        nodes = [{"id": n, **self.G.nodes[n]} for n in self.G.nodes]
        edges = [
            {"source": u, "target": v, **self.G.edges[u, v]}
            for u, v in self.G.edges
        ]
        return {
            "nodes": nodes,
            "edges": edges,
            "stats": self.get_campus_stats()
        }


if __name__ == "__main__":
    # Quick smoke test
    for hid in ["H1", "H2", "H3"]:
        try:
            hg = HostelGraph(hid)
            print(f"{hid}: {hg.get_stats()}")
        except FileNotFoundError:
            print(f"{hid}: Run data_generator.py first")
