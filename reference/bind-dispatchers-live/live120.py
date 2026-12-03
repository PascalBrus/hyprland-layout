"""Live checks for #120: installing, refreshing and uninstalling the Settings app, in the nested Hyprland.

    python3 -I live120.py all | <id>...

Everything is installed into a throwaway HOME, nest/s120/home, with no
XDG_DATA_HOME: the real ~/.local, ~/.config/hypr and hyprpm's state are
never touched. hyprpm itself isn't run, as `hyprpm add` writes
/var/cache/hyprpm with sudo. Instead refresh_only_when_installed runs this
repository's hyprpm.toml build steps the way hyprpm 0.57.2 does (live97.py
on live/97-hyprpm-build-steps): in order, each through /bin/sh in a fresh
clone of the committed HEAD, as the user, with that user's environment.
The app runs from the install, with HOME pointing at it, against the
nested instance's own nest/hyprland.lua (set up as in live98.py, the
require last). A `hyprpm` first on the app's PATH answers `list` with
nothing, or with threecol while nest/s120/listed exists. Dialogs are
answered through the consent actions on D-Bus (README § Dialogs): the
window's win.consent and --uninstall's app.consent.
"""
import os, shutil, subprocess, sys, time

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import checks as c
import live105 as app105
import live113 as l13
import live116 as l16
import live98 as l98
import nest as n
from live105 import Atspi, button, find, press, role

from gi.repository import Gio, GLib

expect = c.expect
MINE = []
DIR = os.path.join(n.NEST, "s120")
HOME = os.path.join(DIR, "home")
CLONE = os.path.join(DIR, "clone")
BIN = os.path.join(DIR, "bin")
LISTED = os.path.join(DIR, "listed")
LOG = os.path.join(DIR, "log")
SHARE = os.path.join(HOME, ".local", "share", "threecol-settings")
COMMAND = os.path.join(HOME, ".local", "bin", "threecol-settings")
APP_ID = app105.APP_ID
GONE = "threecol isn't loaded, and hyprpm list doesn't name it"
UNINSTALLED = "The Settings app is uninstalled"
REQUIRE = 'require("threecol-settings")'


def check(fn):
    MINE.append(fn.__name__)
    return c.check()(fn)


def files(top=HOME):
    """Everything under `top`, relative; GTK's empty ~/.cache left out."""
    out = set()
    for root, dirs, names in os.walk(top):
        for name in dirs + names:
            out.add(os.path.relpath(os.path.join(root, name), top))
    return out - {".cache"}


def fresh_home():
    quit_app()
    shutil.rmtree(HOME, ignore_errors=True)
    os.makedirs(HOME)


def env():
    """The user's environment with the throwaway HOME, aimed at the nested instance."""
    e = dict(os.environ, HOME=HOME, HYPRLAND_INSTANCE_SIGNATURE=n.HIS)
    e.pop("XDG_DATA_HOME", None)
    return e


def sh(command, cwd=None):
    return subprocess.run(["/bin/sh", "-c", command], cwd=cwd, env=env(), capture_output=True, text=True)


def head(repo):
    return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def build_steps(repo):
    import tomllib
    with open(os.path.join(repo, "hyprpm.toml"), "rb") as f:
        return tomllib.load(f)["threecol"]["build"]


def hyprpm_build(repo):
    """Each build step as hyprpm runs it (exit codes ignored); returns the outputs."""
    return [sh(f"cd {repo} && {step}") for step in build_steps(repo)]


def fake_hyprpm():
    """A hyprpm whose `list` names threecol only while LISTED exists, as hyprpm 0.57.2 prints it."""
    os.makedirs(BIN, exist_ok=True)
    path = os.path.join(BIN, "hyprpm")
    with open(path, "w") as f:
        f.write(f'#!/bin/sh\n[ "$1" = list ] || exit 1\n[ -e "{LISTED}" ] || exit 0\n'
                "printf '\\033[0m\\342\\206\\222\\033[0m Repository threecol (by PascalBrus):\\n"
                "  \\342\\224\\202 Plugin threecol\\n  \\342\\224\\224\\342\\224\\200 enabled: \\033[32mtrue\\n'\n")
    os.chmod(path, 0o755)


def install():
    done = subprocess.run([os.path.join(n.REPO, "settings", "install.sh")], env=env(), capture_output=True, text=True)
    expect(done.returncode == 0 and os.path.exists(COMMAND), f"install.sh failed: {done.stderr}")


def processes():
    out = subprocess.run(["pgrep", "-f", f"{SHARE}/threecol-settings"], capture_output=True, text=True).stdout
    return [int(p) for p in out.split()]


