import shutil
import subprocess

import pytest

from catalogue import load
from settings_file import read, read_overrides, write

CAT = load()

# A value other than the default for every setting.
CHANGED = {"fraction": 0.42, "row_limit": 3, "side": None, "bool": None}
EVERY_SETTING_CHANGED = {
    s.name: (not s.default if s.kind == "bool"
             else {"left": "right", "right": "left"}[s.default] if s.kind == "side"
             else CHANGED[s.kind])
    for s in CAT.settings
}

HEADER = "-- Written by threecol-settings; edits here are overwritten on Save.\n"


def test_writes_only_the_values_that_differ_from_the_default():
    lua = write(CAT, {"left_width": 0.3, "right_width": 0.25, "right_rows": 2, "wrap.focus": False, "fill_first": "right"})

    assert lua == HEADER + """
if hl.plugin.threecol ~= nil then
    hl.config({
        plugin = {
            threecol = {
                left_width = 0.3,
                right_rows = 2,
                fill_first = "right",
                wrap = {
                    focus = false,
                },
            },
        },
    })
end
"""


def test_a_setting_the_users_files_also_set_is_written_even_at_its_default():
    values = {s.name: s.default for s in CAT.settings}

    lua = write(CAT, values, always={"left_width", "wrap.focus", "fill_first"})

    assert lua == HEADER + """
if hl.plugin.threecol ~= nil then
    hl.config({
        plugin = {
            threecol = {
                left_width = 0.25,
                fill_first = "left",
                wrap = {
                    focus = true,
                },
            },
        },
    })
end
"""


def test_all_defaults_write_an_empty_threecol_table():
    lua = write(CAT, {s.name: s.default for s in CAT.settings})

    assert "threecol = {\n            },\n" in lua
    assert lua.startswith(HEADER)


@pytest.mark.skipif(shutil.which("luac") is None, reason="needs luac")
def test_the_file_is_valid_lua(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    path.write_text(write(CAT, EVERY_SETTING_CHANGED))

    subprocess.run(["luac", "-p", str(path)], check=True)


def test_what_write_writes_reads_back_to_the_same_values():
    assert read(CAT, write(CAT, EVERY_SETTING_CHANGED)) == EVERY_SETTING_CHANGED


def test_read_leaves_out_the_settings_the_file_doesnt_set():
    assert read(CAT, write(CAT, {"step": 0.07, "left_rows": "unlimited", "binds.swap": False})) == {
        "step": 0.07, "left_rows": "unlimited", "binds.swap": False}


def test_read_ignores_lines_it_doesnt_own():
    lua = write(CAT, {"step": 0.07}).replace("step = 0.07,", "step = 0.07,\n                bogus = 3,\n                -- a comment")

    assert read(CAT, lua) == {"step": 0.07}


# ---- workspace rules ----

GUARDED_EMPTY = HEADER + """
if hl.plugin.threecol ~= nil then
    hl.config({
        plugin = {
            threecol = {
            },
        },
    })
end
"""


def test_writes_one_workspace_rule_per_workspace_after_the_config():
    lua = write(CAT, {}, {
        "2": {"fill_first": "right", "left_rows": "unlimited", "right_rows": 1},
        "name:web": {"centre_master": False, "left_width": 0.3},
    })

    assert lua == GUARDED_EMPTY + """
hl.workspace_rule({
    workspace = "2",
    layout_opts = {
        left_rows = "unlimited",
        right_rows = 1,
        fill_first = "right",
    },
})

hl.workspace_rule({
    workspace = "name:web",
    layout_opts = {
        left_width = 0.3,
        centre_master = false,
    },
})
"""


def test_a_workspace_rule_keeps_the_exact_workspace_string():
    lua = write(CAT, {}, {' r[1-3] w"x\\y': {"left_rows": 0}})

    assert '    workspace = " r[1-3] w\\"x\\\\y",\n' in lua


def test_a_workspace_with_no_overrides_left_is_dropped():
    assert write(CAT, {}, {"3": {}}) == GUARDED_EMPTY


def test_an_override_equal_to_the_default_is_still_written():
    assert "        left_width = 0.25,\n" in write(CAT, {}, {"4": {"left_width": 0.25}})


def test_overrides_read_back_from_the_file():
    overrides = {
        "2": {"fill_first": "right", "left_rows": "unlimited", "right_rows": 1},
        'name:a "b"\\c': {"centre_master": False, "left_width": 0.3, "right_width": 0.25},
        "special:scratch": {"left_rows": 0},
    }
    lua = write(CAT, {"step": 0.07, "left_width": 0.4}, overrides)

    assert read_overrides(CAT, lua) == overrides
    assert read(CAT, lua) == {"step": 0.07, "left_width": 0.4}


def test_reading_overrides_keeps_the_workspace_order():
    lua = write(CAT, {}, {"9": {"left_rows": 2}, "1": {"left_rows": 3}})

    assert list(read_overrides(CAT, lua)) == ["9", "1"]


def test_read_overrides_skips_keys_and_values_it_doesnt_own():
    lua = write(CAT, {}, {"2": {"left_rows": 2}}).replace(
        "left_rows = 2,", 'left_rows = 2,\n        min_width = 0.2,\n        fill_first = "up",\n        bogus = 1,')

    assert read_overrides(CAT, lua) == {"2": {"left_rows": 2}}


@pytest.mark.skipif(shutil.which("luac") is None, reason="needs luac")
def test_the_file_with_workspace_rules_is_valid_lua(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    path.write_text(write(CAT, EVERY_SETTING_CHANGED, {'a"\\b': {"left_rows": 0, "centre_master": True}}))

    subprocess.run(["luac", "-p", str(path)], check=True)
