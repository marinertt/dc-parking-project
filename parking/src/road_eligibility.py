"""Exclude named highway/freeway source edges from parking supply."""
import re
HIGHWAY = re.compile(r"\b(?:INTERSTATE|FWY|FREEWAY|EXPRESSWAY|HWY|HIGHWAY)\b", re.I)
def is_highway(properties):
    return bool(HIGHWAY.search(properties.get('BLOCK_ADDRESS_COMBINED') or ''))
