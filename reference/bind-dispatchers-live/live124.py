"""Live checks for #127 and #128 (spec #124): Monitor overrides and Monitor workspace overrides the
Settings app saves, in the nested Hyprland.

    python3 -I live124.py all | <id>...

The Settings file is written by the app's own `settings_file.write` and put
last in the nested config (`nest/extra.lua`, after the second output's
`hl.monitor`). The nested instance gets a second output, TEST-1
(`hyprctl output create headless`, 1280x720 right of WAYLAND-1). Workspace 9
gets a Workspace override (side widths 0.30), and TEST-1 a Monitor override
(side widths 0.15), so on TEST-1 the Monitor override must win. Both set
both side widths: with centre_master on (the default), unequal sides are
evened out and warned about.

`described` reads TEST-1's description from `hyprctl monitors all -j`. A
nested output has none (both are empty, as #132 found), and the app can't
keep a monitor without one, so `wins` writes the Monitor override for the
description "TEST-1" and then swaps the rule's `m[desc:TEST-1]` for
`m[TEST-1]`: the same rule matched by connector name. `verbatim` loads the
app's text unchanged, with a description no output has, and checks that it
loads without a config error and matches nothing.

#128 adds a Monitor workspace override for workspace 9 on TEST-1 (side
widths 0.20, left_rows 2, right_rows 1), written as `r[9-9] m[desc:TEST-1]`
and, with the same fallback, swapped for `r[9-9] m[TEST-1]`. `rows` moves
workspace 9 with four windows between the outputs and checks, after the move
and after a layout pass of its own, the zone widths and each zone's Rows:
on WAYLAND-1 its Workspace override and the global Row limits (Left 1, Right
unlimited), on TEST-1 its Monitor workspace override, which beats the
Monitor override. `reset` resizes on WAYLAND-1, moves to TEST-1, where the
Kept sizes still win, and checks that `reset` there brings TEST-1's widths.

No key is pressed and the mouse never moves.
"""
import json, os, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import nest as n

sys.path.insert(0, os.path.join(n.REPO, "settings"))
import catalogue  # noqa: E402
import settings_file  # noqa: E402

expect = c.expect
MINE = []
OUTPUT = "TEST-1"
SCREEN = "hl.monitor({ output = 'TEST-1', mode = '1280x720', position = '2560x0', scale = 1 })\n"
TOL = 0.02
CAT = catalogue.load()
WS = 9
ON_WORKSPACE = {"left_width": 0.30, "right_width": 0.30}
ON_MONITOR = {"left_width": 0.15, "right_width": 0.15}
WORKSPACE_ONLY = [0.30, 0.40, 0.30]
MONITOR_WINS = [0.15, 0.70, 0.15]


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def output():
    if OUTPUT not in n.hc("monitors", "all"):
        n.hc("output", "create", "headless", OUTPUT)
        time.sleep(1.0)


def described():
    """TEST-1's description, and whether it tells TEST-1 apart from every other output."""
    output()
    found = {m["name"]: m.get("description", "") for m in json.loads(n.hc("monitors", "all", "-j"))}
    mine = found[OUTPUT]
    others = [d for name, d in found.items() if name != OUTPUT]
    usable = bool(mine.strip()) and "]" not in mine and not any(d.startswith(mine) for d in others)
    return mine, usable, found


def settings(description, both=None):
    """The app's Settings file: the Workspace override, the Monitor override and, with `both`, the
    Monitor workspace override for workspace 9."""
    overrides = {(None, str(WS)): dict(ON_WORKSPACE), (description, None): dict(ON_MONITOR)}
    if both:
        overrides[(description, str(WS))] = dict(both)
    lua = settings_file.write(CAT, {}, overrides)
    expect(settings_file.read_overrides(CAT, lua) == overrides,
           f"the Settings file doesn't read back: {settings_file.read_overrides(CAT, lua)}")
    return lua


def load_for_test1(both=None):
    """Loads the app's Settings file for TEST-1, through the connector-name fallback when its
    description doesn't tell it apart."""
    mine, usable, _found = described()
    if usable:
        load(settings(mine, both))
        return
    lua = settings(OUTPUT, both)
    rules = [f'workspace = "m[desc:{OUTPUT}]",']
    if both:
        rules.append(f'workspace = "r[{WS}-{WS}] m[desc:{OUTPUT}]",')
    for rule in rules:
        expect(rule in lua, f"no rule {rule!r} in the Settings file")
        lua = lua.replace(rule, rule.replace("m[desc:", "m["))
    load(lua)


def load(lua):
    n.extra(SCREEN + lua)
    n.reload()
    time.sleep(0.5)
    errors = n.hc("configerrors").strip()
    expect(errors in ("", "no errors"), f"config errors: {errors!r}")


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
    """The tiled zones' width fractions, left to right."""
    m = monitors()[on(ws)]
    cols = {}
    for w in n.clients(ws):
        if not w["floating"]:
            cols.setdefault(w["at"][0] - m["x"], w["size"][0])
    return [round((cols[x] + 10) / m["width"], 3) for x in sorted(cols)]


