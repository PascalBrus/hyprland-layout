"""The Settings file: the Lua the Settings app writes and reads back.

    lua = write(cat, values)   # values: setting name -> value
    values = read(cat, lua)    # the settings the file sets

write() gives the header, then hl.config guarded by
`if hl.plugin.threecol ~= nil`, holding only the values that differ from the
Catalogue default. read() understands the file write() makes; a line it
doesn't own is ignored.
"""

import re

from catalogue import Catalogue, valid

HEADER = "-- Written by threecol-settings; edits here are overwritten on Save."

_INDENT = "    "


def write(cat: Catalogue, values: dict) -> str:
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
        return f'"{value}"'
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
