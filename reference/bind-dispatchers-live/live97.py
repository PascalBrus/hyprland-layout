"""Live check for #97: do hyprpm build steps run as the user, so a step can
refresh the Settings app (`settings/install.sh --if-installed || true`)?

    python3 -I live97.py --yes

Runs `hyprpm add` and `hyprpm remove` on a throwaway plugin repository,
`probe97`, against the nested Hyprland in sig.txt. hyprpm keeps its state in
/var/cache/hyprpm/<user>/, shared with the real session, and writes it with
sudo, so this asks for the author's sudo password: ask the author first. The
probe's .so is an empty file and is never enabled; the probe is removed again
before the script ends, as is everything it wrote under ~/.local/share.

What it reads (each step writes a line to steps.txt in a temp folder):
- head:   user, uid, $HOME and working directory of the build steps; whether
          settings/install.sh resolves and could write to ~/.local/share; that
          a step exiting 7 neither stops later steps nor fails the build; that
          the clone is gone after the build.
- remove: `hyprpm remove` deletes the probe's /var/cache/hyprpm folder and
          leaves ~/.local/share alone.
- pinned: with a commit pin matching the running Hyprland, the build steps
          come from HEAD's hyprpm.toml but run in the pinned commit's tree.
"""
import json, os, shutil, subprocess, sys, tempfile

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import nest as n

NAME = "probe97"
USER = subprocess.run(["id", "-un"], capture_output=True, text=True).stdout.strip()
CACHE = f"/var/cache/hyprpm/{USER}/{NAME}"
LOCAL = os.path.expanduser(f"~/.local/share/threecol-{NAME}")
CLONE = os.path.join(os.environ["XDG_RUNTIME_DIR"], "hyprpm", USER)
FAILS = []


def expect(ok, seen):
    print(("  ok   " if ok else "  FAIL ") + seen)
    if not ok:
        FAILS.append(seen)


def git(repo, *args):
    subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True)


