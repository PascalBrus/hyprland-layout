# GIFs (#44, #117)

Generators for the README GIFs and the Settings app's GIFs. They are rendered,
not recorded: a Python port of the layout rules places the windows, and
Pillow draws each frame.

One shared engine (`model.py`, `timeline.py`, `render.py`) and one shot module
per GIF in `shots/`:

- `shots/readme_tour.py` → `docs/threecol.gif`, the tour at the top of the
  README. About 45 s, 1600 px wide, with keycaps.
- `shots/readme_settings.py` → `docs/threecol-settings.gif`, in the README's
  Settings section: every setting the tour doesn't show. About 49 s.
- Every other shot `shots/NAME.py` → `out/NAME.gif`, an app GIF the Catalogue
  links as `gifs/out/NAME.gif`. 800×225, a 3–8 s loop, about 300 KB, at most
  705 KB. No keycaps (`tl.show_keys = False`): threecol binds no keys. A
  caption with the Catalogue label instead, and the cursor for mouse binds.

The built GIFs are committed, so installing needs none of the tools below.

## Building

Run `settings/gifs/build.sh` (Python 3 with Pillow and NumPy, the JetBrains
Mono Nerd and Noto Sans fonts, ffmpeg). It runs `test_model.py`, then
rebuilds only the stale GIFs and stamps them. `build.sh NAME...` rebuilds
those anyway. The font paths at the top of `render.py` are Arch's; change
them on other systems.

## Stamps

`stamps.json` holds two kinds of stamp, checked by `.githooks/pre-commit`
when a commit touches `src/core`, `tests/core` or `settings/gifs/`:

- **Per-GIF stamp:** a hash of the shot module plus the engine. A changed
  shot or engine file makes the GIF stale until `build.sh` rebuilds it.
- **Model stamp:** a hash of `src/core` and `tests/core` when `model.py` was
  last checked against them. `test_model.py` copies its expectations by
  hand, so a C++ change can't fail it. After a core change, update
  `model.py` and `test_model.py` if behaviour changed, then run
  `build.sh --model-checked`.

The hook also fails on an app GIF over 705 KB; `build.sh` won't stamp one.

| File | What it is |
|---|---|
| `model.py` | The layout rules from `src/core`: Fill order, Row limits and missing zones, Row heights, the Chain and the Cycle with their loops, focus and swap by direction, moves, the Master messages, Divider and Row-edge clamps, Centred Master, keyboard resize, drop and add area |
| `test_model.py` | Checks the model against `tests/core` expectations: `python3 settings/gifs/test_model.py` |
| `timeline.py` | The engine: tweens, captions, keycaps, cursor, value labels, floating windows, workspace switches |
| `render.py` | Draws the frames: `python3 render.py shot.pkl frames/` |
| `stamps.py` | Which GIFs are stale, the model stamp and the size limit |
| `shots/` | One shot list per GIF |
| `out/` | The built app GIFs |

What isn't faithful to a live session:

- Gaps are about twice the real ones at the README's scale. The border gradient and rounding are made up.
- Workspace switches slide horizontally. A window's open and close have no keycap.
- Centred Master is off in `model.py` unless a shot turns it on (`WS(centre_master=True)`), as most
  `tests/core` cases do; the dispatcher shots that resize turn it on, as threecol's default is.
- A floating window's own size is fixed (`FLOAT_SIZE` in `timeline.py`).
- Terminal text is made up and holds nothing personal.
- `hyprctl reload` isn't shown: it re-places windows until #37 is fixed.
