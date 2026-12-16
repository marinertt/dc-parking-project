import json, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sign_rules import template, Domains, classify_row


class SignRulesTests(unittest.TestCase):
    def test_loading_prohibition_is_not_permission(self):
        rule = template("x", "COMMERCIAL LOADING PROHIBITED", "LZ")
        self.assertEqual(rule["cds_activity"], "no loading")

    def test_accessible_error_group(self):
        self.assertEqual(
            template("R7-8", "RESERVED PARKING FOR DISABLED", "ERROR")["category"],
            "accessible",
        )

    def test_standing_does_not_become_stopping(self):
        rule = template("x", "NO STANDING OR PARKING ANYTIME", "NS")
        self.assertEqual(rule["category"], "no_standing")
        self.assertIsNone(rule["cds_activity"])

    def test_ambiguous_abbreviation_stays_unknown(self):
        self.assertEqual(
            template("x", "PM WTP 12x18", "ERROR")["category"], "unresolved"
        )

    def test_conflicting_duration(self):
        class D:
            arrows = {}

            def band(self, *args):
                return {"raw": list(args), "status": "missing"}

        row = dict(
            SIGNCODE="x",
            SignDescription="15 MINUTE PARKING",
            PARKINGGROUP="Timed",
            SIGNTEXT="20 MINUTE PARKING",
        )
        rule = classify_row(row, D())
        self.assertIsNone(rule["max_stay_minutes"])
        self.assertIn("text_template_duration_conflict", rule["review_flags"])


if __name__ == "__main__":
    unittest.main()
