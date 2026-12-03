"""The Settings app's in-memory state: the global values, the per-workspace
overrides, the combos per Bind target, and what is unsaved.

    m = Model(cat, saved, saved_overrides, saved_binds)  # what the Settings file sets
    m.set("left_width", 0.3)   # ValueError if the setting can't take it
    m.dirty, m.changed(), m.changed_groups()
    m.revert("left_width")     # the global value back to the saved one
    m.discard()                # everything back to the saved file
    m.mark_saved()             # after Save wrote m.values(), m.overrides() and m.binds()
    m.take(values, overrides, binds, unbind)  # start again from an import, as unsaved changes

    ws = (None, "name:web")                  # a Scope: (monitor or None, workspace or None)
    m.add_scope(ws)                          # the user's exact workspace string
    m.set_override(ws, "left_rows", 0)       # ValueError if global only
    m.override(ws, "left_rows")              # 0, or None: follows what is under it
    m.clear_override(ws, "left_rows")        # back to what is under it
    m.scopes(), m.overrides(), m.changed_overrides()
    m.applies("left_rows", "<description>", "3")  # (value, the Scope it comes from, or None: global)

    move = m.add_combo(lua, "super + h")   # ComboError if it doesn't parse
    m.undo_move(move)                      # a Move: taken from another target
    m.remove_combo(lua, 0)
    m.set_option(lua, 0, "locked", True)   # a switch, or the description
    m.combos(lua), m.binds(), m.keys_text(dispatcher), m.changed_targets()
    m.saved_combos(), m.label(lua), m.unbind()

A Monitor workspace override's workspace is a positive number
(numbered(workspace)), a new Workspace override's workspace holds no m[…]
(a monitor's rule: pick the monitor instead), and only per-workspace
settings take overrides, in any scope.

A value differs from its saved one or it doesn't: changing a value back
makes it clean again; the same goes for a Bind target's combos. A scope
stays listed until Save, even with no overrides left; Save drops it.
"""

import re

from catalogue import Catalogue, Dispatcher, valid
from clashes import Move, take, undo
from keys import DESCRIPTION, FIXED, SWITCHES, Bind, ComboError, parse

# Where an override applies: (monitor description or None, workspace string
# or None). (None, ws) is a Workspace override, (m, None) a Monitor override,
# (m, ws) a Monitor workspace override, ws then a positive number.
Scope = tuple[str | None, str | None]

# Fractions are kept to this many places, so 0.1 + 0.15 from a control
# equals a typed 0.25.
PLACES = 4


