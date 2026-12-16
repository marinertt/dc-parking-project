"""Land-use tests need Shapely; scoring tests remain standard-library only."""

import importlib.util
import math
import unittest

AVAILABLE = importlib.util.find_spec("shapely") is not None
if AVAILABLE:
    import numpy as np
    from classify_landuse import ParcelIndex, samples, summarize
    from build_heatmap import R, COS


def parcel(oid, category, x0, y0, x1, y1):
    def point(x, y):
        return [-77 + math.degrees(x / (R * COS)), 38.9 + math.degrees(y / R)]

    return dict(
        type="Feature",
        properties=dict(OBJECTID=oid, PRIMARYLU=category),
        geometry=dict(
            type="Polygon",
            coordinates=[
                [
                    point(x0, y0),
                    point(x1, y0),
                    point(x1, y1),
                    point(x0, y1),
                    point(x0, y0),
                ]
            ],
        ),
    )


@unittest.skipUnless(
    AVAILABLE, "Install requirements-landuse.txt for geometry classification checks"
)
class LandUseTests(unittest.TestCase):
    def test_opposite_sides_keep_different_uses(self):
        index = ParcelIndex(
            [
                parcel(1, "Residential", 0, 5, 100, 30),
                parcel(2, "Commercial", 0, -30, 100, -5),
            ]
        )
        left = samples([[(0, 0), (100, 0)]], "Left")
        right = samples([[(0, 0), (100, 0)]], "Right")
        self.assertEqual(set(index.assign(left[0], left[1])[0]), {"residential"})
        self.assertEqual(set(index.assign(right[0], right[1])[0]), {"commercial"})

    def test_frontage_is_weighted_by_length_not_parcel_count(self):
        index = ParcelIndex(
            [
                parcel(1, "Residential", 0, 5, 80, 30),
                parcel(2, "Commercial", 80, 5, 100, 30),
            ]
        )
        points, normals, weights = samples([[(0, 0), (100, 0)]], "Left")
        assigned = index.assign(points, normals)[0]
        totals = {
            c: float(weights[assigned == c].sum())
            for c in ["residential", "commercial", "mixed", "other", "unknown"]
        }
        result = summarize(totals)
        self.assertEqual(result["frontage_pct"]["residential"], 80)
        self.assertEqual(result["frontage_pct"]["commercial"], 20)
        self.assertEqual(result["category"], "mixed")

    def test_null_parcel_blocks_more_distant_residential_parcel(self):
        index = ParcelIndex(
            [parcel(1, None, 0, 3, 100, 8), parcel(2, "Residential", 0, 10, 100, 30)]
        )
        points, normals, _ = samples([[(0, 0), (100, 0)]], "Left")
        self.assertEqual(set(index.assign(points, normals)[0]), {"unknown"})

    def test_overlapping_conflicting_uses_are_uncertain(self):
        index = ParcelIndex(
            [
                parcel(1, "Commercial", 0, 5, 100, 30),
                parcel(2, "Residential", 0, 5, 100, 30),
            ]
        )
        points, normals, _ = samples([[(0, 0), (100, 0)]], "Left")
        categories, conflicts, _, _ = index.assign(points, normals)
        self.assertEqual(set(categories), {"unknown"})
        self.assertTrue(conflicts.all())

    def test_mixed_parcels_remain_mixed_and_unknown_does_not_disappear(self):
        r = summarize(dict(residential=60, mixed=25, unknown=15))
        self.assertEqual(r["category"], "mixed")
        self.assertEqual(r["frontage_pct"]["unknown"], 15)
        r = summarize(dict(residential=60, unknown=40))
        self.assertEqual(r["category"], "unknown")
        self.assertEqual(r["confidence"], "uncertain")
        self.assertAlmostEqual(sum(r["frontage_pct"].values()), 100)

    def test_rounding_never_creates_negative_unknown_frontage(self):
        r = summarize(dict(residential=33.35, commercial=33.35, mixed=33.3))
        self.assertTrue(all(0 <= p <= 100 for p in r["frontage_pct"].values()))
        self.assertAlmostEqual(sum(r["frontage_pct"].values()), 100)


if __name__ == "__main__":
    unittest.main()