def head(repo):
    return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def write(path, text, mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


def manifest(out, mark, pins=""):
    steps = [
        # which hyprpm.toml the steps came from
        f"""sh -c 'echo manifest={mark} >> {out}/steps.txt'""",
        # who and where the steps run
        f"""sh -c 'printf "%s\\n" "user=$(id -un)" "uid=$(id -u)" "home=$HOME" "pwd=$(pwd)" "version=$(cat VERSION)" >> {out}/steps.txt'""",
        # a failing step
        f"""sh -c 'echo failing=ran >> {out}/steps.txt; exit 7'""",
        # the Settings app refresh, as #96 wrote it
        f"""sh -c 'if [ -x settings/install.sh ]; then echo install_sh=found >> {out}/steps.txt; else echo install_sh=missing >> {out}/steps.txt; fi'""",
        "settings/install.sh --if-installed || true",
        f"""sh -c 'echo after_failing=ran >> {out}/steps.txt'""",
        "touch probe97.so",
    ]
    lines = ",\n    ".join(json.dumps(s) for s in steps)
    return f"""[repository]
name = "{NAME}"
authors = ["live97"]
{pins}
[{NAME}]
description = "throwaway probe for #97"
authors = ["live97"]
output = "probe97.so"
build = [
    {lines},
]
"""


def hyprpm(*args):
    env = dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE=n.HIS)
    r = subprocess.run(["hyprpm", *args], input="y\n", capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


def steps(out):
    p = os.path.join(out, "steps.txt")
    lines = open(p).read().splitlines() if os.path.exists(p) else []
    os.remove(p) if os.path.exists(p) else None
    return dict(l.split("=", 1) for l in lines if "=" in l)


def state_failed():
    p = os.path.join(CACHE, "state.toml")
    if not os.path.exists(p):
        return None
    text = open(p).read()
    return "failed = true" in text


def main():
    if "--yes" not in sys.argv[1:]:
        sys.exit("this runs hyprpm add/remove with sudo: ask the author, then pass --yes")
    n.pick(open(os.path.join(S, "sig.txt")).read().strip())
    hl = json.loads(n.hc("version", "-j"))["commit"]
    if os.path.exists(CACHE) or os.path.exists(LOCAL):
        sys.exit(f"{CACHE} or {LOCAL} already exists: a run didn't clean up, look before removing it")
    subprocess.run(["sudo", "-v"], check=True)

    tmp = tempfile.mkdtemp(prefix="live97-")
    repo, out = os.path.join(tmp, "repo", NAME), os.path.join(tmp, "out")
    os.makedirs(repo)
    os.makedirs(out)
    try:
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "user.name", "live97")
        git(repo, "config", "user.email", "live97@invalid")
        # commit A: no settings/install.sh
        write(f"{repo}/VERSION", "A\n")
        write(f"{repo}/hyprpm.toml", manifest(out, "A"))
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "A")
        old = head(repo)
        # commit B: settings/install.sh, which writes to ~/.local/share
        write(f"{repo}/VERSION", "B\n")
        write(f"{repo}/settings/install.sh",
              '#!/bin/sh\nmkdir -p "$HOME/.local/share/threecol-probe97"\n'
              'printf "args=%s\\nversion=%s\\n" "$*" "$(cat VERSION)" > "$HOME/.local/share/threecol-probe97/installed"\n', 0o755)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "B")

        print("head: hyprpm add, no pin")
        code, log = hyprpm("add", repo)
        s = steps(out)
        expect(code == 0 and os.path.isdir(CACHE), f"hyprpm add exits {code}, {CACHE} exists: {os.path.isdir(CACHE)}")
        expect(s.get("user") == USER and s.get("uid") == str(os.getuid()), f"steps run as {s.get('user')} ({s.get('uid')}), want {USER}")
        expect(s.get("home") == os.path.expanduser("~"), f"$HOME in steps: {s.get('home')}")
        expect(s.get("pwd") == CLONE, f"working directory: {s.get('pwd')}, want the clone {CLONE}")
        expect(s.get("install_sh") == "found" and s.get("version") == "B", f"settings/install.sh {s.get('install_sh')}, tree at {s.get('version')}")
        inst = os.path.join(LOCAL, "installed")
        got = open(inst).read() if os.path.exists(inst) else ""
        expect("version=B" in got and "--if-installed" in got, f"install.sh wrote to ~/.local/share: {got!r}")
        expect(s.get("failing") == "ran" and s.get("after_failing") == "ran", "steps after one exiting 7 still run")
        expect(state_failed() is False, f"plugin recorded failed = {state_failed()} (want false: the build counts the output, not exit codes)")
        expect(not os.path.exists(CLONE), f"the clone {CLONE} is removed after the build: {not os.path.exists(CLONE)}")

        print("remove: hyprpm remove")
        code, log = hyprpm("remove", NAME)
        expect(not os.path.exists(CACHE), f"hyprpm remove exits {code}, {CACHE} gone: {not os.path.exists(CACHE)}")
        expect(os.path.exists(inst), f"~/.local/share is left alone: {os.path.exists(inst)}")
        shutil.rmtree(LOCAL, ignore_errors=True)

        print(f"pinned: commit pin [{hl[:8]}, A]")
        write(f"{repo}/hyprpm.toml", manifest(out, "C", f'commit_pins = [["{hl}", "{old}"]]\n'))
        git(repo, "commit", "-qam", "C: pin")
        code, log = hyprpm("add", repo)
        s = steps(out)
        expect(code == 0 and os.path.isdir(CACHE), f"hyprpm add exits {code}")
        expect(s.get("version") == "A", f"steps ran in the pinned tree: VERSION {s.get('version')}, want A")
        expect(s.get("install_sh") == "missing" and not os.path.exists(LOCAL),
               f"pinned commit has no settings/install.sh: {s.get('install_sh')}, ~/.local/share written: {os.path.exists(LOCAL)}")
        expect(s.get("manifest") == "C", f"steps came from HEAD's hyprpm.toml: manifest {s.get('manifest')}, want C")
        code, log = hyprpm("remove", NAME)
        expect(not os.path.exists(CACHE), "pinned probe removed")
    finally:
        if os.path.exists(CACHE):
            hyprpm("remove", NAME)
        shutil.rmtree(LOCAL, ignore_errors=True)
        shutil.rmtree(tmp, ignore_errors=True)
    print("PASS live97" if not FAILS else f"FAIL live97: {len(FAILS)} failed")


if __name__ == "__main__":
    main()
