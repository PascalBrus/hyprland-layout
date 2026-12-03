"""Live checks for #111: importing the user's config into the Settings app, in the nested Hyprland.

    python3 -I live111.py all | <id>...

The user's config is a small tree in nest/s111/ (hyprland.lua, which
requires core/general.lua and core/workspaces.lua). The nested Hyprland runs
it through nest/extra.lua, then the Settings file nest/s111/threecol-settings.lua
when there is one, as the require the app adds would. The app opens on the
nested workspace 1 with --config nest/s111/hyprland.lua and is driven through
AT-SPI, as in live105.py: no key is pressed and the mouse never moves.

real_config opens the app on the author's own ~/.config/hypr/hyprland.lua
(read only: it never presses Save there, and fails if a Settings file appears).
"""
import json, os, subprocess, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import live105 as app105
import nest as n
from live105 import Atspi, button, find, labels, press, role, sensitive

expect = c.expect
MINE = []
APP = app105.APP
DIR = os.path.join(n.NEST, "s111")
CONFIG = os.path.join(DIR, "hyprland.lua")
FILE = os.path.join(DIR, "threecol-settings.lua")
REAL = os.path.expanduser("~/.config/hypr/hyprland.lua")
REAL_FILE = os.path.join(os.path.dirname(REAL), "threecol-settings.lua")

USER = {
    "hyprland.lua": """\
-- A user's config, as the app imports it (#111).
require("core.general")
require("core.workspaces")
""",
    "core/general.lua": """\
local function pick(x) return x end
local wide = 0.3
hl.config({
    general = { layout = "threecol" },
    plugin = {
        threecol = {
            left_width = wide,
            min_width = pick(0.15),
            wrap = { focus = false },
        },
    },
})
""",
    "core/workspaces.lua": """\
for i = 1, 10 do
    hl.workspace_rule({ workspace = tostring(i), persistent = true })
end
for _, ws in ipairs({ "7", "8" }) do
    hl.workspace_rule({ workspace = ws, layout_opts = { left_rows = 2 } })
end
hl.workspace_rule({ workspace = "3", layout = "threecol", layout_opts = { left_rows = 0, stack_width = 0.3 } })
""",
}


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def launch(config, select):
    n.d(f"hl.dsp.exec_cmd('python3 {APP} --config {config} --select {select}', {{ workspace = '1 silent' }})")
    for _ in range(100):
        if app105.windows():
            time.sleep(1.0)
            return app105.root()
        time.sleep(0.1)
    raise RuntimeError("the app's window never appeared")


def processes():
    out = subprocess.run(["pgrep", "-f", f"{APP} --config"], capture_output=True, text=True).stdout
    return [int(p) for p in out.split()]


def quit_app():
    for pid in processes():
        n.term(pid)
    for _ in range(50):
        if not processes() and not app105.windows():
            break
        time.sleep(0.1)


def option(name):
    return json.loads(n.hc("getoption", f"plugin:threecol:{name}", "-j"))


