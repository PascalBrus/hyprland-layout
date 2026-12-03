from textwrap import dedent

from catalogue import load
from keys import Bind
from lua_import import read

CAT = load()

FOCUS_LEFT = 'hl.dsp.focus({ direction = "left" })'
WIDER = 'hl.dsp.layout("resize wider")'
DRAG = "hl.dsp.window.drag()"
SWAP_NEXT = "hl.dsp.window.swap({ next = true })"


def entry(tmp_path, text, **more):
    (tmp_path / "hyprland.lua").write_text(dedent(text))
    for name, body in more.items():
        (tmp_path / f"{name}.lua").write_text(dedent(body))
    return tmp_path / "hyprland.lua"


def targets(found):
    """Bind target Lua -> [Bind], the binds read that belong to a target."""
    out = {}
    for b in found.binds:
        if b.target:
            out.setdefault(b.target, []).append(Bind(b.combo, b.options))
    return out


def test_binds_for_the_dispatchers_map_to_their_bind_targets_with_options(tmp_path):
    found = read(CAT, entry(tmp_path, """\
        local mod = "SUPER"
        hl.bind(mod .. " + H", hl.dsp.focus({ direction = "left" }))
        hl.bind("SUPER + ALT + L", hl.dsp.layout("resize wider"), { repeating = true, description = "wider" })
        hl.bind("SUPER + mouse:272", hl.dsp.window.drag(), { mouse = true })
        hl.bind("SUPER + N", hl.dsp.window.swap({ next = true }), { locked = false })
        """))

    assert targets(found) == {
        FOCUS_LEFT: [Bind("SUPER + H", {})],
        WIDER: [Bind("SUPER + ALT + L", {"repeating": True, "description": "wider"})],
        DRAG: [Bind("SUPER + mouse:272", {"mouse": True})],
        SWAP_NEXT: [Bind("SUPER + N", {})],  # a switch that is off is left out
    }
    assert [b.where for b in found.binds] == ["hyprland.lua:2", "hyprland.lua:3", "hyprland.lua:4",
                                              "hyprland.lua:5"]
    assert found.couldnt == []


def test_options_the_app_doesnt_edit_are_kept_as_read(tmp_path):
    found = read(CAT, entry(tmp_path, """\
        hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }), { long_press = true, transparent = true,
                                                                     repeating = true })
        """))

    assert targets(found) == {
        FOCUS_LEFT: [Bind("SUPER + H", {"long_press": True, "transparent": True, "repeating": True})]}


def test_function_binds_go_to_couldnt_import_and_still_count_as_binds_on_their_keys(tmp_path):
    found = read(CAT, entry(tmp_path, """\
        hl.bind("SUPER + X", function() hl.dispatch(hl.dsp.layout("reset")) end)
        local function mine() end
        hl.bind("SUPER + Y", mine)
        """))

    assert targets(found) == {}
    assert [(p.where, p.what) for p in found.couldnt] == [
        ("hyprland.lua:1", "SUPER + X: a bind that runs a Lua function; if it runs a threecol dispatcher, redo it"
                           " in the app"),
        ("hyprland.lua:3", "SUPER + Y: a bind that runs a Lua function; if it runs a threecol dispatcher, redo it"
                           " in the app")]
    assert [(b.combo, b.what, b.read) for b in found.binds] == [("SUPER + X", "a Lua function", False),
                                                               ("SUPER + Y", "a Lua function", False)]


def test_binds_in_a_loop_or_a_function_go_to_couldnt_import_when_they_may_run_a_dispatcher(tmp_path):
    found = read(CAT, entry(tmp_path, """\
        local function bind(key, action, opts)
            hl.unbind(key)
            hl.bind(key, action, opts)
        end
        for _, k in ipairs({ "H", "L" }) do
            hl.bind("SUPER + " .. k, hl.dsp.layout("resize wider"))
            hl.bind("SUPER + " .. k, hl.dsp.exec_cmd("kitty"))
        end
        bind("SUPER + R", hl.dsp.layout("reset"))
        """))

    assert found.binds == []
    assert [(p.where, p.what) for p in found.couldnt] == [
        ("hyprland.lua:3", "hl.bind inside a function"),
        ("hyprland.lua:6", "hl.bind in a loop")]


