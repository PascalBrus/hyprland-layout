"""A best-effort reader of the user's Lua config, for import.

    found = read(cat, entry)                  # entry: the hyprland.lua
    found = read(cat, entry, skip=settings)   # leave the Settings file out
    found.settings    # name -> Set(value, where), the last one Lua would apply
    found.overrides   # Scope (monitor, workspace) -> {name -> Set}, from hl.workspace_rule layout_opts:
                      #   "m[desc:X]" -> (X, None), "r[N-N] m[desc:X]" -> (X, "N"), one without m[ -> (None, it)
    found.rules       # [{"workspaceString", "layout"}], for hypr.Layouts
    found.couldnt     # [Problem(where, what)]: the Couldn't import list
    found.steps       # [config_locate.Require | Touch], in the order Lua runs them

It reads entry, and the files it requires, in the order Lua runs them. It
understands literal calls, `local`s holding literals or tables, and `..`.
Anything else that might set a threecol setting or layout_opts goes to
Couldn't import with its file:line: a call in a loop, an if or a function, a
value it can't work out, an invalid value, an unknown setting or
layout_opts key, a workspace rule with `m[` other than the two shapes above.
It never runs the files.

Calls are handled by name in Reader.CALLS, so another statement (hl.bind) is
one more handler. A call's arguments come as Python values: str, int,
float, bool, None, Table, Call (a call it can't run, such as
hl.dsp.layout("…"), with its arguments) or Unknown.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

import config_locate
from catalogue import Catalogue, valid
from keys import DESCRIPTION, FIXED, SWITCHES, Bind, ComboError, key_string, parse


@dataclass(frozen=True)
class Set:
    value: object  # the catalogue form; Unknown when it can't be worked out
    where: str  # file:line, the file relative to the entry's folder


@dataclass(frozen=True)
class Problem:
    where: str
    what: str


@dataclass(frozen=True)
class KeyBind:
    """A bind in the user's files that is still there after their own hl.unbinds."""
    key: str  # as written: hl.unbind needs this spelling
    combo: str  # in the one spelling keys.parse gives
    target: str | None  # the Bind target's Lua; None for a bind that runs something else
    options: dict  # the switches that are on, the description, kept options
    what: str  # what it runs, as written, or "a Lua function"
    where: str
    read: bool = True  # False: what it runs couldn't be read (a function bind)


@dataclass
class Found:
    settings: dict = field(default_factory=dict)
    overrides: dict = field(default_factory=dict)
    rules: list = field(default_factory=list)
    couldnt: list = field(default_factory=list)
    files: list = field(default_factory=list)
    binds: list = field(default_factory=list)  # [KeyBind], in the order Lua runs them
    steps: list = field(default_factory=list)  # [config_locate.Require | Touch], in the order Lua runs them


# ── values ──────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Unknown:
    """A value the reader can't work out, and why."""
    why: str


class Invalid(Unknown):
    """A value it read that the setting can't take."""


@dataclass
class Table:
    """A table constructor: (key, value, line) in order; key None for a list item."""
    items: list

    def get(self, key):
        """The last value set for `key`, and its line; (None, None) if none."""
        for k, v, line in reversed(self.items):
            if k == key:
                return v, line
        return None, None

    def fields(self):
        return [(k, v, line) for k, v, line in self.items if isinstance(k, str)]


@dataclass(frozen=True)
class Call:
    """A call the reader doesn't run, such as hl.dsp.layout("cyclenext")."""
    name: str
    args: tuple
    line: int


# ── tokens ──────────────────────────────────────────────────────────────────

KEYWORDS = {"and", "break", "do", "else", "elseif", "end", "false", "for", "function", "goto", "if", "in",
            "local", "nil", "not", "or", "repeat", "return", "then", "true", "until", "while"}

_TOKEN = re.compile(r"""
    (?P<space>[ \t\r\f\v]+)
  | (?P<newline>\n)
  | (?P<long_comment>--\[(?P<lc_eq>=*)\[)
  | (?P<comment>--[^\n]*)
  | (?P<long_string>\[(?P<ls_eq>=*)\[)
  | (?P<string>["'])
  | (?P<number>0[xX][0-9a-fA-F]*(?:\.[0-9a-fA-F]*)?(?:[pP][+-]?\d+)?|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<op>\.\.\.|\.\.|==|~=|<=|>=|//|::|<<|>>|[-+*/%^\#&~|<>=(){}\[\];:,.])
""", re.VERBOSE)

