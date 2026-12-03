"""A port of the plugin's resolveSettings (src/core/Settings.cpp): the values
one workspace uses, and the rules between settings it had to apply.

    r = resolve(values, opts, (None, "3"))  # the global values, workspace 3's layout_opts
    r.values["left_width"]          # what threecol uses on that workspace
    for w in r.warnings:
        w.rule, w.scope, w.settings, w.fix

    for w in warnings(values, overrides):  # every warning, each in its place
        w.scope                              # None: shown on the global control
        fix_label(w)                         # "Use 0.25 each"
        apply_fix(model, w)                  # sets it; the warning is gone

The rules run in the plugin's order, after layout_opts are merged:

1. centre_master needs both side zones (else it is off);
2. centre_master needs equal widths (else each side gets their average);
3. each existing side is at least min_width (else raised);
4. left_width + right_width leaves min_master_width (else both shrink in
   proportion);
5. a Bounded Row limit is at most 1 / min_row_height (else capped).

A warning belongs to a scope (`scope` is its key, model.Scope) exactly when
the plugin names the workspace in it: its own layout_opts caused it.
Otherwise it is global (`scope` is None). The values come in valid, as the Model
keeps them, so the plugin's checks of single values aren't ported.
tests/resolve_cases.json is run against both, so they can't drift.
"""

import math
from dataclasses import dataclass, field

from model import PLACES, Scope, text_of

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
    scope: Scope | None  # whose layout_opts caused it; None: the globals
    settings: tuple[str, ...]  # every setting involved
    fix: tuple[tuple[str, object], ...]  # setting -> what threecol uses instead
    found: tuple[tuple[str, object], ...] = ()  # setting -> its value when the rule ran


@dataclass
class Resolved:
    values: dict
    warnings: list[RuleWarning] = field(default_factory=list)


def resolve(values: dict, opts: dict, scope: Scope | None = None) -> Resolved:
    v = {**values, **opts}
    own = set(opts)
    r = Resolved(v)

    def warn(rule, caused_by_opts, settings, fix):
        found = tuple((name, v[name]) for name in settings)
        r.warnings.append(RuleWarning(rule, scope if caused_by_opts else None, settings, fix, found))

    for rule in (_centre_needs_sides, _centre_equal_widths, _widths_fit, _row_limits_fit):
        rule(v, own, warn)
    return r


def warnings(values: dict, overrides: dict) -> list[RuleWarning]:
    """The globals resolved alone, then each Workspace override's scope with
    layout_opts (overrides: Scope -> layout_opts, as Model.overrides()).

    Like the plugin's report, a global warning shows once, however many
    workspaces repeat it. Monitor scopes aren't checked yet.
    """
    out = list(resolve(values, {}).warnings)
    for scope, opts in overrides.items():
        if opts and scope[0] is None:
            out += [w for w in resolve(values, opts, scope).warnings if w.scope or w not in out]
    return out


def describe(warning: RuleWarning, labels: dict) -> str:
    """The warning in the app's words, naming settings by their labels. The
    plugin's own wording differs; only the values must match."""
    found = dict(warning.found)

    def named(name):
        return f"{labels[name]} {text_of(found[name])}"

    rule, first = warning.rule, warning.settings[0]
    if rule == CENTRE_NEEDS_SIDES:
        zones = " and ".join(labels[name] for name in warning.settings[1:])
        text = f"{labels['centre_master']} needs both side zones, but {zones} {'are' if ' and ' in zones else 'is'} 0."
    elif rule == CENTRE_EQUAL_WIDTHS:
        text = (f"{labels['centre_master']} needs equal side widths, but {labels['left_width']} is "
                f"{text_of(found['left_width'])} and {labels['right_width']} is {text_of(found['right_width'])}.")
    elif rule == MIN_WIDTH:
        text = f"{named(first)} is below {named('min_width')}."
    elif rule == MIN_MASTER_WIDTH:
        sides = " and ".join(labels[name] for name in warning.settings[:-1])
        text = f"{sides} leave{'' if ' and ' in sides else 's'} Master less than {named('min_master_width')}."
    else:
        text = f"{named(first)} doesn't fit {named('min_row_height')}."
    if warning.scope is None:
        return text
    return f"{workspace_title(warning.scope[1])}: {text}"


