"""Live checks for #115: history, Undo Save, Discard, closing and outside edits, in the nested Hyprland.

    python3 -I live115.py all | <id>...

Set up as live98.py: nest/hyprland.lua requires the Settings file next to it,
and the history goes to nest/state/threecol-settings/history (the nested
session's XDG_STATE_HOME). The app is driven over AT-SPI and its win.*
actions on D-Bus (an Adw dialog's content doesn't reach AT-SPI here); an
outside edit is a write in place from this script.
"""
import os, shutil, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import live105 as app105
import live113 as l13
import live98 as l98
import nest as n
import settings_file  # noqa: E402 (on the path through live98)
from live105 import Atspi, button, find, press, role

expect = c.expect
MINE = []
HISTORY = os.path.join(l13.STATE, "history")


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def shown(app=None):
    return l13.shown_labels(app or app105.root())


def kept():
    """The history's copies, oldest first."""
    if not os.path.isdir(HISTORY):
        return []
    return [os.path.join(HISTORY, p) for p in sorted(os.listdir(HISTORY), key=lambda p: os.path.getmtime(
        os.path.join(HISTORY, p)))]


def width(app=None):
    return round(app105.spin(app or app105.root()).get_value_iface().get_current_value(), 4)


def subtitle(text):
    return l13.wait_for(lambda: text in shown(), 4.0)


def fresh(extra=""):
    shutil.rmtree(HISTORY, ignore_errors=True)
    l98.required(extra)


def saved_file(value):
    return settings_file.write(l98.CAT, {"left_width": value})


def save_and_wait(app):
    l98.save(app)
    time.sleep(1.5)  # the reload, so the next step sees a settled app


CLOSE = {"Close", "Schließen"}  # the header's window control, named in the session's language


def close_button(app):
    found = [b for b in find(app, role(Atspi.Role.BUTTON)) if b.get_name() in CLOSE and app105.showing(b)]
    expect(found, f"no Close button: {[b.get_name() for b in find(app, role(Atspi.Role.BUTTON))][:20]}")
    return found[0]


def running():
    return bool(l98.processes())


# ---- checks ----

@check
def undo_save_and_restore_come_in_unsaved():
    """Each Save that changes the file keeps the old one in history; Undo Save and Restore earlier version bring
    a kept version in as unsaved changes and leave the file on disk alone."""
    fresh()
    defaults = open(l98.FILE).read()
    app = l98.launch()
    l98.set_left_width(app, 0.32)
    save_and_wait(app)
    expect([open(p).read() for p in kept()] == [defaults], f"history after the first Save: {kept()}")
    expect(any(b.get_name() == "Undo Save" for b in find(app105.root(), role(Atspi.Role.BUTTON))),
           f"no Undo Save toast: {shown()[:10]}")
    l98.set_left_width(app105.root(), 0.34)
    save_and_wait(app105.root())
    on_disk = open(l98.FILE).read()
    expect("left_width = 0.34," in on_disk and len(kept()) == 2, f"second Save: {kept()}")
    l13.action("undo-save")
    expect(subtitle("Unsaved changes"), f"Undo Save isn't unsaved: {shown()[:8]}")
    expect(width() == 0.32, f"Undo Save brought {width()}, not 0.32")
    expect(open(l98.FILE).read() == on_disk, "Undo Save wrote the file")
    l13.action("restore-version-at", kept()[0])  # the defaults
    expect(width() == 0.25 and "Unsaved changes" in shown(), f"Restore brought {width()}: {shown()[:8]}")
    expect(open(l98.FILE).read() == on_disk, "Restore wrote the file")
    l98.quit_app()


@check
def menu_has_discard_and_restore():
    """The menu holds Discard changes and Restore earlier version…; Discard puts the saved values back."""
    fresh()
    app = l98.launch()
    l98.set_left_width(app, 0.31)
    expect(subtitle("Unsaved changes"), "no unsaved change to discard")
    [menu] = [a for a in find(app105.root(), role(Atspi.Role.TOGGLE_BUTTON)) if a.get_name() == "Menu"] or [None]
    expect(menu is not None, "no Menu button")
    press(menu)
    time.sleep(0.5)
    items = [a.get_name() for a in find(app105.root(), role(Atspi.Role.MENU_ITEM)) if app105.showing(a)]
    expect({"Discard changes", "Restore earlier version…"} <= set(items), f"menu items: {items}")
    item = next(a for a in find(app105.root(), role(Atspi.Role.MENU_ITEM)) if a.get_name() == "Discard changes")
    press(item)
    expect(subtitle("Saved"), f"not Saved after Discard: {shown()[:8]}")
    expect(width() == 0.25, f"Discard left {width()}")
    l98.quit_app()


