"""The Settings app's calls to Hyprland, through hyprctl.

    hypr.focus_window(pid)   # focus this process's window
    layouts = hypr.layouts() # which layout a workspace string uses
    layouts.not_threecol("name:web")

    hypr.running()               # a Hyprland session hyprctl can reach
    hypr.option("left_rows")     # plugin:threecol:left_rows's live value, or None

Each call does nothing outside a Hyprland session or without hyprctl. More
calls (configerrors, socket2 events) come with later tickets, behind an
interface tests can fake (#103): lua_import.import_config takes anything
with running() and option(), such as this module.
"""

import json
import os
import shutil
import subprocess


def focus_window(pid: int) -> None:
    """Focus the window of `pid`.

    A second launch needs this on top of GTK's present(): Hyprland focuses on
    an xdg-activation request only with misc.focus_on_activate and a token
    from a recent input event, and otherwise just marks the window urgent.
    """
    _dispatch(f'hl.dsp.focus({{ window = "pid:{pid}" }})')


def _dispatch(expr: str) -> None:
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or shutil.which("hyprctl") is None:
        return
    try:
        subprocess.run(["hyprctl", "dispatch", expr], capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        pass


class Layouts:
    """The layouts in use, as Hyprland reported them when asked.

    A workspace string's layout is its live workspace's (by id, or name:),
    else the last of `rules` for that exact string that names one, else
    general:layout. hyprctl doesn't report a rule's layout (workspacerules
    leaves it out, checked on 0.57.2), so layouts() passes no rules and a
    workspace that doesn't exist yet gets general:layout; rules found in the
    user's own files can be passed in later. Selectors such as r[1-3] aren't
    matched: they get general:layout.
    """

    def __init__(self, general: str | None, rules: list, live: list):
        self._general = general
        self._rules = rules
        self._live = {}
        for w in live:
            self._live[str(w.get("id"))] = w.get("tiledLayout")
            self._live["name:" + str(w.get("name"))] = w.get("tiledLayout")

    @classmethod
    def unknown(cls) -> "Layouts":
        return cls(None, [], [])

    def of(self, workspace: str) -> str | None:
        if workspace in self._live:
            return self._live[workspace]
        for rule in reversed(self._rules):
            if rule.get("workspaceString") == workspace and rule.get("layout"):
                return rule["layout"]
        return self._general

    def not_threecol(self, workspace: str) -> bool:
        layout = self.of(workspace)
        return layout is not None and layout != "threecol"


def layouts(rules=()) -> Layouts:
    """What Hyprland says now; unknown outside a Hyprland session.

    `rules` are the workspace rules with a layout found in the user's files
    (lua_import), which hyprctl doesn't report.
    """
    general, live = _json("getoption", "general:layout"), _json("workspaces")
    if not isinstance(general, dict) or not isinstance(live, list):
        return Layouts.unknown()
    return Layouts(general.get("str"), list(rules), live)


# How plugin:threecol:*_rows reports "unlimited": RowLimit's sentinel (src/core/Settings.cpp).
UNLIMITED_SETTING = -(2 ** 63)


def running() -> bool:
    return _json("version") is not None


def option(name: str):
    """plugin:threecol:<name>'s live value in Catalogue form; None if the build lacks it."""
    return option_value(_json("getoption", f"plugin:threecol:{name}"))


def option_value(reply):
    """The value in a hyprctl -j getoption reply; None for anything else ("no such option")."""
    if not isinstance(reply, dict):
        return None
    for kind in ("bool", "float", "int", "str"):
        if kind in reply:
            value = reply[kind]
            return "unlimited" if kind == "int" and value == UNLIMITED_SETTING else value
    return None


def _json(*args):
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or shutil.which("hyprctl") is None:
        return None
    try:
        out = subprocess.run(["hyprctl", "-j", *args], capture_output=True, text=True, timeout=5).stdout
        return json.loads(out)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
