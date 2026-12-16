"""Whole-block population repeated for each connected curb's access ratios.

These are comparative access indicators, not rider demand or vehicle capacity.
"""

import math


def quotient(residents, denominator, known=True):
    if not known or residents is None or denominator is None:
        return dict(value=None, status="unknown")
    if (
        not math.isfinite(residents)
        or not math.isfinite(denominator)
        or residents < 0
        or denominator < 0
    ):
        return dict(value=None, status="unknown")
    if denominator == 0:
        return dict(
            value=None, status="no_service" if residents > 0 else "not_applicable"
        )
    return dict(value=residents / denominator, status="finite")


def columns(block, frequency, access_score, known=True):
    output = {}
    for basis, key in [("modeled", "estimate"), ("census2020", "population_2020")]:
        residents = block.get(key) if block else None
        output[f"ratio_{basis}_whole_block_residents"] = residents
        for name, denominator in [
            ("weighted_departure_hr", frequency),
            ("access_score_point", access_score),
        ]:
            result = quotient(residents, denominator, known)
            output[f"ratio_{basis}_residents_per_{name}"] = (
                round(result["value"], 6) if result["value"] is not None else None
            )
            output[f"ratio_{basis}_{name}_status"] = result["status"]
    return output
