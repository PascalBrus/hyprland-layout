"""Where the user's hyprland.lua and the Settings file are, and the require between them.

    found = locate(config, os.environ)     # Located(entry, how): the running Hyprland's hyprland.lua
    path = settings_file_in(found.entry, lua_import.read(cat, found.entry))
    req = find_require(lua_import.read(cat, entry, skip=path), path)  # Require, or None
    req.after                               # file:line of threecol settings or binds after it
    line = require_line(entry, path)        # require("threecol-settings")
    why = cant_edit(entry)                  # None, or why only Copy line is offered
    add_require(entry, path, state_dir(os.environ))           # after the user's consent
    move_settings(entry, path, new, req, state_dir(os.environ))  # likewise
    remove_require(req, state_dir(os.environ))  # on uninstall, likewise

locate follows Hyprland 0.57.2's own choice of config (hyprland_config); a
require counts by module name, ~ or absolute path (require_files). Edits to
the user's files are made in place after a backup, and only after the
consent dialog, which is the app's.
"""

import os
import re
from dataclasses import dataclass, replace
from pathlib import Path

import history
from settings_file import HEADER

NAME = "threecol-settings.lua"
MARKER = "-- threecol Settings app: keep this line last"


@dataclass(frozen=True)
class Require:
    """A require(module) call lua_import found.

    `files`: the files it may load (require_files). `after`: once
    find_require picked it as the one that loads the Settings file, the
    file:line of each threecol setting or bind Lua runs after it.
    """
    module: str  # as written
    file: Path  # the file it is in
    line: int
    where: str  # file:line, the file relative to hyprland.lua's folder
    files: tuple = ()
    after: tuple = ()

    def named_after(self, shown: int = 3) -> str:
        """The first `shown` places in `after`, and how many more."""
        more = len(self.after) - shown
        return ", ".join(self.after[:shown]) + (f" and {more} more" if more > 0 else "")

    @property
    def call(self) -> str:
        """require("module"), as the app shows and writes it."""
        return require_call(self.module)


def require_call(module: str) -> str:
    return f'require("{module}")'


@dataclass(frozen=True)
class Touch:
    """Something that sets a threecol setting, a layout_opts key or a bind for a Bind target."""
    where: str


def find_require(found, settings: Path) -> Require | None:
    """The first require in `found` (lua_import.read's) that loads `settings`.

    Any require whose module resolves to the file counts: a module name, a
    ~ or absolute path, with or without the marker.
    """
    target = _same(settings)
    for i, step in enumerate(found.steps):
        if isinstance(step, Require) and any(_same(f) == target for f in step.files):
            return replace(step, after=tuple(s.where for s in found.steps[i + 1:] if isinstance(s, Touch)))
    return None


def settings_file_in(entry: Path, found) -> Path:
    """The Settings file: the first file a require in `found` loads that the app wrote.

    Else threecol-settings.lua next to hyprland.lua. So a Settings file the
    user moved is found again from the require.
    """
    for step in found.steps:
        if isinstance(step, Require):
            for f in step.files:
                if f.is_file():
                    if _written_by_app(f):
                        return f
                    break
    return Path(entry).parent / NAME


def _written_by_app(path: Path) -> bool:
    try:
        with open(path) as f:
            return f.readline().rstrip("\n") == HEADER
    except (OSError, UnicodeDecodeError):
        return False


def state_dir(environ) -> Path:
    """Where the app keeps its backups and history: $XDG_STATE_HOME/threecol-settings, else ~/.local/state's."""
    base = environ.get("XDG_STATE_HOME") or str(Path(environ.get("HOME") or Path.home()) / ".local" / "state")
    return Path(base) / "threecol-settings"