def test_a_bind_that_runs_something_else_is_found_with_what_it_runs(tmp_path):
    found = read(CAT, entry(tmp_path, """\
        hl.bind("SUPER + Return", hl.dsp.exec_cmd("kitty"))
        hl.bind("SUPER + H", hl.dsp.focus({ direction = "l" }))
        """))

    assert targets(found) == {}
    assert [(b.key, b.combo, b.what, b.where) for b in found.binds] == [
        ("SUPER + Return", "SUPER + Return", 'hl.dsp.exec_cmd("kitty")', "hyprland.lua:1"),
        ("SUPER + H", "SUPER + H", 'hl.dsp.focus({ direction = "l" })', "hyprland.lua:2")]
    assert found.couldnt == []


def test_the_key_is_kept_as_written_and_the_combo_in_the_one_spelling(tmp_path):
    found = read(CAT, entry(tmp_path, """\
        hl.bind("MOD4 + h", hl.dsp.focus({ direction = "left" }))
        hl.bind("SHIFT+SUPER+L", hl.dsp.layout("resize wider"))
        """))

    assert [(b.key, b.combo) for b in found.binds] == [("MOD4 + h", "SUPER + H"),
                                                      ("SHIFT+SUPER+L", "SUPER + SHIFT + L")]


def test_hl_unbind_removes_the_binds_before_it_on_that_key_string(tmp_path):
    found = read(CAT, entry(tmp_path, """\
        hl.bind("SUPER + H", hl.dsp.exec_cmd("kitty"))
        hl.bind("MOD4 + H", hl.dsp.exec_cmd("foot"))
        hl.unbind("super+h")  -- case and spaces don't count, MOD4 does
        hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }))
        """))

    assert [(b.key, b.what) for b in found.binds] == [("MOD4 + H", 'hl.dsp.exec_cmd("foot")'),
                                                     ("SUPER + H", FOCUS_LEFT)]


def test_binds_are_read_from_required_files(tmp_path):
    found = read(CAT, entry(tmp_path, 'require("binds")\n', binds="""\
        hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }))
        """))

    assert [(b.target, b.where) for b in found.binds] == [(FOCUS_LEFT, "binds.lua:1")]


def test_a_bind_for_a_dispatcher_it_cant_read_goes_to_couldnt_import(tmp_path):
    found = read(CAT, entry(tmp_path, """\
        hl.bind(KEY, hl.dsp.focus({ direction = "left" }))
        hl.bind("SUPER + K", hl.dsp.layout(MSG))
        hl.bind("SUPER + J", hl.dsp.focus({ direction = "down" }), { description = DESC })
        """))

    assert targets(found) == {'hl.dsp.focus({ direction = "down" })': [Bind("SUPER + J", {})]}
    assert [(p.where, p.what) for p in found.couldnt] == [
        ("hyprland.lua:1", "hl.bind with a key it can't read: KEY isn't a local it can read"),
        ("hyprland.lua:2", "SUPER + K: a bind that runs something it can't read; if it runs a threecol dispatcher,"
                           " redo it in the app"),
        ("hyprland.lua:3", "SUPER + J: the bind option description: DESC isn't a local it can read; left out")]


def test_a_bind_in_a_loop_that_cant_be_a_targets_is_left_to_hyprctl(tmp_path):
    found = read(CAT, entry(tmp_path, """\
        for key = 1, 9 do
            hl.bind("SUPER + " .. key, hl.dsp.focus({ workspace = key }))
        end
        hl.bind("switch:on:Lid Switch", function() end)
        """))

    assert found.binds == []
    assert [(p.where, p.what) for p in found.couldnt] == [
        ("hyprland.lua:4", "switch:on:Lid Switch: a bind that runs a Lua function; if it runs a threecol"
                           " dispatcher, redo it in the app")]


def test_calls_in_an_if_go_to_couldnt_import_like_calls_in_a_loop(tmp_path):
    found = read(CAT, entry(tmp_path, """\
        hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }))
        if os.getenv("LAPTOP") then
            hl.config({ plugin = { threecol = { left_width = 0.3 } } })
            hl.unbind("SUPER + H")
        elseif false then
            hl.bind("SUPER + L", hl.dsp.layout("resize wider"))
            hl.workspace_rule({ workspace = "3", layout_opts = { left_rows = 2 } })
        else
            require("laptop")
        end
        """, laptop='hl.config({ plugin = { threecol = { step = 0.2 } } })\n'))

    assert found.settings == {} and found.overrides == {}
    assert targets(found) == {FOCUS_LEFT: [Bind("SUPER + H")]}  # the hl.unbind may not run
    assert [(p.where, p.what) for p in found.couldnt] == [
        ("hyprland.lua:3", "hl.config in an if"),
        ("hyprland.lua:6", "hl.bind in an if"),
        ("hyprland.lua:7", "hl.workspace_rule with layout_opts in an if"),
        ("hyprland.lua:9", 'require("laptop") in an if: its file isn\'t read')]
