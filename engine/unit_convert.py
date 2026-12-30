import re
"""Unit conversion for numeric compliance comparison.

After ``Normalizer.full_normalize`` the value's unit has already been
collapsed to a canonical form (e.g. 日->天, 万元->元, 万->元, TB->GB,
百分比->%). This module maps those canonical units into *families*; units in
the same family differ only by a fixed numeric factor, so two quantities
carrying different same-family units can be converted to a common base and
compared. Units from different families are not like-for-like and must yield
an indeterminate result.
"""

# Each family maps unit-label -> multiplier to convert that unit's magnitude
# into the family's base unit (factor 1.0).
_FAMILIES = [
    # time (base: 天/day)
    {"天": 1.0, "日": 1.0, "周": 7.0, "月": 30.0, "年": 365.0,
     "h": 1.0 / 24.0, "hour": 1.0 / 24.0, "小时": 1.0 / 24.0},
    # length (base: m)
    {"m": 1.0, "米": 1.0, "cm": 0.01, "mm": 0.001, "km": 1000.0},
    # mass (base: kg)
    {"kg": 1.0, "公斤": 1.0, "g": 0.001, "t": 1000.0, "ton": 1000.0, "吨": 1000.0},
    # data (base: GB)  (note: UNIT_DICT already maps TB->GB, so TB won't reach
    # this table; listed for completeness if a raw TB value slips through)
    {"GB": 1.0, "Gb": 1.0, "MB": 1.0 / 1024.0, "KB": 1.0 / (1024.0 * 1024.0),
     "TB": 1024.0},
    # money (base: 元)
    {"元": 1.0, "RMB": 1.0, "万元": 10000.0, "万": 10000.0, "k": 1000.0,
     "K": 1000.0, "M": 1.0e6},
    # ratio (base: percent)
    {"%": 1.0, "percent": 1.0, "百分比": 1.0, "‰": 0.1},
]

# unit-label -> (family_index, factor)
_UNIT_TO_BASE = {}
_family_members = []
for _i, _fam in enumerate(_FAMILIES):
    _family_members.append(set(_fam.keys()))
    for _u, _factor in _fam.items():
        _UNIT_TO_BASE[_u] = (_i, _factor)


def _norm(unit):
    """Normalize a unit label for family lookup.

    Strips common quantity modifiers (每/个/各, 每月, 每周 ...) so that
    "个月" and "月", "个" and a bare counter both resolve to the same family
    entry.
    """
    if not unit:
        return unit
    u = str(unit)
    u = re.sub(r"^[每各]?个", "", u)
    u = re.sub(r"^[每各]", "", u)
    return u or None


def same_family(unit_a, unit_b):
    """True when both units belong to the same conversion family (or either is
    unknown/None, in which case the caller decides)."""
    if unit_a is None or unit_b is None:
        return True
    a = _UNIT_TO_BASE.get(_norm(unit_a)) or _UNIT_TO_BASE.get(unit_a)
    b = _UNIT_TO_BASE.get(_norm(unit_b)) or _UNIT_TO_BASE.get(unit_b)
    if a is None or b is None:
        # Unknown unit: only comparable if both are the same string, else
        # not like-for-like.
        return _norm(unit_a) == _norm(unit_b)
    return a[0] == b[0]


def to_base(value, unit):
    """Convert ``value`` in ``unit`` to the family's base unit.

    Returns (base_value, base_unit) or (value, unit) unchanged when the unit is
    not a known convertible one.
    """
    if value is None or unit is None:
        return value, unit
    entry = _UNIT_TO_BASE.get(_norm(unit)) or _UNIT_TO_BASE.get(unit)
    if entry is None:
        return value, unit
    family_idx, factor = entry
    return value * factor, family_idx