_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "\\": "\\",
            '"': '"', "'": "'", "\n": "\n"}


@dataclass(frozen=True)
class Token:
    kind: str  # name, keyword, string, number, op, eof
    text: object
    line: int


def tokens(text: str) -> list[Token]:
    out, pos, line = [], 0, 1
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            raise LuaSyntax(line, f"unexpected {text[pos]!r}")
        kind = next(k for k in ("space", "newline", "long_comment", "comment", "long_string", "string", "number",
                                "name", "op") if m.group(k) is not None)
        if kind == "newline":
            line += 1
            pos = m.end()
        elif kind in ("space", "comment"):
            pos = m.end()
        elif kind in ("long_comment", "long_string"):
            close = "]" + m.group("lc_eq" if kind == "long_comment" else "ls_eq") + "]"
            end = text.find(close, m.end())
            if end < 0:
                raise LuaSyntax(line, "a long string or comment that never ends")
            body = text[m.end():end]
            if kind == "long_string":
                out.append(Token("string", body[1:] if body.startswith("\n") else body, line))
            line += body.count("\n")
            pos = end + len(close)
        elif kind == "string":
            value, end, lines = _short_string(text, m.end(), m.group("string"), line)
            out.append(Token("string", value, line))
            line += lines
            pos = end
        elif kind == "number":
            try:
                out.append(Token("number", _number(m.group()), line))
            except ValueError:
                raise LuaSyntax(line, f"a malformed number {m.group()!r}") from None
            pos = m.end()
        elif kind == "name":
            word = m.group()
            out.append(Token("keyword" if word in KEYWORDS else "name", word, line))
            pos = m.end()
        else:
            out.append(Token("op", m.group(), line))
            pos = m.end()
    out.append(Token("eof", None, line))
    return out


def _short_string(text, pos, quote, line):
    out, lines = [], 0
    while True:
        if pos >= len(text) or text[pos] == "\n":
            raise LuaSyntax(line, "a string that never ends")
        ch = text[pos]
        if ch == quote:
            return "".join(out), pos + 1, lines
        if ch != "\\":
            out.append(ch)
            pos += 1
            continue
        e = text[pos + 1:pos + 2]
        if e in _ESCAPES:
            out.append(_ESCAPES[e])
            lines += e == "\n"
            pos += 2
        elif e.isdigit():
            digits = re.match(r"\d{1,3}", text[pos + 1:])[0]
            if int(digits) > 255:
                raise LuaSyntax(line, f"a decimal escape \\{digits} past 255")
            out.append(chr(int(digits)))
            pos += 1 + len(digits)
        elif e == "x":
            hexa = re.match(r"[0-9a-fA-F]{2}", text[pos + 2:pos + 4])
            if hexa is None:
                raise LuaSyntax(line, "\\x needs two hexadecimal digits")
            out.append(chr(int(hexa[0], 16)))
            pos += 4
        elif e == "u":
            code = re.match(r"\{([0-9a-fA-F]+)\}", text[pos + 2:])
            if code is None or int(code[1], 16) > 0x10FFFF:
                raise LuaSyntax(line, "\\u needs a code point in braces, such as \\u{48}")
            out.append(chr(int(code[1], 16)))
            pos += 2 + code.end()
        elif e == "z":
            pos += 2
            while pos < len(text) and text[pos].isspace():
                lines += text[pos] == "\n"
                pos += 1
        else:
            raise LuaSyntax(line, f"an unknown escape \\{e}")


def _number(text: str):
    if text[:2].lower() == "0x":
        return int(text, 16) if re.fullmatch(r"0[xX][0-9a-fA-F]+", text) else float.fromhex(text)
    return int(text) if re.fullmatch(r"\d+", text) else float(text)


class LuaSyntax(Exception):
    def __init__(self, line, what):
        super().__init__(what)
        self.line = line
        self.what = what


# ── the reader ──────────────────────────────────────────────────────────────

def read(cat: Catalogue, entry, skip=None, home=None) -> Found:
    """home: what a require("~/…") starts from; the user's home by default."""
    entry = Path(entry)
    reader = Reader(cat, entry.parent, Path(skip) if skip else None, Path(home) if home else Path.home())
    reader.run_file(entry)
    return reader.found


