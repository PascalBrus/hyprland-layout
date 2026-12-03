import pytest

from catalogue import load
from keys import Bind, ComboError
from model import Model

CAT = load()


def test_starts_from_the_defaults_and_the_saved_values():
    m = Model(CAT, {"left_width": 0.3})

    assert m.value("left_width") == 0.3
    assert m.value("right_rows") == "unlimited"
    assert not m.dirty


def test_a_change_makes_it_dirty():
    m = Model(CAT, {})

    m.set("step", 0.07)

    assert m.dirty
    assert m.changed() == {"step"}
    assert m.changed_groups() == {"Limits & resizing"}


def test_changing_a_value_back_makes_it_clean_again():
    m = Model(CAT, {"left_width": 0.3})

    m.set("left_width", 0.4)
    m.set("left_width", 0.3)

    assert not m.dirty
    assert m.changed() == set()


def test_revert_goes_back_to_the_saved_value():
    m = Model(CAT, {"left_rows": 2})
    m.set("left_rows", "unlimited")

    m.revert("left_rows")

    assert m.value("left_rows") == 2
    assert not m.dirty


def test_discard_goes_back_to_the_saved_file_everywhere():
    focus_left = 'hl.dsp.focus({ direction = "left" })'
    m = Model(CAT, {"left_rows": 2}, {(None, "3"): {"left_width": 0.3}}, {focus_left: [Bind("SUPER + H", {})]}, ["SUPER, H"])
    m.set("left_rows", 1)
    m.add_scope((None, "5"))
    m.set_override((None, "5"), "left_rows", 0)
    m.clear_override((None, "3"), "left_width")
    m.remove_combo(focus_left, 0)
    m.take(m.values(), m.overrides(), m.binds(), [])

    m.discard()

    assert not m.dirty
    assert m.value("left_rows") == 2
    assert m.scopes() == [(None, "3")]
    assert m.override((None, "3"), "left_width") == 0.3
    assert [b.combo for b in m.combos(focus_left)] == ["SUPER + H"]
    assert m.unbind() == ["SUPER, H"]


def test_saving_makes_the_current_values_the_saved_ones():
    m = Model(CAT, {})
    m.set("wrap.move", False)

    m.mark_saved()

    assert not m.dirty
    assert m.value("wrap.move") is False


def test_rejects_a_value_out_of_range():
    m = Model(CAT, {})

    for name, value in [("left_width", 1.2), ("left_rows", -1), ("fill_first", "up"), ("persist", 1)]:
        with pytest.raises(ValueError, match=name):
            m.set(name, value)
    assert not m.dirty


def test_a_fraction_from_a_control_matches_the_same_typed_value():
    m = Model(CAT, {})

    m.set("left_width", 0.1 + 0.15)

    assert not m.dirty


def test_values_hold_every_setting_for_the_settings_file():
    m = Model(CAT, {})
    m.set("fill_first", "right")

    values = m.values()

    assert values["fill_first"] == "right"
    assert set(values) == {s.name for s in CAT.settings}


def test_row_text_shows_the_current_value():
    m = Model(CAT, {"min_width": 0.12, "left_rows": 0})
    m.set("centre_master", False)

    assert [m.text(n) for n in ("min_width", "left_rows", "right_rows", "fill_first", "centre_master", "persist")] == [
        "0.12", "0", "Unlimited", "Left", "off", "on"]


FOCUS_LEFT = 'hl.dsp.focus({ direction = "left" })'
WIDER = 'hl.dsp.layout("resize wider")'
DRAG = "hl.dsp.window.drag()"
FOCUS = next(d for d in CAT.dispatchers if d.readme == FOCUS_LEFT)


def test_a_typed_combo_is_added_to_its_target_in_the_one_spelling():
    m = Model(CAT, {})

    m.add_combo(FOCUS_LEFT, "super+h")
    m.add_combo(FOCUS_LEFT, "MOD4 + left")

    assert m.combos(FOCUS_LEFT) == (Bind("SUPER + H"), Bind("SUPER + Left"))
    assert m.dirty
    assert m.changed_groups() == {"Hyprland dispatchers"}
    assert m.binds() == {FOCUS_LEFT: [Bind("SUPER + H"), Bind("SUPER + Left")]}


