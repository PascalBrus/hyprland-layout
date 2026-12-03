"""Adding and rewriting the require in the user's hyprland.lua, with their consent."""

import os

import pytest

from config_locate import MARKER, add_require, cant_edit, require_line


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
