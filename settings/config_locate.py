"""Where the user's config and the Settings file are.

    entry = config_path(config, os.environ)    # the hyprland.lua import reads
    path = settings_path(config, os.environ)   # the Settings file

For now the config is the hyprland.lua given by --config PATH, or the one in
Hyprland's default config folder, $XDG_CONFIG_HOME/hypr or ~/.config/hypr,
and the Settings file is threecol-settings.lua next to it. Finding the
running Hyprland's config and the require come later (#103).
"""

import os
from dataclasses import dataclass
from pathlib import Path

NAME = "threecol-settings.lua"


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
            return Path(cwd) / value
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


def config_path(config: str | None, environ) -> Path:
    if config:
        return Path(config).absolute()
    base = environ.get("XDG_CONFIG_HOME") or str(Path(environ.get("HOME") or Path.home()) / ".config")
    return Path(base) / "hypr" / "hyprland.lua"


def settings_path(config: str | None, environ) -> Path:
    return config_path(config, environ).parent / NAME
