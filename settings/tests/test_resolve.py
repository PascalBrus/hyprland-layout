import json
from pathlib import Path

import pytest

from catalogue import load
from resolve import resolve

CAT = load()
CASES = json.loads((Path(__file__).parents[2] / "tests" / "resolve_cases.json").read_text())["cases"]


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_resolves_each_shared_case_as_the_plugin_does(case):
    values = {**{s.name: s.default for s in CAT.settings}, **case["global"]}

    resolved = resolve(values, case["layout_opts"])

    for name, want in case["resolved"].items():
        assert resolved.values[name] == pytest.approx(want, abs=1e-9), name
    assert [{"rule": w.rule, "workspace": w.from_layout_opts} for w in resolved.warnings] == case["warnings"]
