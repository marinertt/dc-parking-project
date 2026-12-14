"""Exclude named highway/freeway source edges from parking supply."""
import re
HIGHWAY = re.compile(r"\b(?:INTERSTATE|FWY|FREEWAY|EXPRESSWAY|HWY|HIGHWAY)\b", re.I)
def is_highway(properties):
    return bool(HIGHWAY.search(properties.get('BLOCK_ADDRESS_COMBINED') or ''))

WHARF_INTERNAL = re.compile(r"^(?:(?:600|700|800|900) WHARF ST SW|(?:500|600|700|800) WATER ST SW|0 (?:DISTRICT SQ|PARKER ROW|PEARL ST|RILEY ST|SUTTON SQ) SW|600 M PL SW)\b", re.I)
def is_wharf_internal(properties):
    return bool(WHARF_INTERNAL.search(properties.get('BLOCK_ADDRESS_COMBINED') or ''))

WHARF_MAINE_SIDES = {(600,'S'),(600,'W'),(700,'S'),(700,'W'),(800,'W'),(900,'S'),(1100,'S')}
def is_wharf_facing_maine(properties):
    match=re.fullmatch(r"(\d+) MAINE AVE SW ([NSEW])",(properties.get('BLOCK_ADDRESS_COMBINED') or '').strip(),re.I)
    return bool(match and (int(match[1]),match[2].upper()) in WHARF_MAINE_SIDES)
def is_wharf_nonparking(properties):
    return is_wharf_internal(properties) or is_wharf_facing_maine(properties)
