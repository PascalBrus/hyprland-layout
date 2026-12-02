"""The Settings app's calls to Hyprland, through hyprctl.

    hypr.focus_window(pid)   # focus this process's window
    layouts = hypr.layouts() # which layout a workspace string uses
    layouts.not_threecol("name:web")

Each call does nothing outside a Hyprland session or without hyprctl. More
calls (getoption, configerrors, socket2 events) come with later tickets,
behind an interface tests can fake (#103).
"""

import json
import os
import shutil
import subprocess

import keys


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


# Hyprland's modifier mask bits (HL/src/input/Keys.hpp), by the name keys writes.
_MODMASK = (("SHIFT", 1), ("CAPS", 2), ("CTRL", 4), ("ALT", 8), ("MOD2", 16), ("MOD3", 32),
            ("SUPER", 64), ("MOD5", 128))


class KeyGrab:
    """Whether Record mode can catch keys, as Hyprland said when asked.

    reserved: the combos of binds flagged dont_inhibit, which fire even while
    the app inhibits shortcuts, so only Type mode can enter them. blocked:
    why Record can't catch anything (binds.disable_keybind_grabbing, or a
    no_shortcuts_inhibit window rule on the app), or None.
    """

    def __init__(self, reserved: list, blocked: str | None):
        self.reserved = reserved
        self.blocked = blocked

    @classmethod
    def from_hyprctl(cls, binds: str | None, grabbing: dict | None, rule: dict | None) -> "KeyGrab":
        """From `hyprctl binds` (text: its -j form leaves out dont_inhibit),
        `hyprctl -j getoption binds:disable_keybind_grabbing` and
        `hyprctl -j getprop pid:<app> no_shortcuts_inhibit`; None for one
        that didn't answer."""
        reserved = []
        for bind in _binds(binds or ""):
            if "dont_inhibit" in bind.get("flags", "").split(", "):
                combo = _combo(bind)
                if combo and combo not in reserved:
                    reserved.append(combo)
        blocked = None
        if isinstance(grabbing, dict) and grabbing.get("bool"):
            blocked = "binds.disable_keybind_grabbing is on, so Hyprland lets no app catch its keys"
        elif isinstance(rule, dict) and rule.get("no_shortcuts_inhibit"):
            blocked = "a no_shortcuts_inhibit window rule matches this window"
        return cls(reserved, blocked)


def _binds(text: str) -> list:
    """`hyprctl binds` as one dict of its fields per bind."""
    binds = []
    for block in text.split("\nbind\n"):
        fields = {}
        for line in block.splitlines():
            name, sep, value = line.strip().partition(":")
            if sep and line.startswith("\t"):
                fields[name] = value.strip()
        if fields:
            binds.append(fields)
    return binds


def _combo(bind: dict) -> str | None:
    """A bind's combo in the one spelling keys.parse gives, or None."""
    try:
        mask = int(bind.get("modmask", "0"))
        key = f"code:{bind['keycode']}" if bind.get("keycode", "0") != "0" else bind.get("key", "")
        return keys.parse(" + ".join([*(name for name, bit in _MODMASK if mask & bit), key]))
    except (ValueError, KeyError):
        return None


def key_grab(pid: int) -> KeyGrab:
    """What Hyprland says now about Record mode for the window of `pid`."""
    return KeyGrab.from_hyprctl(_run("binds"), _json("getoption", "binds:disable_keybind_grabbing"),
                                _json("getprop", f"pid:{pid}", "no_shortcuts_inhibit"))


def _json(*args):
    try:
        return json.loads(_run("-j", *args) or "")
    except ValueError:
        return None


def _run(*args) -> str | None:
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or shutil.which("hyprctl") is None:
        return None
    try:
        return subprocess.run(["hyprctl", *args], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