def require_files(module: str, folder: Path, home: Path) -> list[Path]:
    """The files require(module) may load, in the order Hyprland 0.57.2 tries them.

    A module starting with /, ./, ../ or ~/ is a path from hyprland.lua's
    folder (ConfigManager.cpp resolveExplicitLuaRequireFile): the path, then
    with .lua added, then its init.lua. Any other is looked up in
    package.path, which Hyprland starts with <folder>/?.lua;<folder>/?/init.lua.
    """
    if module.startswith(("/", "./", "../", "~/")):
        base = Path(home) / module[2:] if module.startswith("~/") else Path(folder) / module
        base = Path(os.path.normpath(base))
        return [base, *([] if module.endswith(".lua") else [base.with_name(base.name + ".lua")]), base / "init.lua"]
    rel = module.replace(".", "/")
    return [Path(folder) / f"{rel}.lua", Path(folder) / rel / "init.lua"]


def _same(path: Path) -> Path:
    return Path(path).resolve()


# ── editing hyprland.lua, after the user's consent ─────────────────────────

def require_line(entry: Path, settings: Path) -> str:
    """The line that loads `settings` from `entry`: require("<module>").

    The module is the Settings file's path under hyprland.lua's folder, so
    Hyprland's package.path finds it. ValueError when no module name can
    (place_problem says why).
    """
    problem = place_problem(entry, settings)
    if problem:
        raise ValueError(problem)
    rel = Path(settings).absolute().relative_to(Path(entry).absolute().parent)
    return require_call(".".join(rel.with_suffix("").parts))


def place_problem(entry: Path, settings: Path) -> str | None:
    """Why the Settings file can't be at `settings`; None if it can."""
    folder = Path(entry).absolute().parent
    try:
        rel = Path(settings).absolute().relative_to(folder)
    except ValueError:
        return f"It must be under {folder}, the folder hyprland.lua is in"
    if rel.suffix != ".lua":
        return "Its name must end in .lua"
    if any("." in part for part in rel.with_suffix("").parts):
        return "A require can't name a file or folder with a dot in its name"
    return None


def cant_edit(entry: Path) -> str | None:
    """Why the app can't add the line to `entry` itself; None if it can.

    A symlink's target is what gets edited (a Nix store or root-owned file
    can't be).
    """
    target = Path(entry).resolve()
    if not target.is_file():
        return f"{target} doesn't exist"
    if not os.access(target, os.W_OK):
        return f"{target} can't be written" + (" (a read-only file system)" if _read_only_fs(target) else "")
    return None


def consent_note(verb: str, why: str | None, state: Path, where: Path | None = None) -> str:
    """The consent dialog's last words: the app does `verb` (add, change, remove) to the line, or why it can't."""
    if why:
        return f"The app can't {verb} it: {why}. Copy the line and {verb} it by hand."
    place = f" in {where}" if where else ""
    return f"The app {verb}s it{place} for you, after a backup in {state}, or you copy it and {verb} it yourself."


def _read_only_fs(path: Path) -> bool:
    try:
        return bool(os.statvfs(path).f_flag & os.ST_RDONLY)
    except OSError:
        return False


def add_require(entry: Path, settings: Path, state: Path) -> Path:
    """Append the marker and the require last to `entry`; returns the backup.

    The symlink's target is edited in place (same inode, not
    write-and-rename), after a backup in `state`. Write the Settings file
    first: Hyprland reloads as soon as the line is there, and watches only a
    file that existed when it loaded.
    """
    target = Path(entry).resolve()
    text = target.read_text()
    backup = _backup(target, text, state)
    tail = "" if text.endswith("\n") or not text else "\n"
    write_in_place(target, f"{text}{tail}\n{MARKER}\n{require_line(entry, settings)}\n")
    return backup


def move_settings(entry: Path, old: Path, new: Path, require: Require | None, state: Path,
                  edit: bool = True) -> Path | None:
    """Move the Settings file from `old` to `new` and point its require there.

    The new file is written first, then the require (any, even a
    hand-written one, wherever it is) is rewritten in place after a backup,
    which is returned, then the old file is removed. With `edit` False
    (Copy line) the require is left to the user, so the old file stays
    while it still loads it: a missing file would stop Hyprland reading
    the rest of the config.
    """
    line = require_line(entry, new)
    text = Path(old).read_text() if Path(old).exists() else None
    if text is not None:
        Path(new).parent.mkdir(parents=True, exist_ok=True)
        write_in_place(Path(new), text)
    backup = None
    if require is not None and edit:
        backup = rewrite_require(require, line, state)
    if text is not None and (edit or require is None):
        Path(old).unlink()
    return backup


