"""The key clash rules (#100, #110): through the Model for a combo the user
adds, and through clashes for the live binds Hyprland reports."""

from catalogue import load
from clashes import Other, doubles, kept, outside, stays, warning
from keys import parse
from lua_import import KeyBind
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
    assert move.combo == "SUPER + J" and move.taken_from == (FOCUS_DOWN,)
    assert m.changed_targets() == {FOCUS_LEFT, FOCUS_DOWN}


def test_undo_puts_both_targets_back():
    m = Model(CAT, {}, saved_binds={FOCUS_DOWN: [Bind("SUPER + Down"), Bind("SUPER + J", {"locked": True})]})
    move = m.add_combo(FOCUS_LEFT, "SUPER + J")

    m.undo_move(move)

    assert m.combos(FOCUS_LEFT) == ()
    assert m.combos(FOCUS_DOWN) == (Bind("SUPER + Down"), Bind("SUPER + J", {"locked": True}))
    assert not m.dirty


FOCUS_RIGHT = 'hl.dsp.focus({ direction = "right" })'


def test_a_combo_import_left_on_two_targets_moves_from_both_and_undo_gives_both_back():
    m = Model(CAT, {})
    m.take({}, {}, {FOCUS_DOWN: [Bind("SUPER + J")], FOCUS_RIGHT: [Bind("SUPER + L"), Bind("SUPER + J")]})

    move = m.add_combo(FOCUS_LEFT, "SUPER + J")

    assert m.combos(FOCUS_LEFT) == (Bind("SUPER + J"),)
    assert m.combos(FOCUS_DOWN) == () and m.combos(FOCUS_RIGHT) == (Bind("SUPER + L"),)
    assert move.taken_from == (FOCUS_DOWN, FOCUS_RIGHT)

    m.undo_move(move)

    assert m.combos(FOCUS_LEFT) == ()
    assert m.combos(FOCUS_DOWN) == (Bind("SUPER + J"),)
    assert m.combos(FOCUS_RIGHT) == (Bind("SUPER + L"), Bind("SUPER + J"))


def test_an_unsaved_combo_moves_too():
    m = Model(CAT, {})
    m.add_combo(FOCUS_DOWN, "SUPER + J")

    move = m.add_combo(FOCUS_LEFT, "SUPER + J")

    assert move.taken_from == (FOCUS_DOWN,)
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
    assert m.saved_combos() == ["SUPER + J"]

    m.mark_saved()
    assert sorted(m.saved_combos()) == ["SUPER + H", "SUPER + J"]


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

    assert move.taken_from == (FOCUS_DOWN,)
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


# ── outside binds named from the user's files (#112) ─────────────────────

def mine(key, what, where, target=None, read=True):
    """A bind lua_import found in the user's files."""
    return KeyBind(key, parse(key), target, {}, what, where, read)


def test_an_outside_bind_in_the_users_files_is_named_with_its_file_and_line():
    found = outside([live(64, "Return"), live(64, "J", "function: 0x1")], own=[], files=[
        mine("SUPER + Return", 'hl.dsp.exec_cmd("kitty")', "hyprland.lua:42"),
        mine("MOD4 + J", "a Lua function", "binds.lua:3", read=False)])

    assert found == {
        "SUPER + Return": [Other('hl.dsp.exec_cmd("kitty")', "hyprland.lua:42", "SUPER + Return")],
        "SUPER + J": [Other("a Lua function", "binds.lua:3", "MOD4 + J", by_hand=True)],
    }


def test_hyprctl_names_only_the_binds_the_files_dont_account_for():
    # Two live binds on SUPER + J: the user's Focus left (not outside) and one
    # in a loop the parser couldn't read; and the app's own on SUPER + H.
    found = outside([live(64, "J", "HL.Dispatcher(focus)"), live(64, "J", "HL.Dispatcher(exec_cmd)"),
                     live(64, "H", "HL.Dispatcher(focus)")], own=["SUPER + H"], files=[
        mine("SUPER + J", FOCUS_LEFT, "binds.lua:1", target=FOCUS_LEFT)])

    assert found == {"SUPER + J": [Other("exec_cmd")]}


def test_a_bind_in_the_files_the_saved_settings_file_unbinds_isnt_live():
    # The Settings file unbound the user's MOD4 + J, so the one live bind left
    # on SUPER + J (besides the app's own) is the one hyprctl alone sees.
    found = outside([live(64, "J", "HL.Dispatcher(exec_cmd)"), live(64, "J", "HL.Dispatcher(focus)")],
                    own=["SUPER + J"], files=[mine("MOD4 + J", FOCUS_LEFT, "binds.lua:1", target=FOCUS_LEFT)],
                    unbound=["mod4+j", "SUPER + J"])

    assert found == {"SUPER + J": [Other("exec_cmd")]}


