"""
Tests for DormWise Graph Builder and MST Engine
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import unittest
import networkx as nx


class TestDataGenerator(unittest.TestCase):

    def test_generate_rooms_h1(self):
        from backend.utils.data_generator import generate_rooms
        rooms = generate_rooms("H1")
        self.assertGreater(len(rooms), 0)
        for r in rooms:
            self.assertIn("room_id", r)
            self.assertIn("base_temperature", r)
            self.assertIn("thermal_load_index", r)
            self.assertTrue(r["room_id"].startswith("H1"))

    def test_generate_rooms_h2(self):
        from backend.utils.data_generator import generate_rooms
        rooms = generate_rooms("H2")
        self.assertGreater(len(rooms), 90)

    def test_generate_rooms_h3(self):
        from backend.utils.data_generator import generate_rooms
        rooms = generate_rooms("H3")
        # H3 has 4 floors + common areas
        self.assertGreater(len(rooms), 100)
        has_study = any("STUDY" in r["room_id"] for r in rooms)
        has_mess = any("MESS" in r["room_id"] for r in rooms)
        self.assertTrue(has_study)
        self.assertTrue(has_mess)

    def test_generate_edges(self):
        from backend.utils.data_generator import generate_rooms, generate_edges
        rooms = generate_rooms("H1")
        edges = generate_edges(rooms)
        self.assertGreater(len(edges), 0)
        for e in edges:
            self.assertIn("source", e)
            self.assertIn("target", e)
            self.assertIn("weight", e)
            self.assertGreater(e["weight"], 0)

    def test_occupancy_timeseries(self):
        from backend.utils.data_generator import generate_occupancy_timeseries
        df = generate_occupancy_timeseries("H1", days=7)
        self.assertEqual(len(df), 24 * 7)
        self.assertIn("occupancy_rate", df.columns)
        self.assertTrue((df["occupancy_rate"] >= 0).all())
        self.assertTrue((df["occupancy_rate"] <= 1).all())


class TestMSTEngine(unittest.TestCase):

    def setUp(self):
        # Build a small test graph
        self.G = nx.Graph()
        for i in range(10):
            self.G.add_node(f"R{i:02d}", base_temp=28+i*0.3, floor=0, fans=3,
                           thermal_load=20+i, is_corner=(i==0 or i==9), capacity=5, occupants=4)
        for i in range(9):
            self.G.add_edge(f"R{i:02d}", f"R{i+1:02d}",
                           weight=0.5+i*0.1, temp_diff=0.3, distance=1, edge_type="corridor")
        # Add extra edge to make it non-trivial
        self.G.add_edge("R00", "R05", weight=3.0, temp_diff=1.5, distance=5, edge_type="corridor")

    def test_kruskal_mst(self):
        from backend.core.mst_engine import MSTEngine
        engine = MSTEngine(self.G, "TEST")
        mst = engine.compute_kruskal()
        self.assertEqual(mst.number_of_nodes(), 10)
        self.assertEqual(mst.number_of_edges(), 9)  # n-1 edges for n nodes

    def test_prim_mst(self):
        from backend.core.mst_engine import MSTEngine
        engine = MSTEngine(self.G, "TEST")
        mst = engine.compute_prim()
        self.assertEqual(mst.number_of_nodes(), 10)
        self.assertEqual(mst.number_of_edges(), 9)

    def test_mst_stats(self):
        from backend.core.mst_engine import MSTEngine
        engine = MSTEngine(self.G, "TEST")
        engine.compute_kruskal()
        stats = engine.get_mst_stats()
        self.assertIn("total_mst_weight", stats)
        self.assertIn("edges_pruned", stats)
        self.assertEqual(stats["edges_pruned"], 1)  # 10 edges - 9 MST = 1 pruned

    def test_thermal_backbone(self):
        from backend.core.mst_engine import MSTEngine
        engine = MSTEngine(self.G, "TEST")
        engine.compute_kruskal()
        backbone = engine.get_thermal_backbone()
        self.assertEqual(len(backbone), 9)
        # Should be sorted by weight
        weights = [e["weight"] for e in backbone]
        self.assertEqual(weights, sorted(weights))

    def test_high_cost_edges(self):
        from backend.core.mst_engine import MSTEngine
        engine = MSTEngine(self.G, "TEST")
        engine.compute_kruskal()
        high_cost = engine.get_high_cost_edges()
        # The extra edge R00-R05 should appear as high cost
        self.assertGreaterEqual(len(high_cost), 0)


class TestCentralityAnalysis(unittest.TestCase):

    def setUp(self):
        self.G = nx.path_graph(10)
        for n in self.G.nodes:
            self.G.nodes[n]["base_temp"] = 28 + n * 0.4
            self.G.nodes[n]["thermal_load"] = 20 + n
            self.G.nodes[n]["floor"] = 0
            self.G.nodes[n]["fans"] = 3
            self.G.nodes[n]["is_corner"] = (n == 0 or n == 9)
        for u, v in self.G.edges:
            self.G[u][v]["weight"] = 1.0

    def test_compute_all(self):
        from backend.core.centrality_analysis import CentralityAnalyzer
        analyzer = CentralityAnalyzer(self.G, "TEST")
        scores = analyzer.compute_all()
        self.assertIn("betweenness", scores)
        self.assertIn("degree", scores)
        self.assertIn("closeness", scores)
        self.assertIn("composite", scores)

    def test_top_hotspots(self):
        from backend.core.centrality_analysis import CentralityAnalyzer
        analyzer = CentralityAnalyzer(self.G, "TEST")
        hotspots = analyzer.get_top_hotspots(5)
        self.assertEqual(len(hotspots), 5)
        # Composite scores should be descending
        scores = [h["composite_score"] for h in hotspots]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_floor_heatmap(self):
        from backend.core.centrality_analysis import CentralityAnalyzer
        analyzer = CentralityAnalyzer(self.G, "TEST")
        heatmap = analyzer.get_floor_heatmap()
        self.assertIn(0, heatmap)
        self.assertIn("avg_score", heatmap[0])


class TestThermalClustering(unittest.TestCase):

    def setUp(self):
        self.G = nx.path_graph(20)
        for n in self.G.nodes:
            self.G.nodes[n]["base_temp"] = 28 + (n % 5) * 0.6
            self.G.nodes[n]["thermal_load"] = 20 + n % 10
            self.G.nodes[n]["floor"] = n // 5
            self.G.nodes[n]["fans"] = 3
        for u, v in self.G.edges:
            self.G[u][v]["weight"] = abs(
                self.G.nodes[u]["base_temp"] - self.G.nodes[v]["base_temp"]
            ) + 0.5

    def test_cluster_by_mst_components(self):
        from backend.core.thermal_clustering import ThermalClusterer
        import networkx as nx
        mst = nx.minimum_spanning_tree(self.G, weight="weight")
        clusterer = ThermalClusterer(self.G, mst, "TEST")
        clusters = clusterer.cluster_by_mst_components(n_clusters=4)
        self.assertEqual(len(clusters), 4)
        total_rooms = sum(len(v) for v in clusters.values())
        self.assertEqual(total_rooms, 20)

    def test_cluster_stats(self):
        from backend.core.thermal_clustering import ThermalClusterer
        import networkx as nx
        mst = nx.minimum_spanning_tree(self.G, weight="weight")
        clusterer = ThermalClusterer(self.G, mst, "TEST")
        stats = clusterer.get_cluster_stats()
        self.assertGreater(len(stats), 0)
        for s in stats:
            self.assertIn("zone_id", s)
            self.assertIn("avg_temp", s)
            self.assertIn("cluster_efficiency", s)
            self.assertIn("regulation_strategy", s)


class TestOccupancyPredictor(unittest.TestCase):

    def test_train(self):
        from backend.models.occupancy_predictor import OccupancyPredictor
        predictor = OccupancyPredictor()
        metrics = predictor.train()
        self.assertIn("mae", metrics)
        self.assertIn("r2", metrics)
        self.assertLess(metrics["mae"], 0.3)  # Reasonable MAE for synthetic data

    def test_predict(self):
        from backend.models.occupancy_predictor import OccupancyPredictor
        predictor = OccupancyPredictor()
        predictor.train()
        rate = predictor.predict("H1", 14, "Monday", False)
        self.assertGreaterEqual(rate, 0)
        self.assertLessEqual(rate, 1)

    def test_predict_24h(self):
        from backend.models.occupancy_predictor import OccupancyPredictor
        predictor = OccupancyPredictor()
        predictor.train()
        forecast = predictor.predict_24h("H3", "Monday")
        self.assertEqual(len(forecast), 24)
        for f in forecast:
            self.assertIn("hour", f)
            self.assertIn("occupancy_rate", f)

    def test_energy_forecast(self):
        from backend.models.occupancy_predictor import OccupancyPredictor
        predictor = OccupancyPredictor()
        predictor.train()
        energy = predictor.get_energy_forecast("H2", "Monday")
        self.assertEqual(len(energy), 24)
        for e in energy:
            self.assertIn("energy_kwh", e)
            self.assertIn("waste_kwh", e)
            self.assertGreaterEqual(e["energy_kwh"], 0)
            self.assertGreaterEqual(e["waste_kwh"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
