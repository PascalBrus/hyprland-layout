"""The Settings file: the Lua the Settings app writes and reads back.

    lua = write(cat, values, overrides, binds, always)  # values: setting name -> value
    lua = write(cat, values, binds=binds, keep_bound={"SUPER + J"})  # no unbind
    values = read(cat, lua)              # the settings the file sets
    overrides = read_overrides(cat, lua) # Scope -> {setting name -> value}
    binds = read_binds(cat, lua)         # Bind target Lua -> [Bind]
    keys = read_unbinds(lua)             # the keys import found, unbound in the user's spelling
    keys = read_unbound(lua)             # every key it unbinds when Hyprland loads it
    keys = read_bound(lua)               # and binds
    lines = binds_part(lua)              # its bind lines, commented-out or not
    names = needs_newer(cat, lua)        # the settings it writes as NEEDS_NEWER lines

write() gives the header, then pcall(hl.config, {...}) holding the values
that differ from the Catalogue default, plus those in `always`: the settings
the user's own files also set, so Save overrides them even back to the
default. The pcall keeps a Lua error in that call from stopping the rest of
the file. It runs only once threecol is loaded (GUARD): Hyprland 0.57.2's
hl.config doesn't raise on a plugin.threecol key it doesn't know, it lists
"unknown config key" in its config errors and goes on (checked live), and
Hyprland runs the config once before it loads plugins. Then one
hl.workspace_rule per Workspace override, scope (None, workspace): the
user's exact workspace string and layout_opts, nothing else, so Hyprland merges it field by field
with the user's own rule for that string. Then one per Monitor override,
scope (description, None), as workspace "m[desc:<description>]", sorted by
description so the file doesn't churn. Then one per Monitor workspace
override, scope (description, N), as workspace "r[N-N] m[desc:<description>]",
sorted by description then workspace number. Hyprland merges every matching
rule in config order, so the later, stronger scope wins (ADR 0002). Rules hold
layout_opts only, never monitor or layout. A setting the running threecol
build lacks (`missing`, #101) is written, globally and in layout_opts, as a
NEEDS_NEWER comment line holding its value, which read() and
read_overrides() read back: Hyprland would list an unknown key as a config
error on every reload. A scope with no overrides is
left out. Then the binds: each combo as hl.unbind(key) and then
hl.bind(key, <target Lua>, opts), so it replaces any earlier bind on that
key, in Catalogue order and outside the pcall: they are Hyprland's own
dispatchers and hl.dsp.layout messages, which load without threecol. Before
them, each key import found for these dispatchers (unbind) is unbound in the
user's exact spelling, so a combo moved or cleared in the app leaves no old
bind behind. A key a bind outside the app uses (keep_bound, keep_keys) is
never unbound, so both run (#100); such an imported key is written as a
comment, so it reads back. A key on two targets is unbound once, before the
first. read(),
read_overrides() and read_binds() understand the file write() makes; a line
they don't own is ignored.
"""

import re

from catalogue import Catalogue, valid
from keys import DESCRIPTION, FIXED, SWITCHES, Bind, ComboError, key_string, parse

HEADER = "-- Written by threecol-settings; edits here are overwritten on Save."

_INDENT = "    "
# hl.config only once threecol is loaded. Before (Hyprland runs the config
# once before hyprpm or hl.plugin.load loads a plugin) every plugin.threecol
# key would be listed as a config error and flash the error overlay;
# hl.get_config gives nil for an option no plugin registered (checked live on
# 0.57.2, live113.py). left_width is in every threecol build.
GUARD = 'if hl.get_config("plugin.threecol.left_width") ~= nil then'


def write(cat: Catalogue, values: dict, overrides: dict | None = None, binds: dict | None = None,
          always=frozenset(), keep_bound=(), unbind=(), keep_keys=(), theirs=frozenset(),
          missing=frozenset()) -> str:
    """missing: the settings the running threecol build lacks (detect.py).

    unbind: the keys import found for the dispatchers, in the user's spelling.

    A key a bind outside the app uses is never unbound: keep_bound holds the
    combos with such a bind whose spelling isn't known (from hyprctl), every
    spelling of them is kept; keep_keys the spellings of those in the
    user's files.

    theirs: (target Lua, combo) pairs a bind in the user's files already
    makes that Save can't unbind (clashes.stays): the app's own bind is
    written as a comment, so it doesn't run twice, and reads back.
    """
    kept = _Kept(set(keep_bound), {key_string(k) for k in keep_keys})
    return (_write_config(cat, values, overrides, always, set(missing))
            + _write_binds(cat, binds or {}, list(unbind), kept, set(theirs)))


