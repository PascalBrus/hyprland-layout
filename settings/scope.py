"""Where an override applies, and the workspace rule that writes it.

    s = Scope(None, "3")      # a Workspace override: (None, workspace string)
    s = Scope(m, None)        # a Monitor override: (monitor description, None)
    s = Scope(m, "3")         # a Monitor workspace override, the workspace a positive number
    s.kind                    # WORKSPACE, MONITOR or MONITOR_WORKSPACE; None for (None, None)
    s.selector                # the rule's workspace string: "3", "m[desc:m]", "r[3-3] m[desc:m]"
    s.title(names)            # "Workspace 3", "name:web", "eDP-1", "Workspace 3 on eDP-1"
    parse(selector)           # the Scope a rule's workspace string writes; None: another m[…] rule
    layers(monitor, workspace)  # the scopes that apply there, weakest first
    numbered(workspace)       # a positive workspace number
    workspace_title(workspace)  # "Workspace 3", "name:web"

A Scope is a tuple, so (None, "3") == Scope(None, "3") and either finds the
other in a dict; Scope(*key) gives a plain key its kind.

layers is the one place the order lives: global, then the Workspace
override, then the Monitor override, then the Monitor workspace override,
later winning, as Hyprland merges matching workspace rules in config order
and the Settings file writes them in that order.
"""

import re
from typing import NamedTuple

WORKSPACE = "Workspace override"
MONITOR = "Monitor override"
MONITOR_WORKSPACE = "Monitor workspace override"


class Scope(NamedTuple):
    monitor: str | None  # its description
    workspace: str | None  # the workspace string, as typed

    @property
    def kind(self) -> str | None:
        if self.monitor is None:
            return None if self.workspace is None else WORKSPACE
        return MONITOR if self.workspace is None else MONITOR_WORKSPACE

    @property
    def selector(self) -> str:
        """The workspace string of the rule that writes this scope."""
        if self.kind == WORKSPACE:
            return self.workspace
        if self.kind == MONITOR:
            return f"m[desc:{self.monitor}]"
        return f"r[{self.workspace}-{self.workspace}] m[desc:{self.monitor}]"

    def title(self, names: dict | None = None) -> str:
        """How the app names it, a monitor by its connector name (names: description -> DP-1),
        or by its description where it has none."""
        monitor = (names or {}).get(self.monitor, self.monitor)
        if self.kind == WORKSPACE:
            return workspace_title(self.workspace)
        if self.kind == MONITOR:
            return monitor
        return f"{workspace_title(self.workspace)} on {monitor}"


# Hyprland skips C isspace() whitespace around bracket statements and keeps what is inside as written;
# a description ends at the first ].
_SPACE = "[ \t\n\v\f\r]*"
_MONITOR = re.compile(rf"{_SPACE}(?:r\[([1-9][0-9]*)-\1\]{_SPACE})?m\[desc:([^\]]*[^\]\s][^\]]*)\]{_SPACE}")


def parse(selector: str) -> Scope | None:
    """The scope a rule's workspace string writes, the inverse of Scope.selector; None for a rule
    with m[ of any other shape (m[DP-1], r[1-3] m[desc:…], …), which no scope writes."""
    if m := _MONITOR.fullmatch(selector):
        return Scope(m[2], m[1])
    if "m[" in selector:
        return None
    return Scope(None, selector)


def layers(monitor: str | None, workspace: str | None) -> list[Scope]:
    """The scopes whose overrides apply to `workspace` on `monitor`, weakest first, each once.
    monitor None: under All monitors; workspace None: on the monitor, no workspace in particular."""
    found = (Scope(None, workspace), Scope(monitor, None), Scope(monitor, workspace))
    return [s for s in dict.fromkeys(found) if s.kind is not None]


def numbered(workspace: str) -> bool:
    """A positive workspace number, the only workspace a Monitor workspace override takes."""
    return re.fullmatch(r"[1-9][0-9]*", workspace) is not None


def workspace_title(workspace: str) -> str:
    """How the app names a workspace: Workspace 3, name:web."""
    return f"Workspace {workspace}" if workspace.isdigit() else workspace
