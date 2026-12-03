"""Live checks for #116: the Settings app with an older threecol build, threecol not loaded, or no Hyprland.

    LIVE116_OLD_SO=<older threecol.so> python3 -I live116.py all | <id>...

Set up as live98.py: nest/hyprland.lua requires nest/threecol-settings.lua,
so a Save reloads by itself. The older build is threecol at 163eee8 (before
#81), which lacks the five wrap.* settings and binds.focus / binds.swap and
has a bool plugin:threecol:wrap instead. Build it once outside the repo:

    git archive 163eee8 | tar -x -C <dir> && cmake -S <dir> -B <dir>/build && cmake --build <dir>/build --target threecol

`hyprctl plugin load` and `plugin unload` each reload the config (a
configreloaded on socket2, checked on 0.57.2), so the app redetects on
them. To see that detection isn't polled, and that it reruns after a Save's
reload, check_again_and_after_save starts the app with a hyprctl in front
of the real one on its PATH that hides threecol from `plugin list` while
nest/s116/hide exists: that changes what the app would detect with no
reload. The app is driven over AT-SPI and its win.* actions on D-Bus: no
key is pressed and the mouse never moves.
"""
import json, os, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import live105 as app105
import live113 as l13
import live98 as l98
import nest as n
from live105 import Atspi, button, find, press, role, sensitive

expect = c.expect
MINE = []
SO = l13.SO
OLD_SO = os.environ.get("LIVE116_OLD_SO", "")
DIR = os.path.join(n.NEST, "s116")
HIDE = os.path.join(DIR, "hide")
BIN = os.path.join(DIR, "bin")
# What the 163eee8 build lacks, as the Catalogue names it.
OLD_LACKS = {"wrap.focus", "wrap.swap", "wrap.move", "wrap.swap_next", "wrap.cycle_next", "binds.focus", "binds.swap"}
COUNT = f"{len(OLD_LACKS)} settings need a newer threecol"
NEEDS = "-- threecol-settings: needs newer threecol: "
NOT_LOADED = "threecol isn't loaded: changes are saved but take effect once it is."
DOWN = "Hyprland isn't running: changes are saved and take effect the next time it starts"
CHANGED = "Saved; your threecol build changed, Save updates the file"


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def shown():
    return l13.shown_labels(app105.root())


def starting(text):
    return [t for t in shown() if t and t.startswith(text)]


def errors():
    return [e for e in json.loads(n.hc("configerrors", "-j") or "[]") if e]


def loaded():
    return n.hc("plugin", "list")


def swap_build(so):
    """Unload whatever threecol is loaded and load `so` (None: none). Each reloads the config."""
    for path in (SO, OLD_SO):
        if path:
            n.hc("plugin", "unload", path)
    l13.wait_for(lambda: "threecol" not in loaded())
    if so:
        n.hc("plugin", "load", so)
        l13.wait_for(lambda: "threecol" in loaded())
    time.sleep(1.0)


def old_build():
    expect(os.path.exists(OLD_SO), f"no older build at LIVE116_OLD_SO={OLD_SO!r}; see this file's docstring")
    swap_build(OLD_SO)
    expect("no such option" in l13.option("wrap:focus"), "the older build has wrap.focus")
    expect("no such option" not in l13.option("binds:swap_next"), "the older build lacks binds.swap_next")


def wrap_focus_off_saved():
    """The Settings file as an earlier Save with the older build left it: wrap.focus off, commented out."""
    open(l98.FILE, "w").write(l98.settings_file.write(l98.CAT, {"wrap.focus": False}, missing={"wrap.focus"}))
    n.reload()


def missing_count():
    return starting(COUNT)


def switch_sensitive():
    [switch] = find(app105.root(), role(Atspi.Role.SWITCH)) or [None]
    expect(switch is not None, "no switch in the inspector")
    return switch is not None and sensitive(switch)


def hiding_hyprctl():
    """A hyprctl that answers `-j plugin list` with [] while HIDE exists, and is the real one otherwise."""
    os.makedirs(BIN, exist_ok=True)
    path = os.path.join(BIN, "hyprctl")
    with open(path, "w") as f:
        f.write(f'#!/bin/sh\nif [ -e "{HIDE}" ] && [ "$*" = "-j plugin list" ]; then echo "[]"; exit 0; fi\n'
                'exec /usr/bin/hyprctl "$@"\n')
    os.chmod(path, 0o755)


# ---- checks ----

