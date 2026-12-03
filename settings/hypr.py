"""The Settings app's calls to Hyprland, through hyprctl.

    hypr.focus_window(pid)   # focus this process's window
    layouts = hypr.layouts() # which layout a workspace string uses
    layouts.not_threecol("name:web")
    hypr.binds()             # hyprctl binds -j, for clashes.outside
    hypr.monitors()          # every monitor Hyprland knows, disabled ones too (monitors.Monitor)

    hypr.running()               # a Hyprland session hyprctl can reach
    hypr.option("left_rows")     # plugin:threecol:left_rows's live value, or None
    hypr.threecol_loaded()       # hyprctl plugin list names threecol
    hypr.threecol_listed()       # hyprpm list names threecol: installed with hyprpm
    hypr.package_path()          # Lua's package.path: confirms hyprland.lua's folder

    hypr.events_socket()         # socket2, whose lines the app reads
    hypr.reloaded(line)          # one says Hyprland reloaded its config
    hypr.autoreload()            # misc.disable_autoreload is off
    hypr.config_errors()         # hyprctl -j configerrors, its "" left out

Each call does nothing outside a Hyprland session or without hyprctl. Tests
fake this interface (#103): lua_import.import_config takes anything with
running() and option(), saving.Saving anything with running(),
autoreload() and config_errors(), and detect.detect anything with
running(), threecol_loaded(), threecol_listed() and option(), such as this
module.
"""

import json
import os
import re
import shutil
import subprocess

import clashes
import errors
import monitors as _monitors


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
    """plugin:threecol:<name>'s live value in Catalogue form; None if the build lacks it.

    A Catalogue name's dots are colons in Hyprland's: wrap.focus is
    plugin:threecol:wrap:focus.
    """
    return option_value(_json("getoption", "plugin:threecol:" + name.replace(".", ":")))


def option_value(reply):
    """The value in a hyprctl -j getoption reply; None for anything else ("no such option")."""
    if not isinstance(reply, dict):
        return None
    for kind in ("bool", "float", "int", "str"):
        if kind in reply:
            value = reply[kind]
            return "unlimited" if kind == "int" and value == UNLIMITED_SETTING else value
    return None


def threecol_loaded() -> bool:
    """Whether `hyprctl plugin list` names threecol; False outside a Hyprland session."""
    return threecol_in(_json("plugin", "list"))


def threecol_in(reply) -> bool:
    """Whether a hyprctl -j plugin list reply names threecol."""
    return isinstance(reply, list) and any(isinstance(p, dict) and p.get("name") == "threecol" for p in reply)


def threecol_listed() -> bool | None:
    """Whether `hyprpm list` names threecol, enabled or not; None without an answer (no hyprpm, or it failed)."""
    if shutil.which("hyprpm") is None:
        return None
    try:
        done = subprocess.run(["hyprpm", "list"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0:
        return None
    return threecol_in_hyprpm(done.stdout)


def threecol_in_hyprpm(text) -> bool:
    """Whether hyprpm list's output has a "Plugin threecol" line (its colours left out)."""
    plain = re.sub(r"\x1b\[[0-9;]*m", "", text or "")
    return any(re.search(r"\bPlugin threecol$", line.strip()) for line in plain.splitlines())


def autoreload() -> bool:
    """Whether Hyprland reloads by itself when a config file changes: misc.disable_autoreload off, or unknown."""
    return option_value(_json("getoption", "misc:disable_autoreload")) is not True


def config_errors() -> list[str]:
    """`hyprctl -j configerrors` without its "" entries: the error overlay's list.

    Never `hyprctl eval`, which wipes it (#98).
    """
    return errors.listed(_json("configerrors"))


def package_path() -> str | None:
    """Lua's package.path in Hyprland's config state, whose first folder is hyprland.lua's."""
    return _run("repl", "package.path")


def binds() -> list:
    """`hyprctl binds -j`: every bind Hyprland holds now; [] outside a Hyprland session."""
    found = _json("binds")
    return found if isinstance(found, list) else []


def monitors() -> list[_monitors.Monitor]:
    """`hyprctl monitors all -j`, which lists disabled monitors too; [] outside a Hyprland session."""
    return _monitors.known(_json("monitors", "all"))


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
                combo = clashes.live_combo(bind)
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


def key_grab(pid: int) -> KeyGrab:
    """What Hyprland says now about Record mode for the window of `pid`."""
    return KeyGrab.from_hyprctl(_run("binds"), _json("getoption", "binds:disable_keybind_grabbing"),
                                _json("getprop", f"pid:{pid}", "no_shortcuts_inhibit"))


def events_socket(env=os.environ) -> str | None:
    """Hyprland's event socket (socket2), where it announces configreloaded; None outside a session."""
    runtime, signature = env.get("XDG_RUNTIME_DIR"), env.get("HYPRLAND_INSTANCE_SIGNATURE")
    if not runtime or not signature:
        return None
    return f"{runtime}/hypr/{signature}/.socket2.sock"


def reloaded(event: str) -> bool:
    """Whether a socket2 line says Hyprland has loaded its config again."""
    return event.rstrip("\n").partition(">>")[0] == "configreloaded"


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
