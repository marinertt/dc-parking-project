import sys, unittest, math, json, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from analyze import quantity, rate
from export_site import export
from lengths import union_length, evidence, linear
from shapely.geometry import LineString, Point, GeometryCollection


class QuantityTests(unittest.TestCase):
    def test_missing_is_not_zero(self):
        self.assertEqual(quantity(None), ("missing", None))
        self.assertEqual(quantity(""), ("missing", None))
        self.assertEqual(quantity(0), ("zero", 0))

    def test_invalid_publisher_values_do_not_inflate_totals(self):
        for v in [-1, "unknown", 1.2, float("nan"), float("inf"), True]:
            self.assertEqual(quantity(v), ("invalid", None))

    def test_numeric_counts(self):
        self.assertEqual(quantity("12"), ("positive", 12))
        self.assertEqual(quantity(393), ("positive", 393))

    def test_undefined_rate_and_explicit_zero(self):
        self.assertIsNone(rate(None, 100))
        self.assertIsNone(rate(10, 0))
        self.assertIsNone(rate(10, None))
        self.assertEqual(rate(0, 100), 0)


class ImmutableReleaseTests(unittest.TestCase):
    def test_changed_manifest_cannot_replace_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            snapshot = base / "release"
            (snapshot / "results").mkdir(parents=True)
            manifest = {"snapshot_id": "release", "sources": []}
            (snapshot / "manifest.json").write_text(json.dumps(manifest))
            (snapshot / "results/verification.json").write_text(
                json.dumps({"snapshot_id": "release"})
            )
            target = base / "site/dc-transit/parking/snapshots/release"
            target.mkdir(parents=True)
            (target / "manifest.json").write_text("old manifest")
            with self.assertRaisesRegex(ValueError, "Immutable snapshot manifest"):
                export(snapshot, base / "site")
            self.assertEqual((target / "manifest.json").read_text(), "old manifest")

    def test_changed_results_cannot_replace_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            snapshot = base / "release"
            (snapshot / "results").mkdir(parents=True)
            content = json.dumps({"snapshot_id": "release", "sources": []})
            (snapshot / "manifest.json").write_text(content)
            (snapshot / "results/verification.json").write_text(
                json.dumps({"snapshot_id": "release"})
            )
            (snapshot / "results/cluster_kpis.csv").write_text("changed")
            target = base / "site/dc-transit/parking/snapshots/release"
            target.mkdir(parents=True)
            (target / "manifest.json").write_text(content)
            (target / "cluster_kpis.csv").write_text("old data")
            with self.assertRaisesRegex(ValueError, "Immutable snapshot result"):
                export(snapshot, base / "site")
            self.assertEqual((target / "cluster_kpis.csv").read_text(), "old data")


class CurbLengthTests(unittest.TestCase):
    def test_duplicate_source_geometry_counted_once(self):
        g = LineString([(0, 0), (10, 0)])
        self.assertAlmostEqual(union_length([g, g]), 10)

    def test_two_distinct_street_sides_both_count(self):
        left = LineString([(0, 0), (10, 0)])
        right = LineString([(0, 5), (10, 5)])
        self.assertAlmostEqual(union_length([left, right]), 20)

    def test_missing_quantity_does_not_hide_permit_curb(self):
        self.assertEqual(
            evidence({"RPP_ZONE": "6", "PARKING_SPACES": None}), "permit_zone"
        )
        self.assertEqual(
            evidence({"RPP_ZONE": "6", "PARKING_SPACES": 10}), "permit_zone"
        )

    def test_mixed_dimension_intersection_keeps_only_line(self):
        g = GeometryCollection([Point(0, 0), LineString([(0, 0), (10, 0)])])
        self.assertEqual(linear(g).geom_type, "LineString")
        self.assertAlmostEqual(linear(g).length, 10)


