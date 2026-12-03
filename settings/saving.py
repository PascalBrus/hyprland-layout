"""The Save flow (#98): write the Settings file in place, wait for Hyprland's
reload, and sort the errors it lists then.

    flow = Saving(hypr, history)     # hypr: anything with running(), autoreload(), config_errors()
    toast = flow.save(path, text)    # OSError if it can't be written
    flow.waiting                     # "reload": the app waits TIMEOUT s for configreloaded
    toast = flow.reloaded()          # on each configreloaded (socket2)
    toast = flow.timed_out()         # TIMEOUT s after a Save that's still "reload"
    outside_edit(disk, known, dirty) # the Settings file changed on disk: "reload", "ask" or None

Each returns the toast to show, or None. The app reads the rest from the
flow: `found` (errors.Sorted) for the banners, `errors` for the menu item.

The file is written in place, never via temp-and-rename, which may not
trigger a reload, and the app never calls `hyprctl eval`, which wipes the
error list.
"""

from pathlib import Path

import errors

TIMEOUT = 3  # seconds to wait for configreloaded with autoreload on


class Saving:
    def __init__(self, hypr, history=None):
        self.hypr = hypr
        self.history = history  # a history.History: the file before each Save that changes it
        self.autoreload = hypr.autoreload()  # misc.disable_autoreload is off
        self.errors = hypr.config_errors()  # Hyprland's list now: the menu item
        # What Hyprland is to do with the last Save: "reload" within TIMEOUT s,
        # "late" (it didn't), "apply" once the user reloads (autoreload off), or None.
        self.waiting = None
        self.found = errors.Sorted()
        self._before = []  # the errors read at the first Save Hyprland hasn't reloaded since
        self._path = None
        self.previous = None  # the file the last Save replaced; None if it made the file

    @property
    def unapplied(self) -> bool:
        """Saved with autoreload off, and Hyprland hasn't reloaded since: no close dialog for this."""
        return self.waiting == "apply"

    def save(self, path: Path, text: str) -> str | None:
        """Write `text` to `path` in place. OSError if it can't, with the old file put back as far as that works."""
        running = self.hypr.running()
        if running and self.waiting is None:
            self._before = self.hypr.config_errors()
        try:
            old = path.read_text()
        except (OSError, UnicodeDecodeError):
            old = None
        path.parent.mkdir(parents=True, exist_ok=True)
        if self.history is not None and old is not None and old != text:
            self.history.keep(old)
        try:
            _write(path, text)
        except OSError:
            if old is not None:
                try:
                    _write(path, old)
                except OSError:
                    pass
            raise
        self.previous, self._path = old, path
        if not running:
            self.waiting = None
            return "Saved. Takes effect the next time Hyprland starts"
        if not self.autoreload:
            self.waiting = "apply"
            return "Saved, not applied yet"
        self.waiting = "reload"
        return None

    def reloaded(self) -> str | None:
        self.autoreload = self.hypr.autoreload()
        self.errors = self.hypr.config_errors()
        if self.waiting is None:
            return None
        self.found = errors.sort(self._before, self.errors, self._path)
        late, self.waiting = self.waiting == "late", None
        return None if late or self.found.settings_file or self.found.elsewhere else "Saved"

    def timed_out(self) -> str | None:
        """No configreloaded within TIMEOUT s; a later one still sorts the errors."""
        if self.waiting != "reload":
            return None
        self.waiting = "late"
        return "Saved, but Hyprland didn't confirm a reload"

    def restore(self) -> str | None:
        """Restore previous save: write the file the last Save replaced back, through the same flow."""
        path, text = self._path, self.previous
        if text is None:
            return None
        toast = self.save(path, text)
        self.previous = None  # not the file that failed again
        return toast


def outside_edit(disk: str | None, known: str | None, dirty: bool) -> str | None:
    """What the app does when the file on disk reads `disk` and it last knew `known`.

    "reload" takes the file quietly; "ask" offers Reload / Keep mine, since
    reloading would throw unsaved changes away. The app's own writes read
    back as `known`, and a file removed or unreadable (None) is left alone:
    Save writes it again.
    """
    if disk is None or disk == known:
        return None
    return "ask" if dirty else "reload"


def _write(path: Path, text: str) -> None:
    # In place, never temp-and-rename: Hyprland watches this file (#98).
    with open(path, "w") as f:
        f.write(text)