@dataclass
class Imported:
    values: dict  # every setting -> the value to start from
    overrides: dict  # Scope (monitor, workspace) -> {name -> value}
    also_set: dict  # name -> file:line, for each setting the user's own files set
    couldnt: list  # [Problem]
    rules: list  # for hypr.Layouts
    binds: dict = field(default_factory=dict)  # Bind target Lua -> [Bind], the user's binds for it
    unbind: list = field(default_factory=list)  # their keys as written, for the Settings file to unbind
    found_binds: list = field(default_factory=list)  # [KeyBind]: every bind found, for clashes


def import_config(cat: Catalogue, entry, hypr, skip=None, settings_file_sets=frozenset()) -> Imported:
    """What the user has now, to start the app from.

    A setting's value is Hyprland's live one (`hypr.option(name)`), unless
    Hyprland isn't running, the build lacks the setting, or the Settings
    file sets it (the live value is then the app's own): then it is the
    value the files set, else the default. An invalid value in the files
    always gives the default. The files give the overrides, the file:line
    of each setting they set, and the Couldn't import list.
    """
    found = read(cat, entry, skip)
    couldnt = list(found.couldnt)
    values = {}
    running = hypr.running()
    for s in cat.settings:
        mine = found.settings.get(s.name)
        live = hypr.option(s.name) if running and s.name not in settings_file_sets else None
        unusable = mine is not None and isinstance(mine.value, Unknown) and (
            isinstance(mine.value, Invalid) or live is None)
        if unusable:
            couldnt.append(Problem(mine.where, f"{s.name}: {mine.value.why}; using the default {_lua_text(s.default)}"))
            values[s.name] = s.default
        elif live is not None:
            values[s.name] = live
        elif mine is not None:
            values[s.name] = mine.value
        else:
            values[s.name] = s.default
    binds, unbind = _binds(found)
    return Imported(
        values=values,
        overrides={scope: {name: v.value for name, v in opts.items()} for scope, opts in found.overrides.items()},
        also_set={name: v.where for name, v in found.settings.items()},
        couldnt=couldnt,
        rules=found.rules,
        binds=binds,
        unbind=unbind,
        found_binds=found.binds,
    )


def _binds(found: Found) -> tuple[dict, list]:
    """The user's binds for the Bind targets, each combo once per target, and their keys, each once."""
    binds, unbind = {}, {}
    for b in found.binds:
        if b.target is None:
            continue
        unbind.setdefault(key_string(b.key), b.key)
        if all(x.combo != b.combo for x in binds.get(b.target, ())):
            binds.setdefault(b.target, []).append(Bind(b.combo, b.options))
    return binds, list(unbind.values())


class Reader:
    """Reads one config: the entry file and what it requires, sharing Found."""

    CALLS = {}  # call name -> method(self, args, line), filled by @handles

    def __init__(self, cat: Catalogue, root: Path, skip: Path | None, home: Path):
        self.settings = {s.name: s for s in cat.settings}
        self.targets = {}  # a target's action, in _form -> the target
        for d in cat.dispatchers:
            for t in d.targets:
                self.targets[_form(_Parser(self, Path(), tokens(t.lua)).expr())] = t
        self.root = root
        self.home = home
        self.skip = _same(skip)
        self.found = Found()
        self.seen = set()  # files already run: Lua's require runs a module once

    def run_file(self, path: Path):
        key = _same(path)
        if key in self.seen or key == self.skip:
            return
        self.seen.add(key)
        self.found.files.append(path)
        try:
            toks = tokens(path.read_text())
        except (OSError, UnicodeDecodeError) as e:
            self.couldnt(path, 0, f"couldn't read the file: {getattr(e, 'strerror', None) or e}")
            return
        except LuaSyntax as e:
            self.couldnt(path, e.line, f"couldn't read the rest of the file: {e.what}")
            return
        try:
            _Parser(self, path, toks).chunk()
        except LuaSyntax as e:
            self.couldnt(path, e.line, f"couldn't read the rest of the file: {e.what}")

    def where(self, path: Path, line: int) -> str:
        try:
            name = path.relative_to(self.root)
        except ValueError:
            name = path
        return f"{name}:{line}" if line else str(name)

    def couldnt(self, path, line, what):
        self.found.couldnt.append(Problem(self.where(path, line), what))

    # ── calls ──

    def call(self, path, name, args, line, context):
        """A call statement or a call in an expression. Returns its value."""
        handler = self.CALLS.get(name)
        if handler is None:
            return Call(name, tuple(args), line)
        handler(self, path, args, line, context)
        return Unknown(f"the result of {name}()")


