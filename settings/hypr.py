"""The Settings app's calls to Hyprland, through hyprctl.

    hypr.focus_window(pid)   # focus this process's window
    layouts = hypr.layouts() # which layout a workspace string uses
    layouts.not_threecol("name:web")
    hypr.binds()             # hyprctl binds -j, for clashes.outside

Each call does nothing outside a Hyprland session or without hyprctl. More
calls (getoption, configerrors, socket2 events) come with later tickets,
behind an interface tests can fake (#103).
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


def layouts() -> Layouts:
    """What Hyprland says now; unknown outside a Hyprland session."""
    general, live = _json("getoption", "general:layout"), _json("workspaces")
    if not isinstance(general, dict) or not isinstance(live, list):
        return Layouts.unknown()
    return Layouts(general.get("str"), [], live)


def binds() -> list:
    """`hyprctl binds -j`: every bind Hyprland holds now; [] outside a Hyprland session."""
    found = _json("binds")
    return found if isinstance(found, list) else []


def _json(*args):
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or shutil.which("hyprctl") is None:
        return None
    try:
        out = subprocess.run(["hyprctl", "-j", *args], capture_output=True, text=True, timeout=5).stdout
        return json.loads(out)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
