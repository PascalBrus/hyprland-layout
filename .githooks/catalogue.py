"""Finds where the Catalogue and the plugin disagree.

    python3 -I .githooks/catalogue.py

Reads settings/catalogue.toml and checks it, as text, against the settings
src/plugin/Config.cpp registers, the defaults in src/core/Settings.hpp and
src/plugin/Config.hpp, the README's "All settings" block and its two Binds
sections, and the GIF files. The README is checked, never generated. Run from
the repo root. Exits 1 and lists each mismatch.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "settings"))

import catalogue  # noqa: E402


# The Config.cpp call that registers a value, by the kind it gives it.
CALL_KINDS = {
    "fraction": "fraction",
    "rowLimit": "row_limit",
    "side": "side",
    "bindSwitch": "bool",
    "makeShared<CBoolValue>": "bool",
}

REGISTERED = re.compile(r'([\w:<>]+)\(\s*"plugin:threecol:([\w:]+)"')
LITERAL = re.compile(r'"plugin:threecol:([\w:]+)"')

# The README's two Binds sections, by the Catalogue's table names.
BINDS_TABLES = {
    "hyprland": "Hyprland dispatchers threecol changes",
    "threecol": "threecol dispatchers",
}

# The type in an All settings line's comment, by kind.
README_TYPES = {
    "fraction": "float",
    "row_limit": 'int or "unlimited"',
    "side": '"left" or "right"',
    "bool": "bool",
}

# The C++ structs that hold the defaults: file, struct, Lua prefix.
DEFAULTS = [
    ("src/core/Settings.hpp", "Settings", ""),
    ("src/core/Settings.hpp", "Wrap", "wrap."),
    ("src/plugin/Config.hpp", "SBindSwitches", "binds."),
]
MEMBER = re.compile(r"^\s*[\w:]+\s+(\w+)\s*=\s*([^;]+);", re.M)
CPP_VALUES = {"true": True, "false": False, "RowLimit::unlimited()": "unlimited", "Side::Left": "left", "Side::Right": "right"}


def problems(root: Path) -> list[str]:
    cat = catalogue.load(root / "settings/catalogue.toml")
    settings = {s.name: s for s in cat.settings}
    found = []
    found += _registered(root, settings)
    found += _defaults(root, settings)
    readme = (root / "README.md").read_text()
    found += _all_settings(readme, settings)
    found += _binds_tables(readme, cat.dispatchers)
    found += _gifs(root, cat)
    return found


def _registered(root: Path, settings: dict) -> list[str]:
    """Names and kinds in Config.cpp against the Catalogue, both ways."""
    text = (root / "src/plugin/Config.cpp").read_text()
    kinds = {}
    for call, name in REGISTERED.findall(text):
        if call in CALL_KINDS:
            kinds.setdefault(name.replace(":", "."), CALL_KINDS[call])
    for name in LITERAL.findall(text):
        kinds.setdefault(name.replace(":", "."), None)

    found = []
    for name, kind in kinds.items():
        if kind is None:
            found.append(f"Config.cpp registers {name} with no kind the check knows")
        elif name not in settings:
            found.append(f"Config.cpp registers {name}, which the Catalogue doesn't list")
        elif settings[name].kind != kind:
            found.append(f"{name}: Config.cpp registers a {kind}, the Catalogue a {settings[name].kind}")
    for name in settings:
        if name not in kinds:
            found.append(f"the Catalogue lists {name}, which Config.cpp doesn't register")
    return found



def _defaults(root: Path, settings: dict) -> list[str]:
    """Defaults in the C++ structs against the Catalogue's."""
    defaults, missing = {}, []
    for path, struct, prefix in DEFAULTS:
        text = (root / path).read_text()
        body = re.search(rf"struct {struct} {{(.*?)\n\s*}};", text, re.S)
        if not body:
            missing.append(f"{Path(path).name}: no struct {struct}")
            continue
        for member, value in MEMBER.findall(body.group(1)):
            parsed = _cpp_value(value.strip())
            if parsed is not None:
                defaults[prefix + _snake(member)] = (Path(path).name, parsed)

    found = missing
    for name, setting in settings.items():
        if name not in defaults:
            if not missing:  # else its struct was the one not found
                found.append(f"{name}: no default in Settings.hpp or Config.hpp")
            continue
        source, value = defaults[name]
        if not _same(value, setting.default):
            found.append(f"{name}: {source} has default {_show(value)}, the Catalogue {_show(setting.default)}")
    return found


def _cpp_value(text: str):
    if text in CPP_VALUES:
        return CPP_VALUES[text]
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return None  # e.g. a nested struct's {}


def _snake(name: str) -> str:
    return re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), name)


def _same(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool) or isinstance(a, str) or isinstance(b, str):
        return a == b and type(a) is type(b)
    return a == b


