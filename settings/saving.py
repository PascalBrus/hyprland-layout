"""The Save flow (#98): write the Settings file in place, wait for Hyprland's
reload, and sort the errors it lists then.

    flow = Saving(hypr, history)     # hypr: anything with running(), autoreload(), config_errors()
    toast = flow.save(path, text)    # OSError if it can't be written
    flow.waiting                     # Waiting.RELOAD: the app waits TIMEOUT s for configreloaded
    toast = flow.reloaded()          # on each configreloaded (socket2)
    toast = flow.timed_out()         # TIMEOUT s after a Save that's still Waiting.RELOAD
    toast = flow.unloaded()          # right after Save, when no require loads the file
    outside_edit(disk, known, dirty) # the Settings file changed on disk: Outside.RELOAD, Outside.ASK or None

Each returns the toast to show, or None. Every Save gets one toast, which
carries Undo Save, errors or not. The app reads the rest from the flow:
`found` (errors.Sorted) for the banners, `errors` for the menu item.

The file is written in place, never via temp-and-rename, which may not
trigger a reload, and the app never calls `hyprctl eval`, which wipes the
error list.
"""

from enum import Enum
from pathlib import Path

import errors
from config_locate import write_in_place

TIMEOUT = 3  # seconds to wait for configreloaded with autoreload on


class Waiting(Enum):
    """What Hyprland is to do with the last Save."""
    RELOAD = "reload"  # reload within TIMEOUT s
    LATE = "late"  # it didn't: a later reload still sorts, without a toast
    APPLY = "apply"  # once the user reloads: autoreload is off


class Outside(Enum):
    """What the app does with an edit made outside it."""
    RELOAD = "reload"  # take the file quietly
    ASK = "ask"  # offer Reload / Keep mine


class Saving:
    def __init__(self, hypr, history=None):
        self.hypr = hypr
        self.history = history  # a history.History: the file before each Save that changes it
        self.autoreload = hypr.autoreload()  # misc.disable_autoreload is off
        self.errors = hypr.config_errors()  # Hyprland's list now: the menu item
        self.waiting: Waiting | None = None  # None: nothing to wait for
        self.found = errors.Sorted()
        self._before = []  # the errors read at the first Save Hyprland hasn't reloaded since
        self._path = None
        self.previous = None  # the file the last Save replaced; None if it made the file
        self._said_unloaded = False  # unloaded() said its toast for the last Save

    @property
    def unapplied(self) -> bool:
        """Saved with autoreload off, and Hyprland hasn't reloaded since: no close dialog for this."""
        return self.waiting == Waiting.APPLY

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
            write_in_place(path, text)
        except OSError:
            if old is not None:
                try:
                    write_in_place(path, old)
                except OSError:
                    pass
            raise
        self.previous, self._path = old, path
        self._said_unloaded = False
        if not running:
            self.waiting = None
            return "Saved. Takes effect the next time Hyprland starts"
        if not self.autoreload:
            self.waiting = Waiting.APPLY
            return "Saved, not applied yet"
        self.waiting = Waiting.RELOAD
        return None

    def reloaded(self) -> str | None:
        self.autoreload = self.hypr.autoreload()
        self.errors = self.hypr.config_errors()
        if self.waiting is None:
            return None
        self.found = errors.sort(self._before, self.errors, self._path)
        late, self.waiting = self.waiting == Waiting.LATE, None
        if late:
            return None  # timed_out said it
        if self.found.settings_file:
            return "Saved, but Hyprland lists errors in the Settings file"
        if self.found.elsewhere:
            return "Saved, but Hyprland lists new errors in your config"
        return "Saved"

    def unloaded(self) -> str | None:
        """No require loads the Settings file just saved: no reload comes until the line is there.

        It stays Waiting.RELOAD, so the reload that adding the line brings still sorts.
        None after a Save that made the file (the consent dialog asks for
        the line) or that said its toast already.
        """
        if self.waiting != Waiting.RELOAD or self.previous is None or self._said_unloaded:
            return None
        self._said_unloaded = True
        return "Saved, but your config doesn't load the Settings file yet"

    def timed_out(self) -> str | None:
        """No configreloaded within TIMEOUT s; a later one still sorts the errors."""
        if self.waiting != Waiting.RELOAD:
            return None
        self.waiting = Waiting.LATE
        return "Saved, but Hyprland didn't confirm a reload"

    def restore(self) -> str | None:
        """Restore previous save: write the file the last Save replaced back, through the same flow."""
        path, text = self._path, self.previous
        if text is None:
            return None
        toast = self.save(path, text)
        self.previous = None  # not the file that failed again
        return toast


def outside_edit(disk: str | None, known: str | None, dirty: bool) -> Outside | None:
    """What the app does when the file on disk reads `disk` and it last knew `known`.

    RELOAD takes the file quietly; ASK offers Reload / Keep mine, since
    reloading would throw unsaved changes away. The app's own writes read
    back as `known`, and a file removed or unreadable (None) is left alone:
    Save writes it again.
    """
    if disk is None or disk == known:
        return None
    return Outside.ASK if dirty else Outside.RELOAD
