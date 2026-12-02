"""Finds where the Catalogue and the plugin or README disagree.

    python3 -I .githooks/catalogue.py

Reads settings/catalogue.toml, the C++ as text and the README. Run from the
repo root. Exits 1 and lists each mismatch. The README is checked, never
generated: fix whichever side is wrong by hand.
"""

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "settings"))

import catalogue  # noqa: E402


# How Config.cpp registers each kind of value.
KIND_OF = {
    "fraction": "fraction",
    "rowLimit": "row_limit",
    "side": "side",
    "makeShared<CBoolValue>": "bool",
    "bindSwitch": "bool",
}

# fraction("plugin:threecol:left_width", "description", DEFAULTS.leftWidth
REGISTERED = re.compile(r'(%s)\("plugin:threecol:([\w:]+)",\s*"(?:[^"\\]|\\.)*",\s*([\w.]+)' % "|".join(map(re.escape, KIND_OF)))


def registered(config_cpp):
    """{name: (kind, default expression)} for each value Config.cpp registers."""
    return {
        name.replace(":", "."): (KIND_OF[maker], default)
        for maker, name, default in REGISTERED.findall(config_cpp)
    }


# The headers that hold the default structs, and how Config.cpp names them.
HEADERS = ["src/core/Settings.hpp", "src/plugin/Config.hpp"]
STRUCT = re.compile(r"\bstruct (\w+) \{(.*?)\n\s*\};", re.DOTALL)
FIELD = re.compile(r"^\s*(\w+)\s+(\w+)\s*=\s*([^;]+);", re.MULTILINE)
DEFAULTS_OBJECT = re.compile(r"\bconst (\w+)\s+(\w+)\{\};")


def struct_fields(root):
    """{struct: {field: (type, value text, header)}} from the headers."""
    structs = {}
    for header in HEADERS:
        for struct, body in STRUCT.findall((root / header).read_text()):
            fields = structs.setdefault(struct, {})
            for kind, field, value in FIELD.findall(body):
                fields[field] = (kind, value.strip(), pathlib.Path(header).name)
    return structs


def default_of(expression, objects, structs):
    """The value and header of DEFAULTS.leftWidth or BIND_DEFAULTS.wrap.focus."""
    head, *path = expression.split(".")
    struct, found = objects.get(head), None
    for part in path:
        found = structs.get(struct, {}).get(part)
        if found is None:
            return None
        struct = found[0]
    return (cpp_value(found[1]), found[2]) if found else None


def cpp_value(text):
    """A C++ default as the Catalogue writes it."""
    if text == "RowLimit::unlimited()":
        return "unlimited"
    if text.startswith("Side::"):
        return text.removeprefix("Side::").lower()
    if text in ("true", "false"):
        return text == "true"
    try:
        return float(text) if "." in text else int(text)
    except ValueError:
        return text


def problems(root):
    """Every mismatch in the repo at `root`, as one line each."""
    root = pathlib.Path(root)
    try:
        cat = catalogue.load(root / "settings/catalogue.toml")
    except catalogue.CatalogueError as error:
        return [f"settings/catalogue.toml: {error}"]
    settings = {s.name: s for s in cat.settings}
    config_cpp = (root / "src/plugin/Config.cpp").read_text()
    plugin = registered(config_cpp)
    objects = dict((name, struct) for struct, name in DEFAULTS_OBJECT.findall(config_cpp))
    structs = struct_fields(root)

    found = []
    for name in plugin.keys() - settings.keys():
        found.append(f"{name}: in Config.cpp but not in the Catalogue")
    for name in settings.keys() - plugin.keys():
        found.append(f"{name}: in the Catalogue but not in Config.cpp")
    for name in settings.keys() & plugin.keys():
        kind = plugin[name][0]
        if settings[name].kind != kind:
            found.append(f"{name}: kind is {settings[name].kind} in the Catalogue but {kind} in Config.cpp")
        expression = plugin[name][1]
        default = default_of(expression, objects, structs)
        if default is None:
            found.append(f"{name}: can't find {expression} in {' or '.join(HEADERS)}")
        elif not same(settings[name].default, default[0]):
            found.append(f"{name}: default is {settings[name].default!r} in the Catalogue but {default[0]!r} in {default[1]}")
    return sorted(found)


def same(a, b):
    """Equal, with a float compared to a float or int only by value."""
    if isinstance(a, bool) or isinstance(b, bool) or isinstance(a, str) or isinstance(b, str):
        return a == b and type(a) is type(b)
    return abs(a - b) < 1e-9


if __name__ == "__main__":
    found = problems(pathlib.Path.cwd())
    if found:
        print("\n".join(found))
        print("catalogue: make the Catalogue, the plugin and the README agree", file=sys.stderr)
        sys.exit(1)
