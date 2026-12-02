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

KINDS = ("fraction", "row_limit", "side", "bool")

# The bind options a Bind target may switch on by default.
BIND_OPTIONS = ("mouse", "repeating", "locked", "release", "non_consuming")


class CatalogueError(Exception):
    """The Catalogue file is broken. The message names the entry."""


@dataclasses.dataclass(frozen=True)
class Setting:
    name: str  # the Lua path under plugin.threecol, e.g. "wrap.focus"
    kind: str  # one of KINDS
    default: object  # a float, int, "unlimited", "left" / "right" or bool
    range: tuple | None  # (low, high) for a fraction or Row limit; high may be "unlimited"
    per_workspace: bool
    group: str
    label: str
    description: str
    gif: str  # a path relative to settings/, or "" until it exists


@dataclasses.dataclass(frozen=True)
class BindTarget:
    lua: str  # exactly what the Settings file writes
    label: str
    options: dict  # default bind options, e.g. {"repeating": True}


@dataclasses.dataclass(frozen=True)
class Dispatcher:
    name: str
    readme: str  # the first code in its README Binds table row
    group: str
    switch: str  # its binds.* setting, or ""
    wrap: str  # its wrap.* setting, or ""
    label: str
    description: str
    gif: str
    targets: tuple


@dataclasses.dataclass(frozen=True)
class Catalogue:
    groups: tuple
    settings: tuple
    dispatchers: tuple


def load(path=PATH):
    with open(path, "rb") as f:
        data = tomllib.load(f)
    groups = tuple(data.get("groups", ()))
    settings = tuple(_setting(entry) for entry in data.get("setting", ()))
    dispatchers = tuple(_dispatcher(entry) for entry in data.get("dispatcher", ()))

    names = {s.name for s in settings}
    _check_unique(settings)
    _check_unique(dispatchers)
    for entry in settings + dispatchers:
        if entry.group not in groups:
            raise CatalogueError(f"{entry.name}: unknown group {entry.group!r}")
    for d in dispatchers:
        for linked in (d.switch, d.wrap):
            if linked and linked not in names:
                raise CatalogueError(f"{d.name}: unknown setting {linked!r}")
    return Catalogue(groups=groups, settings=settings, dispatchers=dispatchers)


def _field(entry, key, where=None):
    """entry[key], or an error starting with `where` (by default "name:")."""
    if key not in entry:
        where = where or f"{entry.get('name', '?')}:"
        raise CatalogueError(f"{where} no {key!r}")
    return entry[key]


def _setting(entry):
    name = _field(entry, "name")
    kind = _field(entry, "kind")
    if kind not in KINDS:
        raise CatalogueError(f"{name}: unknown kind {kind!r}")
    limits = tuple(entry["range"]) if "range" in entry else None
    default = _field(entry, "default")
    if not _in_range(kind, default, limits):
        raise CatalogueError(f"{name}: default {default!r} is out of range {limits}")
    return Setting(
        name=name,
        kind=kind,
        default=default,
        range=limits,
        **{key: _field(entry, key) for key in ("per_workspace", "group", "label", "description", "gif")},
    )


def _dispatcher(entry):
    name = _field(entry, "name")
    return Dispatcher(
        name=name,
        switch=entry.get("switch", ""),
        wrap=entry.get("wrap", ""),
        targets=tuple(_target(name, t) for t in entry.get("target", ())),
        **{key: _field(entry, key) for key in ("readme", "group", "label", "description", "gif")},
    )


def _target(owner, entry):
    where = f"{owner}: a Bind target has"
    options = dict(entry.get("options", {}))
    for option in options:
        if option not in BIND_OPTIONS:
            raise CatalogueError(f"{owner}: unknown bind option {option!r}")
    return BindTarget(lua=_field(entry, "lua", where), label=_field(entry, "label", where), options=options)


def _check_unique(entries):
    seen = set()
    for entry in entries:
        if entry.name in seen:
            raise CatalogueError(f"{entry.name}: listed twice")
        seen.add(entry.name)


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
