import pytest

from catalogue import CatalogueError, load, loads, switched, switches, valid

GROUPS = 'groups = ["Shape", "Limits & resizing"]\n'

LEFT_WIDTH = """
[[setting]]
name = "left_width"
kind = "fraction"
default = 0.25
range = [0.0, 1.0]
per_workspace = true
group = "Shape"
label = "Left width"
description = "How wide the Left zone is."
gif = ""
"""


def test_loads_a_setting():
    cat = loads(GROUPS + LEFT_WIDTH)

    assert cat.groups == ("Shape", "Limits & resizing")
    [s] = cat.settings
    assert (s.name, s.kind, s.default, s.range, s.per_workspace, s.group) == (
        "left_width", "fraction", 0.25, (0.0, 1.0), True, "Shape")
    assert s.label == "Left width"
    assert s.gif == ""


def test_rejects_an_unknown_kind():
    with pytest.raises(CatalogueError, match=r"left_width: unknown kind 'percent'"):
        loads(GROUPS + LEFT_WIDTH.replace('"fraction"', '"percent"'))


def test_rejects_a_default_out_of_range():
    with pytest.raises(CatalogueError, match=r"left_width: default 1.5 is outside 0.0 to 1.0"):
        loads(GROUPS + LEFT_WIDTH.replace("default = 0.25", "default = 1.5"))


RIGHT_ROWS = """
[[setting]]
name = "right_rows"
kind = "row_limit"
default = "unlimited"
range = [0, "unlimited"]
per_workspace = true
group = "Shape"
label = "Right Row limit"
description = "Most windows the Right zone holds."
gif = ""
"""


def test_a_row_limit_may_be_unlimited():
    [s] = loads(GROUPS + RIGHT_ROWS).settings
    assert (s.default, s.range) == ("unlimited", (0, "unlimited"))


@pytest.mark.parametrize("default", ["-1", "1.5", '"many"'])
def test_rejects_a_row_limit_out_of_range(default):
    with pytest.raises(CatalogueError, match=r"right_rows: default .* is outside 0 to unlimited"):
        loads(GROUPS + RIGHT_ROWS.replace('default = "unlimited"', f"default = {default}"))


def setting(name, kind, default, extra=""):
    return f"""
[[setting]]
name = "{name}"
kind = "{kind}"
default = {default}
{extra}
per_workspace = false
group = "Shape"
label = "x"
description = "x"
gif = ""
"""


@pytest.mark.parametrize("kind, default, message", [
    ("side", '"middle"', "is not left or right"),
    ("bool", '"yes"', "is not true or false"),
    ("fraction", '"wide"', "is outside 0.0 to 1.0"),
])
def test_rejects_a_default_of_the_wrong_kind(kind, default, message):
    extra = "range = [0.0, 1.0]" if kind == "fraction" else ""
    with pytest.raises(CatalogueError, match=message):
        loads(GROUPS + setting("x", kind, default, extra))


@pytest.mark.parametrize("kind, extra, message", [
    ("fraction", "", "x: a fraction needs a range"),
    ("row_limit", "", "x: a row_limit needs a range"),
    ("bool", "range = [0.0, 1.0]", "x: a bool has no range"),
])
def test_a_range_goes_with_the_numeric_kinds_only(kind, extra, message):
    default = "true" if kind == "bool" else "0"
    with pytest.raises(CatalogueError, match=message):
        loads(GROUPS + setting("x", kind, default, extra))


def test_rejects_an_unknown_group():
    with pytest.raises(CatalogueError, match=r"left_width: unknown group 'Sizes'"):
        loads(GROUPS + LEFT_WIDTH.replace('group = "Shape"', 'group = "Sizes"'))


def test_rejects_a_duplicate_setting_name():
    with pytest.raises(CatalogueError, match=r"left_width: listed twice"):
        loads(GROUPS + LEFT_WIDTH + LEFT_WIDTH)


def test_rejects_a_missing_field():
    with pytest.raises(CatalogueError, match=r"left_width: missing 'label'"):
        loads(GROUPS + LEFT_WIDTH.replace('label = "Left width"', ""))


def test_rejects_toml_that_does_not_parse():
    with pytest.raises(CatalogueError, match=r"not valid TOML"):
        loads("groups = [")


BINDS_GROUPS = 'groups = ["Looping", "Hyprland behaviour switches", "Hyprland dispatchers"]\n'

SWITCHES = """
[[setting]]
name = "binds.focus"
kind = "bool"
default = true
per_workspace = false
group = "Hyprland behaviour switches"
label = "Direction focus the threecol way"
description = "x"
gif = ""

[[setting]]
name = "wrap.focus"
kind = "bool"
default = true
per_workspace = false
group = "Looping"
label = "Direction focus loops"
description = "x"
gif = ""
"""

FOCUS = """
[[dispatcher]]
readme = 'hl.dsp.focus({ direction = "left" })'
table = "hyprland"
group = "Hyprland dispatchers"
binds = "binds.focus"
wrap = "wrap.focus"
label = "Focus left or right"
description = "One step along the Chain."
gif = ""

[[dispatcher.target]]
lua = 'hl.dsp.focus({ direction = "left" })'
label = "Focus left"

[[dispatcher.target]]
lua = 'hl.dsp.window.drag()'
label = "Drag"
options = { mouse = true }
"""


