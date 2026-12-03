from textwrap import dedent

import pytest

from catalogue import load
from lua_import import read

CAT = load()


def files(tmp_path, **texts):
    """Write the user's files into tmp_path; `core__general` is core/general.lua."""
    for name, text in texts.items():
        path = tmp_path / (name.replace("__", "/") + ".lua")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dedent(text))
    return tmp_path / "hyprland.lua"


def values(found):
    return {name: s.value for name, s in found.settings.items()}


def wheres(found):
    return {name: s.where for name, s in found.settings.items()}


def test_a_literal_hl_config_sets_threecol_settings_with_their_lines(tmp_path):
    entry = files(tmp_path, hyprland="""\
        hl.config({
            general = { layout = "threecol" },
            plugin = {
                threecol = {
                    left_width = 0.3,
                    right_rows = "unlimited",
                    wrap = { focus = false },
                },
            },
        })
        """)

    found = read(CAT, entry)

    assert values(found) == {"left_width": 0.3, "right_rows": "unlimited", "wrap.focus": False}
    assert wheres(found) == {"left_width": "hyprland.lua:5", "right_rows": "hyprland.lua:6",
                             "wrap.focus": "hyprland.lua:7"}
    assert found.couldnt == []


def test_locals_and_concatenation_are_followed(tmp_path):
    entry = files(tmp_path, hyprland="""\
        local side = "ri" .. "ght"
        local width = 0.3
        local opts = { left_width = width, fill_first = side }
        hl.config({ plugin = { threecol = opts } })
        """)

    found = read(CAT, entry)

    assert values(found) == {"left_width": 0.3, "fill_first": "right"}
    assert wheres(found) == {"left_width": "hyprland.lua:3", "fill_first": "hyprland.lua:3"}


def test_requires_are_followed_in_the_order_lua_runs_them(tmp_path):
    entry = files(
        tmp_path,
        hyprland="""\
            require("core.general")
            require "custom"
            hl.config({ plugin = { threecol = { step = 0.1 } } })
            """,
        core__general="""\
            hl.config({ plugin = { threecol = { step = 0.02, left_rows = 2 } } })
            """,
        custom__init="""\
            hl.config({ plugin = { threecol = { left_rows = 3 } } })
            require("core.general") -- already run: Lua runs a module once
            """)

    found = read(CAT, entry)

    assert values(found) == {"step": 0.1, "left_rows": 3}
    assert wheres(found) == {"step": "hyprland.lua:3", "left_rows": "custom/init.lua:1"}


def test_the_settings_file_is_left_out(tmp_path):
    entry = files(
        tmp_path,
        hyprland="""\
            hl.config({ plugin = { threecol = { step = 0.1 } } })
            require("threecol-settings")
            """,
        **{"threecol-settings": 'hl.config({ plugin = { threecol = { left_rows = 3 } } })\n'})

    found = read(CAT, entry, skip=tmp_path / "threecol-settings.lua")

    assert values(found) == {"step": 0.1}


def test_workspace_rules_give_overrides_and_layouts(tmp_path):
    entry = files(tmp_path, hyprland="""\
        local web = "name:" .. "web"
        hl.workspace_rule({ workspace = "2", layout = "threecol",
                            layout_opts = { left_rows = "unlimited", fill_first = "right" } })
        hl.workspace_rule({ workspace = web, layout_opts = { centre_master = 0, left_width = 0.3 } })
        hl.workspace_rule({ workspace = "2", layout_opts = { left_rows = 2 } })
        hl.workspace_rule({ workspace = "5", layout = "dwindle", persistent = true })
        """)

    found = read(CAT, entry)

    overrides = {ws: {name: s.value for name, s in opts.items()} for ws, opts in found.overrides.items()}
    assert overrides == {(None, "2"): {"left_rows": 2, "fill_first": "right"},
                         (None, "name:web"): {"centre_master": False, "left_width": 0.3}}
    assert found.overrides[(None, "2")]["left_rows"].where == "hyprland.lua:5"
    assert found.rules == [{"workspaceString": "2", "layout": "threecol"},
                           {"workspaceString": "5", "layout": "dwindle"}]
    assert found.couldnt == []


