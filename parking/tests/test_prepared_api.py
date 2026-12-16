from pathlib import Path
import sys, unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from export_prepared_api import resolve_side


class PreparedSideTests(unittest.TestCase):
    def sign(self):
        return {"route_id": "route", "blockface_key": "face"}

    def test_exact_zone_basis_without_stale_face_table(self):
        r = resolve_side(
            self.sign(),
            [],
            [dict(route_id="route", blockface_key="face", side="Left", zone_id="z")],
        )
        self.assertEqual(r["street_side"], "left")
        self.assertEqual(r["street_side_basis"], "matched_native_zone")

    def test_conflict_is_not_forced_to_one_side(self):
        r = resolve_side(
            self.sign(),
            [dict(ROUTEID="route", BLOCKFACEKEY="face", SIDE="Left")],
            [dict(route_id="route", blockface_key="face", side="right", zone_id="z")],
        )
        self.assertIsNone(r["street_side"])
        self.assertEqual(r["street_side_status"], "conflict")

    def test_wrong_route_cannot_resolve_side(self):
        r = resolve_side(
            self.sign(), [dict(ROUTEID="other", BLOCKFACEKEY="face", SIDE="Left")], []
        )
        self.assertIsNone(r["street_side"])
        self.assertIn(
            "native_blockface_route_scope_mismatch", r["street_side_review_flags"]
        )

    def test_numeric_side_and_arrow_are_not_used_as_route_side(self):
        r = resolve_side(dict(self.sign(), side_raw=1, arrow="Left"), [], [])
        self.assertIsNone(r["street_side"])
        self.assertEqual(r["street_side_status"], "unknown")

    def test_agreeing_native_sources_are_corroborated(self):
        r = resolve_side(
            self.sign(),
            [dict(ROUTEID="route", BLOCKFACEKEY="face", SIDE="Right")],
            [dict(route_id="route", blockface_key="face", side="right", zone_id="z")],
        )
        self.assertEqual(r["street_side_basis"], "agreeing_blockface_and_zone")
        self.assertEqual(r["curb_zone_ids"], ["z"])


if __name__ == "__main__":
    unittest.main()
