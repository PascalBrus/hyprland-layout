import json
from pathlib import Path

import pytest

from catalogue import load
from resolve import CENTRE_EQUAL_WIDTHS, MIN_WIDTH, resolve, warnings

CAT = load()
CASES = json.loads((Path(__file__).parents[2] / "tests" / "resolve_cases.json").read_text())["cases"]


def _defaults(**values):
    return {**{s.name: s.default for s in CAT.settings}, **values}


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_resolves_each_shared_case_as_the_plugin_does(case):
    values = _defaults(**case["global"])

    resolved = resolve(values, case["layout_opts"], "3")

    for name, want in case["resolved"].items():
        assert resolved.values[name] == pytest.approx(want, abs=1e-9), name
    assert [{"rule": w.rule, "workspace": w.workspace == "3"} for w in resolved.warnings] == case["warnings"]


# ── which warnings go where ──

def test_a_global_problem_shows_once_on_the_globals_however_many_workspaces_share_it():
    found = warnings(_defaults(left_width=0.2, right_width=0.3),
                     {"2": {"fill_first": "right"}, "name:web": {"left_rows": 2}})

    assert [(w.rule, w.workspace) for w in found] == [(CENTRE_EQUAL_WIDTHS, None)]
    assert found[0].settings == ("centre_master", "left_width", "right_width")
    assert dict(found[0].fix) == {"left_width": 0.25, "right_width": 0.25}


def test_a_global_change_that_only_breaks_an_override_shows_on_that_workspace():
    found = warnings(_defaults(centre_master=False, min_width=0.3, left_width=0.3, right_width=0.3),
                     {"3": {"left_width": 0.2}})

    assert [(w.rule, w.workspace) for w in found] == [(MIN_WIDTH, "3")]
    assert found[0].settings == ("left_width", "min_width")
    assert dict(found[0].fix) == {"left_width": 0.3}


def test_a_workspace_repeating_a_global_problem_adds_only_its_own():
    found = warnings(_defaults(centre_master=False, min_width=0.3), {"3": {"left_width": 0.2}})

    assert [(w.rule, w.workspace, w.settings[0]) for w in found] == [
        (MIN_WIDTH, None, "left_width"), (MIN_WIDTH, None, "right_width"), (MIN_WIDTH, "3", "left_width")]


def test_a_workspace_without_overrides_adds_nothing():
    assert warnings(_defaults(left_rows=0), {"4": {}}) == warnings(_defaults(left_rows=0), {})
