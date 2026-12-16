"""Exclude named highway/freeway source edges from parking supply."""

import re

HIGHWAY = re.compile(r"\b(?:INTERSTATE|FWY|FREEWAY|EXPRESSWAY|HWY|HIGHWAY)\b", re.I)


def is_highway(properties):
    return bool(HIGHWAY.search(properties.get("BLOCK_ADDRESS_COMBINED") or ""))


WHARF_INTERNAL = re.compile(
    r"^(?:(?:600|700|800|900) WHARF ST SW|(?:500|600|700|800) WATER ST SW|0 (?:DISTRICT SQ|PARKER ROW|PEARL ST|RILEY ST|SUTTON SQ) SW|600 M PL SW)\b",
    re.I,
)


def is_wharf_internal(properties):
    return bool(WHARF_INTERNAL.search(properties.get("BLOCK_ADDRESS_COMBINED") or ""))


WHARF_MAINE_SIDES = {
    (600, "S"),
    (600, "W"),
    (700, "S"),
    (700, "W"),
    (800, "W"),
    (900, "S"),
    (1100, "S"),
}


def is_wharf_facing_maine(properties):
    match = re.fullmatch(
        r"(\d+) MAINE AVE SW ([NSEW])",
        (properties.get("BLOCK_ADDRESS_COMBINED") or "").strip(),
        re.I,
    )
    return bool(match and (int(match[1]), match[2].upper()) in WHARF_MAINE_SIDES)


def is_wharf_nonparking(properties):
    return is_wharf_internal(properties) or is_wharf_facing_maine(properties)


def is_maine_avenue(properties):
    return bool(
        re.fullmatch(
            r"\d+ MAINE AVE SW [NSEW]",
            (properties.get("BLOCK_ADDRESS_COMBINED") or "").strip(),
            re.I,
        )
    )


def is_arena_frontage(properties):
    # Source label 1000 spans the west frontage at the 1101 Sixth Street entrance.
    return (
        properties.get("BLOCK_ADDRESS_COMBINED") or ""
    ).strip().upper() == "1000 6TH ST SW W"


def is_southwest_nonparking(properties):
    return (
        is_wharf_internal(properties)
        or is_maine_avenue(properties)
        or is_arena_frontage(properties)
    )


def southwest_exclusion_reason(properties):
    if is_maine_avenue(properties):
        return "Maine Avenue SW: both sides, including temporary curb and continuation northwest of The Wharf"
    if is_arena_frontage(properties):
        return "Arena Stage entrance frontage on the west side of Sixth Street SW"
    return "Wharf internal street/promenade curb"