def rewrite_require(require: Require, line: str, state: Path) -> Path:
    """Replace the require call on its line by `line`, in place after a backup; returns the backup.

    ValueError when the call isn't written in a way the app can rewrite.
    """
    target = Path(require.file).resolve()
    text = target.read_text()
    lines = text.splitlines(keepends=True)
    new, n = _call(require.module).subn(lambda _: line, lines[require.line - 1], count=1)
    if not n:
        raise ValueError(f"the require on {require.where} isn't written as require(\"…\")")
    lines[require.line - 1] = new
    backup = _backup(target, text, state)
    write_in_place(target, "".join(lines))
    return backup


def remove_require(require: Require, state: Path) -> Path:
    """Drop the require's line, and the marker above it, in place after a backup; returns the backup.

    The blank line add_require put before the marker goes too, so the file
    is as it was. ValueError when the line holds more than the call (and a
    comment): removing it would break that code.
    """
    target = Path(require.file).resolve()
    text = target.read_text()
    lines = text.splitlines(keepends=True)
    i = require.line - 1
    rest = _call(require.module).sub("", lines[i], count=1)
    if rest == lines[i] or not re.fullmatch(r"\s*;?\s*(--.*)?\s*", rest):
        raise ValueError(f"the require on {require.where} shares its line with other code; remove it by hand")
    start = i
    if start > 0 and lines[start - 1].strip() == MARKER:
        start -= 1
        if start > 0 and not lines[start - 1].strip() and i == len(lines) - 1:
            start -= 1
    backup = _backup(target, text, state)
    write_in_place(target, "".join(lines[:start] + lines[i + 1:]))
    return backup


def _call(module: str) -> re.Pattern:
    """require("module"), require 'module' and the like."""
    return re.compile(r"""require\s*(\(\s*)?(["'])""" + re.escape(module) + r"""\2(?(1)\s*\))""")


def _backup(target: Path, text: str, state: Path) -> Path:
    state.mkdir(parents=True, exist_ok=True)
    stamp = history.stamp()
    backup = state / f"{target.name}.{stamp}"
    n = 1
    while backup.exists():
        n += 1
        backup = state / f"{target.name}.{stamp}-{n}"
    backup.write_text(text)
    return backup


def write_in_place(path: Path, text: str) -> None:
    """Write `text` to `path` in place (the same inode), making it when it isn't there.

    Never temp-and-rename: Hyprland watches the file it loaded, and a
    symlink stays a symlink. Written before the old end is cut, so the file
    is never empty in between.
    """
    fd = os.open(path, os.O_WRONLY | os.O_CREAT, 0o644)
    with open(fd, "w") as f:
        f.write(text)
        f.truncate()


