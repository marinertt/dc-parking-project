"""Checks for duplicate service, distance decay, and directed walking access."""

import unittest
from build_heatmap import score, connections, match_road, R, COS
import math


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.routes = [dict(directions=["0", "1"]), dict(directions=["0", "1"])]
        self.locations = [
            dict(mode="bus", service=[[0, "0", [6]], [0, "1", [6]]]),
            dict(mode="bus", service=[[0, "0", [6]], [0, "1", [6]]]),
            dict(mode="rail", service=[[1, "0", [10]], [1, "1", [10]]]),
        ]

    def test_duplicate_stops_do_not_multiply_service(self):
        base = score(self.routes, self.locations, [[0, 0]], 0)
        duplicate = score(self.routes, self.locations, [[0, 0], [1, 0]], 0)
        self.assertEqual(base, duplicate)
        self.assertEqual(base[1:], (6, 1, 1))

    def test_distance_decay_and_cutoff(self):
        near = score(self.routes, self.locations, [[0, 0]], 0)
        far = score(self.routes, self.locations, [[0, 360]], 0)
        self.assertAlmostEqual(far[1], 6 / math.e, places=3)
        self.assertLess(far[0], near[0])
        self.assertEqual(
            score(self.routes, self.locations, [[0, 721]], 0), (0, 0, 0, 0)
        )

    def test_mode_and_route_count(self):
        bus = score(self.routes, self.locations, [[0, 0]], 0)
        both = score(self.routes, self.locations, [[0, 0], [2, 0]], 0)
        self.assertGreater(both[0], bus[0])
        self.assertEqual(both[3], 2)
        self.assertEqual(
            score(self.routes, self.locations, [[0, 0], [2, 0]], 0, mode="bus"), bus
        )

    def test_opposite_directions_are_not_extra_routes(self):
        one = [dict(mode="bus", service=[[0, "0", [6]]])]
        self.assertEqual(score(self.routes, one, [[0, 0]], 0)[1:], (3, 0.5, 1))


class NetworkTests(unittest.TestCase):
    def test_street_name_uses_block_measure_not_only_route_id(self):
        roads = [
            dict(FROMMEASURE=0, TOMEASURE=100, BLOCK_NAME="wrong block"),
            dict(FROMMEASURE=100, TOMEASURE=200, BLOCK_NAME="right block"),
        ]
        self.assertEqual(
            match_road(dict(MEAS_FROM=125, MEAS_TO=175), roads)["BLOCK_NAME"],
            "right block",
        )
        self.assertEqual(match_road(dict(MEAS_FROM=225, MEAS_TO=250), roads), {})

    def test_mid_edge_and_oneway_foot(self):
        def lon(x):
            return -77 + math.degrees(x / (R * COS))

        def face(x):
            return {"geometry": {"paths": [[[lon(x - 1), 38.9], [lon(x + 1), 38.9]]]}}

        edges = [
            (1, 2, (0, 0), (100, 0), 100, True, False),
            (2, 3, (100, 0), (200, 0), 100, True, False),
        ]
        reverse_graph = {2: [(1, 100)], 3: [(2, 100)]}

        def snap(p):
            x = p[0]
            edge = 0 if x < 100 else 1
            along = x - 100 * edge
            return edge, along, 100 - along, 0

        faces = [face(25), face(175)]
        locations = [
            dict(id="downstream", lon=lon(175), lat=38.9),
            dict(id="upstream", lon=lon(25), lat=38.9),
        ]
        status, links, unmatched = connections(
            reverse_graph, edges, snap, faces, locations
        )
        self.assertEqual(unmatched, [])
        self.assertAlmostEqual(dict(links[0])[0], 150, places=2)
        self.assertNotIn(1, dict(links[1]))
        self.assertAlmostEqual(dict(links[0])[1], 0, places=2)


if __name__ == "__main__":
    unittest.main()
