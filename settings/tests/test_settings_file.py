import shutil
import subprocess

import pytest

from catalogue import load
from keys import Bind
from settings_file import binds_part, needs_newer, read, read_binds, read_overrides, read_bound, read_unbinds, read_unbound, write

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
if hl.get_config("plugin.threecol.left_width") ~= nil then
    pcall(hl.config, {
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
if hl.get_config("plugin.threecol.left_width") ~= nil then
    pcall(hl.config, {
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
    lua = write(CAT, {"step": 0.07}).replace("step = 0.07,", "step = 0.07,\n            bogus = 3,\n"
                                              "            -- left_rows = 2,")

    assert read(CAT, lua) == {"step": 0.07}


# ---- settings the running build lacks (#101) ----

def test_a_setting_the_build_lacks_is_written_as_a_commented_out_line():
    lua = write(CAT, {"left_width": 0.3, "step": 0.07, "wrap.focus": False, "wrap.swap": False},
                missing={"step", "wrap.swap"})

    assert lua == HEADER + """
if hl.get_config("plugin.threecol.left_width") ~= nil then
    pcall(hl.config, {
        plugin = {
            threecol = {
                left_width = 0.3,
                -- threecol-settings: needs newer threecol: step = 0.07,
                wrap = {
                    focus = false,
                    -- threecol-settings: needs newer threecol: swap = false,
                },
            },
        },
    })
end
"""


def test_a_table_whose_settings_the_build_all_lacks_is_commented_out_whole():
    # Builds before #81 have a bool plugin:threecol:wrap: a wrap = { } table, even empty, is a config error.
    lua = write(CAT, {"wrap.focus": False, "wrap.move": False, "binds.swap": False, "binds.cycle_next": False},
                missing={"wrap.focus", "wrap.move", "binds.swap"})

    assert lua == HEADER + """
if hl.get_config("plugin.threecol.left_width") ~= nil then
    pcall(hl.config, {
        plugin = {
            threecol = {
                -- threecol-settings: needs newer threecol: wrap = {
                    -- threecol-settings: needs newer threecol: focus = false,
                    -- threecol-settings: needs newer threecol: move = false,
                -- threecol-settings: needs newer threecol: },
                binds = {
                    -- threecol-settings: needs newer threecol: swap = false,
                    cycle_next = false,
                },
            },
        },
    })
end
"""
    assert read(CAT, lua) == {"wrap.focus": False, "wrap.move": False, "binds.swap": False, "binds.cycle_next": False}
    assert needs_newer(CAT, lua) == {"wrap.focus", "wrap.move", "binds.swap"}


def test_a_layout_opts_key_the_build_lacks_is_written_as_a_commented_out_line():
    lua = write(CAT, {}, {(None, "2"): {"left_rows": 2, "centre_master": False}}, missing={"centre_master"})

    assert lua == CONFIG_EMPTY + """
hl.workspace_rule({
    workspace = "2",
    layout_opts = {
        left_rows = 2,
        -- threecol-settings: needs newer threecol: centre_master = false,
    },
})
"""


def test_commented_out_values_read_back_global_and_per_workspace():
    values = {"left_width": 0.3, "step": 0.07, "wrap.swap": False, "left_rows": "unlimited"}
    overrides = {(None, "2"): {"left_rows": 2, "centre_master": False}, (None, "name:web"): {"centre_master": True}}

    lua = write(CAT, values, overrides, missing={"step", "wrap.swap", "centre_master"})

    assert read(CAT, lua) == values
    assert read_overrides(CAT, lua) == overrides
    assert needs_newer(CAT, lua) == {"step", "wrap.swap", "centre_master"}


def test_every_setting_commented_out_reads_back():
    every = {s.name for s in CAT.settings}
    lua = write(CAT, EVERY_SETTING_CHANGED, missing=every)

    assert read(CAT, lua) == EVERY_SETTING_CHANGED
    assert needs_newer(CAT, lua) == every


def test_a_file_without_commented_out_lines_needs_nothing_newer():
    assert needs_newer(CAT, write(CAT, EVERY_SETTING_CHANGED, {(None, "2"): {"left_rows": 1}})) == set()


@pytest.mark.skipif(shutil.which("luac") is None, reason="needs luac")
def test_the_file_with_commented_out_lines_is_valid_lua(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    every = {s.name for s in CAT.settings}
    path.write_text(write(CAT, EVERY_SETTING_CHANGED, {(None, "2"): {"left_rows": 0, "centre_master": True}}, missing=every))

    subprocess.run(["luac", "-p", str(path)], check=True)


# ---- workspace rules ----

CONFIG_EMPTY = HEADER + """
if hl.get_config("plugin.threecol.left_width") ~= nil then
    pcall(hl.config, {
        plugin = {
            threecol = {
            },
        },
    })
end
"""


def test_writes_one_workspace_rule_per_workspace_after_the_config():
    lua = write(CAT, {}, {
        (None, "2"): {"fill_first": "right", "left_rows": "unlimited", "right_rows": 1},
        (None, "name:web"): {"centre_master": False, "left_width": 0.3},
    })

    assert lua == CONFIG_EMPTY + """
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
    lua = write(CAT, {}, {(None, ' r[1-3] w"x\\y'): {"left_rows": 0}})

    assert '    workspace = " r[1-3] w\\"x\\\\y",\n' in lua


def test_a_workspace_with_no_overrides_left_is_dropped():
    assert write(CAT, {}, {(None, "3"): {}}) == CONFIG_EMPTY


def test_an_override_equal_to_the_default_is_still_written():
    assert "        left_width = 0.25,\n" in write(CAT, {}, {(None, "4"): {"left_width": 0.25}})


def test_overrides_read_back_from_the_file():
    overrides = {
        (None, "2"): {"fill_first": "right", "left_rows": "unlimited", "right_rows": 1},
        (None, 'name:a "b"\\c'): {"centre_master": False, "left_width": 0.3, "right_width": 0.25},
        (None, "special:scratch"): {"left_rows": 0},
    }
    lua = write(CAT, {"step": 0.07, "left_width": 0.4}, overrides)

    assert read_overrides(CAT, lua) == overrides
    assert read(CAT, lua) == {"step": 0.07, "left_width": 0.4}


def test_reading_overrides_keeps_the_workspace_order():
    lua = write(CAT, {}, {(None, "9"): {"left_rows": 2}, (None, "1"): {"left_rows": 3}})

    assert list(read_overrides(CAT, lua)) == [(None, "9"), (None, "1")]


def test_read_overrides_skips_keys_and_values_it_doesnt_own():
    lua = write(CAT, {}, {(None, "2"): {"left_rows": 2}}).replace(
        "left_rows = 2,", 'left_rows = 2,\n        min_width = 0.2,\n        fill_first = "up",\n        bogus = 1,')

    assert read_overrides(CAT, lua) == {(None, "2"): {"left_rows": 2}}


@pytest.mark.skipif(shutil.which("luac") is None, reason="needs luac")
def test_the_file_with_workspace_rules_is_valid_lua(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    path.write_text(write(CAT, EVERY_SETTING_CHANGED, {(None, 'a"\\b'): {"left_rows": 0, "centre_master": True}}))

    subprocess.run(["luac", "-p", str(path)], check=True)


# ---- Monitor overrides ----

def test_monitor_overrides_come_after_the_workspace_overrides_sorted_by_description():
    lua = write(CAT, {}, {
        ("LG Electronics LG ULTRAWIDE 0x1", None): {"left_width": 0.3},
        (None, "2"): {"left_rows": 2},
        ("BOE 0x0BCA", None): {"left_rows": 0, "fill_first": "right"},
        (None, "name:web"): {"centre_master": False},
    })

    assert lua == CONFIG_EMPTY + """
hl.workspace_rule({
    workspace = "2",
    layout_opts = {
        left_rows = 2,
    },
})

hl.workspace_rule({
    workspace = "name:web",
    layout_opts = {
        centre_master = false,
    },
})

hl.workspace_rule({
    workspace = "m[desc:BOE 0x0BCA]",
    layout_opts = {
        left_rows = 0,
        fill_first = "right",
    },
})

hl.workspace_rule({
    workspace = "m[desc:LG Electronics LG ULTRAWIDE 0x1]",
    layout_opts = {
        left_width = 0.3,
    },
})
"""


def test_a_monitor_with_no_overrides_left_is_dropped():
    assert write(CAT, {}, {("BOE 0x0BCA", None): {}}) == CONFIG_EMPTY


def test_a_monitor_override_the_build_lacks_is_written_as_a_commented_out_line_and_reads_back():
    overrides = {("BOE 0x0BCA", None): {"left_rows": 2, "centre_master": False}}
    lua = write(CAT, {}, overrides, missing={"centre_master"})

    assert lua == CONFIG_EMPTY + """
hl.workspace_rule({
    workspace = "m[desc:BOE 0x0BCA]",
    layout_opts = {
        left_rows = 2,
        -- threecol-settings: needs newer threecol: centre_master = false,
    },
})
"""
    assert read_overrides(CAT, lua) == overrides
    assert needs_newer(CAT, lua) == {"centre_master"}


def test_monitor_overrides_read_back_from_the_file():
    overrides = {
        (None, "2"): {"left_rows": 2},
        ("BOE 0x0BCA", None): {"left_rows": 0, "fill_first": "right"},
        ('Dell "U2720Q" \\ 0x1', None): {"left_width": 0.3, "centre_master": False},
    }

    assert read_overrides(CAT, write(CAT, {}, overrides)) == overrides


def test_monitor_workspace_overrides_come_last_sorted_by_description_then_workspace_number():
    lua = write(CAT, {}, {
        ("LG", "10"): {"left_rows": 1},
        ("LG", "2"): {"left_rows": 2},
        ("BOE", "3"): {"left_width": 0.3},
        ("LG", None): {"left_rows": 0},
        (None, "1"): {"right_rows": 1},
    })

    assert lua == CONFIG_EMPTY + """
hl.workspace_rule({
    workspace = "1",
    layout_opts = {
        right_rows = 1,
    },
})

hl.workspace_rule({
    workspace = "m[desc:LG]",
    layout_opts = {
        left_rows = 0,
    },
})

hl.workspace_rule({
    workspace = "r[3-3] m[desc:BOE]",
    layout_opts = {
        left_width = 0.3,
    },
})

hl.workspace_rule({
    workspace = "r[2-2] m[desc:LG]",
    layout_opts = {
        left_rows = 2,
    },
})

hl.workspace_rule({
    workspace = "r[10-10] m[desc:LG]",
    layout_opts = {
        left_rows = 1,
    },
})
"""


def test_all_three_kinds_of_override_read_back_from_the_file():
    overrides = {
        (None, "2"): {"left_rows": 2},
        (None, "name:web"): {"centre_master": False},
        ("BOE 0x0BCA", None): {"left_rows": 0, "fill_first": "right"},
        ("BOE 0x0BCA", "2"): {"left_width": 0.3},
        ('Dell "U2720Q" \\ 0x1', "12"): {"right_rows": 1, "centre_master": False},
    }

    assert read_overrides(CAT, write(CAT, {}, overrides)) == overrides


def test_a_monitor_workspace_override_the_build_lacks_reads_back():
    overrides = {("BOE", "4"): {"left_rows": 2, "centre_master": False}}
    lua = write(CAT, {}, overrides, missing={"centre_master"})

    assert read_overrides(CAT, lua) == overrides
    assert needs_newer(CAT, lua) == {"centre_master"}


def test_a_workspace_rule_that_isnt_a_whole_monitor_selector_reads_back_as_a_workspace_override():
    overrides = {(None, "m[desc:A] x"): {"left_rows": 1}, (None, "m[eDP-1]"): {"left_rows": 2},
                 (None, "r[1-3] m[desc:A]"): {"left_rows": 3}, (None, "r[0-0] m[desc:A]"): {"left_rows": 4},
                 (None, "r[2-2] m[desc:A] x"): {"left_rows": 0}}

    assert read_overrides(CAT, write(CAT, {}, overrides)) == overrides


@pytest.mark.parametrize("workspace", ["m[desc:X] r[3-3]", "m[desc:X]]", "r[3-3] m[desc:X]]"])
def test_a_description_ends_at_the_first_bracket(workspace):
    """Saved before the app refused them: a Workspace override, not a monitor with a broken description."""
    overrides = {(None, workspace): {"left_rows": 1}}

    assert read_overrides(CAT, write(CAT, {}, overrides)) == overrides


# ---- binds ----

FOCUS_LEFT = 'hl.dsp.focus({ direction = "left" })'
FOCUS_RIGHT = 'hl.dsp.focus({ direction = "right" })'
RESET = 'hl.dsp.layout("reset")'
WIDER = 'hl.dsp.layout("resize wider")'
DRAG = "hl.dsp.window.drag()"

def test_binds_come_after_hl_config_each_unbound_first_in_catalogue_order():
    lua = write(CAT, {}, binds={
        RESET: [Bind("SUPER + R")],
        FOCUS_RIGHT: [Bind("SUPER + L")],
        FOCUS_LEFT: [Bind("SUPER + H"), Bind("SUPER + Left")],
    })

    assert lua == CONFIG_EMPTY + """
hl.unbind("SUPER + H")
hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }))
hl.unbind("SUPER + Left")
hl.bind("SUPER + Left", hl.dsp.focus({ direction = "left" }))
hl.unbind("SUPER + L")
hl.bind("SUPER + L", hl.dsp.focus({ direction = "right" }))
hl.unbind("SUPER + R")
hl.bind("SUPER + R", hl.dsp.layout("reset"))
"""


def test_the_unbind_is_skipped_for_a_combo_an_outside_bind_uses():
    lua = write(CAT, {}, binds={
        FOCUS_LEFT: [Bind("SUPER + H"), Bind("SUPER + J")],
        RESET: [Bind("SUPER + R")],
    }, keep_bound={"SUPER + J", "SUPER + Return"})

    assert lua == CONFIG_EMPTY + """
hl.unbind("SUPER + H")
hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }))
hl.bind("SUPER + J", hl.dsp.focus({ direction = "left" }))
hl.unbind("SUPER + R")
hl.bind("SUPER + R", hl.dsp.layout("reset"))
"""


def test_the_keys_import_found_are_unbound_in_the_users_spelling_before_the_binds():
    lua = write(CAT, {}, binds={FOCUS_LEFT: [Bind("SUPER + H")]},
                unbind=["MOD4 + H", "SHIFT + SUPER + L", "SUPER + R"])

    assert lua == CONFIG_EMPTY + """