def near(got, want):
    return len(got) == len(want) and all(abs(g - w) <= TOL for g, w in zip(got, want))


def zones(ws, want, what):
    got = shape(ws)
    return expect(near(got, want), f"{what}: zone widths {got} on {on(ws)}, want {want}")


def rows(ws):
    """Each zone's Rows (tiles one above the other), left to right, and the titles that float."""
    m = monitors()[on(ws)]
    cols = {}
    for w in n.clients(ws):
        if not w["floating"]:
            cols.setdefault(w["at"][0] - m["x"], set()).add(w["at"][1])
    return [len(cols[x]) for x in sorted(cols)], [w["title"] for w in n.clients(ws) if w["floating"]]


def laid_out(ws, widths, want_rows, what):
    zones(ws, widths, what)
    got, floating = rows(ws)
    expect(got == want_rows, f"{what}: Rows per zone {got} on {on(ws)}, want {want_rows}")
    expect(not floating, f"{what}: floating {floating}")


def layout_pass(ws):
    n.goto(ws)
    n.spawn(ws, "A9")
    n.kill("A9")


def three():
    move(WS, "WAYLAND-1")
    n.goto(WS)
    for t in ("A1", "A2", "A3"):
        n.spawn(WS, t)


@check
def description():
    mine, usable, found = described()
    print(f"  descriptions: {found}; TEST-1's {'tells it apart' if usable else 'does not tell it apart'}")


@check
def wins():
    """Workspace 9 on WAYLAND-1 follows its Workspace override; moved to TEST-1, after its next layout
    pass, the Monitor override wins; moved back, the Workspace override again."""
    load_for_test1()
    three()
    zones(WS, WORKSPACE_ONLY, "workspace 9 on WAYLAND-1")
    move(WS, OUTPUT)
    zones(WS, MONITOR_WINS, "workspace 9 right after the move to TEST-1")
    n.goto(WS)
    n.spawn(WS, "A4")  # a layout pass of its own
    n.kill("A4")
    zones(WS, MONITOR_WINS, "workspace 9 on TEST-1 after its next layout pass")
    move(WS, "WAYLAND-1")
    zones(WS, WORKSPACE_ONLY, "workspace 9 back on WAYLAND-1")


ON_BOTH = {"left_width": 0.20, "right_width": 0.20, "left_rows": 2, "right_rows": 1}
BOTH_WINS = [0.20, 0.60, 0.20]


@check
def rows_follow():
    """Workspace 9 with four windows: on WAYLAND-1 its Workspace override's widths and the global
    Row limits; on TEST-1 its Monitor workspace override's widths and Row limits, after the move and
    after its next layout pass; back on WAYLAND-1 the first again."""
    load_for_test1(ON_BOTH)
    three()
    n.spawn(WS, "A4")
    laid_out(WS, WORKSPACE_ONLY, [1, 1, 2], "workspace 9 on WAYLAND-1")
    move(WS, OUTPUT)
    laid_out(WS, BOTH_WINS, [2, 1, 1], "workspace 9 right after the move to TEST-1")
    layout_pass(WS)
    laid_out(WS, BOTH_WINS, [2, 1, 1], "workspace 9 on TEST-1 after its next layout pass")
    move(WS, "WAYLAND-1")
    zones(WS, WORKSPACE_ONLY, "workspace 9 right after the move back")
    got, floating = rows(WS)
    print(f"  back on WAYLAND-1: Rows per zone {got}, floating {floating}")
    layout_pass(WS)
    zones(WS, WORKSPACE_ONLY, "workspace 9 back on WAYLAND-1 after its next layout pass")


@check
def reset():
    """Kept sizes from WAYLAND-1 come along to TEST-1; `reset` there brings TEST-1's widths."""
    load_for_test1(ON_BOTH)
    three()
    n.focus("A1")
    n.msg("resize wider")
    before = shape(WS)
    move(WS, OUTPUT)
    layout_pass(WS)
    after = shape(WS)
    expect(not near(after, BOTH_WINS), f"Kept sizes lost on the move: {before} -> {after}")
    n.focus("A1")
    n.msg("reset")
    time.sleep(0.3)
    zones(WS, BOTH_WINS, "workspace 9 on TEST-1 after reset")
    move(WS, "WAYLAND-1")


@check
def verbatim():
    """The app's Settings file unchanged, for a description no output has: it loads, and matches nothing."""
    output()
    load(settings("Nobody 0xNONE"))
    three()
    move(WS, OUTPUT)
    zones(WS, WORKSPACE_ONLY, "workspace 9 on TEST-1, the Monitor override for another monitor")
    move(WS, "WAYLAND-1")


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    for x in (MINE if args == ["all"] else args):
        c.run_check(x)
