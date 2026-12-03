"""Adding and rewriting the require in the user's hyprland.lua, with their consent."""

import os

import pytest

from catalogue import load
from config_locate import (MARKER, add_require, cant_edit, consent_note, find_require, move_settings, remove_require,
                           require_line)
from lua_import import read


@pytest.fixture
def hypr(tmp_path):
    folder = tmp_path / "hypr"
    folder.mkdir()
    entry = folder / "hyprland.lua"
    entry.write_text("hl.config({ general = { gaps_in = 3 } })\n")
    return entry


def test_the_line_requires_the_module_by_its_name_under_hyprland_luas_folder(hypr):
    assert require_line(hypr, hypr.parent / "threecol-settings.lua") == 'require("threecol-settings")'
    assert require_line(hypr, hypr.parent / "app" / "threecol.lua") == 'require("app.threecol")'


def test_a_settings_file_outside_the_folder_has_no_line(hypr, tmp_path):
    with pytest.raises(ValueError):
        require_line(hypr, tmp_path / "threecol-settings.lua")


def test_adding_appends_the_marker_and_line_last_in_place_after_a_backup(hypr, tmp_path):
    inode = hypr.stat().st_ino
    state = tmp_path / "state"

    backup = add_require(hypr, hypr.parent / "threecol-settings.lua", state)

    assert hypr.read_text() == f'hl.config({{ general = {{ gaps_in = 3 }} }})\n\n{MARKER}\nrequire("threecol-settings")\n'
    assert hypr.stat().st_ino == inode
    assert backup.parent == state
    assert backup.read_text() == "hl.config({ general = { gaps_in = 3 } })\n"


def test_a_file_without_a_last_newline_gets_one_first(hypr, tmp_path):
    hypr.write_text("-- last")

    add_require(hypr, hypr.parent / "threecol-settings.lua", tmp_path / "state")

    assert hypr.read_text() == f'-- last\n\n{MARKER}\nrequire("threecol-settings")\n'


def test_a_symlinks_target_is_edited_and_the_link_stays(hypr, tmp_path):
    link = tmp_path / "link" / "hyprland.lua"
    link.parent.mkdir()
    link.symlink_to(hypr)

    # Hyprland's package.path starts at the folder of the path it was
    # given, the link's, so the Settings file goes there.
    add_require(link, link.parent / "threecol-settings.lua", tmp_path / "state")

    assert link.is_symlink()
    assert hypr.read_text().endswith('require("threecol-settings")\n')


def test_a_writable_file_can_be_edited(hypr):
    assert cant_edit(hypr) is None


@pytest.mark.skipif(os.geteuid() == 0, reason="root writes anything")
def test_a_target_that_cant_be_written_says_why(hypr, tmp_path):
    link = tmp_path / "link.lua"
    link.symlink_to(hypr)
    hypr.chmod(0o444)

    assert str(hypr) in cant_edit(link)


def test_moving_the_settings_file_rewrites_a_hand_written_require_in_place(hypr, tmp_path):
    old, new = hypr.parent / "threecol-settings.lua", hypr.parent / "app" / "threecol.lua"
    old.write_text("-- the settings\n")
    hypr.write_text("local s = require 'threecol-settings' -- mine\nhl.config({})\n")
    inode = hypr.stat().st_ino
    req = find_require(read(load(), hypr, skip=old), old)

    backup = move_settings(hypr, old, new, req, tmp_path / "state")

    assert hypr.read_text() == 'local s = require("app.threecol") -- mine\nhl.config({})\n'
    assert hypr.stat().st_ino == inode
    assert backup.read_text() == "local s = require 'threecol-settings' -- mine\nhl.config({})\n"
    assert new.read_text() == "-- the settings\n"
    assert not old.exists()


def test_moving_rewrites_the_require_where_it_is_and_by_path_too(hypr, tmp_path):
    old, new = hypr.parent / "threecol-settings.lua", hypr.parent / "moved.lua"
    old.write_text("-- the settings\n")
    hypr.write_text('require("last")\n')
    (hypr.parent / "last.lua").write_text(f'{MARKER}\nrequire("{old}")\n')
    req = find_require(read(load(), hypr, skip=old), old)

    move_settings(hypr, old, new, req, tmp_path / "state")

    assert (hypr.parent / "last.lua").read_text() == f'{MARKER}\nrequire("moved")\n'


def test_moving_to_copy_the_line_writes_the_new_file_and_keeps_the_old_one_its_require_loads(hypr, tmp_path):
    old, new = hypr.parent / "threecol-settings.lua", hypr.parent / "app" / "threecol.lua"
    old.write_text("-- the settings\n")
    hypr.write_text('require("threecol-settings")\n')
    req = find_require(read(load(), hypr, skip=old), old)

    backup = move_settings(hypr, old, new, req, tmp_path / "state", edit=False)

    assert backup is None
    assert new.read_text() == "-- the settings\n"  # the copied line loads a file that is there
    assert old.read_text() == "-- the settings\n"  # the require still loads it until the user changes it
    assert hypr.read_text() == 'require("threecol-settings")\n'


def test_moving_without_a_require_moves_only_the_file(hypr, tmp_path):
    old, new = hypr.parent / "threecol-settings.lua", hypr.parent / "moved.lua"
    old.write_text("-- the settings\n")

    assert move_settings(hypr, old, new, None, tmp_path / "state") is None
    assert new.read_text() == "-- the settings\n"
    assert hypr.read_text() == "hl.config({ general = { gaps_in = 3 } })\n"


# ---- removing it, on uninstall (#120) ----

def require_of(hypr):
    settings = hypr.parent / "threecol-settings.lua"
    settings.write_text("-- the settings\n")
    return find_require(read(load(), hypr, skip=settings), settings)


def test_removing_the_line_the_app_added_gives_back_the_file_as_it_was(hypr, tmp_path):
    before = hypr.read_text()
    add_require(hypr, hypr.parent / "threecol-settings.lua", tmp_path / "state")
    inode = hypr.stat().st_ino

    backup = remove_require(require_of(hypr), tmp_path / "state")

    assert hypr.read_text() == before
    assert hypr.stat().st_ino == inode
    assert backup.read_text() == f'{before}\n{MARKER}\nrequire("threecol-settings")\n'
    assert (hypr.parent / "threecol-settings.lua").read_text() == "-- the settings\n"  # the Settings file stays


def test_removing_a_hand_written_line_keeps_the_lines_around_it(hypr, tmp_path):
    hypr.write_text("hl.config({})\nrequire 'threecol-settings'\nhl.bind('SUPER + Q', hl.dsp.exit())\n")

    remove_require(require_of(hypr), tmp_path / "state")

    assert hypr.read_text() == "hl.config({})\nhl.bind('SUPER + Q', hl.dsp.exit())\n"


def test_a_require_that_shares_its_line_with_other_code_isnt_removed(hypr, tmp_path):
    hypr.write_text("local s = require('threecol-settings') s.go()\n")

    with pytest.raises(ValueError):
        remove_require(require_of(hypr), tmp_path / "state")
    assert hypr.read_text() == "local s = require('threecol-settings') s.go()\n"


def test_the_consent_dialog_says_what_the_app_does_to_the_line_or_why_it_cant(tmp_path):
    state = tmp_path / "state"

    assert consent_note("change", None, state, tmp_path / "hyprland.lua") == (
        f"The app changes it in {tmp_path / 'hyprland.lua'} for you, after a backup in {state},"
        " or you copy it and change it yourself.")
    assert consent_note("remove", "it can't be written", state) == (
        "The app can't remove it: it can't be written. Copy the line and remove it by hand.")
