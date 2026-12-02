"""A port of the plugin's resolveSettings (src/core/Settings.cpp): the values
one workspace uses, and the rules between settings it had to apply.

    r = resolve(values, opts)  # the global values, a workspace's layout_opts
    r.values["left_width"]     # what threecol uses on that workspace
    for w in r.warnings:
        w.rule, w.from_layout_opts, w.settings, w.fix

The rules run in the plugin's order, after layout_opts are merged:

1. centre_master needs both side zones (else it is off);
2. centre_master needs equal widths (else each side gets their average);
3. each existing side is at least min_width (else raised);
4. left_width + right_width leaves min_master_width (else both shrink in
   proportion);
5. a Bounded Row limit is at most 1 / min_row_height (else capped).

A warning is the workspace's own (`from_layout_opts`) exactly when the
plugin names the workspace in it. The values come in valid, as the Model
keeps them, so the plugin's checks of single values aren't ported.
tests/resolve_cases.json is run against both, so they can't drift.
"""

import math
from dataclasses import dataclass, field

CENTRE_NEEDS_SIDES = "centre_needs_sides"
CENTRE_EQUAL_WIDTHS = "centre_equal_widths"
MIN_WIDTH = "min_width"
MIN_MASTER_WIDTH = "min_master_width"
ROW_LIMIT = "row_limit"

# The rounding the plugin allows (leaveMasterItsMinimum, makeRowLimitsFit).
EPSILON = 1e-9
INT_MAX = 2**31 - 1


@dataclass(frozen=True)
class RuleWarning:
    rule: str
    from_layout_opts: bool
    settings: tuple[str, ...]  # every setting involved
    fix: tuple[tuple[str, object], ...]  # setting -> what threecol uses instead


@dataclass
class Resolved:
    values: dict
    warnings: list[RuleWarning] = field(default_factory=list)


def _missing(limit) -> bool:
    return limit == 0


def _bounded(limit) -> bool:
    return limit != "unlimited" and limit > 0


def resolve(values: dict, opts: dict) -> Resolved:
    v = {**values, **opts}
    own = set(opts)
    r = Resolved(v)
    _centre_needs_sides(v, own, r.warnings)
    _centre_equal_widths(v, own, r.warnings)
    _widths_fit(v, own, r.warnings)
    _row_limits_fit(v, own, r.warnings)
    return r


def _centre_needs_sides(v, own, warnings):
    if not v["centre_master"]:
        return
    zero = [key for key in ("left_rows", "right_rows") if _missing(v[key])]
    if not zero:
        return
    warnings.append(RuleWarning(CENTRE_NEEDS_SIDES, "centre_master" in own or any(k in own for k in zero),
                            ("centre_master", *zero), (("centre_master", False),)))
    v["centre_master"] = False


def _centre_equal_widths(v, own, warnings):
    if not v["centre_master"] or v["left_width"] == v["right_width"]:
        return
    side = (v["left_width"] + v["right_width"]) / 2
    warnings.append(RuleWarning(CENTRE_EQUAL_WIDTHS, bool(own & {"centre_master", "left_width", "right_width"}),
                            ("centre_master", "left_width", "right_width"),
                            (("left_width", side), ("right_width", side))))
    v["left_width"] = v["right_width"] = side


def _widths_fit(v, own, warnings):
    sides = [key for key, rows in (("left_width", "left_rows"), ("right_width", "right_rows"))
             if not _missing(v[rows])]
    for key in sides:
        if v[key] >= v["min_width"]:
            continue
        warnings.append(RuleWarning(MIN_WIDTH, key in own, (key, "min_width"), ((key, v["min_width"]),)))
        v[key] = v["min_width"]

    room = 1 - v["min_master_width"]
    total = sum(v[key] for key in sides)
    if total <= room + EPSILON:
        return
    fitted = {key: v[key] * room / total for key in sides}
    warnings.append(RuleWarning(MIN_MASTER_WIDTH, any(key in own for key in sides), (*sides, "min_master_width"),
                            tuple(fitted.items())))
    v.update(fitted)


def _row_limits_fit(v, own, warnings):
    if v["min_row_height"] <= 0:
        return
    fits = max(1, int(min(math.floor((1 + EPSILON) / v["min_row_height"]), INT_MAX)))
    for key in ("left_rows", "right_rows"):
        if not _bounded(v[key]) or v[key] <= fits:
            continue
        warnings.append(RuleWarning(ROW_LIMIT, key in own, (key, "min_row_height"), ((key, fits),)))
        v[key] = fits
