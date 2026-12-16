import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from shapely.geometry import LineString
from curb_rule_lengths import summarize


def row(start, end, category="permitted_with_conditions", side="left", face="face"):
    return {
        "key": (face, "route", side),
        "category": category,
        "geometry": LineString([(start, 0), (end, 0)]),
    }


class CurbRuleLengthsTests(unittest.TestCase):
    def test_overlapping_selected_rules_are_not_added_twice(self):
        result = summarize(
            [row(0, 100), row(50, 150, "scheduled_restriction"), row(0, 100, "unknown")]
        )
        self.assertAlmostEqual(result["combined_unique_length_m"], 150)
        self.assertAlmostEqual(sum(result["category_lengths_m"].values()), 300)

    def test_opposite_street_faces_remain_separate(self):
        result = summarize([row(0, 100), row(0, 100, side="right")])
        self.assertAlmostEqual(result["combined_unique_length_m"], 200)

    def test_all_week_overlap_is_reported_without_becoming_selected(self):
        result = summarize([row(0, 100), row(50, 150, "prohibited")])
        self.assertAlmostEqual(result["combined_unique_length_m"], 100)
        self.assertAlmostEqual(result["overlap_with_all_week_or_reserved_m"], 50)
        self.assertAlmostEqual(result["selected_length_without_blocked_overlap_m"], 50)

    def test_reserved_and_all_week_alone_do_not_enter_combined_total(self):
        result = summarize(
            [row(0, 100, "prohibited"), row(0, 100, "reserved_special_use")]
        )
        self.assertEqual(result["combined_unique_length_m"], 0)

    def test_repeated_geometry_and_disjoint_sections(self):
        result = summarize(
            [row(0, 100), row(0, 100), row(200, 250, "event_restriction")]
        )
        self.assertAlmostEqual(result["combined_unique_length_m"], 150)


if __name__ == "__main__":
    unittest.main()