@check
def close_asks_with_unsaved_changes():
    """Closing with unsaved changes asks: Cancel keeps the window, Discard closes without writing, Save writes
    and closes. With nothing unsaved it closes at once."""
    fresh()
    before = open(l98.FILE).read()
    app = l98.launch()
    l98.set_left_width(app, 0.33)
    press(close_button(app105.root()))
    time.sleep(0.5)
    expect(running() and l13.dialogs(app105.root()), "no close dialog with unsaved changes")
    l13.action("consent", "cancel")
    expect(running() and "Unsaved changes" in shown(), "Cancel didn't keep the window and its changes")
    press(close_button(app105.root()))
    time.sleep(0.5)
    l13.action("consent", "discard")
    expect(l13.wait_for(lambda: not running(), 3.0), "Discard didn't close the window")
    expect(open(l98.FILE).read() == before, "Discard wrote the file")

    app = l98.launch()
    l98.set_left_width(app, 0.33)
    press(close_button(app105.root()))
    time.sleep(0.5)
    l13.action("consent", "save")
    expect(l13.wait_for(lambda: not running(), 3.0), "Save didn't close the window")
    expect("left_width = 0.33," in open(l98.FILE).read(), "Save in the close dialog didn't write")

    l98.launch()
    press(close_button(app105.root()))
    expect(l13.wait_for(lambda: not running(), 3.0), "closing with nothing unsaved asked")
    l98.quit_app()


@check
def autoreload_off_saved_closes_without_asking():
    """Saved, not applied yet (autoreload off) is no unsaved change: closing needs no dialog."""
    fresh("hl.config({ misc = { disable_autoreload = true } })")
    app = l98.launch()
    l98.set_left_width(app, 0.33)
    l98.save(app)
    expect(subtitle("Saved, not applied yet"), f"not 'Saved, not applied yet': {shown()[:8]}")
    press(close_button(app105.root()))
    expect(l13.wait_for(lambda: not running(), 3.0), "closing asked with autoreload off and the file saved")
    l98.quit_app()


@check
def outside_edit_with_nothing_unsaved_reloads():
    """An outside edit with nothing unsaved is taken quietly, with a toast."""
    fresh()
    app = l98.launch()
    l13.write_in_place(l98.FILE, saved_file(0.38))
    expect(l13.wait_for(lambda: any("changed outside the app; loaded it" in (t or "") for t in shown()), 4.0),
           f"no toast for the outside edit: {shown()[:8]}")
    expect(width() == 0.38 and "Saved" in shown(), f"after the outside edit: {width()}, {shown()[:8]}")
    expect(len(kept()) == 0, f"history for an outside edit: {kept()}")
    l98.quit_app()


@check
def outside_edit_with_unsaved_changes_keep_mine():
    """With unsaved changes an outside edit shows Reload / Keep mine; Keep mine keeps the changes, and the next
    Save keeps the outside version in history."""
    fresh()
    app = l98.launch()
    l98.set_left_width(app, 0.31)
    outside = saved_file(0.37)
    l13.write_in_place(l98.FILE, outside)
    expect(l13.wait_for(lambda: any((t or "").startswith("The Settings file changed outside") for t in shown()),
                        4.0), f"no Reload / Keep mine bar: {shown()[:8]}")
    press(button(app105.root(), "Keep mine"))
    expect(not any((t or "").startswith("The Settings file changed outside") for t in shown()), "the bar stays")
    expect(width() == 0.31 and "Unsaved changes" in shown(), f"Keep mine lost the changes: {width()}")
    save_and_wait(app105.root())
    expect("left_width = 0.31," in open(l98.FILE).read(), "Save after Keep mine didn't write mine")
    expect(kept() and open(kept()[-1]).read() == outside, "the outside version isn't in history")
    l98.quit_app()


@check
def outside_edit_with_unsaved_changes_reload():
    """Reload in the bar takes the outside version and drops the unsaved changes."""
    fresh()
    app = l98.launch()
    l98.set_left_width(app, 0.31)
    l13.write_in_place(l98.FILE, saved_file(0.36))
    expect(l13.wait_for(lambda: any((t or "").startswith("The Settings file changed outside") for t in shown()),
                        4.0), f"no Reload / Keep mine bar: {shown()[:8]}")
    press(button(app105.root(), "Reload"))
    expect(subtitle("Saved"), f"not Saved after Reload: {shown()[:8]}")
    expect(width() == 0.36, f"Reload brought {width()}")
    l98.quit_app()


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    try:
        for x in (MINE if args == ["all"] else args):
            c.run_check(x)
    finally:
        l98.put_back()
