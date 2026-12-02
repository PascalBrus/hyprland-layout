"""The Settings file: the Lua the Settings app writes and reads back.

    lua = write(cat, values, overrides, always)  # values: setting name -> value
    values = read(cat, lua)              # the settings the file sets
    overrides = read_overrides(cat, lua) # workspace -> {setting name -> value}

write() gives the header, then hl.config guarded by
`if hl.plugin.threecol ~= nil`, holding the values that differ from the
Catalogue default, plus those in `always`: the settings the user's own files
also set, so Save overrides them even back to the default. Then one
hl.workspace_rule per workspace with overrides: the user's exact workspace
string and layout_opts, nothing else, so Hyprland merges it field by field
with the user's own rule for that string. A
workspace with no overrides is left out. read() and read_overrides()
understand the file write() makes; a line they don't own is ignored.
"""

import re

from catalogue import Catalogue, valid

HEADER = "-- Written by threecol-settings; edits here are overwritten on Save."

_INDENT = "    "


def write(cat: Catalogue, values: dict, overrides: dict | None = None, always=frozenset()) -> str:
    flat, nested = [], {}
    for s in cat.settings:
        if s.name not in values or values[s.name] == s.default and s.name not in always:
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
        *_workspace_rules(cat, overrides or {}),
    ])


def _workspace_rules(cat: Catalogue, overrides: dict) -> list[str]:
    lines = []
    for workspace, opts in overrides.items():
        keys = [s.name for s in cat.settings if s.name in opts]
        if not keys:
            continue
        lines += [
            "",
            "hl.workspace_rule({",
            _INDENT + f"workspace = {_lua_string(workspace)},",
            _INDENT + "layout_opts = {",
            *(_INDENT * 2 + f"{name} = {_lua(opts[name])}," for name in keys),
            _INDENT + "},",
            "})",
        ]
    return lines[1:] + [""] if lines else []


def _lua(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return _lua_string(value)
    return repr(value)


_ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _lua_string(text: str) -> str:
    """A double-quoted Lua string that reads back as exactly `text`."""
    out = []
    for ch in text:
        if ch in _ESCAPES:
            out.append(_ESCAPES[ch])
        elif ord(ch) < 32 or ord(ch) == 127:
            out.append(f"\\{ord(ch):03d}")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


_UNESCAPE = re.compile(r'\\(\d{1,3}|.)')


def _unlua_string(text: str) -> str | None:
    """The text of a double-quoted Lua string _lua_string writes, or None."""
    if len(text) < 2 or text[0] != '"' or text[-1] != '"':
        return None
    simple = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", '"': '"'}

    def one(m):
        e = m[1]
        return chr(int(e)) if e.isdigit() else simple.get(e, e)

    return _UNESCAPE.sub(one, text[1:-1])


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


_WORKSPACE = re.compile(r"\s*workspace = (\".*\"),$")


def read_overrides(cat: Catalogue, text: str) -> dict:
    settings = {s.name: s for s in cat.settings if s.per_workspace}
    overrides = {}
    workspace, in_opts = None, False
    for line in text.splitlines():
        if line.startswith("hl.workspace_rule({"):
            workspace, in_opts = None, False
        elif line.startswith("})"):
            workspace, in_opts = None, False
        elif (m := _WORKSPACE.match(line)) and not in_opts:
            workspace = _unlua_string(m[1])
        elif (m := _OPEN.match(line)) and m[1] == "layout_opts" and workspace is not None:
            in_opts = True
        elif _CLOSE.match(line):
            in_opts = False
        elif in_opts and (m := _VALUE.match(line)):
            if m[1] in settings and (value := _value(settings[m[1]], m[2])) is not None:
                overrides.setdefault(workspace, {})[m[1]] = value
    return overrides


def _value(setting, text: str):
    """The value a Lua literal gives a setting, or None if it isn't one."""
    if text in ("true", "false"):
        value = text == "true"
    elif (string := _unlua_string(text)) is not None:
        value = string
    else:
        try:
            value = int(text) if re.fullmatch(r"-?\d+", text) else float(text)
        except ValueError:
            return None
    if setting.kind == "fraction" and isinstance(value, int) and not isinstance(value, bool):
        value = float(value)
    return value if valid(setting, value) else None
