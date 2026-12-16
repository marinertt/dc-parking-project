import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from shapely.geometry import box, mapping
from geography_rule_lengths import assign_block_population, attach_area_memberships


def block(key, polygon, population):
    return dict(
        properties=dict(GEOID=key, POP100=population), geometry=mapping(polygon)
    )


def area(key, polygon):
    return dict(cluster_id=key, geometry=polygon)


class GeographyPopulationTests(unittest.TestCase):
    def test_block_population_not_area_share_or_neighborhood_population(self):
        areas = [area("ward:1", box(0, 0, 10, 10)), area("ward:2", box(10, 0, 20, 10))]
        audit, ledger = assign_block_population(
            [block("a", box(1, 1, 3, 3), 120), block("b", box(12, 1, 19, 9), 450)],
            areas,
            lambda g: __import__("shapely").geometry.shape(g),
        )
        self.assertEqual([a["residents_2020"] for a in areas], [120, 450])
        self.assertEqual(audit["assigned_population_2020"], 570)

    def test_duplicate_blocks_do_not_inflate_denominator(self):
        areas = [area("anc:A", box(0, 0, 10, 10))]
        b = block("same", box(1, 1, 2, 2), 10)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            assign_block_population(
                [b, b], areas, lambda g: __import__("shapely").geometry.shape(g)
            )

    def test_populated_unassigned_block_is_a_failure(self):
        with self.assertRaisesRegex(ValueError, "outside geography"):
            assign_block_population(
                [block("a", box(20, 20, 21, 21), 100)],
                [area("A", box(0, 0, 10, 10))],
                lambda g: __import__("shapely").geometry.shape(g),
            )

    def test_boundary_tie_uses_one_area_and_records_method(self):
        areas = [area("A", box(0, 0, 10, 10)), area("B", box(10, 0, 20, 10))]
        audit, ledger = assign_block_population(
            [block("a", box(9, 1, 11, 2), 10)],
            areas,
            lambda g: __import__("shapely").geometry.shape(g),
        )
        self.assertEqual(sum(a["residents_2020"] for a in areas), 10)
        self.assertEqual(ledger[0]["method"], "largest_intersection_fallback")

    def test_crossing_zone_can_belong_to_both_areas(self):
        from shapely.geometry import LineString

        records = [
            dict(
                type="Feature",
                geometry=mapping(LineString([(0, 0), (20, 0)])),
                properties={},
            )
        ]
        areas = {
            "ward": [
                dict(
                    geometry=mapping(box(-1, -1, 10, 1)),
                    properties={"cluster_id": "ward:1"},
                ),
                dict(
                    geometry=mapping(box(10, -1, 21, 1)),
                    properties={"cluster_id": "ward:2"},
                ),
            ]
        }
        attach_area_memberships(records, areas)
        self.assertEqual(
            set(records[0]["properties"]["area_ids"]["ward"]), {"ward:1", "ward:2"}
        )

    def test_memberships_do_not_assume_anc_prefix_is_ward(self):
        from shapely.geometry import LineString

        records = [
            dict(
                type="Feature",
                geometry=mapping(LineString([(1, 1), (2, 1)])),
                properties={},
            )
        ]
        areas = {
            kind: [
                dict(geometry=mapping(box(0, 0, 3, 3)), properties={"cluster_id": key})
            ]
            for kind, key in [("ward", "ward:4"), ("anc", "anc:3G")]
        }
        attach_area_memberships(records, areas)
        self.assertEqual(
            records[0]["properties"]["area_ids"],
            {"ward": ["ward:4"], "anc": ["anc:3G"]},
        )


if __name__ == "__main__":
    unittest.main()
