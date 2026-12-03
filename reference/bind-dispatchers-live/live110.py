"""Live checks for #110: key clashes in the Settings app, run inside the nested Hyprland.

    python3 -I live110.py all | <id>...

The app opens as in live108.py, with its Settings file in
nest/s110/threecol-settings.lua, and combos are typed into it over AT-SPI.
For the outside bind, nest/extra.lua binds SUPER + U to an exec_cmd before
the app starts; after Save it also loads the Settings file, so
`hyprctl binds -j` shows whether that bind survived. No key is pressed.
"""
import os, socket, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)

import checks as c
import live105 as app
import live108 as l8
import nest as n

expect = c.expect
MINE = []
app.DIR = os.path.join(n.NEST, "s110")
app.CONFIG = os.path.join(app.DIR, "hyprland.lua")
app.FILE = l8.FILE = FILE = os.path.join(app.DIR, "threecol-settings.lua")
FOCUS = l8.FOCUS  # Focus left or right: targets Focus left and Focus right
CHAIN = 'hl.dsp.layout("focus l")'  # Chain focus, another dispatcher
OUTSIDE = 'hl.bind("SUPER + U", hl.dsp.exec_cmd("true"))'


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def toast(a, combo, label):
    return [x for x in app.find(a, app.showing) if x.get_name() == f"{combo} taken from {label}"]


def toast_comes(a, combo, label):
    """The toast, once it shows: the app takes up to a few tenths of a second to add it."""
    for _ in range(30):
        if found := toast(a, combo, label):
            return found
        time.sleep(0.1)
    return []


def undo_buttons(a):
    return [x for x in l8.accessible(a, "Undo") if x.get_role() == app.Atspi.Role.BUTTON]


def chip_owner():
    """Which Focus target the file binds SUPER + Y to: left, right, or None."""
    text = l8.file_text()
    for side in ("left", "right"):
        if f'hl.bind("SUPER + Y", hl.dsp.focus({{ direction = "{side}" }})' in text:
            return side
    return None


GTK_CONFIG = os.path.join(app.DIR, "xdg")


def launch():
    """Start the app with animations off, its stderr in nest/s110/log.

    The nested window sits hidden on the outer workspace 9, where its frame
    clock doesn't tick: a dismissed toast never finishes its hide animation
    and stays in the accessible tree. Without portals (GDK_DEBUG) GTK reads
    gtk-enable-animations from settings.ini.
    """
    os.makedirs(os.path.join(GTK_CONFIG, "gtk-4.0"), exist_ok=True)
    with open(os.path.join(GTK_CONFIG, "gtk-4.0", "settings.ini"), "w") as f:
        f.write("[Settings]\ngtk-enable-animations=0\n")
    command = (f"env GDK_DEBUG=no-portals XDG_CONFIG_HOME={GTK_CONFIG} "
               f"python3 {app.APP} --config {app.CONFIG} >> {app.DIR}/log 2>&1")
    n.d(f"hl.dsp.exec_cmd('{command}', {{ workspace = '1 silent' }})")
    for _ in range(100):
        if app.windows():
            time.sleep(0.8)
            return
        time.sleep(0.1)
    raise RuntimeError("the app's window never appeared")


def start(extra=""):
    app.fresh()
    n.extra(extra)
    n.reload()
    launch()
    a = app.root()
    l8.open_entry(FOCUS)
    return a


@check
def move_toast_and_undo():
    """SUPER + Y typed for Focus right while Focus left holds it moves it, with a toast that outlives the
    default 5 s; Undo gives it back to Focus left and closes the toast."""
    a = start()
    l8.type_combo(a, "Focus left", "SUPER + Y")
    l8.type_combo(a, "Focus right", "super + y")
    expect(toast_comes(a, "SUPER + Y", "Focus left"), "no 'SUPER + Y taken from Focus left' toast")
    expect(len(l8.accessible(a, "Remove SUPER + Y")) == 1, "SUPER + Y isn't on exactly one target after the move")
    time.sleep(7)
    expect(toast(a, "SUPER + Y", "Focus left"), "the toast went away by itself")
    app.press(undo_buttons(a)[0])
    time.sleep(0.6)
    expect(not toast(a, "SUPER + Y", "Focus left"), "the toast stays after Undo")
    app.press(app.button(a, "Save"))
    expect(chip_owner() == "left", f"after Undo SUPER + Y is on {chip_owner()}, want left")
    app.quit_app()


@check
def leaving_or_saving_makes_the_move_final():
    """The toast closes when another entry is opened, and on Save; the move stays."""
    a = start()
    l8.type_combo(a, "Focus left", "SUPER + Y")
    l8.type_combo(a, "Focus right", "SUPER + Y")
    expect(toast_comes(a, "SUPER + Y", "Focus left"), "no toast after the first move")
    l8.open_entry(CHAIN)
    time.sleep(0.6)
    expect(not toast(a, "SUPER + Y", "Focus left") and not undo_buttons(a), "the toast outlives leaving the screen")
    l8.open_entry(FOCUS)
    l8.type_combo(a, "Focus left", "SUPER + Y")
    expect(toast_comes(a, "SUPER + Y", "Focus right"), "no toast after moving it back")
    app.press(app.button(a, "Save"))
    time.sleep(0.6)
    expect(not toast(a, "SUPER + Y", "Focus right") and not undo_buttons(a), "the toast outlives Save")
    expect(chip_owner() == "left", f"after Save SUPER + Y is on {chip_owner()}, want left")
    app.quit_app()