hl.unbind("MOD4 + H") -- found by import
hl.unbind("SHIFT + SUPER + L") -- found by import
hl.unbind("SUPER + R") -- found by import
hl.unbind("SUPER + H")
hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }))
"""


def test_a_key_import_found_stays_bound_when_a_bind_outside_the_app_uses_it():
    # keep_bound: combos hyprctl lists outside binds on, spelling unknown;
    # keep_keys: the spellings of the outside binds in the user's files.
    lua = write(CAT, {}, binds={FOCUS_LEFT: [Bind("SUPER + H"), Bind("SUPER + J")]},
                unbind=["MOD4 + H", "SUPER + J", "MOD4 + K", "SUPER+L"],
                keep_bound={"SUPER + K"}, keep_keys={"super + j", "SUPER + L"})

    assert lua == CONFIG_EMPTY + """
hl.unbind("MOD4 + H") -- found by import
-- hl.unbind("SUPER + J") -- found by import; kept: a bind outside the app uses it
-- hl.unbind("MOD4 + K") -- found by import; kept: a bind outside the app uses it
-- hl.unbind("SUPER+L") -- found by import; kept: a bind outside the app uses it
hl.unbind("SUPER + H")
hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }))
hl.bind("SUPER + J", hl.dsp.focus({ direction = "left" }))
"""


def test_the_keys_import_found_read_back_kept_or_not():
    lua = write(CAT, {}, binds={FOCUS_LEFT: [Bind("SUPER + H")]}, unbind=["MOD4 + H", "SUPER + \"J\""],
                keep_keys={'SUPER + "J"'})

    assert read_unbinds(lua) == ["MOD4 + H", 'SUPER + "J"']
    assert read_binds(CAT, lua) == {FOCUS_LEFT: [Bind("SUPER + H")]}
    assert read_unbinds(write(CAT, {})) == []
    # What the file unbinds when Hyprland loads it: the kept key is a comment.
    assert read_unbound(lua) == ["MOD4 + H", "SUPER + H"]


SWAP_NEXT = 'hl.dsp.layout("swapnext")'


def test_a_combo_the_users_own_bind_already_makes_and_save_cant_remove_is_left_to_it():
    # theirs: (target, combo) pairs a bind in the user's files makes that
    # Save can't unbind (clashes.stays): writing the app's too would run it twice.
    binds = {FOCUS_LEFT: [Bind("SUPER + H")], SWAP_NEXT: [Bind("SUPER + P", {"locked": True})]}
    lua = write(CAT, {}, binds=binds, unbind=["SUPER + P"], keep_keys={"SUPER + P"},
                theirs={(SWAP_NEXT, "SUPER + P")})

    assert lua == CONFIG_EMPTY + """
