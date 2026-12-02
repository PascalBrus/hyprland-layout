"""The key clash rules (#100, #110): through the Model for a combo the user
adds, and through clashes for the live binds Hyprland reports."""

from catalogue import load
from clashes import Other, doubles, outside, warning
from keys import Bind
from model import Model

CAT = load()
FOCUS_LEFT = 'hl.dsp.focus({ direction = "left" })'
FOCUS_DOWN = 'hl.dsp.focus({ direction = "down" })'


def test_a_combo_on_another_target_moves_to_the_new_one():
    m = Model(CAT, {}, saved_binds={FOCUS_DOWN: [Bind("SUPER + J"), Bind("SUPER + Down")]})

    move = m.add_combo(FOCUS_LEFT, "super + j")

    assert m.combos(FOCUS_LEFT) == (Bind("SUPER + J"),)
    assert m.combos(FOCUS_DOWN) == (Bind("SUPER + Down"),)
    assert move.combo == "SUPER + J" and move.taken_from == FOCUS_DOWN
    assert m.changed_targets() == {FOCUS_LEFT, FOCUS_DOWN}


def test_undo_puts_both_targets_back():
    m = Model(CAT, {}, saved_binds={FOCUS_DOWN: [Bind("SUPER + Down"), Bind("SUPER + J", {"locked": True})]})
    move = m.add_combo(FOCUS_LEFT, "SUPER + J")

    m.undo_move(move)

    assert m.combos(FOCUS_LEFT) == ()
    assert m.combos(FOCUS_DOWN) == (Bind("SUPER + Down"), Bind("SUPER + J", {"locked": True}))
    assert not m.dirty


def test_an_unsaved_combo_moves_too():
    m = Model(CAT, {})
    m.add_combo(FOCUS_DOWN, "SUPER + J")

    move = m.add_combo(FOCUS_LEFT, "SUPER + J")

    assert move.taken_from == FOCUS_DOWN
    assert m.combos(FOCUS_DOWN) == () and m.combos(FOCUS_LEFT) == (Bind("SUPER + J"),)


def test_no_move_when_no_other_target_holds_it():
    m = Model(CAT, {}, saved_binds={FOCUS_DOWN: [Bind("SUPER + J")]})

    assert m.add_combo(FOCUS_LEFT, "SUPER + H") is None
    assert m.combos(FOCUS_DOWN) == (Bind("SUPER + J"),)


def test_after_the_move_is_final_removing_the_combo_leaves_both_without_it():
    m = Model(CAT, {}, saved_binds={FOCUS_DOWN: [Bind("SUPER + J")]})
    m.add_combo(FOCUS_LEFT, "SUPER + J")

    m.remove_combo(FOCUS_LEFT, 0)

    assert m.combos(FOCUS_LEFT) == () and m.combos(FOCUS_DOWN) == ()


# ── outside binds, from hyprctl binds -j ─────────────────────────────────

def live(modmask, key, dispatcher="HL.Dispatcher(exec_cmd)", **more):
    """One entry of `hyprctl binds -j` (Hyprland 0.57, Lua config), with what the rules don't read left out."""
    entry = {"modmask": modmask, "key": key, "keycode": 0, "submap": "", "catch_all": False,
             "description": "", "has_description": False, "dispatcher": dispatcher, "arg": "10"}
    return entry | more


def test_a_live_bind_is_named_in_the_one_spelling_with_what_it_runs():
    found = outside([live(64, "j"), live(72, "Return", "HL.Dispatcher(focus)"),
                     live(64, "mouse:272", "HL.Dispatcher(drag)"), live(1, "", keycode=36)], own=[])

    assert found == {
        "SUPER + J": [Other("exec_cmd")],
        "SUPER + ALT + Return": [Other("focus")],
        "SUPER + mouse:272": [Other("drag")],
        "SHIFT + code:36": [Other("exec_cmd")],
    }