def test_loads_a_dispatcher_with_its_bind_targets():
    cat = loads(BINDS_GROUPS + SWITCHES + FOCUS)

    [d] = cat.dispatchers
    assert (d.readme, d.table, d.group, d.binds, d.wrap) == (
        'hl.dsp.focus({ direction = "left" })', "hyprland", "Hyprland dispatchers",
        "binds.focus", "wrap.focus")
    assert [(t.lua, t.label, t.options) for t in d.targets] == [
        ('hl.dsp.focus({ direction = "left" })', "Focus left", {}),
        ("hl.dsp.window.drag()", "Drag", {"mouse": True}),
    ]


@pytest.mark.parametrize("old, new, message", [
    ('table = "hyprland"', 'table = "hypr"', r"unknown table 'hypr'"),
    ('group = "Hyprland dispatchers"', 'group = "Binds"', r"unknown group 'Binds'"),
    ('binds = "binds.focus"', 'binds = "binds.look"', r"binds 'binds.look' is not a binds.\* setting"),
    ('wrap = "wrap.focus"', 'wrap = "binds.focus"', r"wrap 'binds.focus' is not a wrap.\* setting"),
    ("options = { mouse = true }", 'options = { mouse = "yes" }', r"Drag: option 'mouse' is not true or false"),
])
def test_rejects_a_bad_dispatcher(old, new, message):
    with pytest.raises(CatalogueError, match=message):
        loads(BINDS_GROUPS + SWITCHES + FOCUS.replace(old, new))


def test_rejects_a_dispatcher_without_bind_targets():
    bare = FOCUS[:FOCUS.index("[[dispatcher.target]]")]
    with pytest.raises(CatalogueError, match=r"has no Bind targets"):
        loads(BINDS_GROUPS + SWITCHES + bare)


def test_rejects_a_bind_target_listed_twice():
    with pytest.raises(CatalogueError, match=r'hl.dsp.focus\(\{ direction = "left" \}\): listed twice'):
        loads(BINDS_GROUPS + SWITCHES + FOCUS + FOCUS.replace("direction = \"left\" })'\ntable", "direction = \"up\" })'\ntable"))


def test_the_shipped_catalogue_loads():
    from catalogue import load

    cat = load()
    assert len(cat.settings) == 20
    assert sum(len(d.targets) for d in cat.dispatchers) == 42


@pytest.mark.parametrize("old, new, message", [
    ("range = [0.0, 1.0]", "range = [0.0]", r"left_width: range \[0.0\] is not \[low, high\]"),
    ("range = [0.0, 1.0]", 'range = ["a", "b"]', r"left_width: range \['a', 'b'\] is not \[low, high\]"),
    ("per_workspace = true", 'per_workspace = "yes"', r"left_width: per_workspace 'yes' is not true or false"),
])
def test_rejects_a_setting_field_of_the_wrong_shape(old, new, message):
    with pytest.raises(CatalogueError, match=message):
        loads(GROUPS + LEFT_WIDTH.replace(old, new))


@pytest.mark.parametrize("old, new, message", [
    ('binds = "binds.focus"', "binds = true", r"binds True is not a binds.\* setting"),
    ("options = { mouse = true }", "options = true", r"Drag: options True is not a table"),
])
def test_rejects_a_dispatcher_field_of_the_wrong_shape(old, new, message):
    with pytest.raises(CatalogueError, match=message):
        loads(BINDS_GROUPS + SWITCHES + FOCUS.replace(old, new))


def test_valid_says_which_values_a_setting_may_take():
    by_name = {s.name: s for s in load().settings}

    assert valid(by_name["left_width"], 0.4) and not valid(by_name["left_width"], 1.5)
    assert valid(by_name["left_rows"], 0) and valid(by_name["left_rows"], "unlimited")
    assert not valid(by_name["left_rows"], -1) and not valid(by_name["left_rows"], 1.5)
    assert valid(by_name["fill_first"], "right") and not valid(by_name["fill_first"], "middle")
    assert valid(by_name["persist"], False) and not valid(by_name["persist"], 0)


def test_a_switch_lists_the_dispatchers_it_changes():
    cat = load()

    assert [d.readme for d in switched(cat, "wrap.focus")] == [
        'hl.dsp.focus({ direction = "left" })', 'hl.dsp.focus({ direction = "up" })', 'hl.dsp.layout("focus l")']
    assert [d.readme for d in switched(cat, "binds.swap")] == ['hl.dsp.window.swap({ direction = "left" })']
    assert switched(cat, "left_width") == ()


def test_a_dispatcher_lists_its_switches_and_each_lists_it_back():
    cat = load()
    by_name = {s.name: s for s in cat.settings}
    swap = next(d for d in cat.dispatchers if d.readme == 'hl.dsp.window.swap({ direction = "left" })')
    reset = next(d for d in cat.dispatchers if d.readme == 'hl.dsp.layout("reset")')

    assert switches(cat, swap) == (by_name["binds.swap"], by_name["wrap.swap"])
    assert switches(cat, reset) == ()
    for d in cat.dispatchers:
        for s in switches(cat, d):
            assert d in switched(cat, s.name)
