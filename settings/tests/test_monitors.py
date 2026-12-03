import pytest

from catalogue import load
from model import Model
from monitors import ALL, EVERY_MONITOR, INHERITED, Choice, Monitor, Shown, choices, known, overridden, shown, typed

# Trimmed from `hyprctl monitors all -j` on Hyprland 0.57.
REPLY = [
    {"id": 0, "name": "eDP-1", "description": "Lenovo Group Limited 0x8AB1", "disabled": True},
    {"id": 1, "name": "DP-1", "description": "Samsung Electric Company LS49A950U H4ZT101005", "disabled": False},
]


def test_every_monitor_hyprland_knows_connected_or_disabled():
    assert known(REPLY) == [
        Monitor("eDP-1", "Lenovo Group Limited 0x8AB1", disabled=True),
        Monitor("DP-1", "Samsung Electric Company LS49A950U H4ZT101005", disabled=False),
    ]


def test_with_hyprland_down_no_monitor_is_known():
    assert known(None) == []
    assert known({"error": "x"}) == []


def test_all_monitors_first_then_each_by_connector_description_and_disabled():
    got = choices(known(REPLY))

    assert [(c.monitor, c.label, c.short) for c in got] == [
        (None, ALL, ALL),
        ("Lenovo Group Limited 0x8AB1", "eDP-1 · Lenovo Group Limited 0x8AB1 · disabled", "eDP-1"),
        ("Samsung Electric Company LS49A950U H4ZT101005", "DP-1 · Samsung Electric Company LS49A950U H4ZT101005",
         "DP-1"),
    ]
    assert all(c.why_not is None for c in got)


def test_with_hyprland_down_only_all_monitors():
    assert choices(known(None)) == [Choice(None, ALL, ALL, None)]


def test_a_description_with_a_closing_bracket_cant_be_picked_and_says_why():
    [_all, odd] = choices([Monitor("HDMI-A-1", "Acme [Pro] 27")])

    assert odd.monitor == "Acme [Pro] 27"
    assert odd.label == "HDMI-A-1 · Acme [Pro] 27"
    assert odd.why_not == "Its description has a ], which a workspace rule's m[desc:…] can't hold"


def test_a_monitor_without_a_description_cant_be_picked():
    [_all, blank] = choices([Monitor("HEADLESS-2", "")])

    assert blank.label == "HEADLESS-2"
    assert blank.why_not == "Hyprland gives it no description to match it by"


def test_monitors_sharing_a_description_are_one_choice_naming_both_connectors():
    got = choices([Monitor("DP-1", "Dell U2720Q"), Monitor("DP-2", "Dell U2720Q", disabled=True)])

    assert [(c.monitor, c.label, c.short) for c in got[1:]] == [
        ("Dell U2720Q", "DP-1, DP-2 · Dell U2720Q", "DP-1, DP-2")]


CAT = load()
SETTINGS = {s.name: s for s in CAT.settings}
LAPTOP = "Lenovo Group Limited 0x8AB1"


def test_under_a_monitor_a_per_workspace_setting_shows_the_global_value_from_all_monitors():
    m = Model(CAT, {"left_rows": 2}, {(None, "3"): {"left_rows": 0}})

    got = shown(m, SETTINGS["left_rows"], LAPTOP)

    assert (got.text, got.source, got.editable) == ("2", INHERITED, True)


def test_under_a_monitor_its_own_override_shows_with_no_source():
    m = Model(CAT, {"left_rows": 2}, {(LAPTOP, None): {"left_rows": 1}, ("Other", None): {"left_rows": 0}})

    got = shown(m, SETTINGS["left_rows"], LAPTOP)

    assert (got.text, got.source) == ("1", None)


def test_under_a_monitor_a_global_only_setting_is_read_only_and_applies_on_every_monitor():
    m = Model(CAT, {"min_width": 0.1})

    got = shown(m, SETTINGS["min_width"], LAPTOP)

    assert (got.text, got.source, got.editable) == ("0.1", EVERY_MONITOR, False)


def test_under_all_monitors_every_setting_shows_its_global_value_editable():
    m = Model(CAT, {"left_rows": 2, "min_width": 0.1})

    assert shown(m, SETTINGS["left_rows"], None) == Shown("2", None, True)
    assert shown(m, SETTINGS["min_width"], None) == Shown("0.1", None, True)


