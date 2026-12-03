"""Live checks for #113: finding hyprland.lua and adding the require, in the nested Hyprland.

    python3 -I live113.py all | <id>...

The app opens on the nested workspace 1 with no --config, so it finds the
nested instance's own config, nest/hyprland.lua, from that instance's
/proc command line. It edits that file (the harness's copy, put back before
each check) and writes its Settings file next to it; backups go to
nest/state/threecol-settings/ (the nested session's XDG_STATE_HOME). The
consent dialog's content doesn't reach AT-SPI (README § Dialogs), so its
buttons are pressed through the app's win.consent action on D-Bus, the one
its responses run. No key is pressed and the mouse never moves.
"""
import json, os, shutil, subprocess, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import live105 as app105
import nest as n
from live105 import Atspi, button, find, press, role

from gi.repository import Gio, GLib

expect = c.expect
MINE = []
APP = app105.APP
APP_ID = app105.APP_ID
CONFIG = os.path.join(n.NEST, "hyprland.lua")
PRISTINE = CONFIG + ".pristine"
FILE = os.path.join(n.NEST, "threecol-settings.lua")
MOVED = os.path.join(n.NEST, "app", "threecol.lua")
STATE = os.path.join(n.NEST, "state", "threecol-settings")
SO = os.path.join(S, "build", "threecol.so")
MARKER = "-- threecol Settings app: keep this line last"
GTK_CONFIG = os.path.join(n.NEST, "s113", "xdg")
LOG = os.path.join(n.NEST, "s113", "log")


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


# ---- the app and the files ----

def launch():
    """Start the app with no --config and animations off, its stderr in nest/s113/log.

    Off as in live110.py: the hidden nested window's frame clock doesn't
    tick, so a banner never finishes hiding. XDG_CONFIG_HOME here is GTK's
    only: the app finds hyprland.lua from the nested Hyprland's environment.
    """
    os.makedirs(os.path.join(GTK_CONFIG, "gtk-4.0"), exist_ok=True)
    with open(os.path.join(GTK_CONFIG, "gtk-4.0", "settings.ini"), "w") as f:
        f.write("[Settings]\ngtk-enable-animations=0\n")
    command = (f"env GDK_DEBUG=no-portals XDG_CONFIG_HOME={GTK_CONFIG} "
               f"python3 {APP} --select left_width >> {LOG} 2>&1")
    n.d(f"hl.dsp.exec_cmd('{command}', {{ workspace = '1 silent' }})")
    for _ in range(100):
        if app105.windows():
            time.sleep(1.0)
            return app105.root()
        time.sleep(0.1)
    raise RuntimeError("the app's window never appeared")


def processes():
    out = subprocess.run(["pgrep", "-f", f"{APP} --select"], capture_output=True, text=True).stdout
    return [int(p) for p in out.split()]


def quit_app():
    for pid in processes():
        n.term(pid)
    for _ in range(50):
        if not processes() and not app105.windows():
            break
        time.sleep(0.1)


def write_in_place(path, text):
    with open(path, "r+") as f:
        f.write(text)
        f.truncate()


def fresh():
    """No app, the harness's own hyprland.lua (same inode), no Settings file, no backups."""
    quit_app()
    if not os.path.exists(PRISTINE):
        shutil.copy(CONFIG, PRISTINE)
    write_in_place(CONFIG, open(PRISTINE).read())
    for path in (FILE, MOVED):
        if os.path.exists(path):
            os.remove(path)
    shutil.rmtree(STATE, ignore_errors=True)
    n.extra("")
    n.reload()


def action(name, arg=None):
    """Run the app's win.<name> action on D-Bus."""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    params = [GLib.Variant("s", arg)] if arg is not None else []
    bus.call_sync(APP_ID, "/" + APP_ID.replace(".", "/") + "/window/1", "org.gtk.Actions", "Activate",
                  GLib.Variant("(sava{sv})", (name, params, {})), None, Gio.DBusCallFlags.NONE, 5000)
    time.sleep(0.8)


def dialogs(app):
    return find(app, lambda a: a.get_role() in (Atspi.Role.DIALOG, Atspi.Role.ALERT))


def shown_labels(app):
    return [a.get_name() for a in find(app, role(Atspi.Role.LABEL)) if app105.showing(a)]


def errors():
    return [e for e in json.loads(n.hc("configerrors", "-j") or "[]") if e]