-- hl.unbind("SUPER + P") -- found by import; kept: a bind outside the app uses it
hl.unbind("SUPER + H")
hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }))
-- hl.bind("SUPER + P", hl.dsp.layout("swapnext"), { locked = true }) -- your own bind makes it; Save can't remove that
"""
    assert read_binds(CAT, lua) == binds
    assert read_bound(lua) == ["SUPER + H"]  # what Hyprland binds when it loads the file


def test_a_combo_on_two_targets_is_unbound_once_so_both_binds_stay():
    lua = write(CAT, {}, binds={FOCUS_LEFT: [Bind("SUPER + J")], RESET: [Bind("SUPER + J")]})

    assert lua == CONFIG_EMPTY + """
hl.unbind("SUPER + J")
hl.bind("SUPER + J", hl.dsp.focus({ direction = "left" }))
hl.bind("SUPER + J", hl.dsp.layout("reset"))
"""


def test_bind_options_mouse_targets_and_kept_options():
    lua = write(CAT, {}, binds={
        WIDER: [Bind("SUPER + ALT + L", {"repeating": True}),
                Bind("SUPER + ALT + Right", {"repeating": False, "locked": True, "release": True,
                                             "non_consuming": True, "description": 'Say "wider"\\now'})],
        DRAG: [Bind("SUPER + mouse:272", {"mouse": True})],
        RESET: [Bind("SUPER + R", {"transparent": True, "long_press": False, "description": ""})],
    })

    assert lua == CONFIG_EMPTY + """
