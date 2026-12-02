"""Live checks for #119: the dispatcher GIFs in the Settings app's
inspector, run inside the nested Hyprland.

    python3 -I live119.py all | <id>...

Each entry with a #119 GIF (every dispatcher, and every binds.* and wrap.*
switch) is opened with `app.py --select` on the nested display, one launch
at a time, and read over AT-SPI. A second check opens the app the same way
in-process and saves the frame its inspector's GIF shows, twice 0.6 s
apart, as PNGs in nest/s119/shots/ to look at: AT-SPI doesn't expose the
frames, and grim on the nested output times out. No key is pressed and the mouse never
moves.
"""
import os, subprocess, sys, time
import tomllib

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import live117 as l
import nest as n

expect = c.expect
MINE = []
SETTINGS = l.SETTINGS
APP = l.APP
DIR = os.path.join(n.NEST, "s119")
CONFIG = os.path.join(DIR, "hyprland.lua")
SHOTS = os.path.join(DIR, "shots")


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def entries():
    """(key for --select, label, gif) of every entry whose GIF #119 made."""
    with open(os.path.join(SETTINGS, "catalogue.toml"), "rb") as f:
        cat = tomllib.load(f)
    out = [(d["readme"], d["label"], d["gif"]) for d in cat["dispatcher"]]
    out += [(s["name"], s["label"], s["gif"]) for s in cat["setting"] if s["name"].startswith(("binds.", "wrap."))]
    return out


def env():
    e = dict(os.environ, WAYLAND_DISPLAY=n.instance()["wl_socket"], HYPRLAND_INSTANCE_SIGNATURE=n.HIS)
    e.pop("DISPLAY", None)
    return e


def processes():
    out = subprocess.run(["pgrep", "-f", f"{APP} --config {CONFIG}"], capture_output=True, text=True).stdout
    return [int(p) for p in out.split()]


def quit_app():
    for pid in processes():
        n.term(pid)
    for _ in range(50):
        if not processes() and not l.windows():
            break
        time.sleep(0.1)


def launch(select):
    quit_app()
    os.makedirs(DIR, exist_ok=True)
    subprocess.Popen(["python3", APP, "--config", CONFIG, "--select", select], env=env(),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        if l.windows():
            time.sleep(0.8)
            return l.windows()[0]
        time.sleep(0.1)
    raise RuntimeError(f"the app's window never appeared for {select}")


@check
def gif_in_inspector():
    """Each dispatcher and binds/wrap switch shows its GIF, named after its label, full width and in proportion."""
    for key, label, gif in entries():
        expect(gif.startswith("gifs/out/"), f"{key}: GIF field {gif!r}")
        win = launch(key)
        found = l.gifs(l.root())
        names = [a.get_name() for a in found]
        if not expect(names == [f"{label}: animation"], f"{key}: GIFs on screen {names}"):
            continue
        w, h = l.size(found[0])
        inspector = win["size"][0] - 430  # the list pane's width
        expect(w >= inspector - 70, f"{key}: the GIF is {w} px wide in an inspector of about {inspector}")
        expect(abs(w / h - l.GIF_W / l.GIF_H) < 0.05, f"{key}: the GIF is {w}x{h}, not {l.GIF_W}x{l.GIF_H}")
    quit_app()


DRAW = r"""
import sys
from pathlib import Path
settings, config, select, out = sys.argv[1:5]
sys.path.insert(0, settings)
import app
from config_locate import settings_path
import os
from gi.repository import GLib
from gif_view import GifPicture

a = app.App(settings_path(config, os.environ), select)


def pictures(widget):
    if isinstance(widget, GifPicture):
        yield widget
    child = widget.get_first_child()
    while child is not None:
        yield from pictures(child)
        child = child.get_next_sibling()


def draw(name):
    # The frame the inspector's GIF shows now, and its size.
    found = list(pictures(a.props.active_window))
    assert len(found) == 1, f"{len(found)} GIFs in the window"
    texture = found[0].get_paintable()
    print(name, texture.get_width(), texture.get_height(), found[0].get_width(), found[0].get_height(), flush=True)
    texture.save_to_png(f"{out}-{name}.png")


def step(name, then):
    try:
        draw(name)
    except Exception:
        import traceback
        traceback.print_exc()
        a.quit()
        return False
    then()
    return False


def first():
    step("a", lambda: GLib.timeout_add(600, lambda: step("b", a.quit)))
    return False


GLib.timeout_add(1500, first)
GLib.timeout_add(15000, lambda: (print("gave up", file=sys.stderr), a.quit()))
a.run([sys.argv[0]])
"""


def differ(a, b):
    with open(a, "rb") as fa, open(b, "rb") as fb:
        return fa.read() != fb.read()


@check
def gif_plays_in_inspector():
    """Each entry's inspector holds one GifPicture, showing an 800x225 frame that changes within 0.6 s.

    The two frames are saved as nest/s119/shots/<gif>-<label>-a.png and -b.png to look at."""
    os.makedirs(SHOTS, exist_ok=True)
    for key, label, gif in entries():
        out = os.path.join(SHOTS, f"{os.path.basename(gif)[:-4]}-{label.replace(' ', '_').replace(',', '')}")
        try:
            run = subprocess.run(["python3", "-I", "-c", DRAW, SETTINGS, CONFIG, key, out], env=env(),
                                 capture_output=True, text=True, timeout=40)
        except subprocess.TimeoutExpired as e:
            expect(False, f"{key}: drawing timed out: {(e.stderr or b'')[-300:]!r}")
            continue
        if not expect(run.returncode == 0 and os.path.exists(out + "-b.png"),
                      f"{key}: drawing failed: {run.stderr.strip()[-300:]}"):
            continue
        sizes = [line.split()[1:] for line in run.stdout.splitlines()]
        expect(all(s[:2] == ["800", "225"] for s in sizes), f"{key}: frames and widget sizes {sizes}")
        expect(differ(out + "-a.png", out + "-b.png"), f"{key}: the GIF didn't move in 0.6 s")


if __name__ == "__main__":
    args = sys.argv[1:]
    names = MINE if args == ["all"] else args
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    for x in names:
        c.run_check(x)
