"""Live checks for #114: what the Settings app says after Save, in the nested Hyprland.

    python3 -I live114.py all | <id>...

Set up as live98.py: nest/hyprland.lua requires the Settings file next to it,
so a Save reloads by itself. Errors come from nest/extra.lua, which Hyprland
runs before the require: one there before Save (an unknown general key), one
that only appears once nest/s114/new exists, and a wrapped hl.workspace_rule
that raises in its caller, the Settings file, for workspace 7. The app is
driven over AT-SPI and the app's win.* actions on D-Bus: no key is pressed
and the mouse never moves.
"""
import json, os, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import live105 as app105
import live106 as l6
import live113 as l13
import live98 as l98
import nest as n
from live105 import Atspi, button, find, press, role

expect = c.expect
MINE = []
DIR = os.path.join(n.NEST, "s114")
NEW = os.path.join(DIR, "new")
OLD_ERROR = "hl.config({ general = { live114_old = 1 } })"
NEW_ERROR = f'if io.open("{NEW}") then hl.config({{ general = {{ live114_new = 1 }} }}) end'
BREAK_7 = """local real_rule = hl.workspace_rule
hl.workspace_rule = function(rule)
    if rule.workspace == "7" then error("live114: workspace 7 is refused", 2) end
    return real_rule(rule)
end"""


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def shown(app):
    return l13.shown_labels(app)


def errors():
    return [e for e in json.loads(n.hc("configerrors", "-j") or "[]") if e]


def starting(app, text):
    return [t for t in shown(app) if t and t.startswith(text)]


def wait_shown(text, seconds=6.0):
    """Wait until a showing label starts with `text`; the labels then."""
    l13.wait_for(lambda: starting(app105.root(), text), seconds)
    return starting(app105.root(), text)


def fresh(extra=""):
    os.makedirs(DIR, exist_ok=True)
    if os.path.exists(NEW):
        os.remove(NEW)
    l98.required(extra)


# ---- checks ----

@check
def saved_once_reloaded():
    """With no new errors, Save says Saved (the toast next to the header's Saved) and no banner shows."""
    fresh()
    app = l98.launch()
    l98.set_left_width(app, 0.32)
    l98.save(app)
    expect(l13.wait_for(lambda: shown(app105.root()).count("Saved") >= 2, 4.0),
           f"no Saved toast within the 3 s wait: {shown(app105.root())[:8]}")
    app = app105.root()
    expect(not starting(app, "Save caused") and not starting(app, "New errors"), "a banner after a clean Save")
    expect("float: 0.320000" in l98.left_width(), f"left_width: {l98.left_width()!r}")
    l98.quit_app()


@check
def settings_file_errors_and_restore():
    """A Save whose file errors gives the red banner with its line; Restore previous save writes the earlier file
    back, which Hyprland reloads without errors, and the app shows it as saved."""
    fresh(BREAK_7)
    before = open(l98.FILE).read()
    app = l98.launch("left_rows")
    l6.add_workspace(app, "7")
    press(l6.row_button(app, "Workspace 7", "Set its own"))
    [spin] = find(l6.row(app, "Workspace 7"), role(Atspi.Role.SPIN_BUTTON)) or [None]
    expect(spin is not None, "no number on Workspace 7")
    spin.get_value_iface().set_current_value(1)
    time.sleep(0.4)
    l98.save(app)
    banner = wait_shown("Save caused 1 error in the Settings file (line ")
    expect(banner, f"no red banner: {shown(app105.root())[:8]}; Hyprland lists {errors()}")
    expect(not starting(app105.root(), "New errors"), "the Settings file's error is called new elsewhere")
    expect(any("threecol-settings.lua" in e for e in errors()), f"Hyprland's errors: {errors()}")
    expect(shown(app105.root()).count("Saved") < 2, "a Saved toast for a Save that errors")
    # Review S4: the Save's toast still says it saved, with Undo Save.
    expect(wait_shown("Saved, but Hyprland lists errors in the Settings file", 2.0),
           f"no toast for the Save that errors: {shown(app105.root())[:10]}")
    expect(any(b.get_name() == "Undo Save" for b in find(app105.root(), role(Atspi.Role.BUTTON))),
           "no Undo Save after a Save that errors")
    press(button(app105.root(), "Restore previous save"))
    expect(l13.wait_for(lambda: not starting(app105.root(), "Save caused")), "the red banner stays after Restore")
    expect(open(l98.FILE).read() == before, "Restore didn't put the earlier file back")
    expect(errors() == [], f"errors after Restore: {errors()}")
    app = app105.root()
    expect("Saved" in shown(app) and "Workspace 7" not in shown(app),
           f"the app doesn't show the restored file as saved: {shown(app)[:10]}")
    l98.quit_app()


