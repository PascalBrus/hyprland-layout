"""Live checks for #132: the README's Monitor overrides worked example, in the nested Hyprland.

    python3 -I live132.py all | <id>...

The example is read from the README's "### Monitor overrides" part, so these
check the text as it stands. The nested instance gets a second output,
TEST-1 (`hyprctl output create headless`, 1280x720 right of WAYLAND-1),
playing the laptop; WAYLAND-1 plays the ultrawide. Both have an empty
description, which no `desc:` can tell apart (an empty one matches both), so:

- `loads` runs the example verbatim: no config error, and its `desc:` rules,
  whose description neither output has, match nothing;
- `worked`, `moved`, `pushed` and `kept` swap the laptop's `desc:…` for `TEST-1`, the
  same `m[...]` statement matched by connector name, and check that the
  example does what the README's table says, on both outputs and after a move.

No key is pressed and the mouse never moves.
"""
import json, os, re, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import nest as n

expect = c.expect
MINE = []
LAPTOP = "TEST-1"
SCREEN = "hl.monitor({ output = 'TEST-1', mode = '1280x720', position = '2560x0', scale = 1 })\n"
TOL = 0.02


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def example():
    text = open(os.path.join(n.REPO, "README.md")).read()
    part = text[text.index("### Monitor overrides\n"):]
    part = part[:re.search(r"^#{1,3} ", part[4:], re.M).start() + 4]
    return re.search(r"```lua\n(.*?)```", part, re.S)[1]


def laptop_example():
    lua = example()
    descs = set(re.findall(r"m\[desc:([^\]]*)\]", lua))
    assert len(descs) == 1, descs
    return lua.replace(f"desc:{descs.pop()}", LAPTOP)


def output():
    if LAPTOP not in n.hc("monitors", "all"):
        n.hc("output", "create", "headless", LAPTOP)
        time.sleep(1.0)


def load(lua):
    n.extra(SCREEN + lua)
    n.reload()
    time.sleep(0.5)


def monitors():
    return {m["name"]: m for m in json.loads(n.hc("monitors", "-j"))}


def on(ws):
    for w in json.loads(n.hc("workspaces", "-j") or "[]"):
        if w["id"] == ws:
            return w["monitor"]


def move(ws, mon):
    n.d(f"hl.dsp.workspace.move({{ workspace = '{ws}', monitor = '{mon}' }})")
    time.sleep(0.3)


def shape(ws):
    """Each tiled window's zone ("L", "M", "R" by its x) and the zones' width fractions, left to right."""
    m = monitors()[on(ws)]
    cols = {}
    for c_ in n.clients(ws):
        if c_["floating"]:
            continue
        x = c_["at"][0] - m["x"]
        cols.setdefault(x, c_["size"][0])
    xs = sorted(cols)
    return [round((cols[x] + 10) / m["width"], 3) for x in xs]


def near(got, want):
    return len(got) == len(want) and all(abs(g - w) <= TOL for g, w in zip(got, want))


def zones(ws, want, what):
    got = shape(ws)
    return expect(near(got, want), f"{what}: zone widths {got} on {on(ws)}, want {want}")


def spawn(ws, title):
    n.goto(ws)
    n.spawn(ws, title)


@check
def loads():
    output()
    load(example())
    errors = n.hc("configerrors").strip()
    expect(errors in ("", "no errors"), f"config errors: {errors!r}")
    move(1, "WAYLAND-1")
    move(2, LAPTOP)
    for t in ("A1", "A2", "A3"):
        spawn(1, t)
    for t in ("B1", "B2", "B3"):
        spawn(2, t)
    zones(1, [0.20, 0.60, 0.20], "workspace 1, its Workspace override only")
    zones(2, [0.25, 0.50, 0.25], "workspace 2, the global settings only")


@check
def worked():
    output()
    load(laptop_example())
    move(1, "WAYLAND-1")
    move(2, LAPTOP)
    for t in ("A1", "A2", "A3"):
        spawn(1, t)
    for t in ("B1", "B2", "B3"):
        spawn(2, t)
    zones(1, [0.20, 0.60, 0.20], "workspace 1 on the ultrawide")
    zones(2, [0.75, 0.25], "workspace 2 on the laptop")
    expect(not any(w["floating"] for w in n.clients(2)), "workspace 2: a window floats")
    errors = n.hc("configerrors").strip()
    expect(errors in ("", "no errors"), f"config errors: {errors!r}")
    expect(not n.warnings(), f"warnings: {n.warnings()}")


@check
def moved():
    """Workspace 1 to the laptop and back: the move itself lays it out again,
    with no window opened; the Left window pushed out stays in the Right Stack."""
    output()
    load(laptop_example())
    move(1, "WAYLAND-1")
    for t in ("A1", "A2", "A3"):
        spawn(1, t)
    zones(1, [0.20, 0.60, 0.20], "workspace 1 on the ultrawide")
    move(1, LAPTOP)
    zones(1, [0.60, 0.40], "workspace 1 right after the move to the laptop")
    move(1, "WAYLAND-1")
    zones(1, [0.60, 0.20], "workspace 1 right after the move back (Left empty)")
    n.reload()
    time.sleep(0.5)
    zones(1, [0.60, 0.20], "workspace 1 back on the ultrawide, after a reload")


@check
def pushed():
    """Three windows on workspace 1 moved to the laptop: the Left one joins the Right Stack."""
    output()
    load(laptop_example())
    move(1, "WAYLAND-1")
    for t in ("A1", "A2", "A3"):
        spawn(1, t)
    zones(1, [0.20, 0.60, 0.20], "workspace 1 on the ultrawide")
    move(1, LAPTOP)
    spawn(1, "A4")
    zones(1, [0.60, 0.40], "workspace 1 on the laptop")
    floating = [w["title"] for w in n.clients(1) if w["floating"]]
    expect(not floating, f"floating on the laptop: {floating}")
    move(1, "WAYLAND-1")


@check
def kept():
    """Kept sizes come along to the other monitor and win until reset."""
    output()
    load(laptop_example())
    move(1, "WAYLAND-1")
    for t in ("A1", "A2", "A3"):
        spawn(1, t)
    n.focus("A1")
    n.msg("resize wider")
    before = shape(1)
    move(1, LAPTOP)
    spawn(1, "A4")
    after = shape(1)
    expect(not near(after, [0.60, 0.40]), f"kept sizes lost on the move: {before} -> {after}")
    n.focus("A1")
    n.msg("reset")
    zones(1, [0.60, 0.40], "workspace 1 on the laptop after reset")
    move(1, "WAYLAND-1")


@check
def warning():
    """A mistake in a Monitor override is warned about by workspace, as the README quotes it."""
    output()
    load(laptop_example().replace("left_rows = 0, centre_master = false", "left_rows = 0"))
    move(1, LAPTOP)
    spawn(1, "A1")
    spawn(1, "A2")
    want = "workspace 1: centre_master needs both side zones, but left_rows is 0; using centre_master = false"
    expect(want in n.warnings(), f"warnings: {n.warnings()}")
    move(1, "WAYLAND-1")


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    for x in (MINE if args == ["all"] else args):
        c.run_check(x)