def test_a_combo_that_doesnt_parse_changes_nothing():
    m = Model(CAT, {})

    with pytest.raises(ComboError, match="unknown key"):
        m.add_combo(FOCUS_LEFT, "SUPER + nosuchkey")
    assert m.combos(FOCUS_LEFT) == ()
    assert not m.dirty


def test_a_target_holds_a_combo_once():
    m = Model(CAT, {})
    m.add_combo(FOCUS_LEFT, "SUPER + H")

    with pytest.raises(ComboError, match="already"):
        m.add_combo(FOCUS_LEFT, "super + h")


def test_new_combos_start_with_the_targets_default_options():
    m = Model(CAT, {})

    m.add_combo(WIDER, "SUPER + ALT + L")
    m.add_combo(DRAG, "SUPER + mouse:272")

    assert m.combos(WIDER) == (Bind("SUPER + ALT + L", {"repeating": True}),)
    assert m.combos(DRAG) == (Bind("SUPER + mouse:272", {"mouse": True}),)
    with pytest.raises(ComboError, match="mouse button"):
        m.add_combo(DRAG, "SUPER + H")


def test_options_switch_and_describe_a_combo():
    m = Model(CAT, {})
    m.add_combo(WIDER, "SUPER + ALT + L")

    m.set_option(WIDER, 0, "repeating", False)
    m.set_option(WIDER, 0, "locked", True)
    m.set_option(WIDER, 0, "description", "wider")

    assert m.combos(WIDER) == (Bind("SUPER + ALT + L", {"locked": True, "description": "wider"}),)


def test_mouse_and_kept_options_cant_be_changed():
    m = Model(CAT, {}, saved_binds={DRAG: [Bind("SUPER + mouse:272", {"mouse": True, "long_press": True})]})

    with pytest.raises(ValueError, match="mouse"):
        m.set_option(DRAG, 0, "mouse", False)
    with pytest.raises(ValueError, match="long_press"):
        m.set_option(DRAG, 0, "long_press", False)
    assert not m.dirty


def test_removing_a_saved_combo_and_adding_it_back_is_clean():
    m = Model(CAT, {}, saved_binds={FOCUS_LEFT: [Bind("SUPER + H")]})

    m.remove_combo(FOCUS_LEFT, 0)
    assert m.dirty and m.combos(FOCUS_LEFT) == ()
    m.add_combo(FOCUS_LEFT, "SUPER + H")

    assert not m.dirty


def test_saving_makes_the_combos_the_saved_ones():
    m = Model(CAT, {})
    m.add_combo(FOCUS_LEFT, "SUPER + H")

    m.mark_saved()

    assert not m.dirty
    assert m.combos(FOCUS_LEFT) == (Bind("SUPER + H"),)


def test_a_dispatcher_row_shows_its_keys():
    m = Model(CAT, {})
    assert m.keys_text(FOCUS) == "no keys"

    m.add_combo('hl.dsp.focus({ direction = "right" })', "SUPER + L")
    assert m.keys_text(FOCUS) == "SUPER + L"

    m.add_combo(FOCUS_LEFT, "SUPER + H")
    assert m.keys_text(FOCUS) == "SUPER + H, SUPER + L"


def test_a_long_saved_fraction_is_clean_again_after_changing_it_back():
    m = Model(CAT, {"left_width": 0.33333})

    m.set("left_width", 0.4)
    m.set("left_width", 0.33333)

    assert not m.dirty


# ---- per-workspace overrides ----

def test_starts_from_the_saved_overrides():
    m = Model(CAT, {}, {(None, "2"): {"left_rows": 0}, (None, "name:web"): {"fill_first": "right"}})

    assert m.scopes() == [(None, "2"), (None, "name:web")]
    assert m.override((None, "2"), "left_rows") == 0
    assert m.override((None, "2"), "fill_first") is None  # follows the global value
    assert not m.dirty


