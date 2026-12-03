"""Finding the require that loads the Settings file, in the user's files."""

from pathlib import Path
from textwrap import dedent

from catalogue import load
from config_locate import MARKER, find_require, settings_file_in, state_dir
from lua_import import read
from settings_file import HEADER

CAT = load()


def files(tmp_path, **texts):
    """Write the user's files into tmp_path/hypr; `app__x` is app/x.lua."""
    for name, text in texts.items():
        path = tmp_path / "hypr" / (name.replace("__", "/") + ".lua")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dedent(text))
    return tmp_path / "hypr" / "hyprland.lua"


def found_in(tmp_path, entry, settings=None):
    settings = settings or entry.parent / "threecol-settings.lua"
    return find_require(read(CAT, entry, skip=settings, home=tmp_path), settings)


def test_a_require_by_module_name_with_the_marker(tmp_path):
    entry = files(tmp_path, hyprland=f"""\
        hl.config({{ general = {{ gaps_in = 3 }} }})
        {MARKER}
        require("threecol-settings")
        """)

    found = found_in(tmp_path, entry)

    assert (found.file, found.line, found.where) == (entry, 3, "hyprland.lua:3")
    assert found.after == ()


def test_a_hand_written_require_without_the_marker_counts(tmp_path):
    entry = files(tmp_path, hyprland="""\
        require 'threecol-settings'
        """)

    assert found_in(tmp_path, entry).line == 1


def test_a_require_by_home_path(tmp_path):
    entry = files(tmp_path, hyprland="""\
        require("~/hypr/threecol-settings.lua")
        """)

    assert found_in(tmp_path, entry).line == 1


def test_a_require_by_absolute_path_without_lua(tmp_path):
    entry = files(tmp_path, hyprland=f"""\
        require("{tmp_path}/hypr/threecol-settings")
        """)

    assert found_in(tmp_path, entry).line == 1


def test_import_follows_a_require_by_path_too(tmp_path):
    entry = files(tmp_path, hyprland="""\
        require("~/hypr/mine")
        require("./theirs.lua")
        """, mine="""\
        hl.config({ plugin = { threecol = { left_width = 0.3 } } })
        """, theirs="""\
        hl.config({ plugin = { threecol = { right_width = 0.3 } } })
        """)

    found = read(CAT, entry, home=tmp_path)

    assert {n: s.where for n, s in found.settings.items()} == {"left_width": "mine.lua:1", "right_width": "theirs.lua:1"}


def test_a_settings_file_in_a_subfolder_by_dotted_module_name(tmp_path):
    entry = files(tmp_path, hyprland="""\
        require("app.threecol-settings")
        """)

    assert found_in(tmp_path, entry, entry.parent / "app" / "threecol-settings.lua").line == 1
    assert found_in(tmp_path, entry) is None


def test_another_module_isnt_it(tmp_path):
    entry = files(tmp_path, hyprland="""\
        require("binds")
        """, binds="")

    assert found_in(tmp_path, entry) is None


def test_a_require_in_a_file_the_entry_requires_counts(tmp_path):
    entry = files(tmp_path, hyprland="""\
        require("core.last")
        """, core__last="""\
        -- the user's own
        require("threecol-settings")
        """)

    found = found_in(tmp_path, entry)

    assert (found.file, found.where) == (entry.parent / "core" / "last.lua", "core/last.lua:2")


def test_a_threecol_setting_or_bind_after_the_line_is_reported(tmp_path):
    entry = files(tmp_path, hyprland="""\
        hl.config({ plugin = { threecol = { left_width = 0.3 } } })
        require("threecol-settings")
        hl.config({ general = { gaps_in = 3 } })
        hl.bind("SUPER + T", hl.dsp.exec_cmd("kitty"))
        hl.config({ plugin = { threecol = { right_width = 0.3 } } })
        require("late")
        hl.workspace_rule({ workspace = "2", layout_opts = { centre_master = true } })
        """, late="""\
        hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }))
        """)

    assert found_in(tmp_path, entry).after == ("hyprland.lua:5", "late.lua:1", "hyprland.lua:7")


def test_the_settings_file_is_the_one_a_require_loads(tmp_path):
    entry = files(tmp_path, hyprland="""\
        require("mine")
        require("app.threecol")
        """, mine="-- the user's\n", app__threecol=f"{HEADER}\n")

    assert settings_file_in(entry, read(CAT, entry, home=tmp_path)) == entry.parent / "app" / "threecol.lua"


def test_with_no_require_to_one_the_settings_file_goes_next_to_hyprland_lua(tmp_path):
    entry = files(tmp_path, hyprland="""\
        require("mine")
        """, mine="-- the user's\n")

    assert settings_file_in(entry, read(CAT, entry, home=tmp_path)) == entry.parent / "threecol-settings.lua"


def test_backups_go_to_the_state_folder():
    assert state_dir({"HOME": "/home/u"}) == Path("/home/u/.local/state/threecol-settings")
    assert state_dir({"HOME": "/home/u", "XDG_STATE_HOME": "/s"}) == Path("/s/threecol-settings")
