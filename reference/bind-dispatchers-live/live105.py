"""Live checks for #105: the Settings app, run inside the nested Hyprland.

    python3 -I live105.py all | <id>...

The app (settings/app.py) opens on the nested workspace 1 with --config
pointing into nest/s105/, so its Settings file is nest/s105/threecol-settings.lua
and never the author's. Its controls are driven through AT-SPI (the
accessibility bus), so no key is pressed and the mouse never moves.
"""
import json, os, subprocess, sys, time

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import nest as n

expect = c.expect
MINE = []
APP = os.path.join(n.REPO, "settings", "app.py")
APP_ID = "io.github.PascalBrus.ThreecolSettings"
DIR = os.path.join(n.NEST, "s105")
CONFIG = os.path.join(DIR, "hyprland.lua")
FILE = os.path.join(DIR, "threecol-settings.lua")


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


# ---- the app ----

def windows():
    return [w for w in n.clients() if w["class"] == APP_ID]


def launch(wait=True):
    n.d(f"hl.dsp.exec_cmd('python3 {APP} --config {CONFIG}', {{ workspace = '1 silent' }})")
    if not wait:
        return None
    for _ in range(100):
        if windows():
            time.sleep(0.8)
            return windows()[0]
        time.sleep(0.1)
    raise RuntimeError("the app's window never appeared")


def active():
    return json.loads(n.hc("activewindow", "-j") or "{}")


def processes():
    out = subprocess.run(["pgrep", "-f", f"{APP} --config {CONFIG}"], capture_output=True, text=True).stdout
    return [int(p) for p in out.split()]


def quit_app():
    for pid in processes():
        n.term(pid)
    for _ in range(50):
        if not processes() and not windows():
            break
        time.sleep(0.1)


def fresh():
    """No app running and no Settings file."""
    quit_app()
    os.makedirs(DIR, exist_ok=True)
    if os.path.exists(FILE):
        os.remove(FILE)


# ---- AT-SPI ----

def root():
    for _ in range(50):
        desktop = Atspi.get_desktop(0)
        for i in range(desktop.get_child_count()):
            a = desktop.get_child_at_index(i)
            if a is not None and a.get_name() == "threecol-settings":
                return a
        time.sleep(0.1)
    raise RuntimeError("the app isn't on the accessibility bus")


def find(node, pred, out=None):
    out = [] if out is None else out
    try:
        if pred(node):
            out.append(node)
        for i in range(node.get_child_count()):
            child = node.get_child_at_index(i)
            if child is not None:
                find(child, pred, out)
    except gi.repository.GLib.Error:
        pass
    return out


def role(r):
    return lambda a: a.get_role() == r


def showing(a):
    return a.get_state_set().contains(Atspi.StateType.SHOWING)


def sensitive(a):
    return a.get_state_set().contains(Atspi.StateType.SENSITIVE)


def labels(app):
    return [a.get_name() for a in find(app, role(Atspi.Role.LABEL))]


def button(app, name):
    return next(a for a in find(app, role(Atspi.Role.BUTTON)) if a.get_name() == name)


def press(a):
    a.get_action_iface().do_action(0)
    time.sleep(0.4)


def spin(app):
    """The inspector's number (the first setting, left_width, is selected)."""
    [s] = find(app, role(Atspi.Role.SPIN_BUTTON))
    return s


# ---- checks ----

@check
def second_launch():
    """A second launch focuses the first window, and exits."""
    fresh()
    first = launch()
    n.spawn(1, "T1")
    n.focus("T1")
    expect(active().get("class") != APP_ID, "the app still has focus after focusing T1")
    launch(wait=False)
    time.sleep(3)
    expect(len(windows()) == 1, f"{len(windows())} app windows, want 1")
    expect(len(processes()) == 1, f"{len(processes())} app processes, want 1")
    got = active()
    expect(got.get("address") == first["address"], f"focus is on {got.get('class')} {got.get('title')!r}, want the app")
    quit_app()