def test_an_override_makes_its_setting_and_group_dirty():
    m = Model(CAT, {})

    m.set_override((None, "3"), "left_width", 0.3)

    assert m.dirty
    assert m.changed() == {"left_width"}
    assert m.changed_groups() == {"Shape"}
    assert m.changed_overrides() == {((None, "3"), "left_width")}
    assert m.changed_globals() == set()
    assert m.overrides() == {(None, "3"): {"left_width": 0.3}}


def test_an_added_workspace_follows_the_global_values_and_isnt_a_change():
    m = Model(CAT, {})

    m.add_scope((None, " r[1-3] "))

    assert m.scopes() == [(None, " r[1-3] ")]
    assert m.override((None, " r[1-3] "), "left_width") is None
    assert not m.dirty
    assert m.overrides() == {}


def test_back_to_global_clears_just_that_override():
    m = Model(CAT, {}, {(None, "2"): {"left_rows": 0, "fill_first": "right"}, (None, "3"): {"left_rows": 2}})

    m.clear_override((None, "2"), "left_rows")

    assert m.override((None, "2"), "left_rows") is None
    assert m.overrides() == {(None, "2"): {"fill_first": "right"}, (None, "3"): {"left_rows": 2}}
    assert m.changed_overrides() == {((None, "2"), "left_rows")}
    assert m.value("left_rows") == 1


def test_clearing_every_override_drops_the_workspace_from_what_save_writes():
    m = Model(CAT, {}, {(None, "2"): {"left_rows": 0}})

    m.clear_override((None, "2"), "left_rows")

    assert m.overrides() == {}
    assert m.dirty
    assert m.scopes() == [(None, "2")]  # still listed until Save


def test_after_save_an_emptied_workspace_is_gone():
    m = Model(CAT, {}, {(None, "2"): {"left_rows": 0}})
    m.clear_override((None, "2"), "left_rows")
    m.add_scope((None, "5"))

    m.mark_saved()

    assert m.scopes() == []
    assert not m.dirty


def test_changing_an_override_back_is_clean_again():
    m = Model(CAT, {}, {(None, "2"): {"left_width": 0.3}})

    m.set_override((None, "2"), "left_width", 0.4)
    m.set_override((None, "2"), "left_width", 0.1 + 0.2)

    assert not m.dirty


def test_a_global_only_setting_takes_no_override():
    m = Model(CAT, {})

    with pytest.raises(ValueError, match="global only"):
        m.set_override((None, "2"), "min_width", 0.2)
    assert not m.dirty


def test_an_override_out_of_range_is_rejected():
    m = Model(CAT, {})

    with pytest.raises(ValueError, match="left_width"):
        m.set_override((None, "2"), "left_width", 1.5)
    assert m.overrides() == {}


def test_an_empty_workspace_string_is_rejected():
    m = Model(CAT, {})

    with pytest.raises(ValueError):
        m.add_scope((None, ""))
    assert m.scopes() == []


def test_reverting_the_global_value_keeps_the_overrides():
    m = Model(CAT, {})
    m.set("left_rows", 3)
    m.set_override((None, "2"), "left_rows", 0)

    m.revert("left_rows")

    assert m.value("left_rows") == 1
    assert m.overrides() == {(None, "2"): {"left_rows": 0}}
    assert m.changed_globals() == set()


# ---- scopes: Workspace, Monitor and Monitor workspace overrides ----

LAPTOP = "Chimei Innolux Corporation 0x1540"
WIDE = "LG Electronics LG ULTRAWIDE 0x0001"
SCOPES = [(None, "3"), (LAPTOP, None), (LAPTOP, "3")]


@pytest.mark.parametrize("scope", SCOPES)
def test_each_kind_of_scope_takes_and_clears_an_override(scope):
    m = Model(CAT, {})

    m.set_override(scope, "left_rows", 0)

    assert m.override(scope, "left_rows") == 0
    assert m.overrides() == {scope: {"left_rows": 0}}
    assert m.changed_overrides() == {(scope, "left_rows")}
    m.clear_override(scope, "left_rows")
    assert m.override(scope, "left_rows") is None
    assert m.overrides() == {}
    assert not m.dirty


