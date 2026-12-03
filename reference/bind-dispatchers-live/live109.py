"""Live checks for #109: Record mode for key combos, run inside the nested Hyprland.

    python3 -I live109.py all | <id>...

The app opens as in live108.py. nest/extra.lua adds two binds that touch a
file when they run: SUPER + ALT + K, and SUPER + ALT + J with dont_inhibit.

These checks press keys, but only on the nested Hyprland: `vkbd` (built from
vkbd.c into the harness) is a virtual keyboard (zwp_virtual_keyboard_v1)
connected to the nested instance's own Wayland socket, never the outer
session's, so its keys go through the nested Hyprland's binds the way a real
keyboard's would and cannot reach the author's session. The mouse never moves.
"""
import json, os, subprocess, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)

import checks as c
import live105 as app
import live108 as typed
import nest as n

expect = c.expect
MINE = []
app.DIR = os.path.join(n.NEST, "s109")
app.CONFIG = os.path.join(app.DIR, "hyprland.lua")
app.FILE = os.path.join(app.DIR, "threecol-settings.lua")
accessible, open_entry, FOCUS = typed.accessible, typed.open_entry, typed.FOCUS

VKBD = os.path.join(S, "vkbd")
SOURCE = os.path.join(os.path.dirname(os.path.realpath(__file__)), "vkbd.c")
FIRED = {"K": os.path.join(S, "fired_k"), "J": os.path.join(S, "fired_j")}
BINDS = (f'hl.bind("SUPER + ALT + K", hl.dsp.exec_cmd("touch {FIRED["K"]}"))\n'
         f'hl.bind("SUPER + ALT + J", hl.dsp.exec_cmd("touch {FIRED["J"]}"), {{ dont_inhibit = true }})\n')
TARGET = "Focus left"


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


# ---- keys, on the nested instance only ----

def nested_socket():
    """The nested instance's Wayland socket as an absolute path; refuses the outer session's."""
    sock = n.instance()["wl_socket"]
    path = sock if sock.startswith("/") else os.path.join(os.environ["XDG_RUNTIME_DIR"], sock)
    outer = os.environ.get("WAYLAND_DISPLAY", "")
    outer = outer if outer.startswith("/") else os.path.join(os.environ["XDG_RUNTIME_DIR"], outer)
    env = dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE=n.OUTER)
    outers = [i["wl_socket"] for i in json.loads(subprocess.run(["hyprctl", "instances", "-j"], capture_output=True,
                                                                text=True, env=env).stdout or "[]")
              if i["instance"] == n.OUTER]
    assert n.HIS != n.OUTER and os.path.realpath(path) != os.path.realpath(outer) and sock not in outers, \
        "refusing to press keys on the outer session"
    return path


def keys(*combos):
    """Press each combo (e.g. "super+alt+k") on the nested Hyprland, through its own socket."""
    if not os.path.exists(VKBD) or os.path.getmtime(VKBD) < os.path.getmtime(SOURCE):
        flags = subprocess.run(["pkg-config", "--cflags", "--libs", "wayland-client", "xkbcommon"],
                               capture_output=True, text=True, check=True).stdout.split()
        subprocess.run(["cc", "-O2", "-o", VKBD, SOURCE, *flags], check=True)
    subprocess.run([VKBD, nested_socket(), *combos], check=True, timeout=20)
    time.sleep(0.5)


def fired(key):
    """Whether the bind on SUPER + ALT + `key` ran since the last check; clears it."""
    time.sleep(0.3)
    ran = os.path.exists(FIRED[key])
    if ran:
        os.remove(FIRED[key])
    return ran


# ---- the app ----

def start():
    """The app on Focus left or right, in Record mode, with the window focused."""
    for p in FIRED.values():
        if os.path.exists(p):
            os.remove(p)
    c.cfg(rules=BINDS)
    app.fresh()
    app.launch()
    a = app.root()
    open_entry(FOCUS)
    focus_app()
    app.press(accessible(a, "Record")[0])
    time.sleep(0.3)
    return a


def focus_app():
    n.d(f'hl.dsp.focus({{ window = "class:{app.APP_ID}" }})')
    time.sleep(0.3)
    expect(app.active().get("class") == app.APP_ID, f"the app isn't focused: {app.active().get('class')}")


def record_button(a):
    return accessible(a, f"Record a combo for {TARGET}")[0]


def recording(a):
    return record_button(a).get_state_set().contains(app.Atspi.StateType.PRESSED)


def record(a):
    app.press(record_button(a))
    expect(recording(a), "the record button isn't pressed after pressing it")


def chips(a):
    return sorted(x.get_name()[len("Remove "):] for x in app.find(a, lambda x: app.showing(x)
                                                                  and x.get_name().startswith("Remove ")))


# ---- checks ----

@check
def bound_combo_reaches_the_app():
    """While Record is on, SUPER + ALT + K (bound to touch a file) is recorded and doesn't run; once the
    combo is in, the bind runs again. A dont_inhibit bind still runs and is listed as reserved; SUPER +
    SHIFT + 1 is recorded as such, not as exclam."""
    a = start()
    keys("super+alt+k")
    expect(fired("K"), "SUPER + ALT + K didn't run before recording (vkbd or the bind is broken)")
    shown = " ".join(app.labels(a))
    expect("SUPER + ALT + J" in shown and "Reserved" in shown, "the dont_inhibit combo isn't listed as reserved")

    record(a)
    keys("super+alt+k")
    expect(not fired("K"), "SUPER + ALT + K ran while recording")
    expect("SUPER + ALT + K" in chips(a), f"SUPER + ALT + K wasn't recorded: chips {chips(a)}")
    expect(not recording(a), "still recording after a combo")
    keys("super+alt+k")
    expect(fired("K"), "SUPER + ALT + K doesn't run after the combo was recorded: shortcuts not restored")

    record(a)
    keys("super+alt+j")
    expect(fired("J"), "the dont_inhibit bind SUPER + ALT + J didn't run while recording")
    expect("SUPER + ALT + J" not in chips(a), "a dont_inhibit combo reached the app")
    keys("Escape")

    record(a)
    keys("super+shift+1")
    expect("SUPER + SHIFT + 1" in chips(a), f"SUPER + SHIFT + 1 wasn't recorded by its base key: chips {chips(a)}")
    app.quit_app()


@check
def esc_restores_shortcuts():
    """Esc stops recording with no combo, and SUPER + ALT + K runs again."""
    a = start()
    record(a)
    keys("Escape")
    expect(not recording(a), "still recording after Esc")
    expect(chips(a) == [], f"Esc added a combo: {chips(a)}")
    keys("super+alt+k")
    expect(fired("K"), "SUPER + ALT + K doesn't run after Esc: shortcuts not restored")
    app.quit_app()


@check
def focus_loss_restores_shortcuts():
    """Focusing another window stops recording; back on the app, SUPER + ALT + K runs again."""
    a = start()
    n.spawn(1, "T1")
    focus_app()
    record(a)
    n.focus("T1")
    time.sleep(0.3)
    expect(app.active().get("title") == "T1", "T1 didn't take focus")
    expect(not recording(a), "still recording after the window lost focus")
    focus_app()
    keys("super+alt+k")
    expect(fired("K"), "SUPER + ALT + K doesn't run after focus came back: shortcuts not restored")
    expect(chips(a) == [], f"a combo was recorded: {chips(a)}")
    app.quit_app()


if __name__ == "__main__":
    args = sys.argv[1:]
    names = MINE if args == ["all"] else args
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    for x in names:
        c.run_check(x)
