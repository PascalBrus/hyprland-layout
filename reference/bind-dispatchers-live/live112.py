"""Live checks for #112: importing the user's binds into the Settings app, in the nested Hyprland.

    python3 -I live112.py all | <id>...

The user's config is nest/s112/hyprland.lua, which requires binds.lua. The
nested Hyprland runs it through nest/extra.lua, then the Settings file
nest/s112/threecol-settings.lua when there is one, as the require the app
adds would. The app is driven over AT-SPI as in live110.py (animations off);
`hyprctl binds -j` shows what sits on each key. No key is pressed.
"""
import os, subprocess, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)

import checks as c
import live105 as app
import live108 as l8
import live110 as l10
import nest as n

expect = c.expect
MINE = []
app.DIR = l10.app.DIR = os.path.join(n.NEST, "s112")
app.CONFIG = os.path.join(app.DIR, "hyprland.lua")
app.FILE = l8.FILE = FILE = os.path.join(app.DIR, "threecol-settings.lua")
l10.GTK_CONFIG = os.path.join(app.DIR, "xdg")
SUPER_CTRL = 64 | 4
FOCUS = l8.FOCUS  # Focus left or right
CYCLE = 'hl.dsp.layout("cyclenext")'  # Next or previous tile
SWAP = 'hl.dsp.layout("swapnext")'  # Swap with next or previous tile
TAG = "live112"  # the description given to the app's binds, to tell them from the user's

BINDS = """\
hl.bind("SUPER + CTRL + Y", hl.dsp.focus({ direction = "left" }))
hl.bind("MOD4 + CTRL + I", hl.dsp.focus({ direction = "right" }))
hl.bind("CTRL + SUPER + O", hl.dsp.layout("cyclenext"))
hl.bind("SUPER + CTRL + U", hl.dsp.exec_cmd("true"))
hl.bind("SUPER + CTRL + P", hl.dsp.layout("swapnext"))
hl.bind("SUPER + CTRL + P", hl.dsp.exec_cmd("true"))
"""
# Added by hand after the import: a spelling Save's unbinds don't match.
BY_HAND = 'hl.bind("MOD4 + CTRL + Y", hl.dsp.focus({ direction = "left" }))\n'


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def user_config(binds=BINDS):
    os.makedirs(app.DIR, exist_ok=True)
    open(app.CONFIG, "w").write('require("binds")\n')
    open(os.path.join(app.DIR, "binds.lua"), "w").write(binds)
    n.extra(f'package.path = "{app.DIR}/?.lua;" .. package.path\n'
            f'dofile("{app.CONFIG}")\n'
            f'local f = io.open("{FILE}")\n'
            'if f then\n'
            '    f:close()\n'
            f'    dofile("{FILE}")\n'
            'end')
    n.reload()


def on(key):
    return l8.binds_on(SUPER_CTRL, key)


def counts():
    return {k: len(on(k)) for k in "YIOUP"}


def shown(a):
    return [x.get_name() for x in app.find(a, app.showing)]


def chip_warning(a, combo):
    """The ⚠ on a chip: its warning, or None."""
    prefix = f"Double bind on {combo}: "
    return next((s[len(prefix):] for s in shown(a) if s.startswith(prefix)), None)


def open_app(entry):
    l10.launch()
    a = app.root()
    l8.open_entry(entry)
    return a


