"""settings/install.sh and threecol-settings --uninstall, run on a clean $HOME (#120).

Every test gets its own empty HOME under tmp_path, with no XDG_* set, so
nothing touches the real ~/.local or ~/.config.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

SETTINGS = Path(__file__).resolve().parents[1]
INSTALL = SETTINGS / "install.sh"
APP_ID = "io.github.PascalBrus.ThreecolSettings"


def files(home: Path) -> set[str]:
    """Everything under home, relative, directories included."""
    return {str(p.relative_to(home)) for p in home.rglob("*")}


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
