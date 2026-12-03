from pathlib import Path

from config_locate import config_path, settings_path


def test_the_file_goes_next_to_the_given_hyprland_lua():
    assert settings_path("/etc/nest/hyprland.lua", {"HOME": "/home/u"}) == Path("/etc/nest/threecol-settings.lua")


def test_a_relative_config_path_is_taken_from_the_current_folder(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    assert settings_path("nest/hyprland.lua", {}) == tmp_path / "nest" / "threecol-settings.lua"


def test_without_config_it_uses_the_xdg_config_folder():
    assert settings_path(None, {"XDG_CONFIG_HOME": "/x/cfg", "HOME": "/home/u"}) == Path("/x/cfg/hypr/threecol-settings.lua")


def test_without_xdg_config_home_it_uses_dot_config():
    assert settings_path(None, {"HOME": "/home/u"}) == Path("/home/u/.config/hypr/threecol-settings.lua")


def test_an_empty_xdg_config_home_counts_as_unset():
    assert settings_path(None, {"XDG_CONFIG_HOME": "", "HOME": "/home/u"}) == Path("/home/u/.config/hypr/threecol-settings.lua")


def test_the_config_is_the_given_hyprland_lua_else_the_one_in_the_config_folder():
    assert config_path("/etc/nest/hyprland.lua", {}) == Path("/etc/nest/hyprland.lua")
    assert config_path(None, {"XDG_CONFIG_HOME": "/x/cfg"}) == Path("/x/cfg/hypr/hyprland.lua")
    assert config_path(None, {"HOME": "/home/u"}) == Path("/home/u/.config/hypr/hyprland.lua")
