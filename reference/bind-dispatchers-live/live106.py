"""Live checks for #106: per-workspace overrides in the Settings app, in the nested Hyprland.

    python3 -I live106.py all | <id>...
    python3 -I live106.py tree <setting>   # not a check: print the app's accessible tree

The app opens on the nested workspace 1 with --config pointing into
nest/s106/, so its Settings file is nest/s106/threecol-settings.lua, and with
--select, as AT-SPI can't activate a list row. The nested config loads that
file through nest/extra.lua, after a rule that gives workspace 5 the dwindle
layout. The app is driven through AT-SPI, as in live105.py: no key is pressed
and the mouse never moves.
"""
import os, subprocess, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import live105 as app105
import nest as n
from live105 import Atspi, button, find, labels, press, role, sensitive

expect = c.expect
MINE = []
APP = app105.APP
DIR = os.path.join(n.NEST, "s106")
CONFIG = os.path.join(DIR, "hyprland.lua")
FILE = os.path.join(DIR, "threecol-settings.lua")
sys.path.insert(0, os.path.join(n.REPO, "settings"))
import catalogue  # noqa: E402
import settings_file  # noqa: E402

CAT = catalogue.load()
NOT_THREECOL = "Workspace 5 uses dwindle, not threecol. The override is still saved."
GLOBAL_ONLY = "Global only: this setting applies to every workspace and can't be set per workspace."


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


# ---- the app, with its own Settings file ----

def launch(select):
    n.d(f"hl.dsp.exec_cmd('python3 {APP} --config {CONFIG} --select {select}', {{ workspace = '1 silent' }})")
    for _ in range(100):
        if app105.windows():
            time.sleep(0.8)
            return app105.root()
        time.sleep(0.1)
    raise RuntimeError("the app's window never appeared")


def processes():
    out = subprocess.run(["pgrep", "-f", f"{APP} --config {CONFIG}"], capture_output=True, text=True).stdout
    return [int(p) for p in out.split()]


def quit_app():
    for pid in processes():
        n.term(pid)
    for _ in range(50):
        if not processes() and not app105.windows():
            break
        time.sleep(0.1)


def fresh(overrides=None):
    """No app running; a Settings file with just `overrides`, loaded by the nested config."""
    quit_app()
    os.makedirs(DIR, exist_ok=True)
    open(FILE, "w").write(settings_file.write(CAT, {}, overrides or {}))
    n.extra(f'hl.workspace_rule({{ workspace = "5", layout = "dwindle" }})\ndofile("{FILE}")')
    n.reload()


def row(app, title):
    """The Per workspace row titled `title`."""
    got = [a for a in find(app, lambda a: a.get_name() == title and a.get_role() == Atspi.Role.LIST_ITEM)]
    expect(got, f"no row {title!r}")
    return got[0]


def row_button(app, title, name):
    """The button `name` on the Per workspace row `title`."""
    got = [a for a in find(row(app, title), role(Atspi.Role.BUTTON)) if a.get_name() == name]
    expect(got, f"no {name!r} button on {title!r}")
    return got[0]


def row_labels(app, title):
    return [a.get_name() for a in find(row(app, title), role(Atspi.Role.LABEL))]


def add_workspace(app, text):
    [entry] = find(app, lambda a: a.get_role() in (Atspi.Role.ENTRY, Atspi.Role.TEXT)
                   and a.get_name() == "Add a workspace") or [None]
    expect(entry is not None, "no Add a workspace entry")
    entry.get_editable_text_iface().set_text_contents(text)
    time.sleep(0.4)
    add_row = [a for a in find(app, role(Atspi.Role.LIST_ITEM)) if a.get_name().startswith("Add a workspace")]
    add = [a for a in find(add_row[0], role(Atspi.Role.BUTTON)) if a.get_name() == "Add"] if add_row else []
    expect(len(add) == 1 and sensitive(add[0]), "no Add button to press on Add a workspace")
    press(add[0])


# ---- checks ----

