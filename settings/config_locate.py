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


def config_path(config: str | None, environ) -> Path:
    if config:
        return Path(config).absolute()
    base = environ.get("XDG_CONFIG_HOME") or str(Path(environ.get("HOME") or Path.home()) / ".config")
    return Path(base) / "hypr" / "hyprland.lua"


def settings_path(config: str | None, environ) -> Path:
    return config_path(config, environ).parent / NAME