def warnings_shown(a):
    shown = [x.get_name() for x in app.find(a, app.showing)]
    return {
        "chip": any(s.startswith("Double bind on SUPER + U: Also bound to exec_cmd") for s in shown),
        "inline": "SUPER + U: Also bound to exec_cmd; both run" in shown,
        "badge": "1 double bind" in shown,
        "count": "1 warning" in shown,
    }


@check
def outside_bind_is_kept_and_warned_about():
    """SUPER + U, bound to exec_cmd by the user's config, typed for Focus left: both binds are kept, the chip,
    the list row and the count by Save warn, Save writes no unbind for it, and after a reload both binds are
    there. The next start still warns."""
    a = start(OUTSIDE)
    before = {k: v for k, v in warnings_shown(a).items()}
    expect(not any(before.values()), f"warnings before any combo: {before}")
    err = l8.type_combo(a, "Focus left", "SUPER + U")
    expect(err is None, f"SUPER + U wasn't taken: {err}")
    shown = warnings_shown(a)
    expect(all(shown.values()), f"double-bind warning shown on: {shown}")
    expect(not toast(a, "SUPER + U", "Focus left"), "an outside bind gave a 'taken from' toast")
    expect(app.sensitive(app.button(a, "Save")), "Save is blocked by the warning")
    l8.describe(a, "SUPER + U", l8.TAG)
    app.press(app.button(a, "Save"))
    text = l8.file_text()
    expect('hl.unbind("SUPER + U")' not in text, f"the file unbinds SUPER + U: {text!r}")
    expect('hl.bind("SUPER + U", hl.dsp.focus({ direction = "left" })' in text, f"no SUPER + U bind: {text!r}")
    app.quit_app()

    n.extra(OUTSIDE + "\n" + f"dofile('{FILE}')")
    n.reload()
    on_u = l8.binds_on(l8.SUPER, "U")
    expect(len(on_u) == 2, f"{len(on_u)} binds on SUPER + U after the reload, want 2: {on_u}")
    expect(on_u and on_u[-1].get("description") == l8.TAG, f"the app's bind isn't the last on SUPER + U: {on_u}")

    launch()
    a = app.root()
    l8.open_entry(FOCUS)
    shown = warnings_shown(a)
    expect(all(shown.values()), f"after a restart the warning shows on: {shown}")
    app.quit_app()
    n.extra("")
    n.reload()


@check
def reimport_closes_the_toast():
    """Re-import from my config closes the 'taken from · Undo' toast, whose Undo would act on the imported
    binds (#122)."""
    a = start()
    l8.type_combo(a, "Focus left", "SUPER + Y")
    l8.type_combo(a, "Focus right", "SUPER + Y")
    expect(toast_comes(a, "SUPER + Y", "Focus left"), "no toast after the move")
    app.press(app.button(a, "Re-import from my config"))
    time.sleep(0.6)
    expect(not toast(a, "SUPER + Y", "Focus left") and not undo_buttons(a), "the toast outlives Re-import")
    app.quit_app()


def double_bind_on(a, combo):
    return [x.get_name() for x in app.find(a, app.showing)
            if x.get_name().startswith(f"Double bind on {combo}: ")]


@check
def save_waits_for_the_reload():
    """With misc.disable_autoreload on, the binds a Save drops are still live until hyprctl reload: they are
    still the app's own, not outside, so a combo typed meanwhile gets no double-bind warning; after the
    reload neither (#122)."""
    app.fresh()
    n.extra(f"hl.config({{ misc = {{ disable_autoreload = true }} }})\npcall(dofile, '{FILE}')")
    n.reload()
    launch()
    a = app.root()
    l8.open_entry(FOCUS)
    l8.type_combo(a, "Focus left", "SUPER + Y")
    app.press(app.button(a, "Save"))
    n.reload()
    expect(len(l8.binds_on(l8.SUPER, "Y")) == 1, "SUPER + Y isn't live after the first Save and a reload")
    time.sleep(0.5)
    app.press(l8.accessible(a, "Remove SUPER + Y")[0])
    time.sleep(0.4)
    app.press(app.button(a, "Save"))
    time.sleep(2.5)  # longer than any fixed wait for a reload
    expect(len(l8.binds_on(l8.SUPER, "Y")) == 1, "Hyprland reloaded the Settings file with autoreload off")
    err = l8.type_combo(a, "Focus right", "SUPER + Y")
    expect(err is None, f"SUPER + Y wasn't taken: {err}")
    before = double_bind_on(a, "SUPER + Y")
    expect(not before, f"before the reload, the app's own old bind is called outside: {before}")
    events = socket.socket(socket.AF_UNIX)
    events.connect(f"{os.environ['XDG_RUNTIME_DIR']}/hypr/{n.HIS}/.socket2.sock")
    events.settimeout(3)
    n.reload()
    heard = b""
    try:
        while b"configreloaded>>" not in heard:
            heard += events.recv(4096)
    except socket.timeout:
        pass
    events.close()
    expect(b"configreloaded>>" in heard, "hyprctl reload sent no configreloaded on socket2, which the app waits for")
    time.sleep(1)
    after = double_bind_on(a, "SUPER + Y")
    expect(not after, f"after the reload: {after}")
    app.press(app.button(a, "Save"))
    text = l8.file_text()
    expect('hl.unbind("SUPER + Y")' in text and 'hl.bind("SUPER + Y", hl.dsp.focus({ direction = "right" })' in text,
           f"SUPER + Y isn't unbound and bound to Focus right: {text!r}")
    app.quit_app()
    n.extra("")
    n.reload()


if __name__ == "__main__":
    args = sys.argv[1:]
    names = MINE if args == ["all"] else args
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    for x in names:
        c.run_check(x)
