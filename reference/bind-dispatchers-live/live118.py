"""Live checks for #118: each Shape, Limits & resizing and Looping setting's
GIF in the Settings app's inspector, run inside the nested Hyprland.

    python3 -I live118.py all | <id>...

The app opens as in live117.py, once per setting with `--select NAME` (AT-SPI
can't activate a list row), and is read over AT-SPI: the inspector shows
exactly one GIF, named after the setting's label, at the inspector's full
width and in proportion. Playback is checked on gif_view.GifPicture alone for
each GIF file, as live117.py does for widths.gif. No key is pressed and the
mouse never moves.
"""
import os, sys, tomllib

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import live117 as base
import nest as n

expect = c.expect
MINE = []
DIR = os.path.join(n.NEST, "s118")
CONFIG = os.path.join(DIR, "hyprland.lua")
GROUPS = ("Shape", "Limits & resizing", "Looping")


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def settings():
    """(name, label, gif) of every setting in the ticket's sections."""
    with open(os.path.join(base.SETTINGS, "catalogue.toml"), "rb") as f:
        cat = tomllib.load(f)
    return [(s["name"], s["label"], s["gif"]) for s in cat["setting"] if s["group"] in GROUPS]


def launch(select):
    base.DIR, base.CONFIG = DIR, CONFIG
    base.quit_app()
    os.makedirs(DIR, exist_ok=True)
    n.d(f"hl.dsp.exec_cmd('python3 {base.APP} --config {CONFIG} --select {select}', {{ workspace = '1 silent' }})")
    for _ in range(100):
        if base.windows():
            base.time.sleep(0.8)
            return base.windows()[0]
        base.time.sleep(0.1)
    raise RuntimeError("the app's window never appeared")


@check
def gifs_in_inspector():
    """Every setting with a GIF shows it, named after its label, at the inspector's full width, in proportion."""
    for name, label, gif in settings():
        if not gif:
            print(f"  {name}: no GIF yet")
            continue
        win = launch(name)
        found = base.gifs(base.root())
        names = [a.get_name() for a in found]
        expect(names == [f"{label}: animation"], f"{name}: GIFs on screen: {names}")
        if not found:
            continue
        w, h = base.size(found[0])
        inspector = win["size"][0] - 430  # the list pane's width
        expect(w >= inspector - 70, f"{name}: the GIF is {w} px wide in an inspector of about {inspector}")
        expect(abs(w / h - base.GIF_W / base.GIF_H) < 0.05, f"{name}: the GIF is {w}x{h}, not in proportion")
        print(f"  {name}: {gif} shown at {w}x{h}")
    base.quit_app()


@check
def gifs_play():
    """GifPicture steps each GIF while shown and stops once hidden."""
    for gif in sorted({gif for _, _, gif in settings() if gif}):
        out = base.nested(base.PLAYER.replace("gifs/out/widths.gif", gif))
        shown, hidden = (int(x) for x in out.split())
        expect(shown >= 30, f"{gif}: {shown} frames in 2 s while shown, want about 50")
        expect(hidden == 0, f"{gif}: {hidden} frames in 1.5 s while hidden, want 0")
        print(f"  {gif}: {shown} frames in 2 s")


if __name__ == "__main__":
    args = sys.argv[1:]
    names = MINE if args == ["all"] else args
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    for x in names:
        c.run_check(x)
