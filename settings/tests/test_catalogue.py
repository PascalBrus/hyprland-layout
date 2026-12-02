import pytest

import catalogue
from catalogue import CatalogueError

GROUPS = 'groups = ["Shape", "Limits & resizing", "Looping"]\n'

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


def load(tmp_path, text):
    path = tmp_path / "catalogue.toml"
    path.write_text(text)
    return catalogue.load(path)


def test_the_shipped_catalogue_loads():
    cat = catalogue.load()

    assert cat.groups == (
        "Shape",
        "Limits & resizing",
        "Looping",
        "Hyprland behaviour switches",
        "Hyprland dispatchers",
        "threecol dispatchers",
    )
    assert len(cat.settings) == 20
    assert sum(len(d.targets) for d in cat.dispatchers) == 41


def test_loads_a_setting(tmp_path):
    cat = load(tmp_path, GROUPS + LEFT_WIDTH)

    (setting,) = cat.settings
    assert setting.name == "left_width"
    assert setting.kind == "fraction"
    assert setting.default == 0.25
    assert setting.range == (0.0, 1.0)
    assert setting.per_workspace is True
    assert setting.group == "Shape"
    assert setting.label == "Left width"
    assert setting.description == "How wide the Left zone is."
    assert setting.gif == ""
    assert cat.groups == ("Shape", "Limits & resizing", "Looping")


def test_an_unknown_kind_is_an_error(tmp_path):
    text = GROUPS + LEFT_WIDTH.replace('kind = "fraction"', 'kind = "percent"')

    with pytest.raises(CatalogueError, match=r"left_width: unknown kind 'percent'"):
        load(tmp_path, text)


LEFT_ROWS = """
[[setting]]
name = "left_rows"
kind = "row_limit"
default = 1
range = [0, "unlimited"]
per_workspace = true
group = "Shape"
label = "Left Rows"
description = "The most Rows the Left zone holds."
gif = ""
"""


def test_a_row_limit_may_default_to_unlimited(tmp_path):
    cat = load(tmp_path, GROUPS + LEFT_ROWS.replace("default = 1", 'default = "unlimited"'))

    assert cat.settings[0].default == "unlimited"
    assert cat.settings[0].range == (0, "unlimited")


@pytest.mark.parametrize(
    "entry, old, new",
    [
        (LEFT_WIDTH, "default = 0.25", "default = 1.5"),
        (LEFT_WIDTH, "default = 0.25", "default = -0.1"),
        (LEFT_ROWS, "default = 1", "default = -1"),
        (LEFT_ROWS, "default = 1", "default = 1.5"),
        (LEFT_ROWS, "default = 1", 'default = "many"'),
    ],
)
def test_a_default_out_of_range_is_an_error(tmp_path, entry, old, new):
    with pytest.raises(CatalogueError, match=r"default .* is out of range"):
        load(tmp_path, GROUPS + entry.replace(old, new))


def test_an_unknown_group_is_an_error(tmp_path):
    text = GROUPS + LEFT_WIDTH.replace('group = "Shape"', 'group = "Widths"')

    with pytest.raises(CatalogueError, match=r"left_width: unknown group 'Widths'"):
        load(tmp_path, text)


def test_a_duplicate_name_is_an_error(tmp_path):
    with pytest.raises(CatalogueError, match=r"left_width: listed twice"):
        load(tmp_path, GROUPS + LEFT_WIDTH + LEFT_WIDTH)


def test_a_missing_field_is_an_error(tmp_path):
    with pytest.raises(CatalogueError, match=r"left_width: no 'label'"):
        load(tmp_path, GROUPS + LEFT_WIDTH.replace('label = "Left width"', ""))


BINDS_FOCUS = """
[[setting]]
name = "binds.focus"
kind = "bool"
default = true
per_workspace = false
group = "Looping"
label = "threecol focus"
description = "Direction focus walks the Chain."
gif = ""
"""

FOCUS = """
[[dispatcher]]
name = "focus_sideways"
readme = 'hl.dsp.focus({ direction = "left" })'
group = "Looping"
switch = "binds.focus"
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


def test_loads_a_dispatcher_with_its_bind_targets(tmp_path):
    cat = load(tmp_path, GROUPS + BINDS_FOCUS + FOCUS)

    (dispatcher,) = cat.dispatchers
    assert dispatcher.name == "focus_sideways"
    assert dispatcher.readme == 'hl.dsp.focus({ direction = "left" })'
    assert dispatcher.group == "Looping"
    assert dispatcher.switch == "binds.focus"
    assert dispatcher.wrap == ""
    assert dispatcher.label == "Focus left or right"
    assert dispatcher.description == "One step along the Chain."
    assert dispatcher.gif == ""
    assert [t.lua for t in dispatcher.targets] == ['hl.dsp.focus({ direction = "left" })', "hl.dsp.window.drag()"]
    assert [t.label for t in dispatcher.targets] == ["Focus left", "Drag"]
    assert [t.options for t in dispatcher.targets] == [{}, {"mouse": True}]


@pytest.mark.parametrize(
    "old, new, error",
    [
        ('switch = "binds.focus"', 'switch = "binds.nothing"', r"focus_sideways: unknown setting 'binds.nothing'"),
        ('group = "Looping"\nswitch', 'group = "Widths"\nswitch', r"focus_sideways: unknown group 'Widths'"),
        ("{ mouse = true }", "{ sticky = true }", r"focus_sideways: unknown bind option 'sticky'"),
        ('label = "Drag"', "", r"focus_sideways: a Bind target has no 'label'"),
    ],
)
def test_a_bad_dispatcher_is_an_error(tmp_path, old, new, error):
    with pytest.raises(CatalogueError, match=error):
        load(tmp_path, GROUPS + BINDS_FOCUS + FOCUS.replace(old, new))


def test_a_duplicate_dispatcher_is_an_error(tmp_path):
    with pytest.raises(CatalogueError, match=r"focus_sideways: listed twice"):
        load(tmp_path, GROUPS + BINDS_FOCUS + FOCUS + FOCUS)