def workspace_title(workspace: str) -> str:
    """How the app names a workspace: Workspace 3, name:web."""
    return f"Workspace {workspace}" if workspace.isdigit() else workspace


def apply_fix(model, warning: RuleWarning) -> None:
    """Sets what threecol would use anyway: on the globals, or as the scope's overrides."""
    for name, value in _settable(warning):
        if warning.scope is None:
            model.set(name, value)
        else:
            model.set_override(warning.scope, name, value)


def fix_label(warning: RuleWarning) -> str:
    """The fix's button text: "Use 0.25 each"."""
    if warning.rule == CENTRE_NEEDS_SIDES:
        return "Turn Centred Master off"
    texts = [text_of(value) for _name, value in _settable(warning)]
    if len(texts) == 2 and texts[0] == texts[1]:
        return f"Use {texts[0]} each"
    return "Use " + " and ".join(texts)


def _settable(warning: RuleWarning) -> list[tuple[str, object]]:
    """The fix as the Model keeps it, to PLACES. Shrunk widths are rounded
    down, so the two still leave min_master_width."""
    scale = 10**PLACES
    out = []
    for name, value in warning.fix:
        if isinstance(value, float):
            value = (math.floor(value * scale + EPSILON) / scale if warning.rule == MIN_MASTER_WIDTH
                     else round(value, PLACES))
        out.append((name, value))
    return out


def _missing(limit) -> bool:
    return limit == 0


def _bounded(limit) -> bool:
    return limit != "unlimited" and limit > 0


def _centre_needs_sides(v, own, warn):
    if not v["centre_master"]:
        return
    zero = [key for key in ("left_rows", "right_rows") if _missing(v[key])]
    if not zero:
        return
    warn(CENTRE_NEEDS_SIDES, "centre_master" in own or any(k in own for k in zero),
         ("centre_master", *zero), (("centre_master", False),))
    v["centre_master"] = False


def _centre_equal_widths(v, own, warn):
    if not v["centre_master"] or v["left_width"] == v["right_width"]:
        return
    side = (v["left_width"] + v["right_width"]) / 2
    warn(CENTRE_EQUAL_WIDTHS, bool(own & {"centre_master", "left_width", "right_width"}),
         ("centre_master", "left_width", "right_width"), (("left_width", side), ("right_width", side)))
    v["left_width"] = v["right_width"] = side


def _widths_fit(v, own, warn):
    # Only the side zones that exist count; a missing one keeps its width, unused.
    sides = [key for key, rows in (("left_width", "left_rows"), ("right_width", "right_rows"))
             if not _missing(v[rows])]
    for key in sides:
        if v[key] >= v["min_width"]:
            continue
        warn(MIN_WIDTH, key in own, (key, "min_width"), ((key, v["min_width"]),))
        v[key] = v["min_width"]

    room = 1 - v["min_master_width"]
    total = sum(v[key] for key in sides)
    if total <= room + EPSILON:
        return
    fitted = {key: v[key] * room / total for key in sides}
    warn(MIN_MASTER_WIDTH, any(key in own for key in sides), (*sides, "min_master_width"), tuple(fitted.items()))
    v.update(fitted)


def _row_limits_fit(v, own, warn):
    if v["min_row_height"] <= 0:
        return
    fits = max(1, int(min(math.floor((1 + EPSILON) / v["min_row_height"]), INT_MAX)))
    for key in ("left_rows", "right_rows"):
        if not _bounded(v[key]) or v[key] <= fits:
            continue
        warn(ROW_LIMIT, key in own, (key, "min_row_height"), ((key, fits),))
        v[key] = fits
