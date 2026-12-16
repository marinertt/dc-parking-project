from pathlib import Path
import sys, unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from shapely.geometry import LineString, GeometryCollection, box
from rule_sections import make_sections, selected


def zone(a, b, category="permitted_with_conditions", side="left"):
    return dict(
        zone_id=f"{a}-{b}-{category}-{side}",
        measure_from=a,
        measure_to=b,
        key=("face", "route", side),
        category=category,
        geometry=LineString([(a, 0), (b, 0)]),
    )


class RuleSectionTests(unittest.TestCase):
    def test_overlapping_rules_share_one_native_interval(self):
        sections, _, _, _ = make_sections(
            [zone(0, 100), zone(50, 150, "scheduled_restriction")], GeometryCollection()
        )
        self.assertAlmostEqual(sum(s["length_m"] for s in sections), 150)
        self.assertAlmostEqual(
            sum(s["length_m"] for s in sections if s["mask"] == 3), 50
        )
        self.assertTrue(all(0 < s["length_m"] <= 25 + 1e-8 for s in sections))

    def test_opposite_sides_remain_separate(self):
        sections, _, _, _ = make_sections(
            [zone(0, 100), zone(0, 100, side="right")], GeometryCollection()
        )
        self.assertAlmostEqual(sum(s["length_m"] for s in sections), 200)

    def test_excluded_middle_is_not_selectable(self):
        sections, _, _, _ = make_sections([zone(0, 100)], box(40, -1, 60, 1))
        self.assertAlmostEqual(sum(s["length_m"] for s in sections), 80)

    def test_reversed_source_measure_direction(self):
        sections, _, _, _ = make_sections([zone(100, 0)], GeometryCollection())
        self.assertAlmostEqual(sum(s["length_m"] for s in sections), 100)

    def test_no_rule_does_not_become_parking_permission(self):
        self.assertFalse(selected(16))
        self.assertTrue(selected(17))
        self.assertFalse(selected(17, exclude_blocked=True))
        self.assertTrue(selected(8))
        self.assertFalse(selected(8, choices=0))

    def test_invalid_measures_are_reported_not_invented(self):
        z = zone(0, 20)
        z["measure_to"] = 0
        s, stats, bad, _ = make_sections([z], GeometryCollection())
        self.assertEqual(s, [])
        self.assertEqual(stats["invalid_zones"], 1)
        self.assertEqual(bad[0]["reference_length_m"], 20)


if __name__ == "__main__":
    unittest.main()
