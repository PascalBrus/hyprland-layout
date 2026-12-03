"""Live checks for #107: warnings from the resolveSettings port in the Settings app, in the nested Hyprland.

    python3 -I live107.py all | <id>...

Set up as live106.py: the app opens on the nested workspace 1 with --config
pointing into nest/s107/ and --select, as AT-SPI can't activate a list row.
It is driven through AT-SPI: no key is pressed and the mouse never moves.
"""
import os, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import live105 as app105
import nest as n
from live105 import Atspi, button, find, labels, press, role, sensitive, showing

expect = c.expect
MINE = []
APP = app105.APP
DIR = os.path.join(n.NEST, "s107")
CONFIG = os.path.join(DIR, "hyprland.lua")
FILE = os.path.join(DIR, "threecol-settings.lua")
sys.path.insert(0, os.path.join(n.REPO, "settings"))
import catalogue  # noqa: E402
import settings_file  # noqa: E402

CAT = catalogue.load()
UNEQUAL = "Centred Master needs equal side widths, but Left width is 0.2 and Right width is 0.3."
BELOW = "Workspace 3: Left width 0.2 is below Smallest side width 0.3."


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


# ---- the app, with its own Settings file ----

def processes():
    import subprocess
    out = subprocess.run(["pgrep", "-f", f"{APP} --config {CONFIG}"], capture_output=True, text=True).stdout
    return [int(p) for p in out.split()]


def quit_app():
    for pid in processes():
        n.term(pid)
    for _ in range(50):
        if not processes() and not app105.windows():
            break
        time.sleep(0.1)


def fresh(values=None, overrides=None):
    """No app running; a Settings file with `values` and `overrides`."""
    quit_app()
    os.makedirs(DIR, exist_ok=True)
    open(FILE, "w").write(settings_file.write(CAT, values or {}, overrides or {}))


def launch(select):
    n.d(f"hl.dsp.exec_cmd('python3 {APP} --config {CONFIG} --select {select}', {{ workspace = '1 silent' }})")
    for _ in range(100):
        if app105.windows():
            time.sleep(0.8)
            return app105.root()
        time.sleep(0.1)
    raise RuntimeError("the app's window never appeared")


def shown(app, r):
    return [a for a in find(app, role(r)) if showing(a)]


def shown_labels(app):
    return [a.get_name() for a in shown(app, Atspi.Role.LABEL)]


def badges(app):
    """The list rows showing a warning badge, by their title."""
    settings = {s.label for s in CAT.settings}
    return sorted({item.get_name() for item in shown(app, Atspi.Role.LIST_ITEM) if item.get_name() in settings
                   and find(item, lambda a: a.get_name() == "Warning" and showing(a))})


def count(app):
    got = [x for x in shown_labels(app) if x.endswith(" warning") or x.endswith(" warnings")]
    return got[0] if got else None


def shown_button(app, name):
    got = [a for a in shown(app, Atspi.Role.BUTTON) if a.get_name() == name]
    expect(got, f"no {name!r} button showing; buttons: {[a.get_name() for a in shown(app, Atspi.Role.BUTTON)]}")
    return got[0]


# ---- checks ----

@check
def badge_inline_links_count():
    """Unequal widths with Centred Master: badges on all three, the inline warning with links, '1 warning' by Save."""
    fresh({"left_width": 0.2, "right_width": 0.3})
    app = launch("left_width")
    expect(count(app) == "1 warning", f"count by Save: {count(app)!r}")
    expect(badges(app) == ["Centred Master", "Left width", "Right width"], f"badges: {badges(app)}")
    expect(UNEQUAL in shown_labels(app), f"no inline warning: {shown_labels(app)}")
    shown_button(app, "Centred Master")
    shown_button(app, "Use 0.25 each")
    expect(not sensitive(button(app, "Save")), "dirty right after start")
    press(shown_button(app, "Right width"))
    expect("Right width" in shown_labels(app) and UNEQUAL in shown_labels(app),
           "the Right width link didn't open Right width with its warning")
    shown_button(app, "Left width")  # the link back
    quit_app()
    fresh()


