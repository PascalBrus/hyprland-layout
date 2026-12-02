# Live checks for the bind dispatchers (#79)

Checks for the #79 sub-issues, run in the nested Hyprland of [`../since-46-live/`](../since-46-live/), whose `checks.py` and `nest.py` they reuse. Results are in [`RESULTS.md`](RESULTS.md), for the #85 PR.

| File | Checks |
|---|---|
| `live82.py` | #82: `focusmaster` / `swapwithmaster` arguments, ignored messages |
| `live83.py` | #83: direction focus and swap, `binds.focus` / `binds.swap`, `wrap.focus` / `wrap.swap`, `noloop`, edges, a hook that fails |
| `live84.py` | #84: the threecol dispatchers on tiles, floating and fullscreen windows, floating Step resize, looping `window.move` and `move l/r/u/d`, `wrap.move`, `noloop` |
| `live85.py` | #85 (the #81 rows): `window.swap({ next \| prev })`, `window.cycle_next()` with its `tiled` / `floating` arguments, the `cyclenext` / `cycleprev` / `swapnext` / `swapprev` messages, `binds.swap_next` / `binds.cycle_next`, `wrap.swap_next` / `wrap.cycle_next`, `noloop`; focus after a window closes, One-off resize, the ignored messages #82 didn't send; with `--mouse`, the `window.drag()` drops |
| `outer85.py` | #85: `window.drag()` drops and mouse Drag resize, in the author's **real** session on its workspace 9 with their SUPER + mouse binds (the nested one can't get SUPER + mouse). Moves the real pointer: ask first, then `python3 -I outer85.py --yes` |
| `live105.py` | #105: the Settings app (`settings/app.py`) in the nested instance, driven over AT-SPI: a second launch focuses the first window, Save writes a file that `luac -p` accepts and the next start reads, changing back is clean, the range holds, the preview and revert buttons, search |
| `live106.py` | #106: per-workspace overrides in the Settings app: Add a workspace and Set its own write one `hl.workspace_rule` with `layout_opts` only, which reaches workspace 3 after `hyprctl reload`; ↺ clears one override and Save drops an emptied workspace; overrides read back; the not-threecol note on a live dwindle workspace 5; the global-only note. `python3 -I live106.py tree [setting]` prints the app's accessible tree |
| `live108.py` | #108: binds in Type mode. A combo typed for Focus left (with a bad one first) is saved and runs Focus left after a reload, next to the bind `examples/binds.lua` put on its key (kept since #110); the next start reads it back; moving it to another key leaves the old key to its earlier bind; a dispatcher and its `binds.*` / `wrap.*` switches link both ways. Opens entries through the app's `win.open` action on D-Bus, as a list row has no AT-SPI action |
| `live110.py` | #110: key clashes. A combo typed for a second Bind target moves, with a "taken from · Undo" toast that outlives 5 s, closes on Undo (which gives it back), on opening another entry and on Save; a combo an outside bind (`exec_cmd` on SUPER + U in `nest/extra.lua`) uses is kept, warned about on the chip, inline, on the list row and by Save, saved without an unbind, and both binds are there after a reload and warned about on the next start. Starts the app with animations off: the hidden nested window's frame clock doesn't tick, so a dismissed toast would never leave the accessible tree |
| `live117.py` | #117: the inspector's GIF (`settings/gif_view.py`): shown at full width for `left_width`, the placeholder for an empty GIF field, playback while shown and none once hidden |
| `live107.py` | #107: warnings from the `resolveSettings` port: the list badges on every setting involved, the inline warning with links to the other settings, its one-click fix, the count by Save, which a warning never disables, and a workspace-caused warning on that workspace's row |
| `live109.py` | #109: Record mode in the Settings app. While a target records, SUPER + ALT + K (bound to touch a file) reaches the app as a combo and doesn't run, a `dont_inhibit` bind still runs and is listed as reserved, SUPER + SHIFT + 1 is recorded as such (not `exclam`), and Esc and focus loss both stop recording so the bind runs again. Presses keys on the nested instance only, through `vkbd` |
| `vkbd.c` | For `live109.py`: a virtual keyboard (`zwp_virtual_keyboard_v1`) that presses combos on one compositor, given its Wayland socket. `live109.py` builds it into the harness and passes it the nested instance's socket only, refusing the outer session's |
| `live118.py` | #118: each Shape, Limits & resizing and Looping setting with a GIF, opened with `--select`: its GIF in the inspector, named after its label, at full width and in proportion; each GIF file plays while shown and stops once hidden |
| `hookblocker.cpp` | For `live83.py hook_failure`: a test plugin that holds the `moveFocus` hook. Build it as its header says, into the harness directory |

## Run

1. `reference/since-46-live/up.sh "$H"` sets up the harness in `$H` with `build/threecol.so`, links these check files into it (edit them here; they run there as they are), and starts the nested Hyprland. See [`../since-46-live/README.md`](../since-46-live/README.md#set-up). For `live83.py hook_failure`, also build `hookblocker.so` into `$H/`.
2. `cd "$H" && python3 -I live82.py all`, or name checks, e.g. `python3 -I live82.py sm_child ignored`. The scripts drive only the instance in `$H/sig.txt`.
3. `reference/since-46-live/down.sh "$H"` stops it. After a rebuild, run `down.sh` then `up.sh` again to load the new build.

No check presses a key on the outer session. `live109.py` presses keys on the nested instance only, through `vkbd` and that instance's own Wayland socket, so they go through its binds and can't reach the author's. Only the `live85.py` drop checks move the mouse, and only with `--mouse`: ask the author first, as in [`../since-46-live/README.md`](../since-46-live/README.md#mouse-checks).
