import shutil
import subprocess

import pytest

from catalogue import load
from settings_file import read, write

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