@check
def older_build_greys_out():
    """With the older build, the settings it lacks are greyed out with "Needs a newer threecol" and counted by
    Save; the inspector says so, gives hyprpm update and the saved value, and its switch is off limits. A Save
    keeps them commented out, the wrap table too, so Hyprland lists no config error."""
    try:
        l98.required()
        old_build()
        wrap_focus_off_saved()
        expect(errors() == [], f"config errors with the commented-out lines: {errors()}")
        app = l98.launch("wrap.focus")
        expect(missing_count(), f"no count by Save: {shown()[:12]}")
        expect(shown().count("Needs a newer threecol") >= 5, f"the Looping rows aren't marked: {shown()}")
        for text in ("Your threecol build doesn't have this setting yet", "hyprpm update",
                     "Saved as off, not applied until you update"):
            expect(text in shown(), f"the inspector lacks {text!r}: {shown()}")
        expect(not switch_sensitive(), "wrap.focus's switch can be changed")
        l13.action("open", "left_width")
        expect(sensitive(app105.spin(app105.root())), "left_width is greyed out too")
        l98.set_left_width(app, 0.31)
        l98.save(app)
        expect(l13.wait_for(lambda: "float: 0.310000" in l98.left_width()), "the Save isn't applied")
        text = open(l98.FILE).read()
        expect(f"{NEEDS}focus = false," in text and f"{NEEDS}wrap = {{" in text and "left_width = 0.31," in text,
               f"the Settings file:\n{text}")
        expect(errors() == [], f"config errors after the Save: {errors()}")
        expect(missing_count(), "the count went after the Save's reload with the same build")
    finally:
        l98.quit_app()
        swap_build(SO)


@check
def newer_build_brings_the_value_back():
    """Loading a newer build under the running app (its reload reruns detection) ungreys the settings; Save
    turns on, writes the commented-out value as a setting again, and Hyprland applies it."""
    try:
        l98.required()
        old_build()
        wrap_focus_off_saved()
        l98.launch("wrap.focus")
        expect(missing_count(), f"no count by Save: {shown()[:12]}")
        swap_build(SO)
        expect(l13.wait_for(lambda: not missing_count(), 4.0), "the count stays with the newer build")
        expect(switch_sensitive(), "wrap.focus's switch is still off limits")
        expect(CHANGED in shown(), f"subtitle: {shown()[:8]}")
        expect(sensitive(button(app105.root(), "Save")), "Save is off with the file to update")
        l98.save(app105.root())
        expect(l13.wait_for(lambda: '"bool": false' in n.hc("getoption", "-j", "plugin:threecol:wrap:focus")),
               f"wrap.focus isn't applied: {l13.option('wrap:focus')!r}")
        text = open(l98.FILE).read()
        expect(NEEDS not in text and "focus = false," in text, f"the Settings file:\n{text}")
        expect(errors() == [], f"config errors after the Save: {errors()}")
    finally:
        l98.quit_app()
        swap_build(SO)


@check
def check_again_and_after_save():
    """Detection isn't polled: what hyprctl says changes, with no reload, and the app shows the same until
    Check again. A Save's reload reruns it too."""
    try:
        l98.required()
        hiding_hyprctl()
        open(HIDE, "w").close()
        app = l98.launch("left_width", env=f"PATH={BIN}:$PATH")
        expect(starting(NOT_LOADED), f"no not-loaded banner with threecol hidden: {shown()[:8]}")
        os.remove(HIDE)
        time.sleep(2.0)
        expect(starting(NOT_LOADED), "the banner went with no Check again: polled?")
        l13.action("check-again")
        expect(l13.wait_for(lambda: not starting(NOT_LOADED), 3.0), "the banner stays after Check again")
        open(HIDE, "w").close()
        time.sleep(2.0)
        expect(not starting(NOT_LOADED), "the banner came back with no reload: polled?")
        l98.set_left_width(app105.root(), 0.33)
        l98.save(app105.root())
        expect(l13.wait_for(lambda: starting(NOT_LOADED), 6.0), "no detection after the Save's reload")
    finally:
        if os.path.exists(HIDE):
            os.remove(HIDE)
        l98.quit_app()


@check
def threecol_not_loaded():
    """With threecol unloaded, a banner gives the load step and its Check again; nothing is greyed out. Loading
    threecol (a reload) takes the banner away."""
    try:
        l98.required()
        swap_build(None)
        l98.launch("wrap.focus")
        expect(starting(NOT_LOADED), f"no not-loaded banner: {shown()[:8]}")
        expect(not missing_count() and "Needs a newer threecol" not in shown(), "greyed out without threecol")
        expect(switch_sensitive(), "wrap.focus's switch is off limits without threecol")
        press(button(app105.root(), "Check again"))
        expect(starting(NOT_LOADED), "the banner went on Check again with threecol still unloaded")
        swap_build(SO)
        expect(l13.wait_for(lambda: not starting(NOT_LOADED), 4.0), "the banner stays with threecol loaded")
    finally:
        l98.quit_app()
        swap_build(SO)


@check
def hyprland_not_running():
    """Without a Hyprland to reach, a banner says so and everything stays editable."""
    try:
        l98.required()
        app = l98.launch(f"wrap.focus --config {l98.CONFIG}", env="-u HYPRLAND_INSTANCE_SIGNATURE")
        expect(DOWN in shown(), f"no not-running banner: {shown()[:8]}")
        expect(not starting(NOT_LOADED) and not missing_count(), "another detection banner or the count")
        expect(switch_sensitive(), "wrap.focus's switch is off limits")
        expect([b for b in find(app, role(Atspi.Role.BUTTON)) if b.get_name() == "Check again"
                and app105.showing(b)], "no Check again on the banner")
    finally:
        l98.quit_app()


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    try:
        for x in (MINE if args == ["all"] else args):
            c.run_check(x)
    finally:
        l98.put_back()