class _Kept:
    def __init__(self, combos: set, keys: set):
        self.combos, self.keys = combos, keys

    def __contains__(self, key: str) -> bool:
        if key_string(key) in self.keys:
            return True
        try:
            return parse(key) in self.combos
        except ComboError:
            return False


FOUND = " -- found by import"
KEPT = "; kept: a bind outside the app uses it"
THEIRS = " -- your own bind makes it; Save can't remove that"


def _write_binds(cat: Catalogue, binds: dict, unbind: list, kept: _Kept, theirs: set) -> str:
    lines = []
    for key in unbind:
        if key in kept:
            lines.append(f"-- hl.unbind({_lua(key)}){FOUND}{KEPT}")
        else:
            lines.append(f"hl.unbind({_lua(key)}){FOUND}")
    unbound = set()  # a combo on two targets is unbound once, before its first bind
    for d in cat.dispatchers:
        for target in d.targets:
            for b in binds.get(target.lua, ()):
                key = _lua(b.combo)
                opts = _options(b.options)
                if b.combo not in unbound and b.combo not in kept:
                    lines.append(f"hl.unbind({key})")
                    unbound.add(b.combo)
                bind = f"hl.bind({key}, {target.lua}{', ' + opts if opts else ''})"
                lines.append(f"-- {bind}{THEIRS}" if (target.lua, b.combo) in theirs else bind)
    return "".join("\n" + line for line in lines) + ("\n" if lines else "")


def _options(options: dict) -> str:
    """The opts table hl.bind takes, or "" when there is nothing to say."""
    order = [*FIXED, *SWITCHES, DESCRIPTION]
    names = [n for n in order if n in options] + sorted(n for n in options if n not in order)
    parts = [f"{n} = {_lua(options[n])}" for n in names
             if not (n in (*FIXED, *SWITCHES) and options[n] is False) and options[n] != ""]
    return "{ " + ", ".join(parts) + " }" if parts else ""


NEEDS_NEWER = "-- threecol-settings: needs newer threecol: "


def _setting_line(name: str, key: str, value, missing: set) -> str:
    line = f"{key} = {_lua(value)},"
    return NEEDS_NEWER + line if name in missing else line


def _write_config(cat: Catalogue, values: dict, overrides: dict | None, always, missing: set) -> str:
    flat, nested = [], {}
    for s in cat.settings:
        if s.name not in values or values[s.name] == s.default and s.name not in always:
            continue
        table, _, key = s.name.rpartition(".")
        line = _setting_line(s.name, key, values[s.name], missing)
        if table:
            nested.setdefault(table, []).append(line)
        else:
            flat.append(line)
    body = list(flat)
    for table, lines in nested.items():
        # A table the build lacks every setting of is commented out whole:
        # builds before #81 have a bool plugin:threecol:wrap, which an empty
        # wrap = { } would set (a config error, checked live with live116.py).
        out = NEEDS_NEWER if all(line.startswith(NEEDS_NEWER) for line in lines) else ""
        body += [f"{out}{table} = {{", *(_INDENT + line for line in lines), f"{out}}},"]
    inner = _INDENT * 4
    return "\n".join([
        HEADER,
        "",
        GUARD,
        _INDENT + "pcall(hl.config, {",
        _INDENT * 2 + "plugin = {",
        _INDENT * 3 + "threecol = {",
        *(inner + line for line in body),
        _INDENT * 3 + "},",
        _INDENT * 2 + "},",
        _INDENT + "})",
        "end",
        "",
        *_workspace_rules(cat, overrides or {}, missing),
    ])


def _selector(scope) -> str:
    """The workspace string of the rule that writes `scope`."""
    monitor, workspace = scope
    if monitor is None:
        return workspace
    if workspace is None:
        return f"m[desc:{monitor}]"
    return f"r[{workspace}-{workspace}] m[desc:{monitor}]"


_MONITOR = re.compile(r"(?:r\[([1-9][0-9]*)-\1\] )?m\[desc:([^\]]*[^\]\s][^\]]*)\]")


def _scope(selector: str):
    """The scope a rule's workspace string writes: the inverse of _selector."""
    if m := _MONITOR.fullmatch(selector):
        return (m[2], m[1])
    return (None, selector)