def quit_app():
    for pid in processes():
        n.term(pid)
    for _ in range(50):
        if not processes() and not app105.windows():
            break
        time.sleep(0.1)


def run_in_nest(args, unset=""):
    """Start the installed command in the nested instance, HOME the throwaway one, the fake hyprpm first on PATH.

    `unset`: more env -u options, such as "-u HYPRLAND_INSTANCE_SIGNATURE" for no Hyprland to reach."""
    os.makedirs(os.path.join(l13.GTK_CONFIG, "gtk-4.0"), exist_ok=True)
    with open(os.path.join(l13.GTK_CONFIG, "gtk-4.0", "settings.ini"), "w") as f:
        f.write("[Settings]\ngtk-enable-animations=0\n")
    command = (f"env -u XDG_DATA_HOME {unset} HOME={HOME} PATH={BIN}:$PATH GDK_DEBUG=no-portals "
               f"XDG_CONFIG_HOME={l13.GTK_CONFIG} {COMMAND} {args} >> {LOG} 2>&1")
    n.d(f"hl.dsp.exec_cmd('{command}', {{ workspace = '1 silent' }})")


def launch(args="", unset=""):
    run_in_nest(f"--select left_width {args}", unset)
    for _ in range(100):
        if app105.windows():
            time.sleep(1.0)
            return app105.root()
        time.sleep(0.1)
    raise RuntimeError("the installed app's window never appeared")


def action(path, name, arg=None):
    """Run <path>'s org.gtk.Actions action `name` on D-Bus: the window's (win.) or --uninstall's app."""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    params = [GLib.Variant("s", arg)] if arg is not None else []
    bus_name, obj = path
    bus.call_sync(bus_name, obj, "org.gtk.Actions", "Activate", GLib.Variant("(sava{sv})", (name, params, {})),
                  None, Gio.DBusCallFlags.NONE, 5000)
    time.sleep(0.8)


WINDOW = (APP_ID, "/" + APP_ID.replace(".", "/") + "/window/1")
UNINSTALLER = (APP_ID + ".Uninstall", "/" + (APP_ID + ".Uninstall").replace(".", "/"))


def config():
    return open(l98.CONFIG).read()


# ---- checks ----

@check
def refresh_only_when_installed():
    """hyprpm's build steps, run as hyprpm runs them in a fresh clone: on a clean HOME the refresh step installs
    nothing; once install.sh has installed the app, a rebuild of a newer commit re-installs it from that
    commit, the new file included."""
    fresh_home()
    shutil.rmtree(CLONE, ignore_errors=True)
    subprocess.run(["git", "clone", "-q", n.REPO, CLONE], check=True)
    steps = build_steps(CLONE)
    expect(steps[-1] == "settings/install.sh --if-installed || true" and all(s.startswith("cmake") for s in steps[:-1]),
           f"the refresh step isn't last, after the cmake steps: {steps}")

    out = hyprpm_build(CLONE)
    expect(os.path.exists(os.path.join(CLONE, "build", "threecol.so")), f"the plugin didn't build: {out[-2].stderr[-400:]}")
    expect(files() == set(), f"the refresh step installed on a clean HOME: {sorted(files())[:5]}")

    subprocess.run([os.path.join(CLONE, "settings", "install.sh")], env=env(), capture_output=True)
    expect(open(os.path.join(SHARE, "commit")).read().strip() == head(CLONE), "install.sh stamped another commit")
    before = files()

    with open(os.path.join(CLONE, "settings", "refreshed.py"), "w") as f:
        f.write('"""A module only the newer commit has."""\n')
    for args in (["add", "-A"], ["-c", "user.name=live120", "-c", "user.email=live120@invalid", "commit", "-qm", "newer"]):
        subprocess.run(["git", "-C", CLONE, *args], check=True)
    out = hyprpm_build(CLONE)
    expect(out[-1].returncode == 0, f"the refresh step failed: {out[-1].stderr}")
    expect(open(os.path.join(SHARE, "commit")).read().strip() == head(CLONE), "the refresh didn't stamp the newer commit")
    expect(os.path.exists(os.path.join(SHARE, "refreshed.py")), "the refresh didn't copy the newer commit's app")
    expect(files() - before == {os.path.join(".local", "share", "threecol-settings", "refreshed.py")},
           f"the refresh left other changes: {sorted(files() ^ before)}")


