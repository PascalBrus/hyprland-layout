from pathlib import Path

from config_locate import config_folder, config_path, hyprland_config, locate, settings_path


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


def test_dash_c_is_followed_to_its_target_as_hyprland_does(tmp_path):
    target = lua_file(tmp_path / "dots" / "hyprland.lua")
    (tmp_path / "link.lua").symlink_to(target)

    assert hyprland_config(["Hyprland", "-c", "link.lua"], {}, tmp_path) == target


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


# ── which Hyprland: $HYPRLAND_INSTANCE_SIGNATURE, else the only one running ──

class Fake:
    """A /proc and $XDG_RUNTIME_DIR/hypr with Hyprland instances in them."""

    def __init__(self, root: Path):
        self.root = root
        self.proc = root / "proc"
        self.runtime = root / "run"
        self.proc.mkdir()
        (self.runtime / "hypr").mkdir(parents=True)

    def instance(self, signature, pid, argv, environ, cwd=None, alive=True):
        folder = self.runtime / "hypr" / signature
        folder.mkdir()
        (folder / "hyprland.lock").write_text(f"{pid}\nwayland-1\n")
        if alive:
            p = self.proc / str(pid)
            p.mkdir()
            (p / "cmdline").write_bytes(b"\0".join(a.encode() for a in argv) + b"\0")
            (p / "environ").write_bytes(b"".join(f"{k}={v}".encode() + b"\0" for k, v in environ.items()))
            (p / "cwd").symlink_to(cwd or self.root)

    def env(self, **more):
        return {"XDG_RUNTIME_DIR": str(self.runtime), **more}

    def locate(self, environ, config=None):
        return locate(config, environ, proc=self.proc, etc_xdg=self.root / "no-etc")


def test_it_reads_the_running_hyprlands_command_line_and_environment(tmp_path):
    fake = Fake(tmp_path)
    theirs = lua_file(tmp_path / "theirs" / "hypr" / "hyprland.lua")
    lua_file(tmp_path / "mine" / "hypr" / "hyprland.lua")
    fake.instance("sig_a", 41, ["Hyprland"], {"XDG_CONFIG_HOME": str(tmp_path / "theirs")})

    found = fake.locate(fake.env(XDG_CONFIG_HOME=str(tmp_path / "mine")))

    assert found.entry == theirs
    assert "41" in found.how


def test_a_relative_dash_c_is_taken_from_the_running_hyprlands_folder(tmp_path):
    fake = Fake(tmp_path)
    given = lua_file(tmp_path / "start" / "nest.lua")
    fake.instance("sig_a", 41, ["Hyprland", "-c", "nest.lua"], {}, cwd=tmp_path / "start")

    assert fake.locate(fake.env()).entry == given


def test_the_named_instance_wins_over_others(tmp_path):
    fake = Fake(tmp_path)
    b = lua_file(tmp_path / "b.lua")
    fake.instance("sig_a", 41, ["Hyprland", "-c", str(lua_file(tmp_path / "a.lua"))], {})
    fake.instance("sig_b", 42, ["Hyprland", "-c", str(b)], {})

    assert fake.locate(fake.env(HYPRLAND_INSTANCE_SIGNATURE="sig_b")).entry == b


def test_several_instances_and_none_named_asks_the_user(tmp_path):
    fake = Fake(tmp_path)
    fake.instance("sig_a", 41, ["Hyprland", "-c", str(lua_file(tmp_path / "a.lua"))], {})
    fake.instance("sig_b", 42, ["Hyprland", "-c", str(lua_file(tmp_path / "b.lua"))], {})

    found = fake.locate(fake.env())

    assert found.entry is None
    assert "several" in found.how


def test_a_lock_file_left_by_a_hyprland_that_is_gone_doesnt_count(tmp_path):
    fake = Fake(tmp_path)
    a = lua_file(tmp_path / "a.lua")
    fake.instance("sig_a", 41, ["Hyprland", "-c", str(a)], {})
    fake.instance("sig_gone", 99, ["Hyprland", "-c", str(lua_file(tmp_path / "b.lua"))], {}, alive=False)

    assert fake.locate(fake.env()).entry == a


def test_with_no_hyprland_running_it_uses_the_apps_own_environment(tmp_path):
    fake = Fake(tmp_path)
    mine = lua_file(tmp_path / "mine" / "hypr" / "hyprland.lua")

    found = fake.locate(fake.env(XDG_CONFIG_HOME=str(tmp_path / "mine")))

    assert found.entry == mine
    assert "not running" in found.how


def test_dash_dash_config_overrides_everything(tmp_path):
    fake = Fake(tmp_path)
    fake.instance("sig_a", 41, ["Hyprland", "-c", str(lua_file(tmp_path / "a.lua"))], {})

    assert fake.locate(fake.env(), config=str(tmp_path / "given.lua")).entry == tmp_path / "given.lua"


def test_nothing_found_asks_the_user(tmp_path):
    fake = Fake(tmp_path)

    found = fake.locate(fake.env(HOME=str(tmp_path / "empty")))

    assert found.entry is None
    assert "no hyprland.lua" in found.how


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


# ── hyprctl repl 'package.path' confirms the folder ─────────────────────────

def test_the_config_folder_is_the_first_in_hyprlands_package_path():
    path = "/home/u/.config/hypr/?.lua;/home/u/.config/hypr/?/init.lua;/usr/share/lua/5.5/?.lua;./?.lua"

    assert config_folder(path) == Path("/home/u/.config/hypr")


def test_no_answer_confirms_nothing():
    assert config_folder(None) is None
    assert config_folder("") is None
