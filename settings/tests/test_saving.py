"""The Save flow with a faked hypr: what Save says, and when (#98)."""

from history import History
from saving import Outside, Saving, Waiting, outside_edit


class FakeHypr:
    """Hyprland as the Save flow asks it: running, autoreload, configerrors."""

    def __init__(self, path, running=True, autoreload=True, errors=()):
        self.path = path
        self.up = running
        self.reloads = autoreload
        self.errors = list(errors)
        self.read_while = []  # the Settings file's text at each configerrors read

    def running(self):
        return self.up

    def autoreload(self):
        return self.reloads

    def config_errors(self):
        self.read_while.append(self.path.read_text() if self.path.exists() else None)
        return list(self.errors)


def test_saved_once_hyprland_reloads(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    path.write_text("old\n")
    hypr = FakeHypr(path)
    flow = Saving(hypr)

    assert flow.save(path, "new\n") is None  # nothing to say before the reload
    assert path.read_text() == "new\n"
    assert flow.waiting == Waiting.RELOAD
    assert flow.reloaded() == "Saved"
    assert flow.waiting is None
    assert hypr.read_while[-2:] == ["old\n", "new\n"]  # the errors before Save were read before writing


MINE = "/home/me/.config/hypr/hyprland.lua:22: unknown config key 'general.nonsense'"
MY_BINDS = 'require("binds"): .../me/.config/hypr/binds.lua:3: attempt to call a nil value'


def test_errors_the_reload_brought_are_sorted_and_the_toast_names_them(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    hypr = FakeHypr(path, errors=[MINE])
    flow = Saving(hypr)

    flow.save(path, "new\n")
    bad = f"{path}:2: unknown config key 'plugin.threecol.bogus'"
    hypr.errors = [MINE, bad, MY_BINDS]

    # One toast for every Save, which carries Undo Save; the banners say the rest.
    assert flow.reloaded() == "Saved, but Hyprland lists errors in the Settings file"
    assert flow.found.settings_file == (bad,)
    assert flow.found.lines == (2,)
    assert flow.found.elsewhere == (MY_BINDS,)
    assert flow.found.old == (MINE,)
    assert flow.errors == [MINE, bad, MY_BINDS]  # for the menu item


def test_new_errors_only_elsewhere_still_say_saved(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    hypr = FakeHypr(path)
    flow = Saving(hypr)
    flow.save(path, "new\n")
    hypr.errors = [MY_BINDS]

    assert flow.reloaded() == "Saved, but Hyprland lists new errors in your config"


def test_a_save_no_require_loads_yet_says_so_once(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    path.write_text("old\n")
    flow = Saving(FakeHypr(path))
    flow.save(path, "new\n")

    assert flow.unloaded() == "Saved, but your config doesn't load the Settings file yet"
    assert flow.waiting == Waiting.RELOAD  # adding the line reloads, and that reload still sorts
    assert flow.unloaded() is None  # once


def test_the_first_save_no_require_loads_leaves_it_to_the_dialog(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    flow = Saving(FakeHypr(path))
    flow.save(path, "new\n")  # made the file: nothing to undo, and the consent dialog asks for the line

    assert flow.unloaded() is None


def test_a_save_that_said_its_toast_already_says_nothing_more_when_nothing_loads_it(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    path.write_text("old\n")
    flow = Saving(FakeHypr(path, running=False))

    assert flow.save(path, "new\n") == "Saved. Takes effect the next time Hyprland starts"
    assert flow.unloaded() is None


def test_no_reload_in_time(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    flow = Saving(FakeHypr(path))

    flow.save(path, "new\n")

    assert flow.timed_out() == "Saved, but Hyprland didn't confirm a reload"
    assert flow.timed_out() is None  # once


def test_a_reload_after_the_timeout_still_sorts_the_errors_without_a_toast(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    hypr = FakeHypr(path)
    flow = Saving(hypr)
    flow.save(path, "new\n")
    flow.timed_out()
    hypr.errors = [MY_BINDS]

    assert flow.reloaded() is None
    assert flow.found.elsewhere == (MY_BINDS,)
    assert flow.waiting is None


def test_a_timeout_left_from_an_earlier_save_is_ignored_once_reloaded(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    flow = Saving(FakeHypr(path))
    flow.save(path, "new\n")
    flow.reloaded()

    assert flow.timed_out() is None


def test_autoreload_off_waits_for_any_reload_with_no_timeout(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    hypr = FakeHypr(path, autoreload=False, errors=[MINE])
    flow = Saving(hypr)

    assert flow.save(path, "one\n") == "Saved, not applied yet"
    assert flow.unapplied
    assert flow.waiting == Waiting.APPLY
    hypr.errors = [MINE, MY_BINDS]  # from an edit of the user's between the Saves
    assert flow.save(path, "two\n") == "Saved, not applied yet"
    assert flow.timed_out() is None
    assert flow.unapplied

    assert flow.reloaded() == "Saved, but Hyprland lists new errors in your config"  # hyprctl reload, by the user
    assert not flow.unapplied
    assert flow.found.elsewhere == (MY_BINDS,)  # sorted against the list read at the first Save
    assert flow.found.old == (MINE,)


def test_autoreload_off_and_clean_turns_to_saved(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    flow = Saving(FakeHypr(path, autoreload=False))
    flow.save(path, "one\n")

    assert flow.reloaded() == "Saved"


def test_autoreload_is_read_at_start_and_after_each_reload(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    hypr = FakeHypr(path, autoreload=False)
    flow = Saving(hypr)
    hypr.reloads = True  # the user's config turned it on; nothing has reloaded yet

    assert flow.save(path, "one\n") == "Saved, not applied yet"
    flow.reloaded()
    assert flow.save(path, "two\n") is None
    assert flow.waiting == Waiting.RELOAD


def test_a_reload_no_save_waits_for_updates_only_the_error_list(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    hypr = FakeHypr(path)
    flow = Saving(hypr)
    hypr.errors = [MINE]

    assert flow.reloaded() is None
    assert flow.errors == [MINE]
    assert flow.found.old == ()


def test_hyprland_not_running_only_writes(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    hypr = FakeHypr(path, running=False)
    flow = Saving(hypr)

    assert flow.save(path, "new\n") == "Saved. Takes effect the next time Hyprland starts"
    assert path.read_text() == "new\n"
    assert flow.waiting is None
    assert not flow.unapplied


def test_written_in_place(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    path.write_text("a much longer old file\n")
    inode = path.stat().st_ino

    Saving(FakeHypr(path)).save(path, "new\n")

    assert path.stat().st_ino == inode
    assert path.read_text() == "new\n"


def test_restore_previous_save_puts_the_earlier_file_back_and_waits_again(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    path.write_text("good\n")
    hypr = FakeHypr(path)
    flow = Saving(hypr)
    flow.save(path, "bad\n")
    hypr.errors = [f"{path}:1: unknown config key 'plugin.threecol.bad'"]
    flow.reloaded()

    assert flow.previous == "good\n"
    assert flow.restore() is None
    assert path.read_text() == "good\n"
    assert flow.waiting == Waiting.RELOAD
    hypr.errors = []
    assert flow.reloaded() == "Saved"
    assert flow.found.settings_file == ()


def test_nothing_to_restore_after_the_first_save(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    flow = Saving(FakeHypr(path))
    flow.save(path, "first\n")

    assert flow.previous is None


def test_a_save_that_changes_the_file_keeps_the_old_one_in_history(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    path.write_text("old\n")
    history = History(tmp_path / "history")
    flow = Saving(FakeHypr(path), history)

    flow.save(path, "new\n")
    flow.save(path, "new\n")  # nothing changes: nothing kept

    assert [v.text for v in history.versions()] == ["old\n"]


def test_the_first_save_has_nothing_to_keep(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    history = History(tmp_path / "history")

    Saving(FakeHypr(path), history).save(path, "first\n")

    assert history.versions() == []


def test_an_outside_edit_reloads_quietly_with_nothing_unsaved_and_asks_otherwise():
    assert outside_edit("theirs\n", "known\n", dirty=False) == Outside.RELOAD
    assert outside_edit("theirs\n", "known\n", dirty=True) == Outside.ASK


def test_the_apps_own_write_and_a_removed_file_are_not_outside_edits():
    assert outside_edit("known\n", "known\n", dirty=True) is None
    assert outside_edit(None, "known\n", dirty=False) is None


def test_an_outside_edit_kept_out_of_the_app_goes_into_history_on_the_next_save(tmp_path):
    path = tmp_path / "threecol-settings.lua"
    path.write_text("saved by the app\n")
    history = History(tmp_path / "history")
    flow = Saving(FakeHypr(path), history)
    path.write_text("edited outside\n")  # Keep mine: the app keeps its own changes

    flow.save(path, "mine\n")

    assert [v.text for v in history.versions()] == ["edited outside\n"]
    assert path.read_text() == "mine\n"