def hyprland_config(argv: list[str], environ, cwd: Path, etc_xdg=Path("/etc/xdg")) -> Path | None:
    """The hyprland.lua a Hyprland started with argv and environ in cwd uses; None if there is none.

    Hyprland 0.57.2's order (Jeremy.cpp getMainConfigPath, hyprutils
    findConfig): -c / --config, HYPRLAND_CONFIG, then the first of
    $XDG_CONFIG_HOME, ~/.config, each of $XDG_CONFIG_DIRS and /etc/xdg whose
    hypr/hyprland.lua exists. XDG_CONFIG_HOME and HOME count only when
    absolute. Safe mode's recoverycfg.lua is skipped: the app edits the
    normal config, which Hyprland goes back to.
    """
    for flag, value in zip(argv, argv[1:]):
        if flag in ("-c", "--config"):
            return (Path(cwd) / value).resolve()  # main.cpp: std::filesystem::canonical
    if environ.get("HYPRLAND_CONFIG"):
        return Path(cwd) / environ["HYPRLAND_CONFIG"]
    folders = []
    if Path(environ.get("XDG_CONFIG_HOME") or ".").is_absolute():
        folders.append(Path(environ["XDG_CONFIG_HOME"]))
    if Path(environ.get("HOME") or ".").is_absolute():
        folders.append(Path(environ["HOME"]) / ".config")
    folders += [Path(d) for d in (environ.get("XDG_CONFIG_DIRS") or "").split(":") if d]
    folders.append(Path(etc_xdg))
    for folder in folders:
        if (folder / "hypr" / "hyprland.lua").is_file():
            return folder / "hypr" / "hyprland.lua"
    return None


@dataclass(frozen=True)
class Located:
    entry: Path | None  # the hyprland.lua; None: ask the user for it
    how: str  # how it was found, or why it wasn't, to show the user


def locate(config: str | None, environ, proc=Path("/proc"), etc_xdg=Path("/etc/xdg")) -> Located:
    """The hyprland.lua the running Hyprland uses.

    --config PATH (config) overrides everything. Else the Hyprland is the one
    $HYPRLAND_INSTANCE_SIGNATURE names, or the only one running; its pid
    comes from its hyprland.lock, and its /proc command line, environment
    and folder give the file in Hyprland's own order (hyprland_config). With
    no Hyprland running, the app's own environment is used.
    """
    if config:
        return Located(Path(config).absolute(), "given with --config")
    running = instances(environ, proc)
    signature = environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if signature in running:
        pid = running[signature]
    elif len(running) == 1:
        pid = next(iter(running.values()))
    elif running:
        return Located(None, "several Hyprland instances are running and $HYPRLAND_INSTANCE_SIGNATURE"
                             " names none of them")
    else:
        pid = None
    if pid is None:
        argv, env, cwd, how = ["Hyprland"], environ, Path.cwd(), "Hyprland is not running: from the app's environment"
    else:
        try:
            argv = _nul_split((proc / str(pid) / "cmdline").read_bytes())
            env = dict(v.partition("=")[::2] for v in _nul_split((proc / str(pid) / "environ").read_bytes()))
            cwd = Path(os.readlink(proc / str(pid) / "cwd"))
        except OSError as e:
            return Located(None, f"couldn't read how Hyprland (pid {pid}) was started: {e.strerror}")
        how = f"the config of the running Hyprland (pid {pid})"
    entry = hyprland_config(argv, env, cwd, etc_xdg)
    if entry is None:
        return Located(None, "no hyprland.lua found where Hyprland looks for it")
    return Located(entry, how)


def config_folder(package_path: str | None) -> Path | None:
    """hyprland.lua's folder, as `hyprctl repl 'package.path'` gives it; None without an answer.

    Hyprland puts <folder>/?.lua first in package.path (ConfigManager.cpp).
    """
    first = (package_path or "").strip().split(";", 1)[0]
    if not first.endswith("/?.lua"):
        return None
    return Path(first[:-len("/?.lua")])


def instances(environ, proc=Path("/proc")) -> dict[str, int]:
    """The running Hyprland instances: signature -> pid, from each one's hyprland.lock.

    A lock whose pid has no /proc entry is left over from a Hyprland that is gone.
    """
    found = {}
    runtime = environ.get("XDG_RUNTIME_DIR")
    if not runtime:
        return found
    for lock in sorted(Path(runtime, "hypr").glob("*/hyprland.lock")):
        try:
            pid = int(lock.read_text().split("\n", 1)[0])
        except (OSError, ValueError):
            continue
        if (proc / str(pid)).is_dir():
            found[lock.parent.name] = pid
    return found


def _nul_split(data: bytes) -> list[str]:
    return [part.decode(errors="surrogateescape") for part in data.split(b"\0") if part]