def option(name):
    return n.hc("getoption", f"plugin:threecol:{name}")


def wait_for(cond, seconds=6.0):
    end = time.time() + seconds
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.2)
    return cond()


def save_left_width(app, value):
    app105.spin(app).get_value_iface().set_current_value(value)
    time.sleep(0.4)
    press(button(app, "Save"))
    time.sleep(0.6)


def first_save():
    """From fresh(): start, set left_width 0.3, Save, and answer the consent dialog with Add it for me."""
    app = launch()
    save_left_width(app, 0.3)
    app = app105.root()
    expect(dialogs(app), "the first Save showed no consent dialog")
    expect(os.path.exists(FILE), "the Settings file isn't written when the dialog shows")
    expect(open(CONFIG).read() == open(PRISTINE).read(), "hyprland.lua changed before the consent")
    action("consent", "add")
    return app


# ---- checks ----

@check
def finds_the_running_config():
    """With no --config, the app shows the nested instance's hyprland.lua and the Settings file next to it."""
    fresh()
    app = launch()
    want = f"Config: {CONFIG}  ·  Settings file: {FILE}"
    expect(want in shown_labels(app), f"the paths shown aren't {want!r}: {shown_labels(app)[:6]}")
    quit_app()


@check
def written_first_then_loaded_and_watched():
    """First Save: the Settings file, then (after consent) the require, last, in place; the reload uses and watches it."""
    fresh()
    inode = os.stat(CONFIG).st_ino
    first_save()
    text = open(CONFIG).read()
    expect(text == open(PRISTINE).read() + f"\n{MARKER}\nrequire(\"threecol-settings\")\n",
           f"hyprland.lua doesn't end in the marker and the require: {text[-120:]!r}")
    expect(os.stat(CONFIG).st_ino == inode, "hyprland.lua has a new inode")
    expect(os.stat(FILE).st_mtime_ns <= os.stat(CONFIG).st_mtime_ns, "the Settings file was written after the require")
    backups = os.listdir(STATE) if os.path.isdir(STATE) else []
    expect(len(backups) == 1 and open(os.path.join(STATE, backups[0])).read() == open(PRISTINE).read(),
           f"no backup of the old hyprland.lua in {STATE}: {backups}")
    expect(wait_for(lambda: "float: 0.300000" in option("left_width")),
           f"the reload didn't apply the Settings file: {option('left_width')!r}")
    expect(errors() == [], f"config errors after the require: {errors()}")
    # Hyprland watches the file it required: an edit reloads without hyprctl reload.
    write_in_place(FILE, open(FILE).read().replace("left_width = 0.3,", "left_width = 0.35,"))
    expect(wait_for(lambda: "float: 0.350000" in option("left_width")),
           f"an edit to the Settings file wasn't picked up: {option('left_width')!r}")
    quit_app()


@check
def no_errors_before_threecol_loads():
    """With the require in place, the config runs without errors while threecol isn't loaded, as on Hyprland's start."""
    fresh()
    first_save()
    quit_app()
    expect(wait_for(lambda: "float: 0.300000" in option("left_width")), "the Settings file isn't applied")
    n.hc("plugin", "unload", SO)  # Hyprland reloads the config without threecol
    try:
        expect(wait_for(lambda: "threecol" not in n.hc("plugin", "list")), "threecol didn't unload")
        n.reload()
        expect(errors() == [], f"config errors without threecol (the error overlay): {errors()}")
    finally:
        n.hc("plugin", "load", SO)
        wait_for(lambda: "threecol" in n.hc("plugin", "list"))
        time.sleep(1.0)
    expect(wait_for(lambda: "float: 0.300000" in option("left_width")),
           f"threecol loaded again, but left_width is {option('left_width')!r}")
    expect(errors() == [], f"config errors once threecol is loaded: {errors()}")


@check
def missing_line_banner():
    """A Settings file no require loads gives the banner on start; its button asks, Add it for me puts the line back."""
    fresh()
    first_save()
    quit_app()
    write_in_place(CONFIG, open(PRISTINE).read())
    n.reload()
    app = launch()
    banner = [t for t in shown_labels(app) if "doesn't load the Settings file" in t]
    expect(banner, f"no banner for the missing line: {shown_labels(app)[:6]}")
    press(button(app, "Add the line…"))
    app = app105.root()
    expect(dialogs(app), "the banner's button showed no consent dialog")
    action("consent", "add")
    expect(open(CONFIG).read().endswith(f"{MARKER}\nrequire(\"threecol-settings\")\n"), "the line wasn't added back")
    time.sleep(0.5)
    app = app105.root()
    expect(not [t for t in shown_labels(app) if "doesn't load the Settings file" in t], "the banner stays")
    quit_app()


