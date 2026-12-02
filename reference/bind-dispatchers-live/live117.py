"""Live checks for #117: the GIF at the top of the Settings app's inspector,
run inside the nested Hyprland.

    python3 -I live117.py all | <id>...

The app opens as in live105.py (nested workspace 1, --config into nest/s117/)
and is read over AT-SPI. Playback is checked on gif_view.GifPicture alone in
a small window on the nested display, since AT-SPI doesn't expose a frame:
it counts the frames shown while the window is up and after it is hidden.
No key is pressed and the mouse never moves.
"""
import os, subprocess, sys, time

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import nest as n

expect = c.expect
MINE = []
# The settings/ next to this file, even when it runs through the harness's link.
SETTINGS = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "settings")
SETTINGS = os.path.normpath(SETTINGS)
APP = os.path.join(SETTINGS, "app.py")
APP_ID = "io.github.PascalBrus.ThreecolSettings"
DIR = os.path.join(n.NEST, "s117")
CONFIG = os.path.join(DIR, "hyprland.lua")
GIF_W, GIF_H = 800, 225


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def windows():
    return [w for w in n.clients() if w["class"] == APP_ID]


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


def launch():
    quit_app()
    os.makedirs(DIR, exist_ok=True)
    n.d(f"hl.dsp.exec_cmd('python3 {APP} --config {CONFIG}', {{ workspace = '1 silent' }})")
    for _ in range(100):
        if windows():
            time.sleep(0.8)
            return windows()[0]
        time.sleep(0.1)
    raise RuntimeError("the app's window never appeared")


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


def showing(a):
    return a.get_state_set().contains(Atspi.StateType.SHOWING)


def gifs(app):
    return [a for a in find(app, lambda a: a.get_role() == Atspi.Role.IMAGE and showing(a))
            if (a.get_name() or "").endswith(": animation")]


def size(a):
    e = a.get_extents(Atspi.CoordType.WINDOW)
    return e.width, e.height


@check
def gif_in_inspector():
    """left_width (selected at start) shows widths.gif at the inspector's full width, in proportion."""
    win = launch()
    app = root()
    found = gifs(app)
    expect([a.get_name() for a in found] == ["Left width: animation"], f"GIFs on screen: {[a.get_name() for a in found]}")
    w, h = size(found[0])
    inspector = win["size"][0] - 430  # the list pane's width
    expect(w >= inspector - 70, f"the GIF is {w} px wide in an inspector of about {inspector}")
    expect(abs(w / h - GIF_W / GIF_H) < 0.05, f"the GIF is {w}x{h}, not in proportion to {GIF_W}x{GIF_H}")
    quit_app()


EMPTY = r"""
import sys
sys.path.insert(0, sys.argv[1])
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk
from gif_view import gif_view

Gtk.init()
for gif in ("", "gifs/out/missing.gif"):
    view = gif_view(gif, "Left Row limit")
    print(type(view).__name__, view.get_label() if isinstance(view, Gtk.Label) else "")
"""


def nested(script):
    """Runs a GTK script on the nested display with settings/ as its argument."""
    env = dict(os.environ, WAYLAND_DISPLAY=n.instance()["wl_socket"])
    env.pop("DISPLAY", None)
    out = subprocess.run(["python3", "-I", "-c", script, SETTINGS], env=env, capture_output=True, text=True,
                         timeout=20)
    expect(out.returncode == 0, f"the script failed: {out.stderr.strip()[-400:]}")
    return out.stdout


@check
def empty_gif_field():
    """An empty GIF field, or a missing file, gives the placeholder.

    (AT-SPI can't activate a list row, so this checks gif_view itself: the
    inspector passes the selected entry's field to it unchanged.)"""
    got = nested(EMPTY).splitlines()
    expect(got == ["Label No GIF yet"] * 2, f"gif_view for an empty field and a missing file: {got}")


PLAYER = r"""
import sys
sys.path.insert(0, sys.argv[1])
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk
from gif_view import gif_view

Gtk.init()
win = Gtk.Window(title="gif117", default_width=800, default_height=225)
picture = gif_view("gifs/out/widths.gif", "Left width")
win.set_child(picture)
frames = [0]
picture.connect("notify::paintable", lambda *_: frames.__setitem__(0, frames[0] + 1))
counts = {}
loop = GLib.MainLoop()

def shown():
    counts["shown"] = frames[0]
    win.set_visible(False)
    frames[0] = 0

def hidden():
    counts["hidden"] = frames[0]
    print(counts["shown"], counts["hidden"], flush=True)
    loop.quit()

win.present()
GLib.timeout_add(2000, shown)
GLib.timeout_add(3500, hidden)
loop.run()
"""


@check
def gif_plays():
    """GifPicture steps the GIF while shown (about 25 frames a second) and stops once hidden."""
    out = nested(PLAYER)
    shown, hidden = (int(x) for x in out.split())
    expect(shown >= 30, f"{shown} frames in 2 s while shown, want about 50")
    expect(hidden == 0, f"{hidden} frames in 1.5 s while hidden, want 0")


if __name__ == "__main__":
    args = sys.argv[1:]
    names = MINE if args == ["all"] else args
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    for x in names:
        c.run_check(x)