@check
def gone_offer_and_uninstall():
    """The installed app with threecol unloaded and not in hyprpm list: the threecol banner offers Uninstall the
    app…. Listed again, Check again brings back the load step. Uninstalling removes every installed file, then
    asks about the require; Remove it for me takes out the marker and the line, the Settings file stays, and
    Hyprland reloads without errors."""
    try:
        fresh_home()
        fake_hyprpm()
        install()
        l98.required()
        l16.swap_build(None)
        app = launch()
        expect(l16.starting(GONE), f"no plugin-gone offer: {l16.shown()[:8]}")
        expect(button(app, "Uninstall the app…") is not None, "no Uninstall the app… button")

        open(LISTED, "w").close()
        action(WINDOW, "check-again")
        expect(l16.starting(l16.NOT_LOADED) and not l16.starting(GONE), "listed by hyprpm, still offered uninstall")
        os.remove(LISTED)
        action(WINDOW, "check-again")
        expect(l16.starting(GONE), "the offer didn't come back")

        press(button(app105.root(), "Uninstall the app…"))
        expect(l13.wait_for(lambda: l13.dialogs(app105.root())), "Uninstall the app… opened no dialog")
        action(WINDOW, "consent", "uninstall")
        expect(files() == set(), f"left after uninstalling: {sorted(files())[:8]}")
        expect(l13.wait_for(lambda: l13.dialogs(app105.root())), "no dialog about the require")
        action(WINDOW, "consent", "add")
        expect(REQUIRE not in config() and l13.MARKER not in config(), "the require is still in hyprland.lua")
        expect(config().rstrip("\n") == open(l13.PRISTINE).read().rstrip("\n"),
               "hyprland.lua isn't as it was before the require")
        expect(os.path.exists(l98.FILE), "the Settings file went")
        expect(l16.starting(UNINSTALLED), f"no uninstalled banner: {l16.shown()[:8]}")
        n.reload()
        expect(l16.errors() == [], f"config errors after removing the line: {l16.errors()}")
    finally:
        if os.path.exists(LISTED):
            os.remove(LISTED)
        quit_app()
        l16.swap_build(l16.SO)


@check
def no_offer_with_hyprland_down():
    """Review S3: with no Hyprland to reach, nothing says threecol was removed, even with hyprpm not naming it:
    the down banner, no plugin-gone offer."""
    try:
        fresh_home()
        fake_hyprpm()
        install()
        l98.required()
        launch(f"--config {l98.CONFIG}", unset="-u HYPRLAND_INSTANCE_SIGNATURE")
        expect(l16.starting(l16.DOWN), f"no Hyprland-down banner: {l16.shown()[:8]}")
        expect(not l16.starting(GONE), "the plugin-gone offer shows with Hyprland down")
    finally:
        quit_app()


@check
def installed_app_with_threecol_listed():
    """threecol unloaded but in hyprpm list (say, disabled): no offer, the load step with Check again."""
    try:
        fresh_home()
        fake_hyprpm()
        open(LISTED, "w").close()
        install()
        l98.required()
        l16.swap_build(None)
        app = launch()
        expect(l16.starting(l16.NOT_LOADED), f"no not-loaded banner: {l16.shown()[:8]}")
        expect(not l16.starting(GONE), "the offer shows with threecol listed")
        expect(button(app, "Check again") is not None, "no Check again")
    finally:
        os.remove(LISTED)
        quit_app()
        l16.swap_build(l16.SO)


@check
def uninstall_command():
    """threecol-settings --uninstall removes every installed file, says the Settings file stays and why the
    require should go, and shows the consent dialog; Remove it for me takes the line out."""
    try:
        fresh_home()
        install()
        l98.required()
        open(LOG, "w").close()
        run_in_nest("--uninstall")
        expect(l13.wait_for(lambda: l13.dialogs(app105.root()), 10), "--uninstall showed no dialog")
        said = open(LOG).read()
        expect(f"Your Settings file, {l98.FILE}, stays" in said and REQUIRE in said, f"--uninstall said: {said}")
        expect(files() == set(), f"left after --uninstall: {sorted(files())[:8]}")
        action(UNINSTALLER, "consent", "add")
        expect(REQUIRE not in config(), "the require is still in hyprland.lua")
        expect(os.path.exists(l98.FILE), "the Settings file went")
        expect(l13.wait_for(lambda: not subprocess.run(["pgrep", "-f", f"{COMMAND} --uninstall"],
                                                       capture_output=True).stdout), "--uninstall didn't end")
    finally:
        subprocess.run(["pkill", "-f", f"{SHARE}/threecol-settings --uninstall"])


if __name__ == "__main__":
    args = sys.argv[1:]
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    try:
        for x in (MINE if args == ["all"] else args):
            c.run_check(x)
    finally:
        quit_app()
        l98.put_back()
