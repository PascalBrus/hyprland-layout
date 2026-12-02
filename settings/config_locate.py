"""Where the Settings file goes.

    path = settings_path(config, os.environ)

For now it is threecol-settings.lua next to the hyprland.lua given by
--config PATH, or in Hyprland's default config folder,
$XDG_CONFIG_HOME/hypr or ~/.config/hypr. Finding the running Hyprland's
config and the require come later (#103).
"""

from pathlib import Path

NAME = "threecol-settings.lua"


def settings_path(config: str | None, environ) -> Path:
    if config:
        return Path(config).absolute().parent / NAME
    base = environ.get("XDG_CONFIG_HOME") or str(Path(environ.get("HOME") or Path.home()) / ".config")
    return Path(base) / "hypr" / NAME
