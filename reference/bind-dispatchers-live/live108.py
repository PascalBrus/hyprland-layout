"""Live checks for #108: binds in Type mode, run inside the nested Hyprland.

    python3 -I live108.py all | <id>...

The app opens as in live105.py, with its Settings file in
nest/s108/threecol-settings.lua. Combos are typed into the app over AT-SPI
and saved; nest/extra.lua then loads that file after examples/binds.lua and
records what its hl.bind calls get in SETTINGS_BINDS. A bind's target is run
by calling the recorded action, as nest.bind() does, and `hyprctl binds -j`
shows which binds sit on which key. No key is pressed.
"""
import json, os, subprocess, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
from gi.repository import Gio, GLib

import checks as c
import live105 as app
import nest as n

expect = c.expect
MINE = []
app.DIR = os.path.join(n.NEST, "s108")
app.CONFIG = os.path.join(app.DIR, "hyprland.lua")
app.FILE = FILE = os.path.join(app.DIR, "threecol-settings.lua")
TAG = "live108"  # the description the checks give their combo, to find its bind


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def load_settings_file():
    """Load the Settings file after the nested config's own binds, recording its binds, and reload."""
    n.extra(
        "SETTINGS_BINDS = {}\n"
        "local real_bind = hl.bind\n"
        "hl.bind = function(k, a, o) SETTINGS_BINDS[k] = a; return real_bind(k, a, o) end\n"
        f"dofile('{FILE}')\n"
        "hl.bind = real_bind\n")
    n.reload()


def run_bind(key):
    """Run the action the Settings file bound to `key`, as a key press would."""
    r = n.hc("dispatch", "function() hl.dispatch(SETTINGS_BINDS['%s']) end" % key)
    time.sleep(0.3)
    return r


def binds_on(mods, key):
    """The binds on a key: modmask (SUPER = 64) and key, matched as Hyprland does, ignoring case."""
    every = json.loads(n.hc("binds", "-j") or "[]")
    return [b for b in every if b.get("modmask") == mods and b.get("key", "").lower() == key.lower()]


SUPER = 64


def actionable(x):
    try:
        iface = x.get_action_iface()
        return iface is not None and iface.get_n_actions() > 0
    except Exception:
        return False


def accessible(a, name):
    """The showing accessibles named `name` that can be pressed or typed into."""
    return [x for x in app.find(a, lambda x: x.get_name() == name and app.showing(x))
            if actionable(x) or x.get_role() in (app.Atspi.Role.ENTRY, app.Atspi.Role.TEXT)]


FOCUS = 'hl.dsp.focus({ direction = "left" })'  # the Focus left or right dispatcher


def open_entry(name):
    """Open an entry's inspector through the app's win.open action on D-Bus, as a list row does: a list
    row has no AT-SPI action."""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    path = "/" + app.APP_ID.replace(".", "/") + "/window/1"
    bus.call_sync(app.APP_ID, path, "org.gtk.Actions", "Activate",
                  GLib.Variant("(sava{sv})", ("open", [GLib.Variant("s", name)], {})),
                  None, Gio.DBusCallFlags.NONE, 5000)
    time.sleep(0.5)


def type_combo(a, target, text):
    """Open the + of `target`, type `text` and press Add. Returns the error shown, if any."""
    if not accessible(a, f"Combo for {target}"):  # still open after an error
        app.press(accessible(a, f"Add a combo to {target}")[0])
    entry = accessible(a, f"Combo for {target}")[0]
    entry.get_editable_text_iface().set_text_contents(text)
    time.sleep(0.2)
    add = accessible(a, "Add")[0]
    app.press(add)
    time.sleep(0.4)
    errors = [x.get_name() for x in app.find(a, app.role(app.Atspi.Role.LABEL))
              if app.showing(x) and "unknown key" in x.get_name()]
    return errors[0] if errors else None


def describe(a, combo, text):
    menu = accessible(a, f"Options for {combo}")[0]
    app.press(menu)
    entry = accessible(a, "description")[0]
    entry.get_editable_text_iface().set_text_contents(text)
    time.sleep(0.3)
    app.press(menu)  # closes it again


def file_text():
    return open(FILE).read() if os.path.exists(FILE) else ""