def test_what_it_cant_read_goes_to_couldnt_import_with_file_and_line(tmp_path):
    entry = files(
        tmp_path,
        hyprland="""\
            require("core.rules")
            hl.config({ plugin = { threecol = {
                left_width = 2,
                stack_width = 0.3,
                right_width = get_width(),
                min_width = 0.15,
            } } })
            local function setup()
                hl.config({ plugin = { threecol = { step = 0.1 } } })
            end
            """,
        core__rules="""\
            for i = 1, 10 do
                hl.workspace_rule({ workspace = tostring(i), persistent = true })
                hl.workspace_rule({ workspace = tostring(i), layout_opts = { left_rows = i } })
            end
            hl.workspace_rule({ workspace = "3", layout_opts = { stack_width = 0.3, left_rows = -1,
                                                               fill_first = "middle", right_rows = 2 } })
            """)

    found = read(CAT, entry)

    assert [(p.where, p.what) for p in found.couldnt] == [
        ("core/rules.lua:3", "hl.workspace_rule with layout_opts in a loop"),
        ("core/rules.lua:5", "unknown layout_opts key stack_width (workspace 3)"),
        ("core/rules.lua:5", "layout_opts left_rows for workspace 3: -1 is not a value left_rows can take;"
                             " it follows the global value"),
        ("core/rules.lua:6", 'layout_opts fill_first for workspace 3: "middle" is not a value fill_first can take;'
                             " it follows the global value"),
        ("hyprland.lua:4", "unknown setting plugin.threecol.stack_width"),
        ("hyprland.lua:9", "hl.config inside a function"),
    ]
    # Read, but not usable as they stand: the import step decides (the live value, else the default).
    assert values(found)["left_width"].why == "2 is not a value left_width can take"
    assert values(found)["right_width"].why == "the result of get_width()"
    assert values(found)["min_width"] == 0.15
    assert {ws: list(opts) for ws, opts in found.overrides.items()} == {(None, "3"): ["right_rows"]}


def test_a_missing_hyprland_lua_is_listed_without_a_line(tmp_path):
    found = read(CAT, tmp_path / "hyprland.lua")

    assert [(p.where, p.what) for p in found.couldnt] == [
        ("hyprland.lua", "couldn't read the file: No such file or directory")]


def test_a_file_it_cant_parse_is_listed_and_what_came_before_is_kept(tmp_path):
    entry = files(tmp_path, hyprland="""\
        hl.config({ plugin = { threecol = { step = 0.1 } } })
        hl.config({ plugin = { threecol = { left_rows = 2 } )
        """)

    found = read(CAT, entry)

    assert values(found) == {"step": 0.1}
    assert [p.where for p in found.couldnt] == ["hyprland.lua:2"]
    assert found.couldnt[0].what.startswith("couldn't read the rest of the file")


@pytest.mark.parametrize("bad", [r'"\xZZ"', r'"\x4"', r'"\u{}"', r'"\u{zz}"', r'"\u41"', r'"\u{41"',
                                 r'"\u{110000000}"', r'"\300"', "0x", "0x.", "0xp1"])
def test_a_malformed_escape_or_number_goes_to_couldnt_import(tmp_path, bad):
    entry = files(tmp_path, hyprland=f"""\
        hl.config({{ plugin = {{ threecol = {{ step = 0.1 }} }} }})
        local x = {bad}
        """)

    found = read(CAT, entry)  # doesn't raise

    assert [p.where for p in found.couldnt] == ["hyprland.lua:2"]
    assert found.couldnt[0].what.startswith("couldn't read the rest of the file")