@check
def save_and_read_back():
    """Changing left_width makes it dirty; Save writes a valid file that the next start reads."""
    fresh()
    launch()
    app = root()
    save = button(app, "Save")
    expect("Saved" in labels(app) and not sensitive(save), "a fresh start isn't clean")
    spin(app).get_value_iface().set_current_value(0.3)
    time.sleep(0.4)
    expect("Unsaved changes" in labels(app), "no 'Unsaved changes' after a change")
    expect(sensitive(save), "Save is disabled with a change")
    press(save)
    expect("Saved" in labels(app) and not sensitive(save), "not clean after Save")
    text = open(FILE).read() if os.path.exists(FILE) else ""
    expect("left_width = 0.3," in text, f"the file doesn't set left_width = 0.3: {text!r}")
    expect("right_width" not in text, "the file writes a default")
    luac = subprocess.run(["luac", "-p", FILE], capture_output=True, text=True)
    expect(luac.returncode == 0, f"luac -p: {luac.stderr.strip()}")
    quit_app()
    launch()
    app = root()
    value = spin(app).get_value_iface().get_current_value()
    expect(abs(value - 0.3) < 1e-9, f"left_width reads back as {value}, want 0.3")
    expect(not sensitive(button(app, "Save")), "dirty right after start")
    quit_app()


@check
def change_back_is_clean():
    """Changing a value and changing it back makes it clean again."""
    fresh()
    launch()
    app = root()
    s = spin(app).get_value_iface()
    s.set_current_value(0.4)
    time.sleep(0.3)
    s.set_current_value(0.25)
    time.sleep(0.3)
    expect("Saved" in labels(app) and not sensitive(button(app, "Save")), "dirty after changing back")
    quit_app()


@check
def out_of_range():
    """The number can't go past its range."""
    fresh()
    launch()
    app = root()
    s = spin(app).get_value_iface()
    s.set_current_value(1.7)
    time.sleep(0.3)
    expect(s.get_current_value() <= 1.0, f"left_width took {s.get_current_value()}")
    expect(s.get_maximum_value() == 1.0 and s.get_minimum_value() == 0.0,
           f"range {s.get_minimum_value()} to {s.get_maximum_value()}, want 0 to 1")
    quit_app()


@check
def preview_and_revert():
    """The Settings file button opens the preview without saving; the revert button undoes a change."""
    fresh()
    launch()
    app = root()
    spin(app).get_value_iface().set_current_value(0.35)
    time.sleep(0.3)
    press(button(app, "Settings file"))
    # GTK doesn't expose the dialog's text over AT-SPI; what it shows is
    # settings_file.write(), covered by settings/tests/test_settings_file.py.
    expect(len(find(app, role(Atspi.Role.DIALOG))) == 1, "the Settings file button opened no dialog")
    expect(not os.path.exists(FILE), "the preview wrote the file")
    quit_app()
    launch()
    app = root()
    spin(app).get_value_iface().set_current_value(0.35)
    time.sleep(0.3)
    press(button(app, "Back to the saved value"))
    value = spin(app).get_value_iface().get_current_value()
    expect(abs(value - 0.25) < 1e-9, f"left_width is {value} after the revert button, want 0.25")
    expect("Saved" in labels(app) and not sensitive(button(app, "Save")), "dirty after the revert button")
    quit_app()


def sections(app):
    """The list sections on screen, by title."""
    return sorted({a.get_name() for a in find(app, lambda a: showing(a) and a.get_name() in GROUPS)})


GROUPS = {"Shape", "Limits & resizing", "Looping", "Hyprland behaviour switches", "Hyprland dispatchers",
          "threecol dispatchers"}


@check
def search():
    """A search shows only the sections with a hit; clearing it shows them all again."""
    fresh()
    launch()
    app = root()
    # The search field; the inspector's Add a workspace entry (#106) is the other text field.
    [entry] = find(app, lambda a: a.get_role() in (Atspi.Role.ENTRY, Atspi.Role.TEXT) and showing(a)
                   and a.get_name() != "Add a workspace")
    entry.get_editable_text_iface().set_text_contents("swap_next")
    time.sleep(0.6)
    got = sections(app)
    expect(got == ["Hyprland behaviour switches", "Looping"], f"sections for swap_next: {got}")
    entry.get_editable_text_iface().set_text_contents("swapwithmaster child")
    time.sleep(0.6)
    got = sections(app)
    expect(got == ["Hyprland dispatchers"], f"sections for a Bind target's Lua: {got}")
    entry.get_editable_text_iface().set_text_contents("")
    time.sleep(0.6)
    got = sections(app)
    expect(got == sorted(GROUPS), f"sections after clearing: {got}")
    quit_app()


if __name__ == "__main__":
    args = sys.argv[1:]
    names = MINE if args == ["all"] else args
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    for x in names:
        c.run_check(x)