class AccessTests(unittest.TestCase):
    def test_crossing_preserves_outside_and_partitions_length(self):
        from access import split_access
        from shapely.geometry import box

        parts = split_access(
            LineString([(-5, 0), (15, 0)]),
            box(1, -2, 9, 2),
            box(0, -2, 10, 2).difference(box(1, -2, 9, 2)),
        )
        self.assertAlmostEqual(parts["candidate"].length, 10)
        self.assertAlmostEqual(parts["restricted"].length, 8)
        self.assertAlmostEqual(parts["access_review"].length, 2)
        self.assertAlmostEqual(sum(g.length for g in parts.values()), 20)

    def test_internal_curb_is_never_candidate(self):
        from access import split_access
        from shapely.geometry import box

        parts = split_access(
            LineString([(2, 0), (8, 0)]),
            box(1, -2, 9, 2),
            box(0, -2, 10, 2).difference(box(1, -2, 9, 2)),
        )
        self.assertTrue(parts["candidate"].is_empty)
        self.assertAlmostEqual(parts["restricted"].length, 6)


class HighwayEligibilityTests(unittest.TestCase):
    def test_named_highway_edges_are_excluded(self):
        from road_eligibility import is_highway

        for address in [
            "0 INTERSTATE 295 I BN E",
            "0 INTERSTATE 395 BN N",
            "0 INTERSTATE 66 BN W",
            "0 INTERSTATE 695 I BN S",
            "0 INTERSTATE 95 BN N",
            "0 ANACOSTIA FWY SE N",
            "0 WHITEHURST FWY NW S",
        ]:
            self.assertTrue(is_highway({"BLOCK_ADDRESS_COMBINED": address}))

    def test_normal_streets_and_parkway_names_are_not_blanket_excluded(self):
        from road_eligibility import is_highway

        for address in [
            "1200 4TH ST SW E",
            "5000 CHEVY CHASE PKWY NW E",
            "3400 WHITEHAVEN PKWY NW N",
            None,
        ]:
            self.assertFalse(is_highway({"BLOCK_ADDRESS_COMBINED": address}))


class WharfEligibilityTests(unittest.TestCase):
    def test_internal_wharf_curbs_are_excluded(self):
        from road_eligibility import is_wharf_internal

        for address in [
            "600 WHARF ST SW E",
            "900 WHARF ST SW S",
            "500 WATER ST SW W",
            "800 WATER ST SW E",
            "0 DISTRICT SQ SW E",
            "0 RILEY ST SW N",
            "0 PARKER ROW SW S",
            "0 PEARL ST SW N",
            "0 SUTTON SQ SW W",
            "600 M PL SW N",
        ]:
            self.assertTrue(is_wharf_internal({"BLOCK_ADDRESS_COMBINED": address}))

    def test_surrounding_streets_and_other_water_streets_are_preserved(self):
        from road_eligibility import is_wharf_internal

        for address in [
            "1200 4TH ST SW E",
            "700 MAINE AVE SW N",
            "1800 WATER ST SW E",
            "1900 WATER ST SW W",
            "1000 WATER ST SE N",
            "600 WATER ST NW E",
            None,
        ]:
            self.assertFalse(is_wharf_internal({"BLOCK_ADDRESS_COMBINED": address}))


class WharfMaineTests(unittest.TestCase):
    def test_wharf_facing_sides_including_curved_west_sides_are_removed(self):
        from road_eligibility import is_wharf_facing_maine

        for address in [
            "600 MAINE AVE SW S",
            "600 MAINE AVE SW W",
            "700 MAINE AVE SW S",
            "700 MAINE AVE SW W",
            "800 MAINE AVE SW W",
            "900 MAINE AVE SW S",
            "1100 MAINE AVE SW S",
        ]:
            self.assertTrue(is_wharf_facing_maine({"BLOCK_ADDRESS_COMBINED": address}))

    def test_opposite_sides_and_beyond_wharf_are_preserved(self):
        from road_eligibility import is_wharf_facing_maine

        for address in [
            "600 MAINE AVE SW N",
            "600 MAINE AVE SW E",
            "700 MAINE AVE SW N",
            "700 MAINE AVE SW E",
            "800 MAINE AVE SW E",
            "900 MAINE AVE SW N",
            "1100 MAINE AVE SW N",
            "1200 MAINE AVE SW S",
            "1400 MAINE AVE SW S",
        ]:
            self.assertFalse(is_wharf_facing_maine({"BLOCK_ADDRESS_COMBINED": address}))


