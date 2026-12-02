"""The GIF stamps: which GIFs are stale, and whether the model was checked
against the core since it last changed.

    python3 settings/gifs/stamps.py check          # the pre-commit check
    python3 settings/gifs/stamps.py stale          # stale shots: name width output
    python3 settings/gifs/stamps.py target NAME    # the same line for NAME
    python3 settings/gifs/stamps.py stamp NAME     # NAME's GIF was just built (fails over the limit)
    python3 settings/gifs/stamps.py model-checked  # model.py matches the core again

- A per-GIF stamp is a hash of its shot module plus the engine. A GIF whose
  stamp differs, or whose file is missing, is stale.
- The model stamp is a hash of src/core and tests/core when model.py was last
  checked against them. test_model.py copies its expectations by hand, so a
  C++ change can't fail it; this stamp makes the developer look.
- App GIFs (settings/gifs/out/) may be at most 705 KB. The README GIFs keep
  their own size.

The stamps live in stamps.json next to this file. Standard library only: the
pre-commit hook runs it without Pillow.
"""

import hashlib
import json
import sys
from pathlib import Path

GIFS = Path("settings/gifs")
ENGINE = ["model.py", "timeline.py", "render.py"]
CORE = ["src/core", "tests/core"]
STAMPS = GIFS / "stamps.json"
LIMIT = 705_000  # bytes, for app GIFs

# README shots, drawn at the README's scale with keycaps. Every other shot
# is an app GIF: 800 px wide, written to settings/gifs/out/<shot>.gif.
README = {
    "readme_tour": "docs/threecol.gif",
    "readme_settings": "docs/threecol-settings.gif",
}
README_WIDTH, APP_WIDTH = 1600, 800

BUILD = "run settings/gifs/build.sh"


def target(name: str) -> tuple[int, str]:
    """The width a shot is drawn at and the GIF it writes, from the repo root."""
    if name in README:
        return README_WIDTH, README[name]
    return APP_WIDTH, str(GIFS / "out" / f"{name}.gif")


def shots(root: Path) -> list[str]:
    return sorted(p.stem for p in (root / GIFS / "shots").glob("*.py") if not p.name.startswith("_"))


def _hash(root: Path, files: list[Path]) -> str:
    h = hashlib.sha256()
    for f in files:
        h.update(str(f.relative_to(root)).encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


def gif_stamp(root: Path, name: str) -> str:
    return _hash(root, [root / GIFS / "shots" / f"{name}.py"] + [root / GIFS / e for e in ENGINE])


def model_stamp(root: Path) -> str:
    files = sorted(f for d in CORE for f in (root / d).rglob("*") if f.is_file() and "__pycache__" not in f.parts)
    return _hash(root, files)


def _load(root: Path) -> dict:
    path = root / STAMPS
    return json.loads(path.read_text()) if path.is_file() else {"model": "", "gifs": {}}


def _save(root: Path, data: dict):
    (root / STAMPS).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def stale(root: Path) -> list[str]:
    """The shots whose GIF is missing or was built from another shot or engine."""
    saved = _load(root)["gifs"]
    return [n for n in shots(root)
            if saved.get(n) != gif_stamp(root, n) or not (root / target(n)[1]).is_file()]


def problems(root: Path) -> list[str]:
    found = []
    if _load(root)["model"] != model_stamp(root):
        found.append("src/core or tests/core changed since the GIF model was checked against them. Update "
                     "settings/gifs/model.py and test_model.py if behaviour changed, then run "
                     "settings/gifs/build.sh --model-checked")
    for name in stale(root):
        found.append(f"{name}: stale, its shot or the engine changed since it was built; {BUILD}")
    for name in shots(root):
        if name in README:
            continue
        gif = root / target(name)[1]
        if gif.is_file() and gif.stat().st_size > LIMIT:
            kb = -(-gif.stat().st_size // 1000)
            found.append(f"{name}: {target(name)[1]} is {kb} KB, over the {LIMIT // 1000} KB limit")
    return found


def stamp(root: Path, name: str):
    data = _load(root)
    data["gifs"][name] = gif_stamp(root, name)
    _save(root, data)


def stamp_model(root: Path):
    data = _load(root)
    data["model"] = model_stamp(root)
    _save(root, data)


if __name__ == "__main__":
    root = Path.cwd()
    command, args = (sys.argv[1:2] or ["check"])[0], sys.argv[2:]
    if command == "check":
        found = problems(root)
        if found:
            print("\n".join(found))
            print("gifs: rebuild or re-stamp the GIFs", file=sys.stderr)
            sys.exit(1)
    elif command == "stale":
        for name in stale(root):
            print(name, *target(name))
    elif command == "target":
        for name in args:
            print(name, *target(name))
    elif command == "stamp":
        for name in args:
            gif = root / target(name)[1]
            if name not in README and gif.stat().st_size > LIMIT:
                sys.exit(f"{name}: {target(name)[1]} is {gif.stat().st_size // 1000} KB, over the "
                         f"{LIMIT // 1000} KB limit; make the shot shorter or calmer")
            stamp(root, name)
    elif command == "model-checked":
        stamp_model(root)
    else:
        sys.exit(f"stamps.py: unknown command {command}")