def handles(name):
    def register(fn):
        Reader.CALLS[name] = fn
        return fn
    return register


@handles("hl.config")
def _config(self, path, args, line, context):
    if context:
        self.couldnt(path, line, f"hl.config {context}")
        return
    config = args[0] if args else None
    if not isinstance(config, Table):
        self.couldnt(path, line, "hl.config with a value it can't read")
        return
    plugin, plugin_line = config.get("plugin")
    if plugin is None:
        return
    if not isinstance(plugin, Table):
        self.couldnt(path, plugin_line, "plugin = a value it can't read")
        return
    threecol, threecol_line = plugin.get("threecol")
    if threecol is None:
        return
    if not isinstance(threecol, Table):
        self.couldnt(path, threecol_line, "plugin.threecol = a value it can't read")
        return
    self._threecol(path, threecol, "")


def _threecol(self, path, table, prefix):
    for key, value, line in table.fields():
        name = prefix + key
        setting = self.settings.get(name)
        if setting is None and isinstance(value, Table) and any(n.startswith(name + ".") for n in self.settings):
            self._threecol(path, value, name + ".")
        elif setting is None:
            self.couldnt(path, line, f"unknown setting plugin.threecol.{name}")
        else:
            self.found.settings[name] = Set(_setting_value(setting, value), self.where(path, line))
            self.found.steps.append(config_locate.Touch(self.where(path, line)))


Reader._threecol = _threecol


@handles("hl.workspace_rule")
def _workspace_rule(self, path, args, line, context):
    rule = args[0] if args else None
    if not isinstance(rule, Table):
        self.couldnt(path, line, "hl.workspace_rule with a value it can't read")
        return
    opts, opts_line = rule.get("layout_opts")
    layout, _ = rule.get("layout")
    if opts is None and layout is None:
        return  # a rule that doesn't touch layouts, such as persistent = true
    if context:
        self.couldnt(path, line, f"hl.workspace_rule with layout_opts {context}" if opts is not None
                     else f"hl.workspace_rule with a layout {context}")
        return
    workspace, workspace_line = rule.get("workspace")
    if _is_number(workspace):
        workspace = _lua_text(workspace)
    if not isinstance(workspace, str):
        if opts is not None:
            self.couldnt(path, line, "hl.workspace_rule with a workspace it can't read")
        return
    if isinstance(layout, str):
        self.found.rules.append({"workspaceString": workspace, "layout": layout})
    if opts is None:
        return
    scope = _scope(workspace)
    if scope is None:
        self.couldnt(path, workspace_line, f"layout_opts for workspace {workspace}: only m[desc:…] and"
                                           " r[N-N] m[desc:…] rules import; Hyprland still applies this one")
        return
    if not isinstance(opts, Table):
        self.couldnt(path, opts_line, f"layout_opts for workspace {workspace} it can't read")
        return
    for key, value, key_line in opts.fields():
        setting = self.settings.get(key)
        if setting is None or not setting.per_workspace:
            self.couldnt(path, key_line, f"unknown layout_opts key {key} (workspace {workspace})")
            continue
        value = _opt_value(setting, value)
        if isinstance(value, Unknown):
            self.couldnt(path, key_line, f"layout_opts {key} for workspace {workspace}: {value.why};"
                                         " it follows the global value")
            continue
        self.found.overrides.setdefault(scope, {})[key] = Set(value, self.where(path, key_line))
        self.found.steps.append(config_locate.Touch(self.where(path, key_line)))


# Hyprland skips C isspace() whitespace around bracket statements, and keeps what's inside as written.
_MONITOR = re.compile(r"[ \t\n\v\f\r]*(?:r\[([1-9][0-9]*)-\1\][ \t\n\v\f\r]*)?"
                      r"m\[desc:([^\]]*[^\]\s][^\]]*)\][ \t\n\v\f\r]*")


