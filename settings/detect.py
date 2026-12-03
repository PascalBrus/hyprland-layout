"""Which settings the running threecol build has (#101).

    found = detect(cat, hypr)    # anything with running(), threecol_loaded(), threecol_listed() and option(),
                                 # such as hypr.py
    found.running, found.loaded  # Hyprland answers; threecol is in its plugin list
    found.gone                   # Hyprland runs without threecol, and hyprpm list doesn't name it: the app
                                 # offers to uninstall
    found.missing                # the settings the build lacks: greyed out in the app
    found.lacking()              # "2 settings need a newer threecol"
    found.commented(file_has)    # the settings Save writes as commented-out lines

A setting is missing when `hyprctl getoption plugin:threecol:<name>` says
"no such option". With threecol not loaded, or Hyprland not running, no
build can be asked: nothing is missing and the Catalogue is the truth, and
Save keeps commented out what the file already has commented out.
Dispatchers aren't detected: an unknown one does nothing. The app runs this
on start, after each reload and from Check again; it never polls.
"""

from dataclasses import dataclass

from catalogue import Catalogue


@dataclass(frozen=True)
class Detected:
    running: bool
    loaded: bool
    missing: frozenset = frozenset()
    listed: bool | None = True  # in hyprpm list; asked only when Hyprland runs without threecol, None: no answer

    @property
    def gone(self) -> bool:
        """Removed, as far as can be told: Hyprland runs without it, and hyprpm says it hasn't got it."""
        return self.running and not self.loaded and self.listed is False

    def lacking(self, still: bool = False) -> str:
        """"2 settings need a newer threecol", for the count by Save and Check again's toast."""
        n = len(self.missing)
        need = "still " * still + ("needs" if n == 1 else "need")
        return f"{n} setting{'' if n == 1 else 's'} {need} a newer threecol"

    def commented(self, file_has) -> set:
        """What Save writes as commented-out lines; `file_has`: those the Settings file has now."""
        return set(self.missing) if self.loaded else set(file_has)


def detect(cat: Catalogue, hypr) -> Detected:
    if not hypr.running():
        return Detected(running=False, loaded=False)
    if not hypr.threecol_loaded():
        return Detected(running=True, loaded=False, listed=hypr.threecol_listed())
    return Detected(running=True, loaded=True,
                    missing=frozenset(s.name for s in cat.settings if hypr.option(s.name) is None))