@check
def warns_about_settings_after_the_line():
    """A threecol setting after the require is named with its file:line."""
    fresh()
    first_save()
    quit_app()
    text = open(CONFIG).read() + "hl.config({ plugin = { threecol = { right_width = 0.3 } } })\n"
    write_in_place(CONFIG, text)
    line = text.count("\n")
    app = launch()
    want = f"hyprland.lua:{line}"
    expect([t for t in shown_labels(app) if "after the line that loads" in t and want in t],
           f"no warning naming {want}: {shown_labels(app)[:6]}")
    quit_app()


@check
def only_copy_when_it_cant_be_written():
    """A hyprland.lua the app can't write: Add it for me isn't offered, so the file stays as it is."""
    fresh()
    app = launch()
    os.chmod(CONFIG, 0o444)
    try:
        save_left_width(app, 0.3)
        app = app105.root()
        expect(dialogs(app), "the first Save showed no consent dialog")
        action("consent", "add")  # no such response: nothing happens
        expect(open(CONFIG).read() == open(PRISTINE).read(), "the read-only hyprland.lua was changed")
    finally:
        os.chmod(CONFIG, 0o644)
    quit_app()


@check
def move_rewrites_the_require():
    """Moving the Settings file into app/ asks first, then rewrites the require in place; Hyprland follows."""
    fresh()
    first_save()
    inode = os.stat(CONFIG).st_ino
    before = open(CONFIG).read()
    action("move-settings-to", MOVED)
    app = app105.root()
    expect(dialogs(app), "moving showed no consent dialog")
    expect(open(CONFIG).read() == before and os.path.exists(FILE), "something moved before the consent")
    action("consent", "add")
    text = open(CONFIG).read()
    expect(text.endswith(f"{MARKER}\nrequire(\"app.threecol\")\n"), f"the require wasn't rewritten: {text[-80:]!r}")
    expect(os.stat(CONFIG).st_ino == inode, "hyprland.lua has a new inode")
    expect(os.path.exists(MOVED) and not os.path.exists(FILE), "the Settings file didn't move")
    time.sleep(1.5)
    expect(errors() == [], f"config errors after the move: {errors()}")
    expect("float: 0.300000" in option("left_width"), f"left_width after the move: {option('left_width')!r}")
    want = f"Config: {CONFIG}  ·  Settings file: {MOVED}"
    expect(want in shown_labels(app105.root()), "the moved path isn't shown")
    quit_app()
    app = launch()
    expect(want in shown_labels(app), "the next start doesn't find the moved Settings file")
    quit_app()


@check
def move_with_copy_line_writes_the_new_file():
    """Review S1: Copy line on a move writes the Settings file in the new place and leaves hyprland.lua and the
    old file, which its require still loads, so neither the pasted line nor the old one loads a missing file."""
    fresh()
    first_save()
    before, settings = open(CONFIG).read(), open(FILE).read()
    action("move-settings-to", MOVED)
    expect(dialogs(app105.root()), "moving showed no consent dialog")
    action("consent", "copy")
    expect(open(CONFIG).read() == before, "Copy line changed hyprland.lua")
    expect(os.path.exists(MOVED) and open(MOVED).read() == settings, "Copy line didn't write the moved file")
    expect(os.path.exists(FILE), "Copy line removed the file the require still loads")
    time.sleep(1.5)
    expect(errors() == [], f"config errors after Copy line: {errors()}")
    labels = shown_labels(app105.root())
    expect(f"Config: {CONFIG}  ·  Settings file: {MOVED}" in labels, "the app doesn't use the moved file")
    expect(any(t and "doesn't load the Settings file" in t for t in labels),
           f"no missing-line banner for the moved file: {labels[:8]}")
    quit_app()


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    try:
        for x in (MINE if args == ["all"] else args):
            c.run_check(x)
    finally:
        quit_app()
        if os.path.exists(PRISTINE):
            write_in_place(CONFIG, open(PRISTINE).read())
        n.extra("")