def _in_file_order(overrides: dict) -> list:
    """The scopes, weakest first: Workspace overrides as listed, then Monitor overrides by description,
    then Monitor workspace overrides by description and workspace number."""
    workspace = [s for s in overrides if s[0] is None]
    monitor = sorted((s for s in overrides if s[0] is not None and s[1] is None), key=lambda s: s[0])
    both = sorted((s for s in overrides if s[0] is not None and s[1] is not None),
                  key=lambda s: (s[0], int(s[1])))
    return workspace + monitor + both


def _workspace_rules(cat: Catalogue, overrides: dict, missing: set) -> list[str]:
    lines = []
    for scope in _in_file_order(overrides):
        opts = overrides[scope]
        keys = [s.name for s in cat.settings if s.name in opts]
        if not keys:
            continue
        lines += [
            "",
            "hl.workspace_rule({",
            _INDENT + f"workspace = {_lua_string(_selector(scope))},",
            _INDENT + "layout_opts = {",
            *(_INDENT * 2 + _setting_line(name, name, opts[name], missing) for name in keys),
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


def _owned(text: str):
    """The file's lines with a NEEDS_NEWER line's comment taken off: (line, commented out)."""
    for line in text.splitlines():
        indent = len(line) - len(line.lstrip())
        if line[indent:].startswith(NEEDS_NEWER):
            yield line[:indent] + line[indent + len(NEEDS_NEWER):], True
        else:
            yield line, False


def read(cat: Catalogue, text: str) -> dict:
    return _read(cat, text)[0]


def needs_newer(cat: Catalogue, text: str) -> set[str]:
    """The settings the file writes as NEEDS_NEWER lines, globally or in a workspace's layout_opts."""
    return _read(cat, text)[1] | _read_overrides(cat, text)[1]


def _read(cat: Catalogue, text: str) -> tuple[dict, set]:
    settings = {s.name: s for s in cat.settings}
    values, commented = {}, set()
    path = []  # the open tables, outermost first
    for line, out in _owned(text):
        if m := _OPEN.match(line):
            path.append(m[1])
        elif _CLOSE.match(line):
            if path:
                path.pop()
        elif (m := _VALUE.match(line)) and path[:2] == ["plugin", "threecol"]:
            name = ".".join(path[2:] + [m[1]])
            if name in settings and (value := _value(settings[name], m[2])) is not None:
                values[name] = value
                if out:
                    commented.add(name)
    return values, commented


_WORKSPACE = re.compile(r"\s*workspace = (\".*\"),$")


def read_overrides(cat: Catalogue, text: str) -> dict:
    return _read_overrides(cat, text)[0]


def _read_overrides(cat: Catalogue, text: str) -> tuple[dict, set]:
    settings = {s.name: s for s in cat.settings if s.per_workspace}
    overrides, commented = {}, set()
    workspace, in_opts = None, False
    for line, out in _owned(text):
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
                overrides.setdefault(_scope(workspace), {})[m[1]] = value
                if out:
                    commented.add(m[1])
    return overrides, commented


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
        if line.startswith("-- ") and line.endswith(THEIRS):
            line = line[len("-- "):-len(THEIRS)]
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


_UNBIND = re.compile(r'(?:-- )?hl\.unbind\(("(?:[^"\\]|\\.)*")\)' + re.escape(FOUND))


def read_unbinds(text: str) -> list[str]:
    """The keys import found, as write() was given them, kept or not."""
    return [_unlua_string(m[1]) for line in text.splitlines() if (m := _UNBIND.match(line))]


_UNBOUND = re.compile(r'hl\.unbind\(("(?:[^"\\]|\\.)*")\)')


def read_unbound(text: str) -> list[str]:
    """Every key the file unbinds when Hyprland loads it (not the kept ones, which are comments)."""
    return [_unlua_string(m[1]) for line in text.splitlines() if (m := _UNBOUND.match(line))]


def binds_part(text: str) -> list[str]:
    """The file's bind lines, the commented-out ones included: what changes when only the binds around
    the app's change (a key now kept, a combo left to the user's own bind)."""
    return [line for line in text.splitlines() if line.removeprefix("-- ").startswith(("hl.bind(", "hl.unbind("))]


def read_bound(text: str) -> list[str]:
    """Every key the file binds when Hyprland loads it, once per bind (not the commented-out ones)."""
    return [m[1] for line in text.splitlines() if (m := _BIND.match(line))]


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
        return _unlua_string(text)
    return int(text) if re.fullmatch(r"-?\d+", text) else float(text)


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
