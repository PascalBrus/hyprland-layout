"""Sorting Hyprland's config errors after a Save (#98).

    before = errors.listed(reply)       # hyprctl -j configerrors, read before Save
    found = errors.sort(before, after, path)  # path: the Settings file
    found.settings_file, found.red()    # red banner: from the Settings file, with its line numbers
    found.elsewhere, found.yellow()     # yellow banner: new since Save, from the user's files
    found.old                           # there before Save: only the menu item

An entry names its file as Lua does: `<path>:<line>: …`, the path cut to
`...<its end>` when long, sometimes after `require("<module>"): `. A syntax
error in a required file comes as two entries, both naming the file.
"""

import re
from dataclasses import dataclass
from pathlib import Path


def listed(reply) -> list[str]:
    """The entries of a `hyprctl -j configerrors` reply. No errors is `[""]`; no answer is none."""
    if not isinstance(reply, list):
        return []
    return [e for e in reply if isinstance(e, str) and e]


@dataclass(frozen=True)
class Sorted:
    """The errors after a Save. settings_file: every entry naming the Settings
    file, which Save wrote whole, so they are the Save's even when the last
    file had one too. elsewhere: new since Save, in other files. old: in
    other files, and there before Save."""

    settings_file: tuple = ()
    elsewhere: tuple = ()
    old: tuple = ()
    lines: tuple = ()  # the Settings file's line numbers in settings_file, in order

    def red(self) -> str:
        """The red banner's title: what Save caused in the Settings file."""
        count = len(self.lines) or len(self.settings_file)
        at = ", ".join(str(n) for n in self.lines)
        return (f"Save caused {count} error{'' if count == 1 else 's'} in the Settings file"
                + (f" (line{'' if len(self.lines) == 1 else 's'} {at})" if at else ""))

    def yellow(self) -> str:
        """The yellow banner's title: the new errors elsewhere, by file:line."""
        return "New errors in your config since Save: " + ", ".join(places(self.elsewhere))


# A file Lua names, cut to "...<its end>" or whole, and the line after it.
_PLACE = re.compile(r"(\.\.\.)?([^\s'\"]+\.lua)(?::(\d+))?")


def _names(entry: str, path: Path) -> list:
    """The line numbers (None for none) at which `entry` names `path`."""
    whole = {str(path), str(path.resolve())}
    found = []
    for m in _PLACE.finditer(entry):
        cut, file, line = m.groups()
        if (any(w.endswith(file) for w in whole) if cut else file in whole):
            found.append(int(line) if line else None)
    return found


def sort(before: list[str], after: list[str], path: Path) -> Sorted:
    """Sort `after` (read once Hyprland reloaded) against `before` (read before Save writing `path`)."""
    mine, elsewhere, old, lines = [], [], [], set()
    for entry in after:
        names = _names(entry, path)
        if names:
            mine.append(entry)
            lines.update(n for n in names if n is not None)
        elif entry in before:
            old.append(entry)
        else:
            elsewhere.append(entry)
    return Sorted(tuple(mine), tuple(elsewhere), tuple(old), tuple(sorted(lines)))


def places(entries) -> list[str]:
    """Each entry's first `file:line`, as Hyprland wrote it; the whole entry when it names none."""
    found = []
    for entry in entries:
        m = next((m for m in _PLACE.finditer(entry) if m.group(3)), None)
        found.append(m.group(0) if m else entry)
    return found