hl.unbind("SUPER + mouse:272")
hl.bind("SUPER + mouse:272", hl.dsp.window.drag(), { mouse = true })
hl.unbind("SUPER + ALT + L")
hl.bind("SUPER + ALT + L", hl.dsp.layout("resize wider"), { repeating = true })
hl.unbind("SUPER + ALT + Right")
hl.bind("SUPER + ALT + Right", hl.dsp.layout("resize wider"), { locked = true, release = true, non_consuming = true, description = "Say \\"wider\\"\\\\now" })
hl.unbind("SUPER + R")
hl.bind("SUPER + R", hl.dsp.layout("reset"), { long_press = false, transparent = true })
"""


# A combo for every Bind target, two with every option.
EVERY_TARGET_BOUND = {
    t.lua: [Bind(f"SUPER + code:{100 + i}", dict(t.options))]
    for i, t in enumerate(t for d in CAT.dispatchers for t in d.targets)
}
EVERY_TARGET_BOUND[FOCUS_LEFT] = [
    Bind("SUPER + H"),
    Bind("SUPER + CTRL + H", {"repeating": True, "locked": True, "release": True, "non_consuming": True,
                              "description": 'a "quoted", {braced} = text\\'}),
]
EVERY_TARGET_BOUND[WIDER] = [Bind("SUPER + ALT + L", {"repeating": True, "transparent": True, "long_press": False})]


def test_binds_and_their_options_read_back():
    lua = write(CAT, EVERY_SETTING_CHANGED, {(None, "2"): {"left_rows": 0}}, EVERY_TARGET_BOUND)

    assert read_binds(CAT, lua) == EVERY_TARGET_BOUND
    assert read(CAT, lua) == EVERY_SETTING_CHANGED
    assert read_overrides(CAT, lua) == {(None, "2"): {"left_rows": 0}}


def test_binds_come_after_the_workspace_rules():
    lua = write(CAT, {}, {(None, "2"): {"left_rows": 0}}, {RESET: [Bind("SUPER + R")]})

    assert lua.endswith("""
