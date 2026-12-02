"""The pre-commit drift check, .githooks/catalogue.py, run on a copy of the
files it reads with one of them broken by hand."""

import importlib.util
import pathlib
import shutil

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
FILES = [
    "settings/catalogue.toml",
    "src/plugin/Config.cpp",
    "src/plugin/Config.hpp",
    "src/core/Settings.hpp",
    "README.md",
]

spec = importlib.util.spec_from_file_location("catalogue_check", REPO / ".githooks/catalogue.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


@pytest.fixture
def tree(tmp_path):
    for name in FILES:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / name, tmp_path / name)
    return tmp_path


def edit(tree, name, old, new):
    path = tree / name
    text = path.read_text()
    assert old in text, f"{old!r} not in {name}"
    path.write_text(text.replace(old, new, 1))


def test_the_tree_as_it_is_passes(tree):
    assert check.problems(tree) == []


def test_a_setting_missing_from_the_catalogue_fails(tree):
    edit(tree, "settings/catalogue.toml", 'name = "step"', 'name = "stride"')

    found = check.problems(tree)

    assert "step: in Config.cpp but not in the Catalogue" in found
    assert "stride: in the Catalogue but not in Config.cpp" in found


def test_a_setting_missing_from_config_cpp_fails(tree):
    edit(tree, "src/plugin/Config.cpp", '"plugin:threecol:wrap:move"', '"plugin:threecol:wrap:moves"')

    found = check.problems(tree)

    assert "wrap.move: in the Catalogue but not in Config.cpp" in found
    assert "wrap.moves: in Config.cpp but not in the Catalogue" in found


def test_a_kind_that_differs_fails(tree):
    edit(tree, "src/plugin/Config.cpp", 'fraction("plugin:threecol:step"', 'rowLimit("plugin:threecol:step"')

    assert "step: kind is fraction in the Catalogue but row_limit in Config.cpp" in check.problems(tree)


@pytest.mark.parametrize(
    "name, old, new, line",
    [
        ("src/core/Settings.hpp", "step           = 0.05;", "step           = 0.04;", "step: default is 0.05 in the Catalogue but 0.04 in Settings.hpp"),
        ("src/core/Settings.hpp", "leftRows       = 1;", "leftRows       = 2;", "left_rows: default is 1 in the Catalogue but 2 in Settings.hpp"),
        ("src/core/Settings.hpp", "rightRows      = RowLimit::unlimited();", "rightRows      = 3;", "right_rows: default is 'unlimited' in the Catalogue but 3 in Settings.hpp"),
        ("src/core/Settings.hpp", "fillFirst      = Side::Left;", "fillFirst      = Side::Right;", "fill_first: default is 'left' in the Catalogue but 'right' in Settings.hpp"),
        ("src/core/Settings.hpp", "bool move      = true;", "bool move      = false;", "wrap.move: default is True in the Catalogue but False in Settings.hpp"),
        ("src/plugin/Config.hpp", "bool swap      = true;", "bool swap      = false;", "binds.swap: default is True in the Catalogue but False in Config.hpp"),
        ("settings/catalogue.toml", "default = 0.20", "default = 0.30", "min_master_width: default is 0.3 in the Catalogue but 0.2 in Settings.hpp"),
    ],
)
def test_a_default_that_differs_fails(tree, name, old, new, line):
    edit(tree, name, old, new)

    assert line in check.problems(tree)


ALL_SETTINGS_ROW = '| `fill_first` | `"left"` or `"right"` | `"left"` | yes |'


@pytest.mark.parametrize(
    "new, line",
    [
        (
            '| `fill_first` | `"left"` or `"right"` | `"right"` | yes |',
            "fill_first: default is 'left' in the Catalogue but 'right' in the README's All settings",
        ),
        (
            '| `fill_first` | `"left"` or `"right"` | `"left"` | no |',
            "fill_first: per workspace is True in the Catalogue but False in the README's All settings",
        ),
        (
            '| `fill_side` | `"left"` or `"right"` | `"left"` | yes |',
            "fill_side: in the README's All settings but not in the Catalogue",
        ),
    ],
)
def test_an_all_settings_row_that_differs_fails(tree, new, line):
    edit(tree, "README.md", ALL_SETTINGS_ROW, new)

    found = check.problems(tree)

    assert line in found