@pytest.mark.parametrize("scope", SCOPES)
def test_each_kind_of_scope_left_empty_is_dropped_on_save(scope):
    m = Model(CAT, {}, {scope: {"left_rows": 0}, (None, "9"): {"left_rows": 2}})
    m.clear_override(scope, "left_rows")
    assert m.scopes() == [scope, (None, "9")]  # still listed until Save

    m.mark_saved()

    assert m.scopes() == [(None, "9")]


def test_scopes_on_one_workspace_are_kept_apart():
    m = Model(CAT, {}, {(None, "3"): {"left_rows": 2}, (LAPTOP, None): {"left_rows": 1}})

    m.set_override((LAPTOP, "3"), "left_rows", 0)
    m.clear_override((None, "3"), "left_rows")

    assert m.overrides() == {(LAPTOP, None): {"left_rows": 1}, (LAPTOP, "3"): {"left_rows": 0}}
    assert m.override((WIDE, "3"), "left_rows") is None


@pytest.mark.parametrize("scope", SCOPES)
def test_a_global_only_setting_is_refused_in_every_scope(scope):
    m = Model(CAT, {})

    with pytest.raises(ValueError, match="global only"):
        m.set_override(scope, "min_width", 0.2)
    assert m.overrides() == {} and not m.dirty


@pytest.mark.parametrize("workspace", ["name:web", "special:scratch", "0", "-1", "r[1-3]", "1.5", " 3", ""])
def test_a_monitor_workspace_override_takes_only_a_positive_workspace_number(workspace):
    m = Model(CAT, {})

    with pytest.raises(ValueError, match="numbered workspace"):
        m.set_override((LAPTOP, workspace), "left_rows", 0)
    with pytest.raises(ValueError, match="numbered workspace"):
        m.add_scope((LAPTOP, workspace))
    assert m.scopes() == [] and not m.dirty


def test_a_named_workspace_under_a_monitor_is_refused_with_a_pointer_to_all_monitors():
    m = Model(CAT, {})

    with pytest.raises(ValueError) as e:
        m.add_scope((LAPTOP, "name:web"))

    assert str(e.value) == ("a Monitor workspace override needs a numbered workspace, not 'name:web': "
                            "Hyprland can't match a named workspace on one monitor. "
                            "Give it a Workspace override under All monitors instead")


@pytest.mark.parametrize("workspace", ["m[desc:BOE]", "r[3-3] m[desc:BOE]", "m[DP-1]", "1 m[desc:X]"])
def test_a_workspace_override_with_a_monitor_selector_is_refused_with_a_pointer_to_the_monitor_selector(
        workspace):
    m = Model(CAT, {})

    with pytest.raises(ValueError) as e:
        m.add_scope((None, workspace))
    with pytest.raises(ValueError):
        m.set_override((None, workspace), "left_rows", 0)

    assert "monitor selector" in str(e.value)
    assert m.scopes() == [] and not m.dirty


def test_a_saved_workspace_override_with_a_monitor_selector_can_still_be_changed():
    m = Model(CAT, {}, {(None, "m[desc:A] x"): {"left_rows": 1}})

    m.set_override((None, "m[desc:A] x"), "left_rows", 2)

    assert m.override((None, "m[desc:A] x"), "left_rows") == 2


def test_a_scope_names_a_monitor_or_a_workspace():
    m = Model(CAT, {})

    for scope in [(None, None), ("", None), ("  ", "3")]:
        with pytest.raises(ValueError):
            m.add_scope(scope)
    assert m.scopes() == []


# ---- what applies to workspace W on monitor M ----

def test_what_applies_is_the_global_value_while_no_scope_sets_it():
    m = Model(CAT, {"left_rows": 2}, {(LAPTOP, None): {"right_rows": 1}})

    assert m.applies("left_rows", LAPTOP, "3") == (2, None)


