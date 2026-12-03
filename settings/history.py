"""The Settings file's history (#98): before each Save that changes the file,
the file is copied to `<state>/history/<YYYYmmdd-HHMMSS>[-n]`. The last KEEP
copies stay.

    history = History(config_locate.state_dir(os.environ) / "history")
    history.keep(text)          # the file as it was before a Save
    history.versions()          # [Version], newest first
"""

import re
import time
from dataclasses import dataclass
from pathlib import Path

KEEP = 10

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

    def _paths(self) -> list[Path]:
        """The copies, newest first."""
        return [p for *_key, p in sorted(self._found(), reverse=True)]

    def _found(self) -> list[tuple[str, int, Path]]:
        try:
            return [(m[1], int(m[2] or 0), p) for p in self.folder.iterdir() if (m := _NAME.match(p.name))]
        except OSError:
            return []