def _show(value) -> str:
    """A value as Lua spells it."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return f'"{value}"'
    return str(value)



def _blocks(readme: str, heading: str) -> list[list[str]]:
    """The Lua blocks under `heading`, up to the next heading, as lines."""
    lines = readme.splitlines()
    try:
        start = lines.index(heading)
    except ValueError:
        return []
    blocks, block = [], None
    for line in lines[start + 1:]:
        if block is None and line.startswith("#"):
            break
        if line.startswith("```"):
            if block is None:
                block = []
            else:
                blocks.append(block)
                block = None
        elif block is not None:
            block.append(line)
    return blocks


def _readme_value(text: str):
    if text.startswith('"') and text.endswith('"'):
        return text[1:-1]
    return _cpp_value(text)


# An All settings line: `name = default, -- type · scope`.
SETTING = re.compile(r"^\s*(\w+) = (.+?),\s*-- (.+?) · (.+?)\s*$")
TABLE_OPEN = re.compile(r"^\s*(\w+) = \{\s*$")
TABLE_CLOSE = re.compile(r"^\s*\}\)?,?\s*$")
SCOPES = {"per workspace": True, "global": False}


def _all_settings(readme: str, settings: dict) -> list[str]:
    """The README's All settings lines: name, type, default and scope."""
    where = "the README's All settings"
    blocks = _blocks(readme, "### All settings")
    if not blocks:
        return [f"{where}: block not found"]
    found, seen, tables = [], set(), []
    for line in blocks[0]:
        if opened := TABLE_OPEN.match(line):
            tables.append(opened.group(1))
            continue
        if TABLE_CLOSE.match(line):
            tables = tables[:-1]
            continue
        setting_line = SETTING.match(line)
        if not setting_line:
            continue
        if "threecol" not in tables:
            continue
        key, value, kind, scope = setting_line.groups()
        name = ".".join(tables[tables.index("threecol") + 1:] + [key])
        seen.add(name)
        if name not in settings:
            found.append(f"{where} has {name}, which the Catalogue doesn't list")
            continue
        if scope not in SCOPES:
            found.append(f"{where}: {name} has scope {scope}, not per workspace or global")
            continue
        setting = settings[name]
        default = _readme_value(value)
        if kind != README_TYPES[setting.kind]:
            found.append(f"{name}: {where} has type {kind}, the Catalogue a {setting.kind} ({README_TYPES[setting.kind]})")
        if not _same(default, setting.default):
            found.append(f"{name}: {where} has default {_show(default)}, the Catalogue {_show(setting.default)}")
        if SCOPES[scope] != setting.per_workspace:
            found.append(f"{name}: {where} says {scope}, the Catalogue {'per workspace' if setting.per_workspace else 'global'}")
    for name in settings:
        if name not in seen:
            found.append(f"{where} has no line for {name}")
    return found


# A dispatcher line, its comment cut off, and a block's switch comment.
DISPATCHER = re.compile(r"^(hl\.dsp\..*?)(?:\s+--.*)?$")
SWITCH = re.compile(r"^-- Switch: (binds\.\w+)")


def _binds_tables(readme: str, dispatchers) -> list[str]:
    """The dispatchers in the README's two Binds sections, both ways, and the
    switch each one names."""
    rows = {}  # dispatcher line → (table, switch)
    found = []
    for table, heading in BINDS_TABLES.items():
        blocks = _blocks(readme, f"### {heading}")
        if not blocks:
            found.append(f"the README's {heading}: block not found")
            continue
        for block in blocks:
            switch = next((m.group(1) for line in block if (m := SWITCH.match(line))), None)
            for line in block:
                code = DISPATCHER.match(line)
                if not code:
                    continue
                name = code.group(1)
                if name in rows:
                    found.append(f"the README's Binds sections list {name} twice")
                rows[name] = (table, switch if table == "hyprland" else None)

    listed = {d.readme: d for d in dispatchers}
    for name, (table, switch) in rows.items():
        if name not in listed:
            found.append(f"the README's {BINDS_TABLES[table]} has {name}, which the Catalogue doesn't list")
            continue
        d = listed[name]
        if d.table != table:
            found.append(f"{name}: the README has it under {BINDS_TABLES[table]}, the Catalogue under {d.table}")
        elif table == "hyprland" and d.binds != switch:
            found.append(f"{name}: the README's switch is {switch or 'none'}, the Catalogue's {d.binds or 'none'}")
    for name in listed:
        if name not in rows:
            found.append(f"the Catalogue lists {name}, which neither README Binds section has")
    return found



def _gifs(root: Path, cat) -> list[str]:
    """GIF paths that are filled in but whose file is missing. An empty one
    is fine until the GIFs exist."""
    entries = [(s.name, s.gif) for s in cat.settings] + [(d.readme, d.gif) for d in cat.dispatchers]
    return [f"{name}: its GIF settings/{gif} is missing" for name, gif in entries if gif and not (root / "settings" / gif).is_file()]


if __name__ == "__main__":
    try:
        found = problems(Path.cwd())
    except catalogue.CatalogueError as e:
        found = [f"settings/catalogue.toml: {e}"]
    if found:
        print("\n".join(found))
        print("catalogue: make the Catalogue and these sources agree", file=sys.stderr)
        sys.exit(1)