def test_a_live_bind_is_named_by_its_description_and_a_function_as_one():
    found = outside([live(64, "J", "function: 0x55fd15cd2d80"),
                     live(64, "K", description="terminal", has_description=True)], own=[])

    assert found == {"SUPER + J": [Other("a Lua function")], "SUPER + K": [Other("terminal")]}


def test_the_apps_own_bind_isnt_outside():
    # The Settings file loads last, so its bind is the last one on the key.
    found = outside([live(64, "J", "HL.Dispatcher(exec_cmd)"), live(64, "J", "HL.Dispatcher(focus)"),
                     live(64, "H", "HL.Dispatcher(focus)")], own=["SUPER + J", "SUPER + H"])

    assert found == {"SUPER + J": [Other("exec_cmd")]}


def test_the_saved_combos_are_the_apps_own_until_the_next_save():
    m = Model(CAT, {}, saved_binds={FOCUS_DOWN: [Bind("SUPER + J")]})
    m.add_combo(FOCUS_LEFT, "SUPER + H")
    assert m.saved_combos() == {"SUPER + J"}

    m.mark_saved()
    assert m.saved_combos() == {"SUPER + J", "SUPER + H"}


def test_binds_in_a_submap_and_catch_alls_dont_clash():
    assert outside([live(64, "J", submap="resize"), live(0, "", catch_all=True)], own=[]) == {}


def test_a_reserved_bind_is_outside_like_any_other():
    assert outside([live(64, "L", dont_inhibit=True)], own=[]) == {"SUPER + L": [Other("exec_cmd")]}


# ── the double-bind warning ──────────────────────────────────────────────

KITTY = {"SUPER + J": [Other("exec kitty", "hyprland.lua:42")]}


def test_a_combo_an_outside_bind_uses_is_kept_and_warned_about():
    m = Model(CAT, {})

    assert m.add_combo(FOCUS_LEFT, "SUPER + J") is None
    assert m.combos(FOCUS_LEFT) == (Bind("SUPER + J"),)
    assert doubles(m.binds(), KITTY, m.label) == {(FOCUS_LEFT, "SUPER + J"): [Other("exec kitty", "hyprland.lua:42")]}
    assert warning([Other("exec kitty", "hyprland.lua:42")]) == "Also bound to exec kitty (hyprland.lua:42); both run"
    assert warning([Other("exec_cmd"), Other("a Lua function")]) == \
        "Also bound to exec_cmd and to a Lua function; all run"


def test_a_reserved_combo_typed_in_follows_the_same_rules():
    reserved = outside([live(64, "L", dont_inhibit=True)], own=[])
    m = Model(CAT, {}, saved_binds={FOCUS_DOWN: [Bind("SUPER + L")]})

    move = m.add_combo(FOCUS_LEFT, "SUPER + L")

    assert move.taken_from == FOCUS_DOWN
    assert doubles(m.binds(), reserved, m.label) == {(FOCUS_LEFT, "SUPER + L"): [Other("exec_cmd")]}


def test_a_combo_on_two_managed_targets_warns_on_both():
    # As an import can find it (#112): nothing is fixed, both chips warn.
    m = Model(CAT, {}, saved_binds={FOCUS_LEFT: [Bind("SUPER + J")], FOCUS_DOWN: [Bind("SUPER + J")]})

    assert doubles(m.binds(), {}, m.label) == {
        (FOCUS_LEFT, "SUPER + J"): [Other("Focus down")],
        (FOCUS_DOWN, "SUPER + J"): [Other("Focus left")],
    }


def test_unsaved_combos_are_counted():
    m = Model(CAT, {})
    m.add_combo(FOCUS_LEFT, "SUPER + J")
    m.add_combo(FOCUS_DOWN, "SUPER + K")

    assert len(doubles(m.binds(), KITTY | {"SUPER + K": [Other("exec firefox")]}, m.label)) == 2
    m.remove_combo(FOCUS_LEFT, 0)
    assert len(doubles(m.binds(), KITTY, m.label)) == 0
