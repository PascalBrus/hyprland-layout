"""The pre-commit drift check, .githooks/catalogue.py, on a copy of the tree
with one source broken by hand per test."""

import importlib.util
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SOURCES = [
    "settings/catalogue.toml",
    "src/plugin/Config.cpp",
    "src/plugin/Config.hpp",
    "src/core/Settings.hpp",
    "README.md",
]

spec = importlib.util.spec_from_file_location("drift", REPO / ".githooks/catalogue.py")
drift = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drift)


@pytest.fixture
def tree(tmp_path):
    for source in SOURCES:
        (tmp_path / source).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / source, tmp_path / source)
    shutil.copytree(REPO / "settings/gifs/out", tmp_path / "settings/gifs/out")
    return tmp_path


def edit(root, path, old, new):
    text = (root / path).read_text()
    assert text.count(old) == 1, f"{old!r} is not once in {path}"
    (root / path).write_text(text.replace(old, new))


def test_passes_on_the_tree_as_it_is(tree):
    assert drift.problems(tree) == []


def test_a_name_missing_either_way(tree):
    edit(tree, "settings/catalogue.toml", 'name = "min_width"', 'name = "min_widht"')

    found = drift.problems(tree)
    assert "Config.cpp registers min_width, which the Catalogue doesn't list" in found
    assert "the Catalogue lists min_widht, which Config.cpp doesn't register" in found


def test_a_bind_switch_missing_from_the_catalogue(tree):
    edit(tree, "settings/catalogue.toml", 'name = "binds.swap"', 'name = "binds.swop"')
    edit(tree, "settings/catalogue.toml", 'binds = "binds.swap"', 'binds = "binds.swop"')

    assert "Config.cpp registers binds.swap, which the Catalogue doesn't list" in drift.problems(tree)


def test_a_kind_that_differs(tree):
    edit(tree, "src/plugin/Config.cpp", 'rowLimit("plugin:threecol:left_rows"', 'fraction("plugin:threecol:left_rows"')

    assert "left_rows: Config.cpp registers a fraction, the Catalogue a row_limit" in drift.problems(tree)


def test_a_value_of_a_kind_the_check_does_not_know(tree):
    edit(tree, "src/plugin/Config.cpp", 'g_registered = false;',
         'g_registered = false;\n        auto x = makeShared<CIntValue>("plugin:threecol:gaps", "", 0);')

    assert "Config.cpp registers gaps with no kind the check knows" in drift.problems(tree)


@pytest.mark.parametrize("path, old, new, problem", [
    ("src/core/Settings.hpp", "step           = 0.05;", "step           = 0.06;",
     "step: Settings.hpp has default 0.06, the Catalogue 0.05"),
    ("src/core/Settings.hpp", "leftRows       = 1;", "leftRows       = 2;",
     "left_rows: Settings.hpp has default 2, the Catalogue 1"),
    ("src/core/Settings.hpp", "rightRows      = RowLimit::unlimited();", "rightRows      = 3;",
     'right_rows: Settings.hpp has default 3, the Catalogue "unlimited"'),
    ("src/core/Settings.hpp", "fillFirst      = Side::Left;", "fillFirst      = Side::Right;",
     'fill_first: Settings.hpp has default "right", the Catalogue "left"'),
    ("src/core/Settings.hpp", "bool move      = true;", "bool move      = false;",
     "wrap.move: Settings.hpp has default false, the Catalogue true"),
    ("src/plugin/Config.hpp", "bool swapNext  = true;", "bool swapNext  = false;",
     "binds.swap_next: Config.hpp has default false, the Catalogue true"),
    ("settings/catalogue.toml", "default = 0.20", "default = 0.30",
     "min_master_width: Settings.hpp has default 0.2, the Catalogue 0.3"),
])
def test_a_default_that_differs(tree, path, old, new, problem):
    edit(tree, path, old, new)

    assert problem in drift.problems(tree)


@pytest.mark.parametrize("old, new, problems", [
    ("step = 0.05,               -- float · global", "step = 0.5,                -- float · global",
     ["step: the README's All settings has default 0.5, the Catalogue 0.05"]),
    ('fill_first = "left",       -- "left" or "right"', 'fill_first = "right",      -- "left" or "right"',
     ['fill_first: the README\'s All settings has default "right", the Catalogue "left"']),
    ("persist = true,            -- bool · global", "persist = true,            -- bool · per workspace",
     ["persist: the README's All settings says per workspace, the Catalogue global"]),
    ("loops the same way.\n                swap = true,", "loops the same way.\n                swop = true,",
     ["the README's All settings has wrap.swop, which the Catalogue doesn't list",
      "the README's All settings has no line for wrap.swap"]),
])
def test_an_all_settings_line_that_differs(tree, old, new, problems):
    edit(tree, "README.md", old, new)

    found = drift.problems(tree)
    for problem in problems:
        assert problem in found