def test_a_setting_missing_from_all_settings_fails(tree):
    edit(tree, "README.md", "| `persist` | bool | true | no | yes | Save Divider positions across reloads and reboots |\n", "")

    assert "persist: in the Catalogue but not in the README's All settings" in check.problems(tree)


def test_a_per_workspace_flag_in_the_catalogue_is_checked_too(tree):
    edit(tree, "settings/catalogue.toml", 'name = "step"\nkind = "fraction"\ndefault = 0.05\nrange = [0.0, 1.0]\nper_workspace = false', 'name = "step"\nkind = "fraction"\ndefault = 0.05\nrange = [0.0, 1.0]\nper_workspace = true')

    assert "step: per workspace is True in the Catalogue but False in the README's All settings" in check.problems(tree)


def test_a_dispatcher_missing_from_the_catalogue_fails(tree):
    edit(tree, "README.md", '| `hl.dsp.layout("reset")` |', '| `hl.dsp.layout("reset")` |\n| `hl.dsp.layout("zoom")` | Zooms |')

    assert "hl.dsp.layout(\"zoom\"): in the README's threecol dispatchers but not in the Catalogue" in check.problems(tree)


def test_a_dispatcher_missing_from_the_readme_fails(tree):
    edit(tree, "README.md", "| `hl.dsp.window.drag()`, as a mouse bind |", "| Dragging, as a mouse bind |")

    assert "drag: hl.dsp.window.drag() is not in the README's Hyprland dispatchers threecol changes" in check.problems(tree)


def test_a_dispatcher_in_the_other_table_fails(tree):
    edit(tree, "settings/catalogue.toml", 'readme = \'hl.dsp.layout("reset")\'\ngroup = "threecol dispatchers"', 'readme = \'hl.dsp.layout("reset")\'\ngroup = "Hyprland dispatchers"')

    found = check.problems(tree)

    assert "reset: hl.dsp.layout(\"reset\") is not in the README's Hyprland dispatchers threecol changes" in found


def test_a_settings_group_for_a_dispatcher_fails(tree):
    edit(tree, "settings/catalogue.toml", 'readme = \'hl.dsp.layout("reset")\'\ngroup = "threecol dispatchers"', 'readme = \'hl.dsp.layout("reset")\'\ngroup = "Shape"')

    assert "reset: group 'Shape' has no README Binds table" in check.problems(tree)


def test_a_gif_that_is_filled_in_but_missing_fails(tree):
    edit(tree, "settings/catalogue.toml", 'label = "Fill first"\ndescription = "The side new windows go to after Master, before the other side."\ngif = ""', 'label = "Fill first"\ndescription = "The side new windows go to after Master, before the other side."\ngif = "gifs/out/fill_first.gif"')

    assert "fill_first: gif settings/gifs/out/fill_first.gif does not exist" in check.problems(tree)

    (tree / "settings/gifs/out").mkdir(parents=True)
    (tree / "settings/gifs/out/fill_first.gif").write_bytes(b"GIF89a")
    assert check.problems(tree) == []


def test_a_dispatcher_gif_is_checked_too(tree):
    edit(tree, "settings/catalogue.toml", 'label = "Reset sizes"\ndescription = "Puts the workspace\'s Dividers back to the settings and makes the Rows equal."\ngif = ""', 'label = "Reset sizes"\ndescription = "Puts the workspace\'s Dividers back to the settings and makes the Rows equal."\ngif = "gifs/out/reset.gif"')

    assert "reset: gif settings/gifs/out/reset.gif does not exist" in check.problems(tree)