@pytest.mark.parametrize("overrides, want", [
    ({(None, "3"): 3}, (3, (None, "3"))),
    ({(LAPTOP, None): 1}, (1, (LAPTOP, None))),
    ({(None, "3"): 3, (LAPTOP, None): 1}, (1, (LAPTOP, None))),
    ({(LAPTOP, "3"): 0, (LAPTOP, None): 1}, (0, (LAPTOP, "3"))),
    ({(None, "3"): 3, (LAPTOP, None): 1, (LAPTOP, "3"): 0}, (0, (LAPTOP, "3"))),
])
def test_later_scopes_win_global_then_workspace_then_monitor_then_both(overrides, want):
    m = Model(CAT, {"left_rows": 2}, {scope: {"left_rows": v} for scope, v in overrides.items()})

    assert m.applies("left_rows", LAPTOP, "3") == want


def test_another_monitor_or_workspace_doesnt_apply():
    m = Model(CAT, {"left_rows": 2}, {(WIDE, None): {"left_rows": 3}, (LAPTOP, "4"): {"left_rows": 0},
                                      (None, "4"): {"left_rows": 1}})

    assert m.applies("left_rows", LAPTOP, "3") == (2, None)


def test_under_all_monitors_only_the_workspace_override_applies():
    m = Model(CAT, {"left_rows": 2}, {(None, "3"): {"left_rows": 3}, (LAPTOP, None): {"left_rows": 1}})

    assert m.applies("left_rows", None, "3") == (3, (None, "3"))
    assert m.applies("left_rows", None, "4") == (2, None)


def test_on_a_monitor_without_a_workspace_its_monitor_override_applies():
    m = Model(CAT, {"left_rows": 2}, {(None, "3"): {"left_rows": 3}, (LAPTOP, None): {"left_rows": 1}})

    assert m.applies("left_rows", LAPTOP) == (1, (LAPTOP, None))
    assert m.applies("left_rows", WIDE) == (2, None)


def test_what_applies_follows_unsaved_changes():
    m = Model(CAT, {"left_rows": 2}, {(LAPTOP, None): {"left_rows": 1}})

    m.clear_override((LAPTOP, None), "left_rows")
    m.set("left_rows", 3)

    assert m.applies("left_rows", LAPTOP, "3") == (3, None)


# ---- import ----


def test_taking_an_import_replaces_the_values_and_overrides_as_unsaved_changes():
    m = Model(CAT, {"step": 0.07, "left_rows": 3}, {(None, "2"): {"left_rows": 0}, (None, "4"): {"fill_first": "right"}})
    m.set("min_width", 0.2)

    m.take({"step": 0.07, "left_rows": 2, "fill_first": "right"}, {(None, "2"): {"left_rows": 0}, (None, "name:web"): {"left_rows": 2}})

    assert m.value("left_rows") == 2
    assert m.value("min_width") == 0.1  # back to the default: the import didn't set it
    assert m.overrides() == {(None, "2"): {"left_rows": 0}, (None, "name:web"): {"left_rows": 2}}
    assert m.changed_globals() == {"left_rows", "fill_first"}
    assert m.changed_overrides() == {((None, "4"), "fill_first"), ((None, "name:web"), "left_rows")}
    assert m.dirty


def test_taking_what_is_saved_leaves_it_clean():
    m = Model(CAT, {"step": 0.07}, {(None, "2"): {"left_rows": 0}})

    m.take({"step": 0.07}, {(None, "2"): {"left_rows": 0}})

    assert not m.dirty


def test_taking_an_imports_binds_replaces_the_combos_and_the_keys_to_unbind_as_unsaved_changes():
    focus_left = 'hl.dsp.focus({ direction = "left" })'
    m = Model(CAT, {}, saved_binds={focus_left: [Bind("SUPER + H")]}, saved_unbind=["SUPER + H"])

    m.take({}, {}, {focus_left: [Bind("SUPER + H")]}, ["MOD4 + H"])

    assert m.binds() == {focus_left: [Bind("SUPER + H")]}
    assert m.unbind() == ["MOD4 + H"]
    assert m.dirty  # the keys to unbind changed
    m.mark_saved()
    assert not m.dirty
