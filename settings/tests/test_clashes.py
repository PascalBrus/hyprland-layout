"""The key clash rules (#100, #110): through the Model for a combo the user
adds, and through clashes for the live binds Hyprland reports."""

from catalogue import load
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
