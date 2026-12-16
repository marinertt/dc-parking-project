import unittest
from transit_ratios import quotient, columns


class RatioTests(unittest.TestCase):
    def test_both_ratios_use_the_same_whole_block_residents(self):
        block = dict(estimate=1200, population_2020=1000)
        first = columns(block, 12, 60)
        second = columns(block, 6, 30)
        self.assertEqual(first["ratio_modeled_whole_block_residents"], 1200)
        self.assertEqual(second["ratio_modeled_whole_block_residents"], 1200)
        self.assertEqual(
            first["ratio_modeled_residents_per_weighted_departure_hr"], 100
        )
        self.assertEqual(first["ratio_modeled_residents_per_access_score_point"], 20)
        self.assertEqual(
            second["ratio_modeled_residents_per_weighted_departure_hr"], 200
        )
        self.assertEqual(second["ratio_modeled_residents_per_access_score_point"], 40)
        self.assertEqual(first["ratio_census2020_whole_block_residents"], 1000)

    def test_positive_residents_with_zero_service_are_unbounded_not_capped(self):
        self.assertEqual(quotient(1000, 0), dict(value=None, status="no_service"))
        self.assertEqual(quotient(0, 0), dict(value=None, status="not_applicable"))

    def test_missing_transit_is_unknown_not_zero_service(self):
        self.assertEqual(quotient(1000, 0, known=False)["status"], "unknown")
        self.assertEqual(quotient(None, 10)["status"], "unknown")
        self.assertEqual(quotient(1000, None)["status"], "unknown")

    def test_zero_population_and_small_positive_service_are_not_hidden(self):
        self.assertEqual(quotient(0, 5), dict(value=0, status="finite"))
        self.assertEqual(quotient(1000, 0.001)["value"], 1000000)


if __name__ == "__main__":
    unittest.main()
