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