class Model:
    def __init__(self, cat: Catalogue, saved: dict, saved_overrides: dict | None = None,
                 saved_binds: dict | None = None, saved_unbind=()):
        self._settings = {s.name: s for s in cat.settings}
        self._saved = {name: _normal(s, saved.get(name, s.default)) for name, s in self._settings.items()}
        self._values = dict(self._saved)
        self._saved_overrides = {
            ws: {name: _normal(self._settings[name], v) for name, v in opts.items()}
            for ws, opts in (saved_overrides or {}).items() if opts}
        self._overrides = {ws: dict(opts) for ws, opts in self._saved_overrides.items()}
        self._targets = {t.lua: (t, d) for d in cat.dispatchers for t in d.targets}
        self._saved_combos = {lua: tuple(b) for lua, b in (saved_binds or {}).items() if b and lua in self._targets}
        self._combos = dict(self._saved_combos)
        self._saved_unbind = tuple(saved_unbind)
        self._unbind = self._saved_unbind

    def value(self, name: str):
        return self._values[name]

    def values(self) -> dict:
        return dict(self._values)

    def set(self, name: str, value) -> None:
        setting = self._settings[name]
        value = _normal(setting, value)
        if not valid(setting, value):
            raise ValueError(f"{name}: {value!r} is not a value it can take")
        self._values[name] = value

    def revert(self, name: str) -> None:
        self._values[name] = self._saved[name]

    def take(self, values: dict, overrides: dict, binds: dict | None = None, unbind=None) -> None:
        """Start again from an import: its values (the default where it has none), its overrides,
        and, when given, its combos and the keys it found to unbind.

        The saved state stays, so whatever differs from the Settings file is
        an unsaved change. A value a setting can't take gives the default.
        The combos are taken as they are: one bound to two targets stays on
        both (clashes.doubles warns about it), nothing moves.
        """
        if binds is not None:
            self._combos = {lua: tuple(b) for lua, b in binds.items() if b and lua in self._targets}
        if unbind is not None:
            self._unbind = tuple(unbind)
        self._values = {}
        for name, s in self._settings.items():
            value = _normal(s, values.get(name, s.default))
            self._values[name] = value if valid(s, value) else s.default
        self._overrides = {
            ws: {name: _normal(self._settings[name], v) for name, v in opts.items()}
            for ws, opts in overrides.items() if opts}

    def discard(self) -> None:
        """Discard changes: values, overrides, combos and unbinds as the Settings file has them."""
        self._values = dict(self._saved)
        self._overrides = {ws: dict(opts) for ws, opts in self._saved_overrides.items()}
        self._combos = dict(self._saved_combos)
        self._unbind = self._saved_unbind

    def mark_saved(self) -> None:
        self._saved = dict(self._values)
        self._saved_combos = dict(self._combos)
        self._saved_unbind = self._unbind
        self._overrides = self.overrides()
        self._saved_overrides = self.overrides()

    # ── overrides, by scope ──

    def scopes(self) -> list[Scope]:
        return list(self._overrides)

    def add_scope(self, scope: Scope) -> None:
        _check(scope, new=scope not in self._overrides)
        self._overrides.setdefault(scope, {})

    def override(self, scope: Scope, name: str):
        return self._overrides.get(scope, {}).get(name)

    def set_override(self, scope: Scope, name: str, value) -> None:
        setting = self._settings[name]
        if not setting.per_workspace:
            raise ValueError(f"{name} is global only")
        _check(scope, new=scope not in self._overrides)
        value = _normal(setting, value)
        if not valid(setting, value):
            raise ValueError(f"{name}: {value!r} is not a value it can take")
        self._overrides.setdefault(scope, {})[name] = value

    def clear_override(self, scope: Scope, name: str) -> None:
        self._overrides.get(scope, {}).pop(name, None)

    def applies(self, name: str, monitor: str | None = None, workspace: str | None = None):
        """What applies to the workspace on the monitor, and the scope it comes from (None: global).

        The global value, then (None, workspace), then (monitor, None), then
        (monitor, workspace), later winning, as Hyprland merges the rules.
        """
        found = self._values[name], None
        for scope in ((None, workspace), (monitor, None), (monitor, workspace)):
            if scope != (None, None) and (value := self.override(scope, name)) is not None:
                found = value, scope
        return found

    def overrides(self) -> dict:
        """Scope -> its overrides, for the Settings file: no empty scope."""
        return {scope: dict(opts) for scope, opts in self._overrides.items() if opts}

    # ── what is unsaved ──

    def changed_globals(self) -> set[str]:
        return {name for name, value in self._values.items() if value != self._saved[name]}

    def changed_overrides(self) -> set[tuple[Scope, str]]:
        out = set()
        for scope in self._overrides.keys() | self._saved_overrides.keys():
            now, saved = self._overrides.get(scope, {}), self._saved_overrides.get(scope, {})
            out |= {(scope, name) for name in now.keys() | saved.keys() if now.get(name) != saved.get(name)}
        return out

    def changed(self) -> set[str]:
        """The settings with an unsaved change, globally or in a scope."""
        return self.changed_globals() | {name for _scope, name in self.changed_overrides()}

    def changed_groups(self) -> set[str]:
        return ({self._settings[name].group for name in self.changed()}
                | {self._targets[lua][1].group for lua in self.changed_targets()})

    @property
    def dirty(self) -> bool:
        return bool(self.changed() or self.changed_targets() or self._unbind != self._saved_unbind)

    def text(self, name: str) -> str:
        return text_of(self._values[name])

    # ── binds ────────────────────────────────────────────────────────────

    def combos(self, lua: str) -> tuple[Bind, ...]:
        return self._combos.get(lua, ())

    def binds(self) -> dict:
        """Bind target Lua -> [Bind], for the Settings file."""
        return {lua: list(b) for lua, b in self._combos.items()}

    def saved_combos(self) -> list[str]:
        """The combos the saved Settings file holds, once per bind."""
        return [b.combo for binds in self._saved_combos.values() for b in binds]

    def unbind(self) -> list[str]:
        """The keys import found for the Bind targets, as written: Save unbinds them."""
        return list(self._unbind)

    def add_combo(self, lua: str, text: str) -> Move | None:
        """Add a typed combo to the target, with the target's default options.

        Another target holding the combo loses it (clashes.take); the Move
        returned says which, for undo_move. Binds outside the app don't
        stop it: they are warned about (clashes.doubles).
        """
        target, _ = self._targets[lua]
        combo = parse(text, mouse=bool(target.options.get("mouse")))
        if any(b.combo == combo for b in self.combos(lua)):
            raise ComboError(f"{combo} is already a combo of {target.label}")
        self._combos, move = take(self._combos, lua, Bind(combo, dict(target.options)))
        return move

    def undo_move(self, move: Move) -> None:
        """The Undo toast: both targets back as they were before the move."""
        self._combos = undo(self._combos, move)

    def label(self, lua: str) -> str:
        """A Bind target's label, as the app shows it."""
        return self._targets[lua][0].label

    def remove_combo(self, lua: str, index: int) -> None:
        combos = list(self.combos(lua))
        del combos[index]
        self._put(lua, tuple(combos))

    def set_option(self, lua: str, index: int, name: str, value) -> None:
        """Turn a switch on or off, or set the description ("" for none)."""
        if name in SWITCHES:
            if not isinstance(value, bool):
                raise ValueError(f"{name}: {value!r} is not on or off")
        elif name == DESCRIPTION:
            if not isinstance(value, str):
                raise ValueError(f"{name}: {value!r} is not text")
        elif name in FIXED:
            raise ValueError(f"{name} is fixed by the Bind target")
        else:
            raise ValueError(f"{name} is kept as it was read and can't be changed here")
        combos = list(self.combos(lua))
        options = dict(combos[index].options)
        if value in (False, ""):
            options.pop(name, None)
        else:
            options[name] = value
        combos[index] = Bind(combos[index].combo, options)
        self._put(lua, tuple(combos))

    def changed_targets(self) -> set[str]:
        return {lua for lua in self._combos.keys() | self._saved_combos.keys()
                if self.combos(lua) != self._saved_combos.get(lua, ())}

    def keys_text(self, dispatcher: Dispatcher) -> str:
        """A dispatcher's list row: its combos, or "no keys"."""
        combos = [b.combo for t in dispatcher.targets for b in self.combos(t.lua)]
        return ", ".join(combos) if combos else "no keys"

    def _put(self, lua: str, combos: tuple) -> None:
        if combos:
            self._combos[lua] = combos
        else:
            self._combos.pop(lua, None)


