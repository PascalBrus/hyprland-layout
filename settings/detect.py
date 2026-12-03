"""Which settings the running threecol build has (#101).

    found = detect(cat, hypr)    # anything with running(), threecol_loaded(), threecol_listed() and option(),
                                 # such as hypr.py
    found.running, found.loaded  # Hyprland answers; threecol is in its plugin list
    found.gone                   # threecol neither loaded nor in hyprpm list: the app offers to uninstall
    found.missing                # the settings the build lacks: greyed out in the app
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
    listed: bool = True  # in hyprpm list; asked only when threecol isn't loaded

    @property
    def gone(self) -> bool:
        return not self.loaded and not self.listed

    def commented(self, file_has) -> set:
        """What Save writes as commented-out lines; `file_has`: those the Settings file has now."""
        return set(self.missing) if self.loaded else set(file_has)


def detect(cat: Catalogue, hypr) -> Detected:
    if not hypr.running():
        return Detected(running=False, loaded=False, listed=hypr.threecol_listed())
    if not hypr.threecol_loaded():
        return Detected(running=True, loaded=False, listed=hypr.threecol_listed())
    return Detected(running=True, loaded=True,
                    missing=frozenset(s.name for s in cat.settings if hypr.option(s.name) is None))
