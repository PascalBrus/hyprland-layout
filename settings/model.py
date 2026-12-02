"""The Settings app's in-memory state: the global values, the per-workspace
overrides, and what is unsaved.

    m = Model(cat, saved, saved_overrides)  # what the Settings file sets
    m.set("left_width", 0.3)   # ValueError if the setting can't take it
    m.dirty, m.changed(), m.changed_groups()
    m.revert("left_width")     # the global value back to the saved one
    m.mark_saved()             # after Save wrote m.values() and m.overrides()
    m.take(values, overrides)  # start again from an import, as unsaved changes

    m.add_workspace("name:web")              # the user's exact string
    m.set_override("2", "left_rows", 0)      # ValueError if global only
    m.override("2", "left_rows")             # 0, or None: follows global
    m.clear_override("2", "left_rows")       # back to global
    m.workspaces(), m.overrides(), m.changed_overrides()

A value differs from its saved one or it doesn't: changing a value back
makes it clean again. A workspace stays listed until Save, even with no
overrides left; Save drops it.
"""

from catalogue import Catalogue, valid

# Fractions are kept to this many places, so 0.1 + 0.15 from a control
# equals a typed 0.25.
PLACES = 4


class Model:
    def __init__(self, cat: Catalogue, saved: dict, saved_overrides: dict | None = None):
        self._settings = {s.name: s for s in cat.settings}
        self._saved = {name: _normal(s, saved.get(name, s.default)) for name, s in self._settings.items()}
        self._values = dict(self._saved)
        self._saved_overrides = {
            ws: {name: _normal(self._settings[name], v) for name, v in opts.items()}
            for ws, opts in (saved_overrides or {}).items() if opts}
        self._overrides = {ws: dict(opts) for ws, opts in self._saved_overrides.items()}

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

    def take(self, values: dict, overrides: dict) -> None:
        """Start again from an import: its values (the default where it has none) and its overrides.

        The saved state stays, so whatever differs from the Settings file is
        an unsaved change. A value a setting can't take gives the default.
        """
        self._values = {}
        for name, s in self._settings.items():
            value = _normal(s, values.get(name, s.default))
            self._values[name] = value if valid(s, value) else s.default
        self._overrides = {
            ws: {name: _normal(self._settings[name], v) for name, v in opts.items()}
            for ws, opts in overrides.items() if opts}

    def mark_saved(self) -> None:
        self._saved = dict(self._values)
        self._overrides = self.overrides()
        self._saved_overrides = self.overrides()

    # ── per-workspace overrides ──

    def workspaces(self) -> list[str]:
        return list(self._overrides)

    def add_workspace(self, workspace: str) -> None:
        if not workspace.strip():
            raise ValueError("a workspace needs a name or number")
        self._overrides.setdefault(workspace, {})

    def override(self, workspace: str, name: str):
        return self._overrides.get(workspace, {}).get(name)

    def set_override(self, workspace: str, name: str, value) -> None:
        setting = self._settings[name]
        if not setting.per_workspace:
            raise ValueError(f"{name} is global only")
        value = _normal(setting, value)
        if not valid(setting, value):
            raise ValueError(f"{name}: {value!r} is not a value it can take")
        self._overrides.setdefault(workspace, {})[name] = value

    def clear_override(self, workspace: str, name: str) -> None:
        self._overrides.get(workspace, {}).pop(name, None)

    def overrides(self) -> dict:
        """Workspace -> its overrides, for the Settings file: no empty workspace."""
        return {ws: dict(opts) for ws, opts in self._overrides.items() if opts}

    # ── what is unsaved ──

    def changed_globals(self) -> set[str]:
        return {name for name, value in self._values.items() if value != self._saved[name]}

    def changed_overrides(self) -> set[tuple[str, str]]:
        out = set()
        for ws in self._overrides.keys() | self._saved_overrides.keys():
            now, saved = self._overrides.get(ws, {}), self._saved_overrides.get(ws, {})
            out |= {(ws, name) for name in now.keys() | saved.keys() if now.get(name) != saved.get(name)}
        return out

    def changed(self) -> set[str]:
        """The settings with an unsaved change, globally or on a workspace."""
        return self.changed_globals() | {name for _ws, name in self.changed_overrides()}

    def changed_groups(self) -> set[str]:
        return {self._settings[name].group for name in self.changed()}

    @property
    def dirty(self) -> bool:
        return bool(self.changed())

    def text(self, name: str) -> str:
        return text_of(self._values[name])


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