def test_the_settings_a_monitor_overrides_are_marked_and_no_others():
    m = Model(CAT, {}, {(LAPTOP, None): {"left_rows": 1}, ("Other", None): {"right_rows": 0},
                        (None, "3"): {"left_width": 0.3}})
    m.set_override((LAPTOP, None), "fill_first", "right")

    assert overridden(m, LAPTOP) == {"left_rows", "fill_first"}
    assert overridden(m, None) == set()


def test_the_list_marks_a_setting_a_monitor_workspace_override_sets_on_that_monitor_too():
    m = Model(CAT, {}, {(LAPTOP, "3"): {"right_width": 0.4}, (LAPTOP, None): {"left_rows": 0},
                        ("Other", "3"): {"fill_first": "right"}, (None, "3"): {"centre_master": False}})

    assert overridden(m, LAPTOP) == {"right_width", "left_rows"}
    assert overridden(m, "Other") == {"fill_first"}


def test_back_to_all_monitors_clears_just_that_monitors_override():
    m = Model(CAT, {"left_rows": 2}, {(LAPTOP, None): {"left_rows": 1}, ("Other", None): {"left_rows": 0},
                                      (None, "3"): {"left_rows": 3}})

    m.clear_override((LAPTOP, None), "left_rows")

    assert shown(m, SETTINGS["left_rows"], LAPTOP) == Shown("2", INHERITED, True)
    assert overridden(m, LAPTOP) == set()
    assert m.overrides() == {("Other", None): {"left_rows": 0}, (None, "3"): {"left_rows": 3}}
    assert m.changed_overrides() == {((LAPTOP, None), "left_rows")}


ULTRAWIDE = "Samsung Electric Company LS49A950U H4ZT101005"
OFFICE = "Dell Inc. DELL U2720Q 8XYZ"


def test_a_monitor_with_overrides_hyprland_doesnt_know_is_listed_not_connected_after_the_known_ones():
    m = Model(CAT, {}, {(OFFICE, None): {"left_rows": 1}, (LAPTOP, None): {"left_rows": 0},
                        (None, "3"): {"left_rows": 2}})

    got = choices(known(REPLY), m)

    assert [(c.monitor, c.label, c.short, c.why_not) for c in got] == [
        (None, ALL, ALL, None),
        (LAPTOP, f"eDP-1 · {LAPTOP} · disabled", "eDP-1", None),
        (ULTRAWIDE, f"DP-1 · {ULTRAWIDE}", "DP-1", None),
        (OFFICE, f"{OFFICE} · not connected", OFFICE, None),
    ]


def test_an_unknown_monitor_with_no_overrides_left_stays_listed_until_save_then_leaves():
    m = Model(CAT, {}, {(OFFICE, None): {"left_rows": 1}, (LAPTOP, None): {"left_rows": 0}})
    m.clear_override((OFFICE, None), "left_rows")
    m.clear_override((LAPTOP, None), "left_rows")

    assert OFFICE in [c.monitor for c in choices(known(REPLY), m)]

    m.mark_saved()

    assert [c.monitor for c in choices(known(REPLY), m)] == [None, LAPTOP, ULTRAWIDE]


def test_a_typed_description_with_a_closing_bracket_is_refused_with_the_reason():
    with pytest.raises(ValueError, match=r"has a \], which a workspace rule's m\[desc:…\] can't hold"):
        typed("Acme [Pro] 27")


def test_a_blank_typed_description_is_refused():
    with pytest.raises(ValueError, match="Type the monitor's description"):
        typed("  ")


def test_a_typed_description_is_kept_without_surrounding_space():
    assert typed("  Dell Inc. DELL U2720Q \n") == "Dell Inc. DELL U2720Q"


def test_an_added_monitor_is_listed_not_connected_until_save_drops_it_empty():
    m = Model(CAT, {})
    m.add_scope((typed(OFFICE), None))

    assert choices(known(REPLY), m)[-1].label == f"{OFFICE} · not connected"

    m.mark_saved()

    assert [c.monitor for c in choices(known(REPLY), m)] == [None, LAPTOP, ULTRAWIDE]