def numbered(workspace: str) -> bool:
    """A positive workspace number, the only workspace a Monitor workspace override takes."""
    return re.fullmatch(r"[1-9][0-9]*", workspace) is not None


def _check(scope: Scope, new: bool = True) -> None:
    """ValueError unless the scope can be written as a Hyprland workspace rule.

    A new Workspace override can't hold an m[…] selector: that is a monitor's
    rule, picked in the monitor selector. One a saved file already has stays.
    """
    monitor, workspace = scope
    if monitor is None and workspace is None:
        raise ValueError("an override needs a monitor or a workspace")
    if monitor is not None and not monitor.strip():
        raise ValueError("a monitor needs a description")
    if monitor is not None and workspace is not None:
        # Written as r[N-N] m[desc:…]: Hyprland can't combine name: with m[...].
        if not numbered(workspace):
            raise ValueError(f"a Monitor workspace override needs a numbered workspace, not {workspace!r}: "
                             "Hyprland can't match a named workspace on one monitor. "
                             "Give it a Workspace override under All monitors instead")
    elif workspace is not None and not workspace.strip():
        raise ValueError("a workspace needs a name or number")
    elif workspace is not None and new and "m[" in workspace:
        raise ValueError(f"a Workspace override can't hold a monitor rule like {workspace!r}: "
                         "pick the monitor in the monitor selector at the left of the header bar instead")


def _normal(setting, value):
    """A fraction rounded to PLACES, so values from a control and the file compare equal."""
    if setting.kind == "fraction" and not isinstance(value, bool) and isinstance(value, (int, float)):
        return round(float(value), PLACES)
    return value


def text_of(value) -> str:
    """A value as the app shows it: 0.25, Unlimited, Left, on."""
    if isinstance(value, bool):
        return "on" if value else "off"
    if value == "unlimited":
        return "Unlimited"
    if isinstance(value, str):
        return value.capitalize()
    return f"{value:g}"