@check
def fix_clears():
    """'Use 0.25 each' sets both widths, clears the badges, the warning and the count; Save writes them."""
    fresh({"left_width": 0.2, "right_width": 0.3})
    app = launch("left_width")
    press(shown_button(app, "Use 0.25 each"))
    expect(count(app) is None, f"count after the fix: {count(app)!r}")
    expect(badges(app) == [], f"badges after the fix: {badges(app)}")
    expect(UNEQUAL not in shown_labels(app), "the warning stayed")
    [spin] = [s for s in shown(app, Atspi.Role.SPIN_BUTTON)] or [None]
    expect(spin is not None and abs(spin.get_value_iface().get_current_value() - 0.25) < 1e-9, "Left width isn't 0.25")
    press(button(app, "Save"))
    got = settings_file.read(CAT, open(FILE).read())
    # 0.25 is the default, so the Settings file leaves both out.
    expect("left_width" not in got and "right_width" not in got, f"saved: {got}")
    quit_app()
    fresh()


@check
def live_and_never_blocks():
    """A change that breaks a rule warns at once, and Save still saves it."""
    fresh()
    app = launch("left_width")
    expect(count(app) is None and badges(app) == [], "warnings with the defaults")
    [spin] = shown(app, Atspi.Role.SPIN_BUTTON)
    spin.get_value_iface().set_current_value(0.4)
    time.sleep(0.4)
    expect(count(app) == "1 warning", f"count after the change: {count(app)!r}")
    expect("Centred Master needs equal side widths, but Left width is 0.4 and Right width is 0.25." in shown_labels(app),
           "no inline warning after the change")
    shown_button(app, "Use 0.325 each")
    expect(sensitive(button(app, "Save")), "Save is blocked by a warning")
    press(button(app, "Save"))
    got = settings_file.read(CAT, open(FILE).read())
    expect(got.get("left_width") == 0.4, f"saved: {got}")
    expect(count(app) == "1 warning", "the warning went with Save")
    quit_app()
    fresh()


@check
def workspace_row():
    """A global min_width that only breaks workspace 3's override warns on its row; the fix sets the override."""
    values = {"centre_master": False, "min_width": 0.3, "left_width": 0.3, "right_width": 0.3}
    fresh(values, {"3": {"left_width": 0.2}})
    app = launch("left_width")
    expect(count(app) == "1 warning", f"count: {count(app)!r}")
    expect(badges(app) == ["Left width", "Smallest side width"], f"badges: {badges(app)}")
    got = shown_labels(app)
    expect(got.count(BELOW) == 1, f"the workspace warning shows {got.count(BELOW)} times")
    # It is the row under Workspace 3, not the card under the All workspaces control.
    items = [a for a in shown(app, Atspi.Role.LIST_ITEM)]
    names = [a.get_name() for a in items]
    at = next(i for i, a in enumerate(items) if BELOW in [x.get_name() for x in find(a, role(Atspi.Role.LABEL))])
    expect(at > 0 and names[at - 1] == "Workspace 3", f"the warning isn't right under Workspace 3: {names}")
    quit_app()
    app = launch("min_width")
    expect(BELOW in shown_labels(app), "Smallest side width doesn't show the workspace's warning")
    press(shown_button(app, "Use 0.3"))
    expect(count(app) is None, f"count after the fix: {count(app)!r}")
    press(button(app, "Save"))
    text = open(FILE).read()
    expect(settings_file.read_overrides(CAT, text) == {"3": {"left_width": 0.3}}, f"saved overrides: {text}")
    expect(settings_file.read(CAT, text).get("min_width") == 0.3, "the fix moved the global min_width")
    quit_app()
    fresh()


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    for x in (MINE if args == ["all"] else args):
        c.run_check(x)
