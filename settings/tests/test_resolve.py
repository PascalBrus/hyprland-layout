import json
from pathlib import Path

import pytest

from catalogue import load
from model import Model
from resolve import CENTRE_EQUAL_WIDTHS, CENTRE_NEEDS_SIDES, MIN_MASTER_WIDTH, MIN_WIDTH, apply_fix, describe, fix_label, resolve, warnings

CAT = load()
CASES = json.loads((Path(__file__).parents[2] / "tests" / "resolve_cases.json").read_text())["cases"]


def _defaults(**values):
    return {**{s.name: s.default for s in CAT.settings}, **values}


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_resolves_each_shared_case_as_the_plugin_does(case):
    values = _defaults(**case["global"])

    resolved = resolve(values, case["layout_opts"], (None, "3"))

    for name, want in case["resolved"].items():
        assert resolved.values[name] == pytest.approx(want, abs=1e-9), name
    assert [{"rule": w.rule, "workspace": w.scope == (None, "3")} for w in resolved.warnings] == case["warnings"]


# ── which warnings go where ──

def test_a_global_problem_shows_once_on_the_globals_however_many_workspaces_share_it():
    found = warnings(_defaults(left_width=0.2, right_width=0.3),
                     {(None, "2"): {"fill_first": "right"}, (None, "name:web"): {"left_rows": 2}})

    assert [(w.rule, w.scope) for w in found] == [(CENTRE_EQUAL_WIDTHS, None)]
    assert found[0].settings == ("centre_master", "left_width", "right_width")
    assert dict(found[0].fix) == {"left_width": 0.25, "right_width": 0.25}


def test_a_global_change_that_only_breaks_an_override_shows_on_that_workspace():
    found = warnings(_defaults(centre_master=False, min_width=0.3, left_width=0.3, right_width=0.3),
                     {(None, "3"): {"left_width": 0.2}})

    assert [(w.rule, w.scope) for w in found] == [(MIN_WIDTH, (None, "3"))]
    assert found[0].settings == ("left_width", "min_width")
    assert dict(found[0].fix) == {"left_width": 0.3}


def test_a_workspace_repeating_a_global_problem_adds_only_its_own():
    found = warnings(_defaults(centre_master=False, min_width=0.3), {(None, "3"): {"left_width": 0.2}})

    assert [(w.rule, w.scope, w.settings[0]) for w in found] == [
        (MIN_WIDTH, None, "left_width"), (MIN_WIDTH, None, "right_width"), (MIN_WIDTH, (None, "3"), "left_width")]


def test_a_workspace_without_overrides_adds_nothing():
    assert warnings(_defaults(left_rows=0), {(None, "4"): {}}) == warnings(_defaults(left_rows=0), {})


# ── under a monitor ──

LAPTOP = "Chimei Innolux 0x1404"
WIDE = "LG Electronics LG ULTRAWIDE"


def test_a_clash_only_on_one_monitor_shows_on_its_monitor_override():
    found = warnings(_defaults(), {(WIDE, None): {"left_width": 0.3}, (LAPTOP, None): {"fill_first": "right"}})

    assert [(w.rule, w.scope, w.where) for w in found] == [(CENTRE_EQUAL_WIDTHS, (WIDE, None), (WIDE, None))]


def test_a_workspace_fine_everywhere_that_clashes_on_one_monitor_goes_to_the_monitor_override():
    # Workspace 3 is fine under All monitors, and the laptop is fine alone; together they leave Master too little.
    found = warnings(_defaults(centre_master=False),
                     {(None, "3"): {"left_width": 0.5}, (LAPTOP, None): {"right_width": 0.4}})

    assert [(w.rule, w.scope, w.where) for w in found] == [(MIN_MASTER_WIDTH, (LAPTOP, None), (LAPTOP, "3"))]
    assert dict(found[0].found) == {"left_width": 0.5, "right_width": 0.4, "min_master_width": 0.2}


def test_a_monitor_workspace_override_is_the_strongest_scope():
    found = warnings(_defaults(centre_master=False), {
        (None, "3"): {"left_width": 0.5}, (LAPTOP, None): {"right_width": 0.2}, (LAPTOP, "3"): {"right_width": 0.4}})

    assert [(w.rule, w.scope, w.where) for w in found] == [(MIN_MASTER_WIDTH, (LAPTOP, "3"), (LAPTOP, "3"))]


def test_a_workspace_clash_a_monitor_repeats_counts_once():
    found = warnings(_defaults(), {(None, "3"): {"left_rows": 0}, (LAPTOP, None): {"fill_first": "right"}})

    assert [(w.rule, w.scope, w.where) for w in found] == [(CENTRE_NEEDS_SIDES, (None, "3"), (None, "3"))]


def test_a_monitor_clash_on_every_workspace_counts_once():
    found = warnings(_defaults(), {(None, "2"): {"fill_first": "right"}, (None, "3"): {"right_rows": 2},
                                   (LAPTOP, None): {"left_rows": 0}})

    assert [(w.rule, w.scope, w.where) for w in found] == [(CENTRE_NEEDS_SIDES, (LAPTOP, None), (LAPTOP, None))]