def test_a_readme_dispatcher_missing_from_the_catalogue(tree):
    edit(tree, "README.md", 'hl.dsp.layout("reset")\n',
         'hl.dsp.layout("reset")\nhl.dsp.layout("swapsides")  -- Swaps Left and Right\n')

    assert ("the README's threecol dispatchers has hl.dsp.layout(\"swapsides\"), which the Catalogue doesn't list"
            in drift.problems(tree))


def test_a_catalogue_dispatcher_missing_from_the_readme(tree):
    edit(tree, "settings/catalogue.toml", "readme = 'hl.dsp.layout(\"reset\")'", "readme = 'hl.dsp.layout(\"clear\")'")

    found = drift.problems(tree)
    assert "the Catalogue lists hl.dsp.layout(\"clear\"), which neither README Binds section has" in found
    assert "the README's threecol dispatchers has hl.dsp.layout(\"reset\"), which the Catalogue doesn't list" in found


def test_a_dispatcher_in_the_other_table(tree):
    edit(tree, "settings/catalogue.toml",
         "readme = 'hl.dsp.layout(\"reset\")'\ntable = \"threecol\"", "readme = 'hl.dsp.layout(\"reset\")'\ntable = \"hyprland\"")

    assert ("hl.dsp.layout(\"reset\"): the README has it under threecol dispatchers, the Catalogue under hyprland"
            in drift.problems(tree))


def test_a_switch_that_differs(tree):
    edit(tree, "README.md", "-- Switch: binds.cycle_next\n", "-- Switch: binds.focus\n")

    assert ("hl.dsp.window.cycle_next(): the README's switch is binds.focus, the Catalogue's binds.cycle_next"
            in drift.problems(tree))


def set_gif(root, entry, gif):
    """Sets the gif field of the Catalogue entry whose first line is `entry`."""
    path = root / "settings/catalogue.toml"
    head, rest = path.read_text().split(entry + "\n", 1)
    body, tail = rest.split("\ngif = ", 1)
    tail = tail.split("\n", 1)[1]
    path.write_text(f"{head}{entry}\n{body}\ngif = \"{gif}\"\n{tail}")


def test_a_gif_that_is_filled_in_but_missing(tree):
    set_gif(tree, 'name = "left_width"', "gifs/out/left_width.gif")
    set_gif(tree, "readme = 'hl.dsp.layout(\"reset\")'", "gifs/out/missing.gif")

    found = drift.problems(tree)
    assert "left_width: its GIF settings/gifs/out/left_width.gif is missing" in found
    assert "hl.dsp.layout(\"reset\"): its GIF settings/gifs/out/missing.gif is missing" in found


def test_a_gif_that_exists_passes(tree):
    set_gif(tree, 'name = "min_width"', "gifs/out/min_width.gif")
    (tree / "settings/gifs/out/min_width.gif").write_bytes(b"GIF89a")

    assert drift.problems(tree) == []


def test_an_empty_gif_passes(tree):
    set_gif(tree, 'name = "left_width"', "")

    assert drift.problems(tree) == []


def test_an_all_settings_line_without_its_comment(tree):
    edit(tree, "README.md", "persist = true,            -- bool · global", "persist = true,")

    assert "the README's All settings has no line for persist" in drift.problems(tree)


def test_an_all_settings_scope_that_is_unknown(tree):
    edit(tree, "README.md", "persist = true,            -- bool · global", "persist = true,            -- bool · local")

    assert "the README's All settings: persist has scope local, not per workspace or global" in drift.problems(tree)


def test_an_all_settings_type_that_differs(tree):
    edit(tree, "README.md", "step = 0.05,               -- float", "step = 0.05,               -- bool")

    assert "step: the README's All settings has type bool, the Catalogue a fraction (float)" in drift.problems(tree)


def test_a_dispatcher_listed_twice(tree):
    edit(tree, "README.md", 'hl.dsp.layout("reset")\n',
         'hl.dsp.layout("reset")\nhl.dsp.layout("focus l")  -- Again\n')

    assert "the README's Binds sections list hl.dsp.layout(\"focus l\") twice" in drift.problems(tree)


def test_a_later_use_of_a_setting_keeps_its_kind(tree):
    edit(tree, "src/plugin/Config.cpp", "g_registered = ok;",
         'g_registered = ok;\n        auto x = getOption("plugin:threecol:left_width");')

    assert drift.problems(tree) == []


def test_every_struct_is_checked_when_one_is_missing(tree):
    edit(tree, "src/plugin/Config.hpp", "struct SBindSwitches {", "struct SBindSwitchez {")
    edit(tree, "src/core/Settings.hpp", "step           = 0.05;", "step           = 0.06;")

    found = drift.problems(tree)
    assert "Config.hpp: no struct SBindSwitches" in found
    assert "step: Settings.hpp has default 0.06, the Catalogue 0.05" in found