@check
def reaches_workspace():
    """A Left Row limit of 0 set for workspace 3 in the app reaches workspace 3 after Save and hyprctl reload."""
    fresh()
    n.spawn(3, "T1")
    n.spawn(3, "T2")
    time.sleep(0.5)
    g = n.geo(3)
    expect(g["T2"][0] < g["T1"][0], f"T2 isn't Left of Master before: {g}")
    app = launch("left_rows")
    add_workspace(app, "3")
    expect("Workspace 3" in labels(app), "no Workspace 3 row after Add a workspace")
    expect(not sensitive(button(app, "Save")), "adding a workspace alone made it dirty")
    press(row_button(app, "Workspace 3", "Set its own"))
    spins = find(row(app, "Workspace 3"), role(Atspi.Role.SPIN_BUTTON))
    expect(len(spins) == 1, f"{len(spins)} numbers on Workspace 3 after Set its own")
    spins[0].get_value_iface().set_current_value(0)
    time.sleep(0.4)
    expect("Unsaved changes" in labels(app), "no 'Unsaved changes' after an override")
    press(button(app, "Save"))
    text = open(FILE).read()
    expect('hl.workspace_rule({\n    workspace = "3",\n    layout_opts = {\n        left_rows = 0,\n    },\n})'
           in text, f"no rule for workspace 3: {text!r}")
    expect("layout =" not in text and "monitor" not in text, "the rule holds more than layout_opts")
    luac = subprocess.run(["luac", "-p", FILE], capture_output=True, text=True)
    expect(luac.returncode == 0, f"luac -p: {luac.stderr.strip()}")
    n.reload()
    g = n.geo(3)
    expect(g["T2"][0] > g["T1"][0], f"T2 isn't Right of Master after the reload: {g}")
    expect(n.layout(3) == "threecol", f"workspace 3 uses {n.layout(3)} after the reload")
    quit_app()
    n.kill("T1")
    n.kill("T2")
    fresh()


@check
def back_to_global():
    """↺ on a workspace row clears just that override; Save drops a workspace with none left."""
    fresh({"3": {"left_rows": 0, "fill_first": "right"}, "4": {"left_rows": 2}, "name:web": {"left_rows": 3}})
    app = launch("left_rows")
    got = labels(app)
    expect("Workspace 3" in got and "Workspace 4" in got and "name:web" in got, f"rows read back: {got}")
    press(row_button(app, "Workspace 4", "Back to global"))
    press(row_button(app, "Workspace 3", "Back to global"))
    expect("Unsaved changes" in labels(app), "not dirty after ↺")
    expect("global" in row_labels(app, "Workspace 3"), f"Workspace 3 after ↺: {row_labels(app, 'Workspace 3')}")
    expect(find(row(app, "name:web"), role(Atspi.Role.SPIN_BUTTON)), "name:web lost its own value")
    press(button(app, "Save"))
    got = settings_file.read_overrides(CAT, open(FILE).read())
    expect(got == {"3": {"fill_first": "right"}, "name:web": {"left_rows": 3}}, f"saved overrides: {got}")
    quit_app()
    fresh()


@check
def round_trip():
    """Overrides read back from the Settings file into the next start."""
    fresh({"3": {"left_rows": "unlimited"}, "special:x": {"left_rows": 2}})
    app = launch("left_rows")
    [toggle] = [a for a in find(row(app, "Workspace 3"), role(Atspi.Role.TOGGLE_BUTTON))] or [None]
    expect(toggle is not None and toggle.get_state_set().contains(Atspi.StateType.PRESSED),
           "Workspace 3 doesn't show Unlimited")
    spins = find(row(app, "special:x"), role(Atspi.Role.SPIN_BUTTON))
    expect(spins and spins[0].get_value_iface().get_current_value() == 2, "special:x doesn't show 2")
    expect(not sensitive(button(app, "Save")), "dirty right after start")
    quit_app()
    fresh()


@check
def notes():
    """The not-threecol note shows on workspace 5 only; a global-only setting says so."""
    fresh({"3": {"left_rows": 0}, "5": {"left_rows": 2}})
    n.spawn(5, "T5")  # a live workspace 5: hyprctl reports a live workspace's layout, not a rule's
    expect(n.layout(5) == "dwindle", f"workspace 5 uses {n.layout(5)}")
    app = launch("left_rows")
    got = labels(app)
    expect(got.count(NOT_THREECOL) == 1, f"the not-threecol note shows {got.count(NOT_THREECOL)} times")
    expect(NOT_THREECOL in row_labels(app, "Workspace 5"), "the note isn't on Workspace 5's row")
    expect(GLOBAL_ONLY not in got, "a per-workspace setting says global only")
    quit_app()
    n.kill("T5")
    app = launch("min_width")
    got = labels(app)
    expect(GLOBAL_ONLY in got, "Smallest side width doesn't say global only")
    expect("Per workspace" not in got and "Workspace 3" not in got, "a global-only setting has a Per workspace list")
    quit_app()
    fresh()


# ---- for writing checks ----

def dump(node, depth=0):
    try:
        print("  " * depth + f"{node.get_role_name()} {node.get_name()!r}")
        for i in range(node.get_child_count()):
            child = node.get_child_at_index(i)
            if child is not None:
                dump(child, depth + 1)
    except Exception as e:
        print("  " * depth + f"! {e}")


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    if args[:1] == ["tree"]:
        fresh({"3": {"left_rows": 0}, "5": {"left_rows": "unlimited"}})
        dump(launch(args[1] if len(args) > 1 else "left_rows"))
        quit_app()
        sys.exit()
    for x in (MINE if args == ["all"] else args):
        c.run_check(x)
