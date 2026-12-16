import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from shapely.geometry import LineString, box
from neighborhood_rule_lengths import neighborhood_summaries, per_1000


def area(name, geom, population=100):
    return dict(
        cluster_id=name,
        cluster=name,
        neighborhood_names=name,
        residents_2020=population,
        geometry=geom,
    )


def line(a, b, category="permitted_with_conditions", side="left"):
    return {
        "key": ("face", "route", side),
        "category": category,
        "geometry": LineString([a, b]),
    }


class NeighborhoodRuleLengthTests(unittest.TestCase):
    def test_clip_length_and_normalize_by_residents(self):
        results, audit = neighborhood_summaries(
            [line((0, 0), (100, 0))],
            [area("A", box(-1, -1, 50, 1), 100), area("B", box(50, -1, 101, 1), 200)],
        )
        self.assertAlmostEqual(results[0]["combined_unique_length_m"], 50)
        self.assertAlmostEqual(results[0]["combined_metres_per_1000"], 500)
        self.assertAlmostEqual(results[1]["combined_metres_per_1000"], 250)
        self.assertAlmostEqual(audit["combined_length_residual_m"], 0)

    def test_duplicate_rules_are_removed_before_neighborhood_allocation(self):
        results, audit = neighborhood_summaries(
            [line((0, 0), (100, 0)), line((0, 0), (100, 0), "scheduled_restriction")],
            [area("A", box(-1, -1, 101, 1))],
        )
        self.assertAlmostEqual(results[0]["combined_unique_length_m"], 100)

    def test_shared_boundary_and_outside_count_once(self):
        results, audit = neighborhood_summaries(
            [line((0, -10), (0, 110))],
            [area("A", box(-1, 0, 0, 100)), area("B", box(0, 0, 1, 100))],
        )
        self.assertAlmostEqual(sum(n["combined_unique_length_m"] for n in results), 100)
        self.assertAlmostEqual(audit["unassigned_combined_length_m"], 20)
        self.assertAlmostEqual(audit["combined_length_residual_m"], 0)

    def test_no_population_is_missing_ratio_not_infinity(self):
        self.assertIsNone(per_1000(100, 0))
        self.assertIsNone(per_1000(100, None))

    def test_prohibited_overlap_is_allocated_separately(self):
        results, _ = neighborhood_summaries(
            [line((0, 0), (100, 0)), line((50, 0), (100, 0), "prohibited")],
            [area("A", box(-1, -1, 101, 1))],
        )
        self.assertAlmostEqual(
            results[0]["selected_length_without_blocked_overlap_m"], 50
        )
        self.assertAlmostEqual(
            results[0]["without_blocked_overlap_metres_per_1000"], 500
        )


if __name__ == "__main__":
    unittest.main()
