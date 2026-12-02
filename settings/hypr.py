"""The Settings app's calls to Hyprland, through hyprctl.

    hypr.focus_window(pid)   # focus this process's window

Each call does nothing outside a Hyprland session or without hyprctl. More
calls (getoption, configerrors, socket2 events) come with later tickets,
behind an interface tests can fake (#103).
"""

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
