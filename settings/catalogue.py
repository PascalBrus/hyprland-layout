"""The Catalogue: every threecol setting, dispatcher and Bind target.

    cat = catalogue.load()          # settings/catalogue.toml
    cat.settings, cat.dispatchers   # in the file's order
    cat.groups                      # the list's sections, in order

load() checks each entry and raises CatalogueError naming the first bad one.
Rules across settings are not here; they live in the resolve port.
"""

import dataclasses
import pathlib
import tomllib

PATH = pathlib.Path(__file__).with_name("catalogue.toml")


class CatalogueError(Exception):
    """The Catalogue file is broken. The message names the entry."""


@dataclasses.dataclass(frozen=True)
class Setting:
    name: str  # the Lua path under plugin.threecol, e.g. "wrap.focus"
    kind: str  # "fraction", "row_limit", "side" or "bool"
    default: object
    range: tuple | None  # (low, high); high may be "unlimited"
    per_workspace: bool
    group: str
    label: str
    description: str
    gif: str  # a path under settings/, or "" until it exists


@dataclasses.dataclass(frozen=True)
class Catalogue:
    groups: tuple
    settings: tuple


def load(path=PATH):
    with open(path, "rb") as f:
        data = tomllib.load(f)
    groups = tuple(data.get("groups", ()))
    settings = tuple(_setting(entry) for entry in data.get("setting", ()))
    _check_names(settings)
    for entry in settings:
        if entry.group not in groups:
            raise CatalogueError(f"{entry.name}: unknown group {entry.group!r}")
    return Catalogue(groups=groups, settings=settings)


def _check_names(entries):
    seen = set()
    for entry in entries:
        if entry.name in seen:
            raise CatalogueError(f"{entry.name}: listed twice")
        seen.add(entry.name)


KINDS = ("fraction", "row_limit", "side", "bool")


def _setting(entry):
    name = entry["name"]
    kind = entry["kind"]
    if kind not in KINDS:
        raise CatalogueError(f"{name}: unknown kind {kind!r}")
    limits = tuple(entry["range"]) if "range" in entry else None
    if not _in_range(kind, entry["default"], limits):
        raise CatalogueError(f"{name}: default {entry['default']!r} is out of range {limits}")
    return Setting(
        name=name,
        kind=kind,
        default=entry["default"],
        range=limits,
        per_workspace=entry["per_workspace"],
        group=entry["group"],
        label=entry["label"],
        description=entry["description"],
        gif=entry["gif"],
    )


def _in_range(kind, value, limits):
    """Whether `value` is a valid `kind` value within `limits`."""
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "side":
        return value in ("left", "right")
    if limits is None:
        return False
    low, high = limits
    if kind == "fraction":
        return isinstance(value, float) and low <= value <= high
    # A Row limit: a whole number, or "unlimited" when the range allows it.
    if value == "unlimited":
        return high == "unlimited"
    if isinstance(value, bool) or not isinstance(value, int):
        return False
    return value >= low and (high == "unlimited" or value <= high)
