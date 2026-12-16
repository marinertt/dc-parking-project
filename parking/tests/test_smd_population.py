from pathlib import Path
import sys, unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from smd_population import read_population


class SMDPopulationTests(unittest.TestCase):
    def test_official_population_matches_all_boundary_ids_and_city_total(self):
        import json

        folder = Path(__file__).resolve().parents[1] / "data/geographies-20261216"
        if not (folder / "smd-population.xlsx").exists():
            self.skipTest("Frozen official SMD workbook not installed")
        ids = [
            f["properties"]["SMD_ID"]
            for f in json.loads((folder / "smds.geojson").read_text())["features"]
        ]
        values, cells = read_population(folder / "smd-population.xlsx", ids)
        self.assertEqual(len(values), 345)
        self.assertEqual(sum(values.values()), 689545)
        self.assertEqual(values["3E07"], 1952)
        self.assertEqual(values["6D01"], 1898)
        self.assertIn("3/4G01", values)
        self.assertTrue(cells["6D01"].startswith("Sheet1!B"))

    def test_missing_population_ids_are_rejected(self):
        folder = Path(__file__).resolve().parents[1] / "data/geographies-20261216"
        if not (folder / "smd-population.xlsx").exists():
            self.skipTest("Frozen official SMD workbook not installed")
        with self.assertRaisesRegex(ValueError, "IDs differ"):
            read_population(folder / "smd-population.xlsx", ["6D01"])


if __name__ == "__main__":
    unittest.main()
