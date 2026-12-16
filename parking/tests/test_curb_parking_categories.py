import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from curb_parking_categories import classify_zone, map_category


def zone(category="no_parking", **changes):
    z = {
        "normalized_rules": [
            {"category": category, "role": "rule", "conditions": [], "review_flags": []}
        ],
        "matched_active_sign_ids": ["a"],
        "unmatched_sign_tokens": [],
        "ambiguous_sign_tokens": [],
        "review_flags": [],
        "schedule": {
            "bands": [
                {
                    "status": "decoded",
                    "days_of_week": ["mon"],
                    "time_of_day_start": "07:00",
                    "time_of_day_end": "09:00",
                }
            ]
        },
    }
    z.update(changes)
    return z


class CurbParkingCategoriesTests(unittest.TestCase):
    def test_rush_hour_prohibition_does_not_become_permanent(self):
        result = classify_zone(zone())
        self.assertEqual(result["parking_category"], "prohibited")
        self.assertEqual(result["parking_timing"], "scheduled_hours")
        self.assertIsNone(result["permanently_unavailable"])

    def test_paid_rule_does_not_grant_current_permission(self):
        result = classify_zone(zone("paid_parking"))
        self.assertEqual(result["parking_category"], "permitted_with_conditions")
        self.assertIsNone(result["current_parking_permission"])

    def test_incomplete_attachment_is_unknown(self):
        self.assertEqual(
            classify_zone(zone("paid_parking", unmatched_sign_tokens=["missing"]))[
                "parking_category"
            ],
            "unknown",
        )

    def test_loading_prohibition_is_not_general_parking_prohibition(self):
        self.assertEqual(
            classify_zone(zone("no_loading"))["parking_category"], "unknown"
        )

    def test_reserved_is_not_general_public_parking(self):
        for category in [
            "accessible",
            "residents_only",
            "government",
            "loading",
            "bus_zone",
        ]:
            with self.subTest(category=category):
                self.assertEqual(
                    classify_zone(zone(category))["parking_category"],
                    "reserved_special_use",
                )

    def test_exception_remains_unresolved(self):
        self.assertEqual(
            classify_zone(zone(source_exception="Except Sunday"))["parking_category"],
            "unknown",
        )

    def test_conflicting_rule_types_are_not_arbitrarily_prioritized(self):
        z = zone()
        z["normalized_rules"].append(
            {
                "category": "paid_parking",
                "role": "rule",
                "conditions": [],
                "review_flags": [],
            }
        )
        self.assertEqual(classify_zone(z)["parking_category"], "unknown")

    def test_permit_exception_plaque_is_not_permission(self):
        z = zone("residential_permit")
        z["normalized_rules"][0]["role"] = "modifier"
        self.assertEqual(classify_zone(z)["parking_category"], "unknown")

    def test_snow_emergency_retains_event_condition(self):
        z = zone("snow_emergency")
        z["normalized_rules"][0]["conditions"] = ["snow emergency"]
        self.assertEqual(classify_zone(z)["parking_timing"], "conditional_schedule")

    def test_missing_schedule_is_not_all_week(self):
        self.assertEqual(
            classify_zone(zone(schedule={"bands": []}))["parking_timing"],
            "schedule_unresolved",
        )

    def test_map_does_not_color_rush_hour_as_all_week_prohibition(self):
        self.assertEqual(map_category(classify_zone(zone())), "scheduled_restriction")

    def test_map_retains_event_restriction(self):
        z = zone("snow_emergency")
        z["normalized_rules"][0]["conditions"] = ["snow emergency"]
        self.assertEqual(map_category(classify_zone(z)), "event_restriction")

    def test_map_unknown_schedule_cannot_be_all_week(self):
        self.assertEqual(
            map_category(classify_zone(zone(schedule={"bands": []}))), "unknown"
        )

    def test_map_all_week_requires_explicit_schedule(self):
        z = zone(
            schedule={
                "bands": [
                    {
                        "status": "decoded",
                        "all_day": True,
                        "days_of_week": [
                            "mon",
                            "tue",
                            "wed",
                            "thu",
                            "fri",
                            "sat",
                            "sun",
                        ],
                    }
                ]
            }
        )
        self.assertEqual(map_category(classify_zone(z)), "prohibited")


if __name__ == "__main__":
    unittest.main()
