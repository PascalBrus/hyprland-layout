"""The Settings app's in-memory state: the global values and what is unsaved.

    m = Model(cat, saved)      # saved: the values the Settings file sets
    m.set("left_width", 0.3)   # ValueError if the setting can't take it
    m.dirty, m.changed(), m.changed_groups()
    m.revert("left_width")     # back to the saved value
    m.mark_saved()             # after Save wrote m.values()

A value differs from its saved one or it doesn't: changing a value back
makes it clean again.
"""

from catalogue import Catalogue, valid

# Fractions are kept to this many places, so 0.1 + 0.15 from a control
# equals a typed 0.25.
PLACES = 4


class Model:
    def __init__(self, cat: Catalogue, saved: dict):
        self._settings = {s.name: s for s in cat.settings}
        self._saved = {name: _normal(s, saved.get(name, s.default)) for name, s in self._settings.items()}
        self._values = dict(self._saved)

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

    def mark_saved(self) -> None:
        self._saved = dict(self._values)

    def changed(self) -> set[str]:
        return {name for name, value in self._values.items() if value != self._saved[name]}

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
