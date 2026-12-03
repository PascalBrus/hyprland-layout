"""Installing and uninstalling the Settings app for one user (#96).

    python3 -I installer.py install <settings folder> <commit>   # what install.sh runs once the dependencies are in
    where = Places(os.environ)       # ~/.local/share/threecol-settings, ~/.local/bin/threecol-settings, …
    installed(where)                 # an install is there: install.sh --if-installed refreshes only then
    uninstall(where)                 # removes exactly what install wrote; returns those paths
    offer(where, settings, require)  # the plugin-gone dialog's text, ending in left_behind's
    stamp(Path(__file__).parent)     # the commit an installed copy came from; None when run from a clone

Files are copied, never linked: hyprpm runs install.sh in a clone it
deletes after the build. installed.json lists every file install wrote and
every folder it made, so uninstall needs no clone and removes nothing else.
A re-install removes the earlier install first, so a file a newer app
dropped doesn't stay behind. The Settings file, the backups and the history
under ~/.local/state are the user's, not installed: they stay.
"""

import json
import os
import shutil
import sys
from pathlib import Path

APP_ID = "io.github.PascalBrus.ThreecolSettings"
NAME = "threecol-settings"
LIST = "installed.json"
STAMP = "commit"
ICON = "icon.svg"
# What isn't the app: the tests' setup (conftest.py) and the installer itself (install.sh).
SKIP = {"conftest.py", "install.sh"}


class Places:
    """Where an install goes, from HOME and XDG_DATA_HOME."""

    def __init__(self, environ):
        home = Path(environ["HOME"])
        data = Path(environ.get("XDG_DATA_HOME") or home / ".local" / "share")
        self.share = data / NAME
        self.command = home / ".local" / "bin" / NAME
        self.desktop = data / "applications" / f"{APP_ID}.desktop"
        self.icon = data / "icons" / "hicolor" / "scalable" / "apps" / f"{APP_ID}.svg"


def app_files(source: Path) -> list[Path]:
    """The app as it runs, relative to settings/: its modules, launcher, Catalogue, icon and built GIFs."""
    names = [p.name for p in source.iterdir() if p.is_file() and p.name not in SKIP
             and (p.suffix in (".py", ".toml", ".svg") or p.name == NAME)]
    gifs = [p.relative_to(source) for p in sorted((source / "gifs" / "out").glob("*.gif"))]
    return [Path(n) for n in sorted(names)] + gifs


def installed(where: Places) -> bool:
    return (where.share / LIST).is_file()


def install(source: Path, where: Places, commit: str) -> list[Path]:
    """Copy the app from `source` (settings/) and record what was written; an earlier install goes first."""
    if installed(where):
        uninstall(where)
    made, wrote = [], []

    def folder(path: Path):
        for parent in reversed([path, *path.parents]):
            if not parent.exists():
                parent.mkdir()
                made.append(parent)

    def put(path: Path, text: str | None = None, copy: Path | None = None, mode=0o644):
        folder(path.parent)
        if copy is not None:
            shutil.copyfile(copy, path)
        else:
            path.write_text(text)
        path.chmod(mode)
        wrote.append(path)

    for rel in app_files(source):
        put(where.share / rel, copy=source / rel, mode=0o755 if rel.name == NAME else 0o644)
    put(where.share / STAMP, f"{commit}\n")
    put(where.command, f'#!/bin/sh\nexec python3 -B "{where.share / NAME}" "$@"\n', mode=0o755)
    put(where.icon, copy=source / ICON)
    put(where.desktop, desktop_entry(where))
    listed = where.share / LIST
    wrote.append(listed)
    listed.write_text(json.dumps({"files": [str(p) for p in wrote], "folders": [str(p) for p in made]},
                                 indent=1) + "\n")
    return wrote


def desktop_entry(where: Places) -> str:
    return ("[Desktop Entry]\nType=Application\nName=threecol settings\n"
            "Comment=Settings, workspace overrides and binds for the threecol layout\n"
            f'Exec="{where.command}"\nIcon={APP_ID}\nTerminal=false\nCategories=Settings;\n'
            "StartupNotify=true\n")


def uninstall(where: Places) -> list[Path]:
    """Remove what installed.json lists: its files, then its folders that are empty now."""
    if not installed(where):
        return []
    listed = json.loads((where.share / LIST).read_text())
    removed = []
    for name in listed["files"]:
        path = Path(name)
        if path.is_file() or path.is_symlink():
            path.unlink()
            removed.append(path)
    for name in reversed(listed["folders"]):
        try:
            Path(name).rmdir()
        except OSError:
            pass  # not empty: something of the user's is in it
    return removed


def offer(where: Places, settings: Path | None, require) -> str:
    """The plugin-gone dialog's text: why it offers to uninstall, what goes and what stays."""
    return ("threecol isn't loaded, and hyprpm list doesn't name it. Uninstalling removes the app from"
            f" {where.share}, its command {where.command} and its menu entry. " + left_behind(settings, require))


def left_behind(settings: Path | None, require) -> str:
    """What uninstall leaves, and why the require should go; `require` is a config_locate.Require or None."""
    if settings is None or not settings.exists():
        return "No Settings file was found, so nothing is left behind."
    text = (f"Your Settings file, {settings}, stays: it holds your settings, and you may want them back"
            " in your own config.")
    if require is None:
        return text + " Nothing in your config loads it any more, so you can delete it."
    return (text + f" {require.where} still loads it with {require.call}. Remove that line, and"
            " the marker above it, so that Hyprland stops applying the app's settings. Delete the Settings file"
            " only once the line is gone: while the line is there, a missing file stops Hyprland reading the"
            " rest of your config.")


def stamp(here: Path) -> str | None:
    """The commit the app in `here` was installed from; None for a copy install.sh didn't write."""
    try:
        return (here / STAMP).read_text().strip() or None
    except OSError:
        return None


def main(argv):
    if len(argv) == 4 and argv[1] == "install":
        install(Path(argv[2]), Places(os.environ), argv[3])
        return 0
    print("usage: installer.py install <settings folder> <commit>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