hl.workspace_rule({
    workspace = "2",
    layout_opts = {
        left_rows = 0,
    },
})

hl.unbind("SUPER + R")
hl.bind("SUPER + R", hl.dsp.layout("reset"))
""")


def test_no_binds_read_back_as_none():
    assert read_binds(CAT, write(CAT, {"step": 0.07})) == {}


@pytest.mark.skipif(shutil.which("luac") is None, reason="needs luac")
def test_the_file_with_binds_is_valid_lua(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    path.write_text(write(CAT, EVERY_SETTING_CHANGED, binds=EVERY_TARGET_BOUND))

    subprocess.run(["luac", "-p", str(path)], check=True)


def test_the_binds_part_is_what_the_bind_lines_say_commented_out_or_not():
    binds = {FOCUS_LEFT: [Bind("SUPER + H")], SWAP_NEXT: [Bind("SUPER + P")]}
    lua = write(CAT, {"step": 0.07}, binds=binds, unbind=["MOD4 + H"], theirs={(SWAP_NEXT, "SUPER + P")})

    assert binds_part(lua) == [
        'hl.unbind("MOD4 + H") -- found by import',
        'hl.unbind("SUPER + H")',
        'hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }))',
        'hl.unbind("SUPER + P")',
        '-- hl.bind("SUPER + P", hl.dsp.layout("swapnext")) -- your own bind makes it; Save can\'t remove that',
    ]
    assert binds_part(write(CAT, {"step": 0.07})) == []