def user_config(general=None):
    """The user's files in DIR, run by the nested Hyprland, then the Settings file if any."""
    for name, text in USER.items():
        path = os.path.join(DIR, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").write(general if general and name == "core/general.lua" else text)
    n.extra(f'package.path = "{DIR}/?.lua;" .. package.path\n'
            f'dofile("{CONFIG}")\n'
            f'local f = io.open("{FILE}")\n'
            'if f then\n'
            '    f:close()\n'
            f'    dofile("{FILE}")\n'
            'end')
    n.reload()


def fresh():
    quit_app()
    if os.path.exists(FILE):
        os.remove(FILE)
    user_config()


def spin_value(app):
    [s] = find(app, lambda a: a.get_role() == Atspi.Role.SPIN_BUTTON and app105.showing(a)) or [None]
    expect(s is not None, "no number in the inspector")
    return s


# ---- checks ----

def imported_couldnt():
    """The Couldn't import list the app's import gives for CONFIG, with the nested instance's live values."""
    sys.path.insert(0, os.path.join(n.REPO, "settings"))
    import catalogue, hypr, lua_import

    class Nested:
        def running(self):
            return True

        def option(self, name):
            try:
                return hypr.option_value(option(name.replace(".", ":")))
            except ValueError:  # "no such option" isn't JSON
                return None

    return lua_import.import_config(catalogue.load(), CONFIG, Nested(), skip=FILE).couldnt


@check
def first_start():
    """No Settings file: values from Hyprland, overrides and file:line from the files, Couldn't import listed."""
    fresh()
    expect(abs(option("left_width")["float"] - 0.3) < 1e-6, f"nested left_width: {option('left_width')}")
    expect(abs(option("min_width")["float"] - 0.15) < 1e-6, f"nested min_width: {option('min_width')}")
    app = launch(CONFIG, "left_width")
    got = labels(app)
    expect("Unsaved changes" in got, f"not dirty after the import: {got[:6]}")
    expect("Also set in core/general.lua:7, overridden by Save" in got, "no 'also set in' line for left_width")
    expect(abs(spin_value(app).get_value_iface().get_current_value() - 0.3) < 1e-6, "left_width isn't 0.3")
    # min_width = pick(0.15): the parser can't read it, Hyprland's value is taken, nothing to redo.
    expect("0.15" in got, "min_width doesn't show Hyprland's 0.15 in the list")
    quit_app()
    # Opened on step, which has no GIF: while left_width's GIF plays, the dialog's
    # rows didn't reach AT-SPI within 10 s (seen after #117 added the GIF).
    app = launch(CONFIG, "step")
    couldnt = [b for b in find(app, role(Atspi.Role.BUTTON)) if b.get_name().startswith("Couldn't import")]
    expect([b.get_name() for b in couldnt] == ["Couldn't import (2)"], f"{[b.get_name() for b in couldnt]}")
    # The dialog's rows aren't read: in the nested session no Adw.Dialog's (or
    # Adw.Window's) content reaches AT-SPI, not even in a bare libadwaita app
    # (README.md, Dialogs). The same list, from the app's own import of these
    # files, gives the rows the button counts.
    got = [(p.what, p.where) for p in imported_couldnt()]
    expect(got == [("hl.workspace_rule with layout_opts in a loop", "core/workspaces.lua:5"),
                   ("unknown layout_opts key stack_width (workspace 3)", "core/workspaces.lua:7")],
           f"the Couldn't import list: {got}")
    quit_app()
    app = launch(CONFIG, "left_width")
    expect(not os.path.exists(FILE), "a Settings file appeared before Save")

    # Back to the default: still written, so it wins over core/general.lua.
    spin_value(app).get_value_iface().set_current_value(0.25)
    time.sleep(0.4)
    press(button(app, "Save"))
    text = open(FILE).read()
    expect("left_width = 0.25," in text, f"left_width at its default isn't written:\n{text}")
    expect("min_width = 0.15," in text and "focus = false," in text, f"imported values missing:\n{text}")
    expect('workspace = "3",' in text and "left_rows = 0," in text, f"workspace 3's override missing:\n{text}")
    expect("stack_width" not in text, "the unknown key was written")
    luac = subprocess.run(["luac", "-p", FILE], capture_output=True, text=True)
    expect(luac.returncode == 0, f"luac -p: {luac.stderr.strip()}")
    n.reload()
    expect(abs(option("left_width")["float"] - 0.25) < 1e-6, f"left_width after reload: {option('left_width')}")
    quit_app()


@check
def reimport():
    """Re-import starts again from the files: a setting the Settings file sets comes from the files, unsaved."""
    fresh()
    open(FILE, "w").write(subprocess.run(
        [sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {os.path.join(n.REPO, 'settings')!r}); "
         "import catalogue, settings_file; "
         "print(settings_file.write(catalogue.load(), {'left_width': 0.25, 'step': 0.07}, {}, always={'left_width'}), end='')"],
        capture_output=True, text=True, check=True).stdout)
    user_config(USER["core/general.lua"].replace("local wide = 0.3", "local wide = 0.35"))
    expect(abs(option("left_width")["float"] - 0.25) < 1e-6, "the Settings file doesn't win in the nested config")
    app = launch(CONFIG, "left_width")
    expect("Saved" in labels(app), "dirty on a start with a Settings file")
    expect(abs(spin_value(app).get_value_iface().get_current_value() - 0.25) < 1e-6, "not started from the file")
    press(button(app, "Re-import from my config"))
    got = labels(app)
    expect("Unsaved changes" in got, "Re-import left it clean")
    expect(abs(spin_value(app).get_value_iface().get_current_value() - 0.35) < 1e-6,
           "left_width isn't the files' 0.35 after Re-import")
    expect(sensitive(button(app, "Save")), "Save isn't enabled after Re-import")
    press(button(app, "Save"))
    text = open(FILE).read()
    expect("left_width = 0.35," in text and "step" not in text, f"after Re-import and Save:\n{text}")
    quit_app()


@check
def real_config():
    """The author's own config opens and imports without error, its binds included; nothing is written there."""
    if os.path.exists(REAL_FILE):
        expect(False, f"{REAL_FILE} exists: not a first start, skipped")
        return
    quit_app()
    n.extra("")
    n.reload()
    app = launch(REAL, "left_width")
    # Since #112 the binds are imported too: the config's binds for the
    # dispatchers are unsaved changes, and its function binds and binds in
    # loops are listed in Couldn't import, as lua_import finds them.
    sys.path.insert(0, os.path.join(n.REPO, "settings"))
    import catalogue, lua_import
    found = lua_import.read(catalogue.load(), REAL)
    couldnt = [b.get_name() for b in find(app, role(Atspi.Role.BUTTON)) if b.get_name().startswith("Couldn't import")
               and app105.showing(b)]
    want = [f"Couldn't import ({len(found.couldnt)})"] if found.couldnt else []
    expect(couldnt == want, f"Couldn't import on the real config: {couldnt}, want {want}")
    got = labels(app)
    dirty = any(b.target for b in found.binds)
    expect(("Unsaved changes" if dirty else "Saved") in got, f"the real config's import: {got[:8]}")
    quit_app()
    expect(not os.path.exists(REAL_FILE), f"{REAL_FILE} was written")


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    try:
        for x in (MINE if args == ["all"] else args):
            c.run_check(x)
    finally:
        quit_app()
        n.extra("")