@check
def import_then_save_runs_no_bind_twice():
    """First start imports the user's binds in any spelling; after Save and a reload each of them is on its key
    once, the app's; the outside bind keeps its key, and the double from before import stays as it was, warned
    about with the other bind's file:line."""
    app.quit_app()
    if os.path.exists(FILE):
        os.remove(FILE)
    user_config()
    before = counts()
    expect(before == {"Y": 1, "I": 1, "O": 1, "U": 1, "P": 2}, f"binds before the import: {before}")

    a = open_app(FOCUS)
    for combo in ("SUPER + CTRL + Y", "SUPER + CTRL + I"):
        expect(l8.accessible(a, f"Remove {combo}"), f"{combo} wasn't imported for Focus left or right")
        l8.describe(a, combo, TAG)
    l8.open_entry(CYCLE)
    expect(l8.accessible(a, "Remove SUPER + CTRL + O"), "CTRL + SUPER + O wasn't imported as SUPER + CTRL + O")
    l8.describe(a, "SUPER + CTRL + O", TAG)
    l8.open_entry(SWAP)
    warning = chip_warning(a, "SUPER + CTRL + P")
    expect(warning is not None and warning.startswith('Also bound to hl.dsp.exec_cmd("true") (binds.lua:6)'),
           f"SUPER + CTRL + P's warning doesn't name the other bind and its file:line: {warning!r}")
    expect(warning is not None and "remove it by hand" in warning,
           f"SUPER + CTRL + P's warning doesn't say the user's own bind must go by hand: {warning!r}")
    app.press(app.button(a, "Save"))
    time.sleep(0.5)
    text = l8.file_text()
    for line in ('hl.unbind("MOD4 + CTRL + I") -- found by import',
                 'hl.unbind("CTRL + SUPER + O") -- found by import',
                 '-- hl.unbind("SUPER + CTRL + P") -- found by import; kept: a bind outside the app uses it',
                 '-- hl.bind("SUPER + CTRL + P", hl.dsp.layout("swapnext")) -- your own bind makes it'):
        expect(line in text, f"the Settings file lacks {line!r}:\n{text}")
    expect('hl.unbind("SUPER + CTRL + U")' not in text, "the outside bind's key is unbound")
    luac = subprocess.run(["luac", "-p", FILE], capture_output=True, text=True)
    expect(luac.returncode == 0, f"luac -p: {luac.stderr.strip()}")
    app.quit_app()

    n.reload()
    after = counts()
    expect(after == before, f"binds per key after Save and a reload: {after}, want {before}")
    for key in "YIO":
        expect([b.get("description") for b in on(key)] == [TAG], f"SUPER + CTRL + {key} isn't the app's alone: "
                                                                  f"{on(key)}")
    expect(not any(b.get("description") == TAG for b in on("P")), "the app also bound SUPER + CTRL + P")

    # The next start reads it all back from the Settings file: nothing to save, still warned.
    a = open_app(SWAP)
    expect("Unsaved changes" not in shown(a), "the next start has unsaved changes")
    expect(chip_warning(a, "SUPER + CTRL + P") == warning, "the next start doesn't warn the same on SUPER + CTRL + P")
    app.quit_app()


@check
def a_bind_added_by_hand_in_another_spelling_runs_once():
    """After the first Save, the user adds MOD4 + CTRL + Y for Focus left by hand: the chip says Save can't remove
    it; after Save the key holds that one bind, not the app's as well."""
    if not os.path.exists(FILE):
        expect(False, "needs the Settings file of import_then_save_runs_no_bind_twice")
        return
    user_config(BINDS + BY_HAND)
    expect(len(on("Y")) == 2, f"before Save, SUPER + CTRL + Y has {len(on('Y'))} binds, want 2 (the app's and MOD4)")
    a = open_app(FOCUS)
    warning = chip_warning(a, "SUPER + CTRL + Y")
    expect(warning == 'Also bound to hl.dsp.focus({ direction = "left" }) as MOD4 + CTRL + Y (binds.lua:7);'
                      " Save can't remove it, so it runs instead of this one: remove it by hand",
           f"SUPER + CTRL + Y's warning: {warning!r}")
    # Nothing in the app changed, but the file Save writes did.
    expect("Saved; your binds changed, Save updates the file" in shown(a), "the title doesn't say Save updates it")
    expect(app.sensitive(app.button(a, "Save")), "Save is disabled")
    app.press(app.button(a, "Save"))
    time.sleep(0.5)
    app.quit_app()
    n.reload()
    expect([b.get("description") or "" for b in on("Y")] == [""], f"SUPER + CTRL + Y after Save: {on('Y')}, want the "
                                                            "hand-written bind alone")


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    try:
        for x in (MINE if args == ["all"] else args):
            c.run_check(x)
    finally:
        app.quit_app()
        n.extra("")
        n.reload()