def _scope(workspace: str):
    """The scope a rule's workspace string sets, or None for a monitor rule of another shape."""
    if m := _MONITOR.fullmatch(workspace):
        return (m[2], m[1])
    if "m[" in workspace:
        return None
    return (None, workspace)


@handles("hl.bind")
def _bind(self, path, args, line, context):
    key, action, opts = (list(args) + [None] * 3)[:3]
    form = _form(action)
    target = self.targets.get(form)
    # An action it can't read may run one of the dispatchers: a function, or
    # a call like a target's with an argument it can't work out.
    unread = form is None and (not isinstance(action, Call) or any(_may_be(action, f) for f in self.targets))
    if context:
        if target or unread:
            self.couldnt(path, line, f"hl.bind {context}")
        return  # a bind it doesn't own, in a function or a loop: hyprctl still sees it
    if not isinstance(key, str):
        if target or unread:
            self.couldnt(path, line, f"hl.bind with a key it can't read: {_unknown(key).why if key is not None else 'none'}")
        return
    try:
        combo = parse(key, mouse=bool(target and target.options.get("mouse")))
    except ComboError as e:
        combo, error = None, e
    where = self.where(path, line)
    if unread:
        what = "a Lua function" if isinstance(action, Unknown) and action.why == "a function" else "something it can't read"
        self.couldnt(path, line, f"{key}: a bind that runs {what}; if it runs a threecol dispatcher, redo it in the app")
        if combo:
            self.found.binds.append(KeyBind(key, combo, None, {}, what, where, read=False))
        return
    if combo is None:
        if target:
            self.couldnt(path, line, f"hl.bind on {key!r}: {error}")
        return
    options = {}
    if isinstance(opts, Table):
        for name, value, opt_line in opts.fields():
            if isinstance(value, (Unknown, Call)):
                if target:
                    self.couldnt(path, opt_line, f"{key}: the bind option {name}: {_unknown(value).why}; left out")
                continue
            if isinstance(value, Table) or value is None:
                continue
            if name in (*FIXED, *SWITCHES) and value is False or name == DESCRIPTION and value == "":
                continue
            options[name] = value
    self.found.binds.append(KeyBind(key, combo, target.lua if target else None, options,
                                    target.lua if target else _source(action), where))
    if target:
        self.found.steps.append(config_locate.Touch(where))


@handles("hl.unbind")
def _unbind(self, path, args, line, context):
    """hl.unbind(key) removes the binds before it on that key string, whatever they run."""
    key = args[0] if args else None
    if context or not isinstance(key, str):
        return
    self.found.binds = [b for b in self.found.binds if key_string(b.key) != key_string(key)]


def _form(value):
    """An action in a form that compares equal however it is written; None if part of it can't be read."""
    if isinstance(value, Call):
        args = tuple(_form(a) for a in value.args)
        return None if None in args else ("call", value.name, args)
    if isinstance(value, Table):
        named = {(k, _form(v)) for k, v, _ in value.items if k is not None}
        listed = tuple(_form(v) for k, v, _ in value.items if k is None)
        if any(v is None for _k, v in named) or None in listed:
            return None
        return ("table", frozenset(named), listed)
    if isinstance(value, (Unknown, _Name)) or value is None:
        return None
    return (type(value).__name__, value)


def _may_be(value, form) -> bool:
    """Whether an action with parts it can't read may be the one `_form` gave `form`."""
    if isinstance(value, Unknown):
        return True
    if isinstance(value, Call):
        return form[0] == "call" and form[1] == value.name and len(form[2]) == len(value.args) \
            and all(_may_be(v, f) for v, f in zip(value.args, form[2]))
    if isinstance(value, Table):
        if form[0] != "table":
            return False
        named = {k: v for k, v, _ in value.items if k is not None}
        listed = [v for k, v, _ in value.items if k is None]
        theirs = dict(form[1])
        return named.keys() == theirs.keys() and len(listed) == len(form[2]) \
            and all(_may_be(v, theirs[k]) for k, v in named.items()) \
            and all(_may_be(v, f) for v, f in zip(listed, form[2]))
    return _form(value) == form