def test_a_bind_added_later_on_a_combo_the_settings_file_unbinds_is_still_outside():
    # The user added an exec bind on the app's SUPER + J after the last Save,
    # before the Settings file loads: its hl.unbind("SUPER + J") removed it,
    # so only the app's own bind is live. It is still outside (#100): the next
    # Save must keep the key, so both run, and the chip warns.
    found = outside([live(64, "J", "HL.Dispatcher(focus)")], own=["SUPER + J"],
                    files=[mine("SUPER + J", 'hl.dsp.exec_cmd("kitty")', "hyprland.lua:9")],
                    unbound=["SUPER + J"])

    assert found == {"SUPER + J": [Other('hl.dsp.exec_cmd("kitty")', "hyprland.lua:9", "SUPER + J")]}
    assert kept(found) == (set(), {"SUPER + J"})


# ── what Save can't override (#112) ──────────────────────────────────────

WIDER = 'hl.dsp.layout("resize wider")'


def test_the_keys_outside_binds_use_are_kept():
    keep_bound, keep_keys = kept({
        "SUPER + J": [Other('hl.dsp.exec_cmd("kitty")', "hyprland.lua:4", "MOD4 + J")],
        "SUPER + K": [Other("exec_cmd")],  # hyprctl alone: its spelling isn't known
    })

    assert (keep_bound, keep_keys) == ({"SUPER + K"}, {"MOD4 + J"})


def test_a_hand_written_bind_save_cant_remove_must_be_removed_by_hand():
    # Save unbinds the keys import found (unbind) and each combo the app
    # binds, in the one spelling; hl.unbind ignores case and spaces only.
    files = [
        mine("super+h", FOCUS_LEFT, "binds.lua:1", target=FOCUS_LEFT),  # the one spelling: removed
        mine("MOD4 + H", FOCUS_LEFT, "binds.lua:2", target=FOCUS_LEFT),  # MOD4, not imported
        mine("SHIFT + SUPER + L", WIDER, "binds.lua:3", target=WIDER),  # other order, not imported
        mine("MOD4 + J", FOCUS_DOWN, "binds.lua:4", target=FOCUS_DOWN),  # imported: removed
        mine("SUPER + K", FOCUS_DOWN, "binds.lua:5", target=FOCUS_DOWN),  # imported, but an outside bind uses it
        mine("SUPER + X", "a Lua function", "binds.lua:6", read=False),  # outside: never unbound
    ]

    left = stays(files, unbind=["MOD4 + J", "SUPER + K"], keep_bound=set(), keep_keys={"SUPER + K"})

    assert left == {
        "SUPER + H": [Other(FOCUS_LEFT, "binds.lua:2", "MOD4 + H", by_hand=True, target=FOCUS_LEFT)],
        "SUPER + SHIFT + L": [Other(WIDER, "binds.lua:3", "SHIFT + SUPER + L", by_hand=True, target=WIDER)],
        "SUPER + K": [Other(FOCUS_DOWN, "binds.lua:5", "SUPER + K", by_hand=True, target=FOCUS_DOWN)],
    }


def test_the_louder_warning_says_both_run_and_to_remove_it_by_hand():
    assert warning([Other(FOCUS_LEFT, "binds.lua:2", "MOD4 + H", by_hand=True)]) == (
        'Also bound to hl.dsp.focus({ direction = "left" }) as MOD4 + H (binds.lua:2); Save can\'t remove it,'
        " so both run: remove it by hand")
    assert warning([Other("a Lua function", "binds.lua:6", "SUPER + X", by_hand=True),
                    Other('hl.dsp.exec_cmd("kitty")', "hyprland.lua:4", "SUPER + X")]) == (
        'Also bound to a Lua function (binds.lua:6) and to hl.dsp.exec_cmd("kitty") (hyprland.lua:4);'
        " Save can't remove a Lua function, so all run: remove it by hand")


def test_a_bind_save_cant_remove_that_runs_the_chips_own_target_runs_instead_of_the_apps():
    # The Settings file leaves that combo to the user's bind (settings_file.write's theirs): nothing runs twice.
    mod4 = Other(FOCUS_LEFT, "binds.lua:2", "MOD4 + H", by_hand=True, target=FOCUS_LEFT)

    assert warning([mod4], target=FOCUS_LEFT) == (
        'Also bound to hl.dsp.focus({ direction = "left" }) as MOD4 + H (binds.lua:2); Save can\'t remove it,'
        " so it runs instead of this one: remove it by hand")
    assert warning([mod4, Other("exec_cmd")], target=FOCUS_LEFT) == (
        'Also bound to hl.dsp.focus({ direction = "left" }) as MOD4 + H (binds.lua:2) and to exec_cmd;'
        ' Save can\'t remove hl.dsp.focus({ direction = "left" }), so both run: remove it by hand')
