import pytest

from catalogue import load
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


def test_a_long_saved_fraction_is_clean_again_after_changing_it_back():
    m = Model(CAT, {"left_width": 0.33333})

    m.set("left_width", 0.4)
    m.set("left_width", 0.33333)

    assert not m.dirty