@check
def new_errors_elsewhere_and_old_ones():
    """An error new since Save, in the user's own file, gives the yellow banner with file:line; one from before
    Save shows in neither banner, only in the menu item."""
    fresh(f"{OLD_ERROR}\n{NEW_ERROR}")
    expect(len(errors()) == 1, f"the error from before Save: {errors()}")
    app = l98.launch()
    n.reload()  # hyprctl dispatch, which started the app, empties the list as hyprctl eval does
    expect(len(errors()) == 1, f"the error from before Save, once the app runs: {errors()}")
    open(NEW, "w").close()  # no reload: Hyprland doesn't watch it
    l98.set_left_width(app, 0.34)
    l98.save(app)
    banner = wait_shown("New errors in your config since Save: ")
    expect(len(banner) == 1 and "extra.lua:2" in banner[0] and "extra.lua:1" not in banner[0],
           f"the yellow banner: {banner}; Hyprland lists {errors()}")
    expect(not starting(app105.root(), "Save caused"), "a red banner for errors in another file")
    # The menu button's own accessible has no action; the toggle button inside it does.
    [menu] = [a for a in find(app105.root(), role(Atspi.Role.TOGGLE_BUTTON)) if a.get_name() == "Menu"] or [None]
    expect(menu is not None, "no Menu button")
    press(menu)
    time.sleep(0.5)
    items = [a.get_name() for a in find(app105.root(), role(Atspi.Role.MENU_ITEM)) if app105.showing(a)]
    expect("Hyprland config has errors (2)" in items, f"no menu item for the errors: {items}")
    l98.quit_app()


@check
def autoreload_off():
    """With misc.disable_autoreload, Save says Saved, not applied yet, with a Copy command banner, and doesn't
    reload; the user's hyprctl reload applies it and the app turns to Saved."""
    fresh("hl.config({ misc = { disable_autoreload = true } })")
    app = l98.launch()
    l98.set_left_width(app, 0.33)
    l98.save(app)
    time.sleep(2.0)
    app = app105.root()
    expect("Saved, not applied yet" in shown(app), f"not 'Saved, not applied yet': {shown(app)[:8]}")
    expect(starting(app, "Autoreload is off."), f"no autoreload banner: {shown(app)[:8]}")
    copy = [b for b in find(app, role(Atspi.Role.BUTTON)) if b.get_name() == "Copy command" and app105.showing(b)]
    expect(copy, "no Copy command button")
    expect("float: 0.330000" not in l98.left_width(), "applied with autoreload off")
    n.reload()
    expect(l13.wait_for(lambda: "Saved, not applied yet" not in shown(app105.root())),
           "still 'Saved, not applied yet' after hyprctl reload")
    app = app105.root()
    expect("Saved" in shown(app) and not starting(app, "Autoreload is off."),
           f"after the reload: {shown(app)[:8]}")
    expect("float: 0.330000" in l98.left_width(), f"left_width after the reload: {l98.left_width()!r}")
    l98.quit_app()


@check
def hyprland_not_running():
    """Without a Hyprland to reach, Save writes the file and says it takes effect on the next start."""
    fresh()
    app = l98.launch(f"left_width --config {l98.CONFIG}", env="-u HYPRLAND_INSTANCE_SIGNATURE")
    l98.set_left_width(app, 0.36)
    l98.save(app)
    toast = wait_shown("Saved. Takes effect the next time Hyprland starts", 2.0)
    expect(toast, f"no not-running toast: {shown(app105.root())[:8]}")
    expect("left_width = 0.36," in open(l98.FILE).read(), "the Settings file isn't written")
    l98.quit_app()


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    try:
        for x in (MINE if args == ["all"] else args):
            c.run_check(x)
    finally:
        l98.put_back()
