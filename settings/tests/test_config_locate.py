from pathlib import Path

from config_locate import config_path, hyprland_config, settings_path


def lua_file(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("-- config\n")
    return path


# ── Hyprland 0.57.2's order (Jeremy.cpp getMainConfigPath) ──────────────────

def test_dash_c_comes_first(tmp_path):
    given = lua_file(tmp_path / "given.lua")
    lua_file(tmp_path / "cfg" / "hypr" / "hyprland.lua")

    assert hyprland_config(["Hyprland", "-c", str(given)], {"XDG_CONFIG_HOME": str(tmp_path / "cfg")}, tmp_path) == given
    assert hyprland_config(["Hyprland", "--config", str(given)], {}, tmp_path) == given


def test_a_relative_dash_c_is_taken_from_hyprlands_folder(tmp_path):
    given = lua_file(tmp_path / "nest" / "hyprland.lua")

    assert hyprland_config(["Hyprland", "-c", "nest/hyprland.lua"], {}, tmp_path) == given


def test_hyprland_config_comes_second(tmp_path):
    named = lua_file(tmp_path / "named.lua")
    lua_file(tmp_path / "cfg" / "hypr" / "hyprland.lua")

    assert hyprland_config(["Hyprland"], {"HYPRLAND_CONFIG": str(named), "XDG_CONFIG_HOME": str(tmp_path / "cfg")},
                           tmp_path) == named


def test_then_the_first_folder_holding_hypr_hyprland_lua(tmp_path):
    env = {"XDG_CONFIG_HOME": str(tmp_path / "cfg"), "HOME": str(tmp_path / "home"),
           "XDG_CONFIG_DIRS": f"{tmp_path / 'dir1'}:{tmp_path / 'dir2'}"}
    etc = tmp_path / "etc-xdg"
    found = [lua_file(tmp_path / f / "hypr" / "hyprland.lua")
             for f in ("etc-xdg", "dir2", "dir1", "home/.config", "cfg")]

    for expected in reversed(found):
        assert hyprland_config(["Hyprland"], env, tmp_path, etc_xdg=etc) == expected
        expected.unlink()
    assert hyprland_config(["Hyprland"], env, tmp_path, etc_xdg=etc) is None


def test_a_relative_xdg_config_home_or_home_is_ignored_as_hyprland_does(tmp_path):
    lua_file(tmp_path / "cfg" / "hypr" / "hyprland.lua")
    lua_file(tmp_path / "home" / ".config" / "hypr" / "hyprland.lua")

    assert hyprland_config(["Hyprland"], {"XDG_CONFIG_HOME": "cfg", "HOME": "home"}, tmp_path,
                           etc_xdg=tmp_path / "none") is None


def test_safe_modes_recovery_config_is_skipped_for_the_normal_one(tmp_path):
    normal = lua_file(tmp_path / "cfg" / "hypr" / "hyprland.lua")

    assert hyprland_config(["Hyprland", "--safe-mode"], {"XDG_CONFIG_HOME": str(tmp_path / "cfg")}, tmp_path) == normal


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