# ── the one-click fix ──

def _model_warnings(m):
    return warnings(m.values(), m.overrides())


def test_a_global_fix_sets_the_resolved_values_and_clears_the_warning():
    m = Model(CAT, {"left_width": 0.2, "right_width": 0.3})
    [w] = _model_warnings(m)

    apply_fix(m, w)

    assert (m.value("left_width"), m.value("right_width")) == (0.25, 0.25)
    assert _model_warnings(m) == []
    assert fix_label(w) == "Use 0.25 each"


def test_a_workspace_fix_sets_its_override_and_leaves_the_globals():
    m = Model(CAT, {"centre_master": False, "min_width": 0.3, "left_width": 0.3, "right_width": 0.3},
              {(None, "3"): {"left_width": 0.2}})
    [w] = _model_warnings(m)

    apply_fix(m, w)

    assert m.override((None, "3"), "left_width") == 0.3
    assert m.value("min_width") == 0.3 and m.value("left_width") == 0.3
    assert _model_warnings(m) == []
    assert fix_label(w) == "Use 0.3"


def test_a_monitor_fix_sets_the_monitor_override_and_leaves_the_workspace_override():
    m = Model(CAT, {"centre_master": False}, {(None, "3"): {"left_width": 0.5}, (LAPTOP, None): {"right_width": 0.4}})
    [w] = _model_warnings(m)

    apply_fix(m, w)

    assert (m.override((LAPTOP, None), "left_width"), m.override((LAPTOP, None), "right_width")) == (0.4444, 0.3555)
    assert m.override((None, "3"), "left_width") == 0.5
    assert _model_warnings(m) == []


def test_a_shrink_fix_rounds_down_so_the_warning_clears():
    # 0.24375 and 0.55625 would round up to 0.2438 + 0.5563, over 0.8 again.
    m = Model(CAT, {"centre_master": False, "left_width": 0.39, "right_width": 0.89})
    [w] = _model_warnings(m)

    apply_fix(m, w)

    assert (m.value("left_width"), m.value("right_width")) == (0.2437, 0.5562)
    assert _model_warnings(m) == []
    assert fix_label(w) == "Use 0.2437 and 0.5562"


@pytest.mark.parametrize("values, label", [
    ({"left_rows": 0}, "Turn Centred Master off"),
    ({"min_row_height": 0.3, "left_rows": 5}, "Use 3"),
])
def test_every_rule_offers_a_fix_that_clears_it(values, label):
    m = Model(CAT, values)
    [w] = _model_warnings(m)

    apply_fix(m, w)

    assert _model_warnings(m) == []
    assert fix_label(w) == label


# ── what a warning says ──

LABELS = {s.name: s.label for s in CAT.settings}


@pytest.mark.parametrize("values, overrides, text", [
    ({"left_rows": 0}, {}, "Centred Master needs both side zones, but Left Row limit is 0."),
    ({"left_width": 0.2, "right_width": 0.3}, {},
     "Centred Master needs equal side widths, but Left width is 0.2 and Right width is 0.3."),
    ({"centre_master": False, "min_width": 0.3, "left_width": 0.3, "right_width": 0.3}, {(None, "3"): {"left_width": 0.2}},
     "Workspace 3: Left width 0.2 is below Smallest side width 0.3."),
    ({"centre_master": False, "left_width": 0.5, "right_width": 0.4}, {},
     "Left width and Right width leave Master less than Smallest Master width 0.2."),
    ({"min_row_height": 0.3, "left_rows": 5}, {}, "Left Row limit 5 doesn't fit Smallest Row height 0.3."),
])
def test_a_warning_names_its_settings_by_label(values, overrides, text):
    m = Model(CAT, values, overrides)
    [w] = _model_warnings(m)

    assert describe(w, LABELS) == text


@pytest.mark.parametrize("overrides, names, text", [
    ({(None, "3"): {"left_width": 0.5}, (LAPTOP, None): {"right_width": 0.4}}, {LAPTOP: "eDP-1"},
     "Workspace 3 on eDP-1: Left width and Right width leave Master less than Smallest Master width 0.2."),
    ({(LAPTOP, None): {"left_width": 0.5, "right_width": 0.4}}, {LAPTOP: "eDP-1"},
     "On eDP-1: Left width and Right width leave Master less than Smallest Master width 0.2."),
    ({(None, "name:web"): {"left_width": 0.5}, (LAPTOP, None): {"right_width": 0.4}}, {},
     f"name:web on {LAPTOP}: Left width and Right width leave Master less than Smallest Master width 0.2."),
])
def test_a_warning_under_a_monitor_names_the_monitor_by_its_connector(overrides, names, text):
    [w] = warnings(_defaults(centre_master=False), overrides)

    assert describe(w, LABELS, names) == text
