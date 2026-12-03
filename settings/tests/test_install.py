"""settings/install.sh and threecol-settings --uninstall, run on a clean $HOME (#120).

Every test gets its own empty HOME under tmp_path, with no XDG_* set, so
nothing touches the real ~/.local or ~/.config.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

import settings_file

SETTINGS = Path(__file__).resolve().parents[1]
INSTALL = SETTINGS / "install.sh"
APP_ID = "io.github.PascalBrus.ThreecolSettings"


def files(home: Path) -> set[str]:
    """Everything under home, relative, directories included."""
    return {str(p.relative_to(home)) for p in home.rglob("*")}


def left(home: Path) -> set[str]:
    """files(home) after the app ran, without the empty ~/.cache that loading GTK makes."""
    cache = home / ".cache"
    assert not cache.exists() or not any(cache.iterdir())
    return files(home) - {".cache"}


def env_for(home: Path, path=None, **more) -> dict:
    env = {"HOME": str(home), "PATH": path if path is not None else os.environ["PATH"], "LANG": "C.UTF-8"}
    env.update(more)
    return env


def install(home: Path, *args, **env):
    return subprocess.run(["/bin/sh", str(INSTALL), *args], env=env_for(home, **env), capture_output=True,
                          text=True)


def head() -> str:
    return subprocess.run(["git", "-C", str(SETTINGS), "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


@pytest.fixture
def home(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    return home


def test_install_copies_the_app_the_command_the_desktop_entry_and_the_stamp(home):
    done = install(home)

    assert done.returncode == 0, done.stderr
    share = home / ".local/share/threecol-settings"
    for name in ("app.py", "catalogue.py", "catalogue.toml", "installer.py", "threecol-settings"):
        assert (share / name).is_file()
    assert (share / "gifs/out/widths.gif").is_file()
    assert not (share / "tests").exists() and not (share / "conftest.py").exists()
    assert not [p for p in home.rglob("*") if p.is_symlink()]  # copies, never links: the clone goes away
    command = home / ".local/bin/threecol-settings"
    assert os.access(command, os.X_OK)
    assert str(share) in command.read_text()
    desktop = (home / f".local/share/applications/{APP_ID}.desktop").read_text()
    assert f'Exec="{command}"' in desktop and f"Icon={APP_ID}" in desktop
    assert (home / f".local/share/icons/hicolor/scalable/apps/{APP_ID}.svg").is_file()
    assert (share / "commit").read_text().strip() == head()
    assert all(f.startswith(".local") for f in files(home))  # nothing in ~/.config, nothing else


def test_the_installed_command_runs_the_installed_copy(home):
    install(home)

    shown = subprocess.run([str(home / ".local/bin/threecol-settings"), "--help"], env=env_for(home),
                           capture_output=True, text=True)

    assert shown.returncode == 0, shown.stderr
    assert "--uninstall" in shown.stdout


def test_a_reinstall_leaves_nothing_of_the_earlier_one_behind(home):
    install(home)
    first = files(home)
    (home / ".local/share/threecol-settings/dropped.py").write_text("# a module a newer app no longer has\n")
    listed = home / ".local/share/threecol-settings/installed.json"
    listed.write_text(listed.read_text().replace('"files": [', f'"files": [\n "{listed.parent}/dropped.py",'))

    assert install(home).returncode == 0
    assert files(home) == first


def test_if_installed_does_nothing_on_a_clean_home(home):
    done = install(home, "--if-installed")

    assert done.returncode == 0
    assert files(home) == set()


def test_if_installed_refreshes_an_install(home):
    install(home)
    stamp = home / ".local/share/threecol-settings/commit"
    stamp.write_text("an older commit\n")

    assert install(home, "--if-installed").returncode == 0
    assert stamp.read_text().strip() == head()


def uninstall(home, *args, **env):
    return subprocess.run([str(home / ".local/bin/threecol-settings"), "--uninstall", *args],
                          env=env_for(home, **env), capture_output=True, text=True)


def test_uninstall_on_a_clean_home_leaves_it_clean(home):
    install(home)

    done = uninstall(home)

    assert done.returncode == 0, done.stderr
    assert left(home) == set()


def test_uninstall_leaves_the_settings_file_and_says_why_the_require_should_go(home):
    hypr = home / ".config/hypr"
    hypr.mkdir(parents=True)
    config = '-- mine\n\n-- threecol Settings app: keep this line last\nrequire("threecol-settings")\n'
    (hypr / "hyprland.lua").write_text(config)
    (hypr / "threecol-settings.lua").write_text(settings_file.HEADER + "\n")
    install(home)

    done = uninstall(home)  # no display: no dialog, the line to remove is printed

    assert done.returncode == 0, done.stderr
    assert left(home) == {".config", ".config/hypr", ".config/hypr/hyprland.lua",
                           ".config/hypr/threecol-settings.lua"}
    assert (hypr / "hyprland.lua").read_text() == config
    assert f"{hypr / 'threecol-settings.lua'}, stays" in done.stdout
    assert 'require("threecol-settings")' in done.stdout and "hyprland.lua:4" in done.stdout
    assert "No display to show the consent dialog on, so your config is unchanged" in done.stdout


def test_uninstall_reads_the_config_given_with_config(home, tmp_path):
    mine = tmp_path / "elsewhere"
    mine.mkdir()
    (mine / "hyprland.lua").write_text('-- threecol Settings app: keep this line last\nrequire("threecol-settings")\n')
    (mine / "threecol-settings.lua").write_text(settings_file.HEADER + "\n")
    install(home)

    done = uninstall(home, "--config", str(mine / "hyprland.lua"))

    assert done.returncode == 0, done.stderr
    assert f"{mine / 'threecol-settings.lua'}, stays" in done.stdout
    assert "hyprland.lua:2" in done.stdout


def test_hyprpm_refreshes_the_app_after_building_the_plugin():
    import tomllib

    steps = tomllib.loads((SETTINGS.parent / "hyprpm.toml").read_text())["threecol"]["build"]

    assert steps[-1] == "settings/install.sh --if-installed || true"
    assert all(s.startswith("cmake") for s in steps[:-1])
    assert os.access(INSTALL, os.X_OK)  # hyprpm runs it as a command


# ---- the dependency check ----

# Loaded by every python3 install.sh runs (not isolated), this takes away
# what $MISSING names, as a system without it would be.
TAKE_AWAY = '''
import os, sys
missing = os.environ.get("MISSING")
if missing == "python":
    sys.version_info = (3, 10, 12, "final", 0)
elif missing == "gi":
    class NoGi:
        def find_spec(self, name, path=None, target=None):
            if name == "gi":
                raise ImportError("No module named 'gi'")
    sys.meta_path.insert(0, NoGi())
elif missing in ("Gtk", "Adw"):
    import gi
    real = gi.require_version
    def require_version(namespace, version):
        if namespace == missing:
            raise ValueError(f"Namespace {namespace} not available")
        return real(namespace, version)
    gi.require_version = require_version
'''


@pytest.fixture
def without(home, tmp_path):
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "sitecustomize.py").write_text(TAKE_AWAY)
    return lambda missing: install(home, PYTHONPATH=str(fake), MISSING=missing)


@pytest.mark.parametrize("missing, named", [
    ("python", "Python 3.11 or newer: Arch package python,"),
    ("gi", "PyGObject: Arch package python-gobject,"),
    ("Gtk", "GTK 4: Arch package gtk4,"),
    ("Adw", "libadwaita: Arch package libadwaita,"),
])
def test_a_missing_dependency_is_named_and_nothing_is_installed(home, without, missing, named):
    done = without(missing)

    assert done.returncode != 0
    assert named in done.stderr and "or your distro's equivalent" in done.stderr
    assert files(home) == set()


def test_gtk_and_libadwaita_missing_are_both_named(home, tmp_path):
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "sitecustomize.py").write_text(TAKE_AWAY.replace('missing in ("Gtk", "Adw")', "True")
                                           .replace("namespace == missing", 'namespace in ("Gtk", "Adw")'))

    done = install(home, PYTHONPATH=str(fake))

    assert "gtk4" in done.stderr and "libadwaita" in done.stderr
    assert files(home) == set()


def test_no_python3_at_all_is_named_and_nothing_is_installed(home, tmp_path):
    empty = tmp_path / "bin"
    empty.mkdir()

    done = install(home, path=str(empty))

    assert done.returncode != 0
    assert "Python 3.11 or newer" in done.stderr
    assert files(home) == set()


def test_without_pygobject_gtk_and_libadwaita_are_named_too(home, without):
    done = without("gi")  # they can't be checked without it

    assert done.returncode != 0
    for named in ("PyGObject: Arch package python-gobject,", "GTK 4: Arch package gtk4,",
                  "libadwaita: Arch package libadwaita,"):
        assert named in done.stderr
    assert files(home) == set()


def test_without_python_3_11_every_dependency_is_named(home, without):
    done = without("python")

    assert done.returncode != 0
    for named in ("Python 3.11 or newer", "PyGObject", "GTK 4", "libadwaita"):
        assert named in done.stderr
    assert files(home) == set()
