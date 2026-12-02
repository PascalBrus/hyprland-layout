from catalogue import load
from controls import control

CAT = load()

# From #105: a switch for a bool, a slider plus a number for the Shape widths,
# a number for other fractions, a number plus Unlimited for Row limits and a
# Left/Right toggle for fill_first.
EXPECTED = {
    "left_width": "slider", "right_width": "slider",
    "left_rows": "rows", "right_rows": "rows",
    "fill_first": "side",
    "centre_master": "switch",
    "min_width": "number", "min_master_width": "number", "min_row_height": "number", "step": "number",
    "persist": "switch",
    "wrap.focus": "switch", "wrap.swap": "switch", "wrap.move": "switch", "wrap.swap_next": "switch",
    "wrap.cycle_next": "switch",
    "binds.focus": "switch", "binds.swap": "switch", "binds.swap_next": "switch", "binds.cycle_next": "switch",
}


def test_every_setting_gets_the_control_for_its_kind():
    assert {s.name: control(s).widget for s in CAT.settings} == EXPECTED


def test_every_setting_sits_in_its_section():
    sections = {s.name: s.group for s in CAT.settings}

    assert {n for n, g in sections.items() if g == "Shape"} == {
        "left_width", "right_width", "left_rows", "right_rows", "fill_first", "centre_master"}
    assert {n for n, g in sections.items() if g == "Limits & resizing"} == {
        "min_width", "min_master_width", "min_row_height", "step", "persist"}
    assert {n for n, g in sections.items() if g == "Looping"} == {n for n in EXPECTED if n.startswith("wrap.")}
    assert {n for n, g in sections.items() if g == "Hyprland behaviour switches"} == {
        n for n in EXPECTED if n.startswith("binds.")}


def test_a_fraction_runs_from_0_to_1_in_hundredths():
    c = control(next(s for s in CAT.settings if s.name == "min_row_height"))

    assert (c.low, c.high, c.step, c.digits) == (0.0, 1.0, 0.01, 2)


def test_a_row_limit_starts_at_0_in_whole_numbers_and_allows_unlimited():
    c = control(next(s for s in CAT.settings if s.name == "left_rows"))

    assert (c.low, c.step, c.digits, c.unlimited) == (0, 1, 0, True)
    assert c.high >= 10
