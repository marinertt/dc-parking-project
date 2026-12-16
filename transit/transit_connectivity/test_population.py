"""Population units, vacancy arithmetic, deduplication and same-side allocation."""

import importlib.util
import json
import math
from pathlib import Path
import tempfile
import unittest

AVAILABLE = importlib.util.find_spec("shapely") is not None
if AVAILABLE:
    import numpy as np
    import shapely
    from model_population import (
        housing_units,
        deduplicate,
        acs_rates,
        select_rate,
        aggregate,
        curb_components,
        assign_faces,
    )
    from build_heatmap import R, COS


@unittest.skipUnless(
    AVAILABLE, "Install geometry requirements to test population preprocessing"
)
class PopulationTests(unittest.TestCase):
    def test_single_home_is_not_lost_when_unit_registry_count_is_zero(self):
        self.assertEqual(
            housing_units(dict(HOUSING_UNIT_COUNT=1, RESIDENTIAL_UNIT_COUNT=0)),
            (1, "housing_count"),
        )
        self.assertEqual(
            housing_units(dict(HOUSING_UNIT_COUNT=200, RESIDENTIAL_UNIT_COUNT=200)),
            (200, "housing_count"),
        )
        self.assertIsNone(
            housing_units(dict(HOUSING_UNIT_COUNT=0, RESIDENTIAL_UNIT_COUNT=0))[0]
        )

    def test_duplicate_mar_record_is_kept_once_not_summed(self):
        rows = [
            dict(
                properties=dict(
                    MAR_ID=1, OBJECTID=1, ADDRESS_TYPE="ADDRESS", LAST_EDITED_DATE=1
                )
            ),
            dict(
                properties=dict(
                    MAR_ID=1, OBJECTID=2, ADDRESS_TYPE="ADDRESS", LAST_EDITED_DATE=2
                )
            ),
            dict(
                properties=dict(
                    MAR_ID=2, OBJECTID=3, ADDRESS_TYPE="PLACE", LAST_EDITED_DATE=2
                )
            ),
        ]
        rows, n, excluded = deduplicate(rows)
        self.assertEqual((len(rows), n, excluded), (1, 1, 1))
        self.assertEqual(rows[0]["properties"]["OBJECTID"], 2)

    def test_vacancy_adjustment_and_apartment_size(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            h = [
                dict(
                    GEO_ID="1500000US110010001001",
                    B25002_E001="100",
                    B25002_E002="80",
                    B25002_M001="10",
                    B25002_M002="8",
                )
            ]
            p = [
                dict(
                    GEO_ID="1500000US110010001001",
                    B25008_E001="160",
                    B25008_M001="-555555555",
                )
            ]
            (root / "acs2024_b25002_dc.json").write_text(json.dumps(h))
            (root / "acs2024_b25008_dc.json").write_text(json.dumps(p))
            rate = acs_rates(root)["1500000US110010001001"]
            self.assertAlmostEqual(rate["occupancy_rate"], 0.8)
            self.assertAlmostEqual(rate["people_per_occupied_unit"], 2)
            self.assertAlmostEqual(rate["people_per_unit"], 1.6)
            self.assertIsNone(rate["household_population_moe"])
            townhouse = rate["people_per_unit"]
            apartment = 100 * rate["people_per_unit"]
            self.assertEqual(apartment / townhouse, 100)

    def test_missing_blockgroup_uses_explicit_broader_rate(self):
        rate = select_rate(
            "110010001001000", {"1400000US11001000100": dict(people_per_unit=2)}
        )
        self.assertEqual(rate["level"], "tract")
        self.assertEqual(rate["people_per_unit"], 2)

    def test_missing_housing_records_are_not_zero_residents(self):
        row = aggregate([], [], [], [], [], [], [])
        self.assertIsNone(row["estimate"])
        self.assertIsNone(row["housing_units"])

    def test_face_aggregation_conserves_registered_capacity(self):
        units = [1, 100, 2]
        estimates = [1.6, 160, 3.2]
        props = [{}, {}, {}]
        a = aggregate(
            [0, 1], props, units, estimates, [False] * 3, [2] * 3, [False] * 3
        )
        b = aggregate([2], props, units, estimates, [False] * 3, [2] * 3, [False] * 3)
        self.assertAlmostEqual(a["estimate"] + b["estimate"], sum(estimates))
        self.assertEqual(a["housing_units"] + b["housing_units"], sum(units))
        self.assertEqual(a["largest_address_units"], 100)
        self.assertEqual(a["single_unit_addresses"], 1)
        self.assertEqual(a["multiunit_addresses"], 1)

    def test_opposite_curbs_do_not_exchange_address_population(self):
        def lon(x):
            return -77 + math.degrees(x / (R * COS))

        def lat(y):
            return 38.9 + math.degrees(y / R)

        faces = [
            dict(
                attributes=dict(ROUTEID="road", SIDE="Left"),
                geometry=dict(paths=[[[lon(0), lat(5)], [lon(100), lat(5)]]]),
            ),
            dict(
                attributes=dict(ROUTEID="road", SIDE="Right"),
                geometry=dict(paths=[[[lon(0), lat(-5)], [lon(100), lat(-5)]]]),
            ),
        ]
        points = np.array([shapely.Point(50, 20), shapely.Point(50, -20)], dtype=object)
        blocks = np.array(
            [shapely.box(-100, 0, 200, 200), shapely.box(-100, -200, 200, 0)],
            dtype=object,
        )
        assigned, fallback, gaps = assign_faces(
            points,
            [dict(ROUTEID="road")] * 2,
            np.array([0, 1]),
            blocks,
            curb_components(faces),
        )
        self.assertEqual(list(assigned), [0, 1])
        self.assertFalse(fallback.any())
        self.assertTrue(np.allclose(gaps, 15))


if __name__ == "__main__":
    unittest.main()
