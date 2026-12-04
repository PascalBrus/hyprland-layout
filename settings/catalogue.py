"""The Catalogue: every threecol setting and dispatcher the Settings app shows.

    cat = load()            # settings/catalogue.toml
    cat = loads(text)       # the same, from TOML text

Both return a frozen Catalogue or raise CatalogueError naming the entry at
fault. switches(cat, dispatcher) and switched(cat, name) link a dispatcher
and its binds.* / wrap.* switches both ways. valid(setting, value) says whether a value is one the setting may take. Rules across settings (Centred Master's equal widths, min_row_height
capping Row limits) aren't checked here; they belong to the resolve port.
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path

PATH = Path(__file__).with_name("catalogue.toml")

# The README's two Binds sections: Hyprland dispatchers threecol changes, and
# threecol dispatchers.
TABLES = ("hyprland", "threecol")

# The C++ split in Config.cpp: fraction(), rowLimit(), side() and the bools.
KINDS = ("fraction", "row_limit", "side", "bool")
RANGED = ("fraction", "row_limit")
SIDES = ("left", "right")


class CatalogueError(ValueError):
    pass


@dataclass(frozen=True)
class Setting:
    name: str
    kind: str
    default: object
    range: tuple | None
    per_workspace: bool
    group: str
    label: str
    description: str
    gif: str


@dataclass(frozen=True)
class BindTarget:
    lua: str  # exactly as the Settings file writes it
    label: str
    options: dict  # default bind options, e.g. {"repeating": True}; no keys


@dataclass(frozen=True)
class Dispatcher:
    readme: str  # its dispatcher line in the README's Binds blocks
    table: str  # its README Binds section: "hyprland" or "threecol"
    group: str
    binds: str | None  # its binds.* switch
    wrap: str | None  # its wrap.* setting
    label: str
    description: str
    gif: str
    targets: tuple[BindTarget, ...]


@dataclass(frozen=True)
class Catalogue:
    groups: tuple[str, ...]  # the app's list sections, in order
    settings: tuple[Setting, ...]
    dispatchers: tuple[Dispatcher, ...]


def load(path: Path = PATH) -> Catalogue:
    return loads(Path(path).read_text())


def loads(text: str) -> Catalogue:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise CatalogueError(f"not valid TOML: {e}") from None
    groups = tuple(data.get("groups", ()))
    settings = tuple(_setting(_Entry(entry), groups) for entry in data.get("setting", []))
    _unique(s.name for s in settings)
    names = {s.name for s in settings}
    dispatchers = tuple(_dispatcher(_Entry(entry, "readme"), groups, names) for entry in data.get("dispatcher", []))
    _unique(d.readme for d in dispatchers)
    _unique(t.lua for d in dispatchers for t in d.targets)
    return Catalogue(groups, settings, dispatchers)


class _Entry:
    """One TOML table, whose missing fields are reported by its name."""

    def __init__(self, table: dict, name_key: str = "name"):
        self.table = table
        self.name = table.get(name_key, "?")

    def __getitem__(self, key):
        if key not in self.table:
            raise CatalogueError(f"{self.name}: missing {key!r}")
        return self.table[key]

    def get(self, key):
        return self.table.get(key)


def _unique(names):
    seen = set()
    for name in names:
        if name in seen:
            raise CatalogueError(f"{name}: listed twice")
        seen.add(name)


def _setting(entry: _Entry, groups: tuple[str, ...]) -> Setting:
    name = entry["name"]
    kind, default, rng = entry["kind"], entry["default"], entry.get("range")
    if kind not in KINDS:
        raise CatalogueError(f"{name}: unknown kind {kind!r}")
    if kind in RANGED:
        if rng is None:
            raise CatalogueError(f"{name}: a {kind} needs a range")
        if not _is_range(kind, rng):
            raise CatalogueError(f"{name}: range {rng!r} is not [low, high]")
        low, high = rng
        if not _in_range(kind, default, low, high):
            raise CatalogueError(f"{name}: default {default!r} is outside {low} to {high}")
    elif rng is not None:
        raise CatalogueError(f"{name}: a {kind} has no range")
    elif kind == "side" and default not in SIDES:
        raise CatalogueError(f"{name}: default {default!r} is not left or right")
    elif kind == "bool" and not isinstance(default, bool):
        raise CatalogueError(f"{name}: default {default!r} is not true or false")
    if entry["group"] not in groups:
        raise CatalogueError(f"{name}: unknown group {entry['group']!r}")
    if not isinstance(entry["per_workspace"], bool):
        raise CatalogueError(f"{name}: per_workspace {entry['per_workspace']!r} is not true or false")
    return Setting(
        name=name,
        kind=kind,
        default=default,
        range=tuple(rng) if rng is not None else None,
        per_workspace=entry["per_workspace"],
        group=entry["group"],
        label=entry["label"],
        description=entry["description"],
        gif=entry["gif"],
    )


def _dispatcher(entry: _Entry, groups: tuple[str, ...], settings: set[str]) -> Dispatcher:
    name = entry["readme"]
    if entry["table"] not in TABLES:
        raise CatalogueError(f"{name}: unknown table {entry['table']!r}")
    if entry["group"] not in groups:
        raise CatalogueError(f"{name}: unknown group {entry['group']!r}")
    for field in ("binds", "wrap"):
        switch = entry.get(field)
        if switch is not None and not (isinstance(switch, str) and switch.startswith(field + ".") and switch in settings):
            raise CatalogueError(f"{name}: {field} {switch!r} is not a {field}.* setting")
    targets = tuple(_target(_Entry(t, "label")) for t in entry.get("target") or ())
    if not targets:
        raise CatalogueError(f"{name}: has no Bind targets")
    return Dispatcher(
        readme=name,
        table=entry["table"],
        group=entry["group"],
        binds=entry.get("binds"),
        wrap=entry.get("wrap"),
        label=entry["label"],
        description=entry["description"],
        gif=entry["gif"],
        targets=targets,
    )


def _target(entry: _Entry) -> BindTarget:
    options = entry.get("options")
    if options is None:
        options = {}
    if not isinstance(options, dict):
        raise CatalogueError(f"{entry.name}: options {options!r} is not a table")
    for option, value in options.items():
        if not isinstance(value, bool):
            raise CatalogueError(f"{entry.name}: option {option!r} is not true or false")
    return BindTarget(lua=entry["lua"], label=entry["label"], options=options)


def switches(cat: Catalogue, dispatcher: Dispatcher) -> tuple[Setting, ...]:
    """The dispatcher's binds.* and wrap.* switches, in that order."""
    by_name = {s.name: s for s in cat.settings}
    return tuple(by_name[name] for name in (dispatcher.binds, dispatcher.wrap) if name is not None)


def switched(cat: Catalogue, name: str) -> tuple[Dispatcher, ...]:
    """The dispatchers the setting `name` changes, as their binds.* or wrap.* switch."""
    return tuple(d for d in cat.dispatchers if name in (d.binds, d.wrap))


def valid(setting: Setting, value) -> bool:
    """Whether value is one the setting may take."""
    if setting.kind in RANGED:
        return _in_range(setting.kind, value, *setting.range)
    if setting.kind == "side":
        return value in SIDES
    return isinstance(value, bool)


def _is_range(kind: str, rng) -> bool:
    if not (isinstance(rng, list) and len(rng) == 2):
        return False
    low, high = rng
    if kind == "row_limit":
        return _is_int(low) and low >= 0 and (high == "unlimited" or (_is_int(high) and high >= low))
    return _is_number(low) and _is_number(high) and 0 <= low <= high <= 1


def _in_range(kind: str, value, low, high) -> bool:
    if kind == "row_limit":
        if value == "unlimited":
            return high == "unlimited"
        return _is_int(value) and value >= low and (high == "unlimited" or value <= high)
    return _is_number(value) and low <= value <= high


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)
