"""Importing the user's Monitor overrides and Monitor workspace overrides."""

from textwrap import dedent

import pytest

from catalogue import load
from lua_import import import_config, read
from model import Model
from settings_file import read_overrides, write

CAT = load()
LAPTOP = "Chimei Innolux 0x1521"


def entry(tmp_path, text):
    (tmp_path / "hyprland.lua").write_text(dedent(text))
    return tmp_path / "hyprland.lua"


def overrides(found):
    return {scope: {name: s.value for name, s in opts.items()} for scope, opts in found.overrides.items()}


def test_a_monitor_rule_gives_a_monitor_override(tmp_path):
    found = read(CAT, entry(tmp_path, f"""\
        hl.workspace_rule({{ workspace = "m[desc:{LAPTOP}]", layout_opts = {{ left_rows = 2 }} }})
        """))

    assert overrides(found) == {(LAPTOP, None): {"left_rows": 2}}
    assert found.overrides[(LAPTOP, None)]["left_rows"].where == "hyprland.lua:1"
    assert found.couldnt == []


def test_a_one_workspace_range_on_a_monitor_gives_a_monitor_workspace_override(tmp_path):
    found = read(CAT, entry(tmp_path, f"""\
        hl.workspace_rule({{ workspace = "r[12-12] m[desc:{LAPTOP}]", layout_opts = {{ left_width = 0.3 }} }})
        """))

    assert overrides(found) == {(LAPTOP, "12"): {"left_width": 0.3}}
    assert found.couldnt == []


@pytest.mark.parametrize("workspace", [
    "m[eDP-1]",
    f"r[1-5] m[desc:{LAPTOP}]",
    f"r[3-4] m[desc:{LAPTOP}]",
    f"r[0-0] m[desc:{LAPTOP}]",
    f"m[desc:{LAPTOP}] r[3-3]",
    f"name:web m[desc:{LAPTOP}]",
    f"m[desc:{LAPTOP}] n[s:web]",
    "m[desc: ]",
])
def test_any_other_monitor_rule_goes_to_couldnt_import_with_file_and_line(tmp_path, workspace):
    (tmp_path / "rules.lua").write_text(dedent(f"""\
        hl.workspace_rule({{ workspace = "2", layout_opts = {{ left_rows = 2 }} }})
        hl.workspace_rule({{ workspace = {workspace!r},
                             layout_opts = {{ left_rows = 3 }} }})
        """))

    found = read(CAT, entry(tmp_path, 'require("rules")\n'))

    assert overrides(found) == {(None, "2"): {"left_rows": 2}}
    assert [(p.where, p.what) for p in found.couldnt] == [
        ("rules.lua:2", f"layout_opts for workspace {workspace}: only m[desc:…] and r[N-N] m[desc:…] rules"
                        " import; Hyprland still applies this one")]


@pytest.mark.parametrize("workspace, scope", [
    (f"r[3-3]m[desc:{LAPTOP}]", (LAPTOP, "3")),
    (f"r[3-3]   m[desc:{LAPTOP}]", (LAPTOP, "3")),
    (f"r[3-3]\tm[desc:{LAPTOP}]", (LAPTOP, "3")),
    (f"  r[3-3] m[desc:{LAPTOP}]  ", (LAPTOP, "3")),
    (f" m[desc:{LAPTOP}] ", (LAPTOP, None)),
])
def test_whitespace_around_the_statements_gives_the_same_scope(tmp_path, workspace, scope):
    """Hyprland skips whitespace between bracket statements; the description is kept as written."""
    found = read(CAT, entry(tmp_path, f"""\
        hl.workspace_rule({{ workspace = {workspace!r}, layout_opts = {{ left_rows = 2 }} }})
        """))

    assert overrides(found) == {scope: {"left_rows": 2}}
    assert found.couldnt == []


class NotRunning:
    def running(self):
        return False


def test_imported_monitor_rules_save_and_read_back_as_the_same_scopes(tmp_path):
    got = import_config(CAT, entry(tmp_path, f"""\
        hl.workspace_rule({{ workspace = "3", layout_opts = {{ left_rows = 1 }} }})
        hl.workspace_rule({{ workspace = "r[3-3]m[desc:{LAPTOP}]", layout_opts = {{ left_rows = 3 }} }})
        hl.workspace_rule({{ workspace = " m[desc:{LAPTOP}]", layout_opts = {{ left_rows = 2 }} }})
        """), NotRunning())
    m = Model(CAT, {})
    m.take(got.values, got.overrides, got.binds, got.unbind)

    saved = write(CAT, m.values(), m.overrides())

    assert f'workspace = "m[desc:{LAPTOP}]"' in saved
    assert f'workspace = "r[3-3] m[desc:{LAPTOP}]"' in saved
    assert read_overrides(CAT, saved) == {(None, "3"): {"left_rows": 1}, (LAPTOP, None): {"left_rows": 2},
                                          (LAPTOP, "3"): {"left_rows": 3}}