def _source(value) -> str:
    """An action as Lua, the way the warning names it: hl.dsp.exec_cmd("kitty")."""
    if isinstance(value, Call):
        return f"{value.name}({', '.join(_source(a) for a in value.args)})"
    if isinstance(value, Table):
        parts = [_source(v) if k is None else f"{k} = {_source(v)}" for k, v, _ in value.items]
        return "{ " + ", ".join(parts) + " }" if parts else "{}"
    return _lua_text(value)


def _opt_value(setting, value):
    """A layout_opts value in catalogue form, read as the plugin reads its text; Unknown if it isn't one."""
    if isinstance(value, (Unknown, Call)):
        return _unknown(value)
    if isinstance(value, Table) or value is None:
        return Invalid(f"{_lua_text(value)} is not a value {setting.name} can take")
    text = value if isinstance(value, str) else _lua_text(value)
    out = None
    if setting.kind == "bool":
        out = {"true": True, "1": True, "false": False, "0": False}.get(text)
    elif setting.kind == "side":
        out = text
    elif setting.kind == "row_limit" and text == "unlimited":
        out = text
    else:
        try:
            number = float(text)
        except ValueError:
            number = None
        if number is not None and setting.kind == "fraction":
            out = number
        elif number is not None and number == int(number):
            out = int(number)
    if out is not None and valid(setting, out):
        return out
    return Invalid(f"{_lua_text(value)} is not a value {setting.name} can take")


def _setting_value(setting, value):
    """A setting's value from hl.config, in catalogue form; Unknown if it isn't one."""
    if isinstance(value, (Unknown, Call)):
        return _unknown(value)
    if setting.kind == "fraction" and isinstance(value, int) and not isinstance(value, bool):
        value = float(value)
    if valid(setting, value):
        return value
    return Invalid(f"{_lua_text(value)} is not a value {setting.name} can take")


def _unknown(value) -> Unknown:
    return Unknown(f"the result of {value.name}()") if isinstance(value, Call) else value


