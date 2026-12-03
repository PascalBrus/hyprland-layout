"""The Settings file's history (#98): before each Save that changes the file,
the file is copied to `<state>/history/<YYYYmmdd-HHMMSS>[-n]`. The last KEEP
copies stay.

    history = History(config_locate.state_dir(os.environ) / "history")
    history.keep(text)          # the file as it was before a Save
    history.versions()          # [Version], newest first
    history.saves(cat, now)     # [(Version, what the Save after it changed)]
    changes(cat, before, after) # "Left width 0.3 → 0.25, Focus left keys"
    model.take(*parsed(cat, text))  # a version back as unsaved changes
"""

import re
import time
from dataclasses import dataclass
from pathlib import Path

import settings_file
from catalogue import Catalogue
from model import Model, text_of

KEEP = 10
SHOWN = 3  # changes named in a summary; the rest are counted

_NAME = re.compile(r"(\d{8}-\d{6})(?:-(\d+))?$")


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
        stamp = time.strftime("%Y%m%d-%H%M%S", now or time.localtime())
        # After the newest copy of that second, never a name rotation freed.
        taken = [n for when, n, _p in self._found() if when == stamp]
        path = self.folder / (f"{stamp}-{max(taken) + 1}" if taken else stamp)
        path.write_text(text)
        for old in self._paths()[KEEP:]:
            old.unlink()
        return path

    def versions(self) -> list[Version]:
        out = []
        for path in self._paths():
            try:
                out.append(Version(path, _NAME.match(path.name)[1], path.read_text()))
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
            return [(m[1], int(m[2] or 0), p) for p in self.folder.iterdir() if (m := _NAME.match(p.name))]
        except OSError:
            return []


def parsed(cat: Catalogue, text: str) -> tuple:
    """A Settings file as Model takes it: values, overrides, binds, the keys it unbinds."""
    return (settings_file.read(cat, text), settings_file.read_overrides(cat, text),
            settings_file.read_binds(cat, text), settings_file.read_unbinds(text))


def changes(cat: Catalogue, before: str, after: str) -> str:
    """What going from the file `before` to `after` changed, in the app's labels."""
    m = Model(cat, *parsed(cat, before))
    m.take(*parsed(cat, after))
    changed, overrides, targets = m.changed_globals(), m.changed_overrides(), m.changed_targets()
    old = Model(cat, *parsed(cat, before))
    said = [f"{s.label} {text_of(old.value(s.name))} → {text_of(m.value(s.name))}"
            for s in cat.settings if s.name in changed]
    said += [f"{s.label} on workspace {ws}" for ws in dict.fromkeys(w for w, _n in sorted(overrides))
             for s in cat.settings if (ws, s.name) in overrides]
    said += [f"{t.label} keys" for d in cat.dispatchers for t in d.targets if t.lua in targets]
    if not said:
        return "No setting changed"
    more = len(said) - SHOWN
    return ", ".join(said[:SHOWN]) + (f" and {more} more" if more > 0 else "")
