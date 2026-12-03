"""The monitors the Settings app offers in its monitor selector.

    found = known(hypr_reply)       # `hyprctl monitors all -j`; [] with Hyprland down
    for c in choices(found):        # All monitors first, then each monitor
        c.monitor, c.label, c.short, c.why_not
    s = shown(model, setting, c.monitor)   # s.text, s.source (INHERITED, EVERY_MONITOR, None), s.editable
    names = overridden(model, c.monitor)   # the settings its Monitor override sets
    BINDS_EVERY_MONITOR                    # what a dispatcher's inspector says under a monitor

A monitor is kept by its description, which the Settings file writes as
m[desc:<description>]; the connector name (DP-1) is only shown.
"""

from dataclasses import dataclass

from catalogue import Setting
from model import Model, text_of

ALL = "All monitors"


@dataclass(frozen=True)
class Monitor:
    name: str
    description: str
    disabled: bool = False


def known(reply) -> list[Monitor]:
    """Every monitor in a `hyprctl monitors all -j` reply, disabled ones too, in Hyprland's order."""
    if not isinstance(reply, list):
        return []
    return [Monitor(str(m.get("name", "")), str(m.get("description", "")), bool(m.get("disabled")))
            for m in reply if isinstance(m, dict)]


@dataclass(frozen=True)
class Choice:
    """One entry of the monitor selector.

    monitor: the description the scope keys on, or None for All monitors.
    label: the entry's text; short: what the window title names.
    why_not: why it can't be picked (shown greyed out), or None.
    """
    monitor: str | None
    label: str
    short: str
    why_not: str | None


def choices(found: list[Monitor]) -> list[Choice]:
    """All monitors, then each known monitor.

    Monitors with the same description are one choice: m[desc:…] can't tell
    them apart. It is "disabled" only when every one of them is.
    """
    by_description: dict[str, list[Monitor]] = {}
    for m in found:
        by_description.setdefault(m.description, []).append(m)
    out = [Choice(None, ALL, ALL, None)]
    for description, same in by_description.items():
        short = ", ".join(m.name for m in same)
        parts = [short, description] + (["disabled"] if all(m.disabled for m in same) else [])
        out.append(Choice(description, " · ".join(p for p in parts if p), short, _why_not(description)))
    return out


def _why_not(description: str) -> str | None:
    if not description.strip():
        return "Hyprland gives it no description to match it by"
    if "]" in description:
        return "Its description has a ], which a workspace rule's m[desc:…] can't hold"
    return None


# Where a value shown under a monitor comes from, when not from the monitor itself.
INHERITED = "from All monitors"
EVERY_MONITOR = "Global only: applies on every monitor. Pick All monitors to change it."
BINDS_EVERY_MONITOR = "Binds apply on every monitor. Pick All monitors to change them."


@dataclass(frozen=True)
class Shown:
    """A setting's main value as the selected monitor sees it.

    source: INHERITED or EVERY_MONITOR, or None when the value is the
    viewed scope's own. editable: whether this scope can hold the setting.
    """
    text: str
    source: str | None
    editable: bool


def shown(model: Model, setting: Setting, monitor: str | None) -> Shown:
    """`setting` under `monitor` (a description), or under All monitors for None."""
    if monitor is None:
        return Shown(model.text(setting.name), None, True)
    if not setting.per_workspace:
        return Shown(model.text(setting.name), EVERY_MONITOR, False)
    value, source = model.applies(setting.name, monitor)
    return Shown(text_of(value), None if source == (monitor, None) else INHERITED, True)


def overridden(model: Model, monitor: str | None) -> set[str]:
    """The settings `monitor`'s Monitor override sets, which the list marks; none under All monitors."""
    if monitor is None:
        return set()
    return set(model.overrides().get((monitor, None), {}))
