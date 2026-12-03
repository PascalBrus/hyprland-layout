"""Which settings the running threecol build has, with a faked hypr (#101)."""

from catalogue import load
from detect import Detected, detect

CAT = load()
EVERY = {s.name for s in CAT.settings}


class FakeHypr:
    """Hyprland as detection asks it: running, plugin list, getoption."""

    def __init__(self, running=True, loaded=True, lacks=(), listed=True):
        self.up, self.loaded, self.lacks, self.listed = running, loaded, set(lacks), listed
        self.asked = []  # the options asked for
        self.hyprpm_asked = False

    def running(self):
        return self.up

    def threecol_loaded(self):
        return self.up and self.loaded

    def threecol_listed(self):
        self.hyprpm_asked = True
        return self.listed

    def option(self, name):
        self.asked.append(name)
        if not self.up or not self.loaded or name in self.lacks:
            return None  # "no such option"
        return 1


def test_an_option_the_build_lacks_is_missing():
    found = detect(CAT, FakeHypr(lacks={"step", "wrap.cycle_next"}))

    assert found == Detected(running=True, loaded=True, missing=frozenset({"step", "wrap.cycle_next"}))


def test_a_build_with_every_option_misses_none():
    hypr = FakeHypr()

    assert detect(CAT, hypr).missing == frozenset()
    assert set(hypr.asked) == EVERY  # each setting is asked for


def test_threecol_not_loaded_greys_nothing_out():
    found = detect(CAT, FakeHypr(loaded=False))

    assert found == Detected(running=True, loaded=False, missing=frozenset())


def test_hyprland_down_greys_nothing_out_and_asks_for_no_option():
    hypr = FakeHypr(running=False)

    assert detect(CAT, hypr) == Detected(running=False, loaded=False, missing=frozenset())
    assert hypr.asked == []


def test_the_commented_out_settings_follow_the_build_when_it_is_known():
    found = detect(CAT, FakeHypr(lacks={"step"}))

    assert found.commented({"wrap.swap"}) == {"step"}  # wrap.swap is back: written as a setting again


def test_the_commented_out_settings_stay_as_the_file_has_them_when_the_build_is_unknown():
    file_has = {"step", "wrap.swap"}

    assert detect(CAT, FakeHypr(loaded=False)).commented(file_has) == file_has
    assert detect(CAT, FakeHypr(running=False)).commented(file_has) == file_has


# ---- the plugin gone (#120) ----

def test_threecol_neither_loaded_nor_in_hyprpm_list_is_gone():
    assert detect(CAT, FakeHypr(loaded=False, listed=False)).gone


def test_threecol_in_hyprpm_list_but_not_loaded_isnt_gone():
    assert not detect(CAT, FakeHypr(loaded=False, listed=True)).gone


def test_with_hyprland_down_threecol_isnt_gone_and_hyprpm_isnt_asked():
    hypr = FakeHypr(running=False, listed=False)  # or hyprpm isn't there: nothing says threecol was removed

    assert not detect(CAT, hypr).gone
    assert not hypr.hyprpm_asked


def test_a_loaded_threecol_isnt_gone_and_hyprpm_isnt_asked():
    hypr = FakeHypr(listed=False)  # loaded by hand, say, from a build of its own

    assert not detect(CAT, hypr).gone
    assert not hypr.hyprpm_asked


def test_without_an_answer_from_hyprpm_threecol_isnt_gone():
    assert not detect(CAT, FakeHypr(loaded=False, listed=None)).gone  # no hyprpm, or it failed


def test_what_the_build_lacks_is_counted_in_words():
    assert detect(CAT, FakeHypr(lacks={"step"})).lacking() == "1 setting needs a newer threecol"
    assert detect(CAT, FakeHypr(lacks={"step", "wrap.swap"})).lacking(still=True) == (
        "2 settings still need a newer threecol")