def _lua_text(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return f'"{value}"'
    if value is None:
        return "nil"
    if isinstance(value, (Table, Call)):
        return "a table" if isinstance(value, Table) else f"{value.name}(…)"
    return f"{value:g}" if isinstance(value, float) else str(value)


def _same(path):
    if path is None:
        return None
    try:
        return Path(path).resolve()
    except OSError:
        return Path(path).absolute()


# ── the parser: Lua 5.4's grammar, read for its values ──────────────────────

_BINARY = {  # operator -> (left priority, right priority), from lparser.c
    "or": (1, 1), "and": (2, 2),
    "<": (3, 3), ">": (3, 3), "<=": (3, 3), ">=": (3, 3), "~=": (3, 3), "==": (3, 3),
    "|": (4, 4), "~": (5, 5), "&": (6, 6), "<<": (7, 7), ">>": (7, 7),
    "..": (9, 8), "+": (10, 10), "-": (10, 10),
    "*": (11, 11), "/": (11, 11), "//": (11, 11), "%": (11, 11),
    "^": (14, 13),
}
_UNARY = 12


class _Parser:
    def __init__(self, reader: Reader, path: Path, toks: list[Token]):
        self.reader = reader
        self.path = path
        self.toks = toks
        self.pos = 0
        self.scopes = [{}]  # local name -> value, innermost last
        self.context = []  # "in a loop" / "inside a function", innermost last

    # ── tokens ──

    @property
    def tok(self) -> Token:
        return self.toks[self.pos]

    def next(self) -> Token:
        tok = self.toks[self.pos]
        self.pos += 1
        return tok

    def at(self, *texts) -> bool:
        return self.tok.kind in ("op", "keyword") and self.tok.text in texts

    def accept(self, text) -> bool:
        if self.at(text):
            self.pos += 1
            return True
        return False

    def expect(self, text):
        if not self.accept(text):
            raise LuaSyntax(self.tok.line, f"expected {text!r} near {self.tok.text!r}")

    def name(self) -> str:
        if self.tok.kind != "name":
            raise LuaSyntax(self.tok.line, f"expected a name near {self.tok.text!r}")
        return self.next().text

    # ── locals ──

    def lookup(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return Unknown(f"{name} isn't a local it can read")

    def assign(self, name, value):
        for i in range(len(self.scopes) - 1, -1, -1):
            if name in self.scopes[i]:
                # Set in a loop or a branch, the value after it isn't known.
                self.scopes[i][name] = value if i == len(self.scopes) - 1 else Unknown(f"{name} changes")
                return

    def block(self, context=None, names=()):
        self.scopes.append({n: Unknown(f"{n} changes on each pass") for n in names})
        if context:
            self.context.append(context)
        while not self.at("end", "else", "elseif", "until") and self.tok.kind != "eof":
            self.statement()
        if context:
            self.context.pop()
        self.scopes.pop()

    def current_context(self):
        return self.context[-1] if self.context else None

    # ── statements ──

    def chunk(self):
        self.block()
        if self.tok.kind != "eof":
            raise LuaSyntax(self.tok.line, f"unexpected {self.tok.text!r}")

    def statement(self):
        tok = self.tok
        if self.accept(";"):
            return
        if tok.kind == "keyword":
            word = tok.text
            if word == "if":
                self.next()
                self.expr()
                self.expect("then")
                self.block("in an if")
                while self.accept("elseif"):
                    self.expr()
                    self.expect("then")
                    self.block("in an if")
                if self.accept("else"):
                    self.block("in an if")
                self.expect("end")
            elif word == "while":
                self.next()
                self.expr()
                self.expect("do")
                self.block("in a loop")
                self.expect("end")
            elif word == "do":
                self.next()
                self.block()
                self.expect("end")
            elif word == "for":
                self.next()
                names = [self.name()]
                if self.accept("="):
                    self.exprlist()
                else:
                    while self.accept(","):
                        names.append(self.name())
                    self.expect("in")
                    self.exprlist()
                self.expect("do")
                self.block("in a loop", names)
                self.expect("end")
            elif word == "repeat":
                self.next()
                self.scopes.append({})
                self.context.append("in a loop")
                while not self.at("until") and self.tok.kind != "eof":
                    self.statement()
                self.expect("until")
                self.expr()
                self.context.pop()
                self.scopes.pop()
            elif word == "function":
                self.next()
                name = self.name()
                while self.accept(".") or self.accept(":"):
                    name = self.name()
                self.funcbody()
                self.assign(name, Unknown("a function"))
            elif word == "local":
                self.next()
                if self.accept("function"):
                    name = self.name()
                    self.scopes[-1][name] = Unknown("a function")
                    self.funcbody()
                    return
                names = [self.name()]
                self.attrib()
                while self.accept(","):
                    names.append(self.name())
                    self.attrib()
                exprs = self.exprlist() if self.accept("=") else []
                for i, name in enumerate(names):
                    self.scopes[-1][name] = exprs[i] if i < len(exprs) else None
            elif word == "return":
                self.next()
                if not self.at("end", "else", "elseif", "until", ";") and self.tok.kind != "eof":
                    self.exprlist()
                self.accept(";")
            elif word == "break":
                self.next()
            elif word == "goto":
                self.next()
                self.name()
            else:
                raise LuaSyntax(tok.line, f"unexpected {word!r}")
            return
        if self.accept("::"):
            self.name()
            self.expect("::")
            return
        # An assignment or a call.
        targets = [self.suffixed(statement=True)]
        if self.at("=", ","):
            while self.accept(","):
                targets.append(self.suffixed(statement=True))
            self.expect("=")
            exprs = self.exprlist()
            for i, target in enumerate(targets):
                if isinstance(target, _Name):
                    self.assign(target.name, exprs[i] if i < len(exprs) else None)

    def attrib(self):
        if self.accept("<"):
            self.name()
            self.expect(">")

    def funcbody(self):
        self.expect("(")
        names = []
        if not self.at(")"):
            while True:
                if self.accept("..."):
                    break
                names.append(self.name())
                if not self.accept(","):
                    break
        self.expect(")")
        self.block("inside a function", names)
        self.expect("end")

    # ── expressions ──

    def exprlist(self) -> list:
        out = [self.expr()]
        while self.accept(","):
            out.append(self.expr())
        return out

    def expr(self, limit=0):
        line = self.tok.line
        if self.at("not", "-", "#", "~"):
            op = self.next().text
            value = self.expr(_UNARY)
            value = -value if op == "-" and _is_number(value) else Unknown(f"a {op} expression")
        else:
            value = self.simple()
        while self.tok.kind in ("op", "keyword") and self.tok.text in _BINARY and _BINARY[self.tok.text][0] > limit:
            op = self.next().text
            right = self.expr(_BINARY[op][1])
            value = _binary(op, value, right, line)
        return value

    def simple(self):
        tok = self.tok
        if tok.kind in ("number", "string"):
            self.next()
            return tok.text
        if tok.kind == "keyword" and tok.text in ("true", "false", "nil"):
            self.next()
            return {"true": True, "false": False, "nil": None}[tok.text]
        if self.accept("..."):
            return Unknown("...")
        if self.at("{"):
            return self.table()
        if self.accept("function"):
            self.funcbody()
            return Unknown("a function")
        return _value(self.suffixed())

    def table(self) -> Table:
        self.expect("{")
        items = []
        while not self.at("}"):
            line = self.tok.line
            if self.accept("["):
                key = self.expr()
                self.expect("]")
                self.expect("=")
                items.append((key, self.expr(), line))
            elif self.tok.kind == "name" and self.toks[self.pos + 1].kind == "op" and self.toks[self.pos + 1].text == "=":
                key = self.next().text
                self.next()
                items.append((key, self.expr(), line))
            else:
                items.append((None, self.expr(), line))
            if not (self.accept(",") or self.accept(";")):
                break
        self.expect("}")
        return Table(items)

    def suffixed(self, statement=False):
        """A name, a field, an index or a call; a call statement is run here."""
        if self.accept("("):
            value = self.expr()
            self.expect(")")
            path = None
        else:
            path = self.name()
            value = _Name(path, self.lookup(path))
        while True:
            if self.accept("."):
                key = self.name()
                path = path and f"{path}.{key}"
                value = _Name(path, _field(_value(value), key)) if path else _field(_value(value), key)
            elif self.accept("["):
                key = self.expr()
                self.expect("]")
                path = None
                value = _field(_value(value), key)
            elif self.accept(":"):
                self.name()
                self.args()
                path, value = None, Unknown("a method call")
            elif self.at("(", "{") or self.tok.kind == "string":
                call_line = self.tok.line
                args = self.args()
                value = self.run_call(path, args, call_line)
                path = None
            else:
                return value

    def args(self) -> list:
        if self.tok.kind == "string":
            return [self.next().text]
        if self.at("{"):
            return [self.table()]
        self.expect("(")
        args = [] if self.at(")") else self.exprlist()
        self.expect(")")
        return args

    def run_call(self, name, args, line):
        if name is None:
            return Unknown("the result of a call")
        if name == "require":
            return self.require(args, line)
        return self.reader.call(self.path, name, args, line, self.current_context())

    def require(self, args, line):
        module = args[0] if args else None
        if not isinstance(module, str):
            return Unknown("a module")
        files = config_locate.require_files(module, self.reader.root, self.reader.home)
        self.reader.found.steps.append(config_locate.Require(module, self.path, line,
                                                             self.reader.where(self.path, line), tuple(files)))
        if self.current_context():
            self.reader.couldnt(self.path, line, f"require({_lua_text(module)}) {self.current_context()}:"
                                                 " its file isn't read")
            return Unknown("a module")
        for candidate in files:
            if candidate.is_file():
                self.reader.run_file(candidate)
                break
        return Unknown("a module")


@dataclass(frozen=True)
class _Name:
    """A name or dotted field as written, with its value (for a call's name)."""
    name: str
    value: object


def _value(v):
    return v.value if isinstance(v, _Name) else v


def _field(table, key):
    if isinstance(table, Table):
        value, _line = table.get(key)
        return value
    return Unknown("a field of something it can't read")


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _binary(op, left, right, line):
    if op == "..":
        if isinstance(left, (str, int, float)) and isinstance(right, (str, int, float)) \
                and not isinstance(left, bool) and not isinstance(right, bool):
            return _concat_text(left) + _concat_text(right)
        return next((v for v in (left, right) if isinstance(v, Unknown)), Unknown("a .. it can't work out"))
    if op in ("+", "-", "*", "/") and _is_number(left) and _is_number(right):
        if op == "/":
            return left / right if right else Unknown("a division by 0")
        return {"+": left + right, "-": left - right, "*": left * right}[op]
    return Unknown(f"a {op} expression")


def _concat_text(v) -> str:
    if isinstance(v, float):
        return repr(v) if v != int(v) else f"{v:.1f}"
    return str(v)
