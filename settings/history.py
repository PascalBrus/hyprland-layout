"""The Settings file's history (#98): before each Save that changes the file,
the file is copied to `<state>/history/<YYYYmmdd-HHMMSS>[-n]`. The last KEEP
copies stay.

    history = History(config_locate.state_dir(os.environ) / "history")
    history.keep(text)          # the file as it was before a Save
    history.versions()          # [Version], newest first
    history.saves(cat, now)     # [(Version, what the Save after it changed)]
    changes(cat, before, after) # "Left width 0.3 → 0.25, Focus left keys"
    stamp()                     # "20261203-100005": history and backup names end in one
    stamp_of(path.name)         # that stamp back, or None
    shown(stamp)                # "3 Dec 2026, 10:00:05"
    model.take(*parsed(cat, text))  # a version back as unsaved changes
"""

import re
import time
from dataclasses import dataclass
from pathlib import Path

import settings_file
from catalogue import Catalogue
from model import Model, text_of
from scope import MONITOR, WORKSPACE, Scope

KEEP = 10
SHOWN = 3  # changes named in a summary; the rest are counted

FORMAT = "%Y%m%d-%H%M%S"
_STAMP = re.compile(r"(\d{8}-\d{6})(?:-(\d+))?$")  # a name's end: the stamp, and -n after a second's first


def stamp(now: time.struct_time | None = None) -> str:
    return time.strftime(FORMAT, now or time.localtime())


def stamp_of(name: str) -> str | None:
    """The stamp a history or backup name ends in; None if it ends in none."""
    m = _STAMP.search(name)
    return m[1] if m else None


def shown(stamp: str) -> str:
    """A stamp as "3 Dec 2026, 10:00:05"; as it is when it isn't one."""
    try:
        return time.strftime("%-d %b %Y, %H:%M:%S", time.strptime(stamp, FORMAT))
    except ValueError:
        return stamp


@dataclass(frozen=True)
class Version:
    path: Path
    when: str  # YYYYmmdd-HHMMSS: the Save that replaced it
    text: str


class History:
    def __init__(self, folder: Path):
        self.folder = Path(folder)

    def keep(self, text: str, now: time.struct_time | None = None) -> Path:
        """Copy `text` in, then drop all but the newest KEEP copies."""
        self.folder.mkdir(parents=True, exist_ok=True)
        at = stamp(now)
        # After the newest copy of that second, never a name rotation freed.
        taken = [n for when, n, _p in self._found() if when == at]
        path = self.folder / (f"{at}-{max(taken) + 1}" if taken else at)
        path.write_text(text)
        for old in self._paths()[KEEP:]:
            old.unlink()
        return path

    def versions(self) -> list[Version]:
        out = []
        for path in self._paths():
            try:
                out.append(Version(path, stamp_of(path.name), path.read_text()))
            except (OSError, UnicodeDecodeError):
                continue
        return out

    def saves(self, cat: Catalogue, now: str) -> list[tuple[Version, str]]:
        """Each kept version with what the Save that replaced it changed; `now` is the file today."""
        versions = self.versions()
        after = [now] + [v.text for v in versions]
        return [(v, changes(cat, v.text, newer)) for v, newer in zip(versions, after)]

    def _paths(self) -> list[Path]:
        """The copies, newest first."""
        return [p for *_key, p in sorted(self._found(), reverse=True)]

    def _found(self) -> list[tuple[str, int, Path]]:
        try:
            return [(m[1], int(m[2] or 0), p) for p in self.folder.iterdir() if (m := _STAMP.fullmatch(p.name))]
        except OSError:
            return []


def parsed(cat: Catalogue, text: str) -> tuple:
    """A Settings file as Model takes it: values, overrides, binds, the keys it unbinds."""
    return (settings_file.read(cat, text), settings_file.read_overrides(cat, text),
            settings_file.read_binds(cat, text), settings_file.read_unbinds(text))


def changes(cat: Catalogue, before: str, after: str) -> str:
    """What going from the file `before` to `after` changed, in the app's labels."""
    m = Model(cat, *parsed(cat, before))
    old = m.values()
    m.take(*parsed(cat, after))
    changed, overrides, targets = m.changed_globals(), m.changed_overrides(), m.changed_targets()
    said = [f"{s.label} {text_of(old[s.name])} → {text_of(m.value(s.name))}"
            for s in cat.settings if s.name in changed]
    scopes = sorted({scope for scope, _n in overrides}, key=lambda s: (s[0] or "", s[1] or ""))
    said += [f"{s.label} on {_where(scope)}" for scope in scopes
             for s in cat.settings if (scope, s.name) in overrides]
    said += [f"{t.label} keys" for d in cat.dispatchers for t in d.targets if t.lua in targets]
    if not said:
        return "No setting changed"
    more = len(said) - SHOWN
    return ", ".join(said[:SHOWN]) + (f" and {more} more" if more > 0 else "")


def _where(scope) -> str:
    """The scope as a change names it: "workspace 2", "monitor BOE 0x0BCA",
    "workspace 2 on monitor BOE 0x0BCA"."""
    scope = Scope(*scope)
    if scope.kind == WORKSPACE:
        return f"workspace {scope.workspace}"
    if scope.kind == MONITOR:
        return f"monitor {scope.monitor}"
    return f"workspace {scope.workspace} on monitor {scope.monitor}"