class SouthwestFrontageTests(unittest.TestCase):
    def test_both_maine_sides_and_northwest_continuation_excluded(self):
        from road_eligibility import is_southwest_nonparking

        for a in [
            "600 MAINE AVE SW N",
            "600 MAINE AVE SW E",
            "700 MAINE AVE SW N",
            "800 MAINE AVE SW E",
            "900 MAINE AVE SW N",
            "1100 MAINE AVE SW N",
            "1200 MAINE AVE SW N",
            "1400 MAINE AVE SW S",
            "1500 MAINE AVE SW E",
            "1000 6TH ST SW W",
        ]:
            self.assertTrue(is_southwest_nonparking({"BLOCK_ADDRESS_COMBINED": a}))

    def test_other_sixth_street_side_and_residential_streets_preserved(self):
        from road_eligibility import is_southwest_nonparking

        for a in [
            "1000 6TH ST SW E",
            "900 6TH ST SW W",
            "1200 4TH ST SW E",
            "1200 4TH ST SW W",
            "1800 WATER ST SW E",
        ]:
            self.assertFalse(is_southwest_nonparking({"BLOCK_ADDRESS_COMBINED": a}))


class BridgeEligibilityTests(unittest.TestCase):
    def policy(self):
        from bridge_eligibility import BridgeExclusions
        from shapely.geometry import box

        p = BridgeExclusions.__new__(BridgeExclusions)
        p.mask = box(4, -1, 6, 1)
        return p

    def test_partial_bridge_clip_preserves_approach(self):
        p = self.policy()
        keep, removed, reason = p.split(
            LineString([(0, 0), (10, 0)]), {"BLOCK_ADDRESS_COMBINED": "100 C ST SW N"}
        )
        self.assertAlmostEqual(keep.length, 8)
        self.assertAlmostEqual(removed.length, 2)

    def test_south_capitol_corridor_and_named_bridges_are_fully_excluded(self):
        p = self.policy()
        for address in [
            "200 SOUTH CAPITOL ST SE E",
            "2100 SOUTH CAPITOL ST SE W",
            "0 ARLINGTON MEMORIAL BRG SW N",
        ]:
            keep, removed, reason = p.split(
                LineString([(0, 0), (10, 0)]), {"BLOCK_ADDRESS_COMBINED": address}
            )
            self.assertTrue(keep.is_empty)
            self.assertAlmostEqual(removed.length, 10)

    def test_chain_bridge_road_and_south_capitol_terrace_are_not_name_filtered(self):
        from bridge_eligibility import whole_record_reason

        for address in [
            "2500 CHAIN BRIDGE RD NW N",
            "3100 WALBRIDGE PL NW W",
            "4000 SOUTH CAPITOL TER SW W",
            "2600 SOUTH CAPITOL ST SW W",
        ]:
            self.assertIsNone(whole_record_reason({"BLOCK_ADDRESS_COMBINED": address}))

    def test_street_outside_bridge_mask_remains(self):
        keep, removed, reason = self.policy().split(
            LineString([(0, 4), (10, 4)]),
            {"BLOCK_ADDRESS_COMBINED": "1200 4TH ST SW E"},
        )
        self.assertAlmostEqual(keep.length, 10)
        self.assertTrue(removed.is_empty)


if __name__ == "__main__":
    unittest.main()