@check
def typed_bind_runs_after_reload():
    """A combo typed for Focus left, already bound by examples/binds.lua, is saved and runs Focus left after
    a reload. The next start reads it back. Until the import (#111/#112) reads examples/binds.lua, its
    SUPER + R is a bind outside the app, so since #110 it is kept: no unbind, both binds stay."""
    app.fresh()
    app.launch()
    a = app.root()
    open_entry(FOCUS)
    err = type_combo(a, "Focus left", "super + nosuchkey")
    expect(err and "unknown key 'nosuchkey'" in err, f"a bad combo shows {err!r}, want unknown key")
    err = type_combo(a, "Focus left", "super + r")
    expect(err is None, f"SUPER + R wasn't taken: {err}")
    expect(accessible(a, "Remove SUPER + R"), "no SUPER + R chip after typing super + r")
    describe(a, "SUPER + R", TAG)
    expect("SUPER + R" in app.labels(a), "the list row doesn't show SUPER + R")
    app.press(app.button(a, "Save"))
    text = file_text()
    want = (f'hl.bind("SUPER + R", hl.dsp.focus({{ direction = "left" }}), {{ description = "{TAG}" }})\n')
    expect(want in text and "hl.unbind" not in text, f"the file doesn't bind SUPER + R as wanted: {text!r}")
    luac = subprocess.run(["luac", "-p", FILE], capture_output=True, text=True)
    expect(luac.returncode == 0, f"luac -p: {luac.stderr.strip()}")
    app.quit_app()

    load_settings_file()
    on_r = binds_on(SUPER, "R")
    expect(len(on_r) == 2, f"{len(on_r)} binds on SUPER + R, want 2 (examples' reset kept, #110): {on_r}")
    expect(on_r and on_r[-1].get("description") == TAG, f"the last bind on SUPER + R isn't the saved one: {on_r}")
    c.windows(1, ["T1", "T2"])  # Master T1, Left T2
    n.focus("T1")
    run_bind("SUPER + R")
    expect(n.active() == "T2", f"focus is on {n.active()} after the SUPER + R bind, want T2 (left of Master)")

    app.launch()
    a = app.root()
    open_entry(FOCUS)
    expect(accessible(a, "Remove SUPER + R"), "SUPER + R isn't read back on the next start")
    expect(not app.sensitive(app.button(a, "Save")), "dirty right after start")
    app.quit_app()


@check
def moved_combo_removes_the_old_bind():
    """Moving Focus left from SUPER + R to SUPER + Y: after Save and a reload, SUPER + Y runs Focus left and
    SUPER + R has only examples/binds.lua's reset again."""
    app.fresh()
    app.launch()
    a = app.root()
    open_entry(FOCUS)
    type_combo(a, "Focus left", "SUPER + R")
    describe(a, "SUPER + R", TAG)
    app.press(app.button(a, "Save"))
    app.quit_app()
    load_settings_file()
    expect([b.get("description") for b in binds_on(SUPER, "R")] == ["", TAG], "SUPER + R wasn't bound first")

    app.launch()
    a = app.root()
    open_entry(FOCUS)
    app.press(accessible(a, "Remove SUPER + R")[0])
    type_combo(a, "Focus left", "SUPER + Y")
    describe(a, "SUPER + Y", TAG)
    app.press(app.button(a, "Save"))
    text = file_text()
    expect('"SUPER + R"' not in text and 'hl.bind("SUPER + Y"' in text, f"the file after the move: {text!r}")
    app.quit_app()

    load_settings_file()
    on_r, on_y = binds_on(SUPER, "R"), binds_on(SUPER, "Y")
    expect(len(on_r) == 1 and on_r[0].get("description") != TAG,
           f"SUPER + R after the move: {on_r}, want only the examples' reset")
    expect([b.get("description") for b in on_y] == [TAG], f"SUPER + Y after the move: {on_y}")
    c.windows(1, ["T1", "T2"])
    n.focus("T1")
    run_bind("SUPER + Y")
    expect(n.active() == "T2", f"focus is on {n.active()} after the SUPER + Y bind, want T2")
    n.focus("T1")
    n.bind("SUPER + R")  # the examples' reset: focus stays
    expect(n.active() == "T1", f"SUPER + R still moves focus: {n.active()}")


@check
def switch_links_both_ways():
    """Focus left or right shows binds.focus and wrap.focus, each linked; wrap.focus links back to the
    three dispatchers it changes."""
    app.fresh()
    app.launch()
    a = app.root()
    open_entry(FOCUS)
    shown = [x.get_name() for x in app.find(a, app.showing)]
    expect("binds.focus" in shown and "wrap.focus" in shown, "Focus left or right doesn't show its switches")
    links = [x.get_name() for x in app.find(a, lambda x: app.showing(x) and x.get_name().startswith("Open "))]
    expect(len(links) == 2, f"switch links on Focus left or right: {links}")
    app.press(accessible(a, links[-1])[0])  # wrap.focus
    shown = [x.get_name() for x in app.find(a, app.showing)]
    expect("wrap.focus · default on · global only" in shown, f"the link didn't open wrap.focus: {shown[-30:]}")
    # A row's link button is named by its row: the dispatcher's label.
    links = [x.get_name() for x in app.find(a, lambda x: app.showing(x) and x.get_role() == app.Atspi.Role.BUTTON)]
    want = ["Focus left or right", "Focus up or down", "Chain focus"]
    expect(all(w in links for w in want), f"wrap.focus links to {links}, want {want}")
    app.press(next(x for x in accessible(a, "Chain focus") if x.get_role() == app.Atspi.Role.BUTTON))
    shown = [x.get_name() for x in app.find(a, app.showing)]
    expect('hl.dsp.layout("focus l")' in shown, "the link didn't open Chain focus")
    app.quit_app()


if __name__ == "__main__":
    args = sys.argv[1:]
    names = MINE if args == ["all"] else args
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    for x in names:
        c.run_check(x)
