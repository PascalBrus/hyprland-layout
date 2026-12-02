"""The Settings file: the Lua the Settings app writes and reads back.

    lua = write(cat, values, binds)   # values: setting name -> value
                                      # binds: Bind target Lua -> [Bind]
    values = read(cat, lua)           # the settings the file sets
    binds = read_binds(cat, lua)      # the combos it binds

write() gives the header, then hl.config guarded by
`if hl.plugin.threecol ~= nil`, holding only the values that differ from the
Catalogue default, then the binds: each combo as hl.unbind(key) and then
hl.bind(key, <target Lua>, opts), so it replaces any earlier bind on that
key. The binds go in Catalogue order, outside the guard: they are
Hyprland's own dispatchers and hl.dsp.layout messages, which load without
threecol. read() and read_binds() understand the file write() makes; a
line they don't own is ignored.
"""

import re

from catalogue import Catalogue, valid
from keys import DESCRIPTION, FIXED, SWITCHES, Bind

HEADER = "-- Written by threecol-settings; edits here are overwritten on Save."

_INDENT = "    "


def write(cat: Catalogue, values: dict, binds: dict | None = None) -> str:
    return _write_config(cat, values) + _write_binds(cat, binds or {})


def _write_binds(cat: Catalogue, binds: dict) -> str:
    lines = []
    for d in cat.dispatchers:
        for target in d.targets:
            for b in binds.get(target.lua, ()):
                key = _lua(b.combo)
                opts = _options(b.options)
                lines.append(f"hl.unbind({key})")
                lines.append(f"hl.bind({key}, {target.lua}{', ' + opts if opts else ''})")
    return "".join("\n" + line for line in lines) + ("\n" if lines else "")


def _options(options: dict) -> str:
    """The opts table hl.bind takes, or "" when there is nothing to say."""
    order = [*FIXED, *SWITCHES, DESCRIPTION]
    names = [n for n in order if n in options] + sorted(n for n in options if n not in order)
    parts = [f"{n} = {_lua(options[n])}" for n in names
             if not (n in (*FIXED, *SWITCHES) and options[n] is False) and options[n] != ""]
    return "{ " + ", ".join(parts) + " }" if parts else ""


def _write_config(cat: Catalogue, values: dict) -> str:
    flat, nested = [], {}
    for s in cat.settings:
        if s.name not in values or values[s.name] == s.default:
            continue
        table, _, key = s.name.rpartition(".")
        line = f"{key} = {_lua(values[s.name])},"
        if table:
            nested.setdefault(table, []).append(line)
        else:
            flat.append(line)
    body = list(flat)
    for table, lines in nested.items():
        body += [f"{table} = {{", *(_INDENT + line for line in lines), "},"]
    inner = _INDENT * 4
    return "\n".join([
        HEADER,
        "",
        "if hl.plugin.threecol ~= nil then",
        _INDENT + "hl.config({",
        _INDENT * 2 + "plugin = {",
        _INDENT * 3 + "threecol = {",
        *(inner + line for line in body),
        _INDENT * 3 + "},",
        _INDENT * 2 + "},",
        _INDENT + "})",
        "end",
        "",
    ])


def _lua(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        return f'"{escaped}"'
    return repr(value)


_OPEN = re.compile(r"\s*(\w+) = \{$")
_CLOSE = re.compile(r"\s*\},?$")
_VALUE = re.compile(r"\s*(\w+) = (.+?),$")


def read(cat: Catalogue, text: str) -> dict:
    settings = {s.name: s for s in cat.settings}
    values = {}
    path = []  # the open tables, outermost first
    for line in text.splitlines():
        if m := _OPEN.match(line):
            path.append(m[1])
        elif _CLOSE.match(line):
            if path:
                path.pop()
        elif (m := _VALUE.match(line)) and path[:2] == ["plugin", "threecol"]:
            name = ".".join(path[2:] + [m[1]])
            if name in settings and (value := _value(settings[name], m[2])) is not None:
                values[name] = value
    return values


_BIND = re.compile(r'hl\.bind\("([^"\\]*)", (.*)\)$')
_OPTION = re.compile(r'\s*(\w+) = ("(?:[^"\\]|\\.)*"|true|false|-?\d+(?:\.\d+)?)\s*(?:,|$)')


def read_binds(cat: Catalogue, text: str) -> dict:
    """The combos the file binds: Bind target Lua -> [Bind], in file order.

    A bind line whose target isn't in the Catalogue, or whose options it
    can't read, is ignored.
    """
    targets = sorted((t.lua for d in cat.dispatchers for t in d.targets), key=len, reverse=True)
    binds = {}
    for line in text.splitlines():
        if not (m := _BIND.match(line)):
            continue
        combo, rest = m[1], m[2]
        for lua in targets:
            if rest == lua:
                options = {}
            elif rest.startswith(lua + ", {") and rest.endswith("}"):
                options = _read_options(rest[len(lua) + 3:-1])
            else:
                continue
            if options is not None:
                binds.setdefault(lua, []).append(Bind(combo, options))
            break
    return binds


def _read_options(body: str) -> dict | None:
    options, at = {}, 0
    while body[at:].strip():
        if not (m := _OPTION.match(body, at)):
            return None
        options[m[1]] = _literal(m[2])
        at = m.end()
    return options


def _literal(text: str):
    if text in ("true", "false"):
        return text == "true"
    if text.startswith('"'):
        return re.sub(r"\\(.)", lambda m: {"n": "\n"}.get(m[1], m[1]), text[1:-1])
    return int(text) if re.fullmatch(r"-?\d+", text) else float(text)


def _value(setting, text: str):
    """The value a Lua literal gives a setting, or None if it isn't one."""
    if text in ("true", "false"):
        value = text == "true"
    elif len(text) >= 2 and text[0] == text[-1] == '"':
        value = text[1:-1]
    else:
        try:
            value = int(text) if re.fullmatch(r"-?\d+", text) else float(text)
        except ValueError:
            return None
    if setting.kind == "fraction" and isinstance(value, int) and not isinstance(value, bool):
        value = float(value)
    return value if valid(setting, value) else None
