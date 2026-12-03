"""Live checks for #98, built with #114: a Save is applied by Hyprland's own reload, in the nested Hyprland.

    python3 -I live98.py all | <id>...

Before each check, nest/hyprland.lua (the harness's own, put back afterwards)
ends in the require the app adds, and the Settings file next to it,
nest/threecol-settings.lua, holds the defaults. Hyprland then watches that
file, so a Save reloads it with no hyprctl reload. The app starts with no
--config, as in live113.py, and is driven over AT-SPI: no key is pressed and
the mouse never moves. Its helpers serve live114.py too.
"""
import os, shutil, socket, subprocess, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import live105 as app105
import live106 as l6
import live113 as l13
import nest as n
from live105 import Atspi, button, find, press, role

expect = c.expect
MINE = []
APP = app105.APP
CONFIG = l13.CONFIG
PRISTINE = l13.PRISTINE
FILE = l13.FILE
MARKER = l13.MARKER
sys.path.insert(0, os.path.join(n.REPO, "settings"))
import catalogue  # noqa: E402
import settings_file  # noqa: E402

CAT = catalogue.load()


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


# ---- the app and the files ----

def launch(select="left_width", env=""):
    """Start the app with no --config, animations off as in live113.py, on `select`; `env` holds env options."""
    os.makedirs(os.path.join(l13.GTK_CONFIG, "gtk-4.0"), exist_ok=True)
    with open(os.path.join(l13.GTK_CONFIG, "gtk-4.0", "settings.ini"), "w") as f:
        f.write("[Settings]\ngtk-enable-animations=0\n")
    command = (f"env {env} GDK_DEBUG=no-portals XDG_CONFIG_HOME={l13.GTK_CONFIG} "
               f"python3 {APP} --select {select} >> {l13.LOG} 2>&1")
    n.d(f"hl.dsp.exec_cmd('{command}', {{ workspace = '1 silent' }})")
    for _ in range(100):
        if app105.windows():
            time.sleep(1.0)
            return app105.root()
        time.sleep(0.1)
    raise RuntimeError("the app's window never appeared")


def processes():
    out = subprocess.run(["pgrep", "-f", f"{APP} .*--select"], capture_output=True, text=True).stdout
    return [int(p) for p in out.split()]


def quit_app():
    for pid in processes():
        n.term(pid)
    for _ in range(50):
        if not processes() and not app105.windows():
            break
        time.sleep(0.1)


def required(extra=""):
    """No app; the Settings file with the defaults, which nest/hyprland.lua requires last; `extra` in extra.lua."""
    quit_app()
    if not os.path.exists(PRISTINE):
        shutil.copy(CONFIG, PRISTINE)
    l13.write_in_place(CONFIG, open(PRISTINE).read() + f"\n{MARKER}\nrequire(\"threecol-settings\")\n")
    open(FILE, "w").write(settings_file.write(CAT, {}))
    n.extra(extra)
    n.reload()


def put_back():
    quit_app()
    if os.path.exists(PRISTINE):
        l13.write_in_place(CONFIG, open(PRISTINE).read())
    if os.path.exists(FILE):
        os.remove(FILE)
    n.extra("")
    n.reload()


def set_left_width(app, value):
    app105.spin(app).get_value_iface().set_current_value(value)
    time.sleep(0.4)


def save(app):
    press(button(app, "Save"))


class Events:
    """Hyprland's socket2, read from here on."""

    def __init__(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.connect(f"{os.environ['XDG_RUNTIME_DIR']}/hypr/{n.HIS}/.socket2.sock")
        self.sock.settimeout(0.2)
        self.heard = b""

    def for_(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            try:
                self.heard += self.sock.recv(65536)
            except socket.timeout:
                pass
        return self.heard.decode(errors="replace").splitlines()

    def close(self):
        self.sock.close()


def left_width():
    return n.hc("getoption", "plugin:threecol:left_width")


# ---- checks ----

@check
def one_save_one_reload():
    """One Save gives exactly one configreloaded on socket2, which applies the Settings file."""
    required()
    app = launch()
    set_left_width(app, 0.31)
    events = Events()
    try:
        save(app)
        heard = events.for_(4.0)
    finally:
        events.close()
    reloads = [e for e in heard if e.startswith("configreloaded>>")]
    expect(len(reloads) == 1, f"{len(reloads)} configreloaded after one Save: {reloads}")
    expect("float: 0.310000" in left_width(), f"left_width after the Save: {left_width()!r}")
    put_back()


@check
def layout_opts_reach_a_live_workspace():
    """A Left Row limit of 0 for workspace 3, saved in the app, reaches workspace 3's windows with no hyprctl reload."""
    required()
    n.spawn(3, "T1")
    n.spawn(3, "T2")
    time.sleep(0.5)
    g = n.geo(3)
    expect(g["T2"][0] < g["T1"][0], f"T2 isn't Left of Master before: {g}")
    app = launch("left_rows")
    l6.add_workspace(app, "3")
    press(l6.row_button(app, "Workspace 3", "Set its own"))
    [spin] = find(l6.row(app, "Workspace 3"), role(Atspi.Role.SPIN_BUTTON)) or [None]
    expect(spin is not None, "no number on Workspace 3 after Set its own")
    spin.get_value_iface().set_current_value(0)
    time.sleep(0.4)
    save(app)
    expect(l13.wait_for(lambda: (lambda g: g["T2"][0] > g["T1"][0])(n.geo(3))),
           f"T2 isn't Right of Master after the Save: {n.geo(3)}")
    n.kill("T1")
    n.kill("T2")
    put_back()


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    try:
        for x in (MINE if args == ["all"] else args):
            c.run_check(x)
    finally:
        put_back()
