"""Where the user's config and the Settings file are.

    entry = config_path(config, os.environ)    # the hyprland.lua import reads
    path = settings_path(config, os.environ)   # the Settings file

For now the config is the hyprland.lua given by --config PATH, or the one in
Hyprland's default config folder, $XDG_CONFIG_HOME/hypr or ~/.config/hypr,
and the Settings file is threecol-settings.lua next to it. Finding the
running Hyprland's config and the require come later (#103).
"""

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


def config_path(config: str | None, environ) -> Path:
    if config:
        return Path(config).absolute()
    base = environ.get("XDG_CONFIG_HOME") or str(Path(environ.get("HOME") or Path.home()) / ".config")
    return Path(base) / "hypr" / "hyprland.lua"


def settings_path(config: str | None, environ) -> Path:
    return config_path(config, environ).parent / NAME
