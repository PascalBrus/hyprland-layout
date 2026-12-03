# Live results: bind dispatchers (#79)

## #82: `focusmaster` / `swapwithmaster`, ignored messages (2026-11-09)

- Hyprland 0.57.1, commit `acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9`, nested instance, default `plugin:threecol:*` values (one check sets `fill_first = "right"`).
- threecol at `d09ac8a`, loaded from `build/threecol.so` built from it.
- Run with [`live82.py`](live82.py). Focus and positions read from `hyprctl clients -j`. Setup: Master T1, Left T2, Stack T3 above T4; F a floating window.
- Line numbers are Hyprland's `src/layout/algorithm/tiled/master/MasterAlgorithm.cpp` at that commit.
- A negative control (an expected focus and swap that are wrong) fails, so the checks can fail.

**Result: 14 of 14 pass.**

| Check | Message and arguments | Master layout | Seen | Result |
|---|---|---|---|---|
| `fm_from_other` | `focusmaster` none / `auto` / `master` / `previous`, from T4 | `:614-615` | Focus T1, nothing moves | PASS |
| `fm_auto_on_master` | `focusmaster` none / `auto`, on Master | `:622-630`, `:640` | Focus T2, the first window after Master in Fill order | PASS |
| `fm_auto_fill_first_right` | `focusmaster`, on Master, `fill_first = "right"` | `:622-630` | Focus on Right's top Row (T2, then T3 after swapping it to the top) | PASS |
| `fm_master_on_master` | `focusmaster master`, on Master | `:632-633` | Focus stays on T1 | PASS |
| `fm_previous` | `focusmaster previous` | `:617-618`, `:635-638` | Nothing saved: T2. From T4: T1, then back to T4. `auto` from T3 leaves T4 saved. T4 closed: T2 | PASS |
| `fm_from_floating` | `focusmaster`, from F | `:614-615` | Focus T1, nothing moves | PASS |
| `fm_previous_from_floating` | `focusmaster previous` from T4, then from F, then on Master | `:617-618`, `:637` | F replaces T4 as saved, so on Master it falls back to auto: T2 | PASS |
| `sm_from_other` | `swapwithmaster` none / `auto` / `master` / `ignoremaster`, from T4 | `:571-578` | T4 and T1 trade places, focus stays on T4 | PASS |
| `sm_child` | `swapwithmaster child`, from T3 | `:575-578` | T3 and T1 trade places, focus on T1 | PASS |
| `sm_on_master` | `swapwithmaster` none / `auto` / `child` / `master`, on Master | `:579-589` | T1 and T2 trade places; focus stays on T1, with `master` goes to T2 | PASS |
| `sm_ignoremaster_on_master` | `swapwithmaster [auto\|master\|child] ignoremaster`, on Master | `:571`, `:579` | Nothing moves, focus stays | PASS |
| `sm_into_hole` | `swapwithmaster` none / `child`, from T4, T1 closed (a Master Hole) | none: threecol's own | T4 moves into Master, focus stays on T4 | PASS |
| `sm_from_floating` | `swapwithmaster` none / `child` / `master`, from F | `:559-560` | Nothing moves, F stays floating and focused | PASS |
| `ignored` | `addmaster`, `removemaster`, `orientationleft` / `right` / `top` / `bottom` / `center` / `next` / `prev`, `orientationcycle left top`, `mfact 0.1`, `mfact exact 0.5`, `togglesplit`, `swapsplit`, `preselect l`, on T1, T3 and F | `:689-796`, dwindle | Nothing moves, focus stays, `hyprctl` answers `ok`, no notification, no saved Dividers | PASS |

Not checked live: `focusmaster` with no focused window. It now does nothing, as the master layout does (`:600-601`), but a layout message only reaches the focused workspace, so there is no easy way to send one with nothing focused there. This case is covered in the plugin code only.

Bugs found and fixed in `d09ac8a`, both with unit tests:

1. `focusmaster previous` from a floating window kept the tile saved before. The master layout saves the floating window (`:617-618`), so `previous` on Master then falls back to auto (`:637-638`). threecol now does the same.
2. With no focused window, `focusmaster` focused Master. The master layout does nothing (`:600-601`). threecol now does nothing too.

One small difference is left: if the floating window that `focusmaster previous` came from is tiled later, the master layout goes back to it, but threecol falls back to auto.

## #83: direction focus and swap, switches, looping, edges (2026-11-10)

- **Hyprland 0.57.2**, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, nested instance. The installed package moved to 0.57.2 since #82; the README cites 0.57.1 (`acc1aa0b`), and `moveFocus` (`ConfigActions.cpp:448-536`) is the same at 0.57.0 and 0.57.1.
- threecol built from the #83 commit, loaded from `build/threecol.so`. Default `plugin:threecol:*` values; every switch changed at runtime with `hl.config`, never a reload, and read back with `hyprctl getoption`.
- Run with [`live83.py`](live83.py). Setup: Master T1, Left T2, Stack T3 above T4 (Chain T2, T1, T3, T4). Where threecol's behaviour runs, the expected window is worked out from the tiles' positions alone. Where Hyprland's runs, runs with every combination of `binds.focus` / `binds.swap` and `wrap.focus` / `wrap.swap` must match.
- A negative control (expecting `wrap.focus = false` results with looping on) fails, so the checks can fail.

**Result: 12 of 12 pass.**

| Check | Dispatcher | Switches | Seen | Result |
|---|---|---|---|---|
| `focus_loops` | `focus({ direction })`, all 4 directions from all 4 tiles | `binds.focus` on, `wrap.focus` on | left / right one step along the Chain, T4 right → T2 and T2 left → T4; up / down inside the Stack, T4 down → T3, T3 up → T4; up / down on Master and on the lone Left Row stay | PASS |
| `focus_no_wrap` | the same 16 | `wrap.focus` off | The same, but T4 right, T2 left, T4 down and T3 up stay | PASS |
| `swap_loops` | `window.swap({ direction })`, 16 in a row | `binds.swap` on, `wrap.swap` on | Each swaps with the window focus would go to from the positions before it, looping; focus stays on the swapped window | PASS |
| `swap_no_wrap` | the same 16 | `wrap.swap` off | No swap past an end | PASS |
| `focus_message_noloop` | `layout("focus l/r/u/d")`, with and without `noloop` | `wrap.focus` on, then off | Loops by default; `noloop` stops just that message at an end and steps normally elsewhere; `wrap.focus` off stops it too | PASS |
| `focus_hyprland` | `focus({ direction })` | `binds.focus` off, `wrap.focus` on and off | Hyprland's: geometry picks, and at the screen edge its own wrap from the far edge (`ConfigActions.cpp:487-534`); `wrap.focus` changes nothing | PASS |
| `swap_hyprland` | `window.swap({ direction })` | `binds.swap` off, `wrap.swap` on and off | Hyprland's: geometry swaps, nothing at the screen edge; `wrap.swap` changes nothing | PASS |
| `floating` | focus from two floating windows, swap from one, every direction | all 4 combinations | Identical every time; focus moves between the floating windows | PASS |
| `fullscreen` | focus and swap, every direction, T2 fullscreen | all 4 combinations | Identical every time, fullscreen holds, focus doesn't follow the Chain | PASS |
| `other_layout` | focus and swap, every direction, 3 windows on a dwindle workspace | all 4 combinations | Identical every time (windows named by position, as dwindle places them differently run to run) | PASS |
| `edges` | focus and swap at threecol's edges, with a headless monitor right of the nested one holding window M | looping on, then `wrap.focus` / `wrap.swap` off | Looping: T4 right → T2, not M. Off: T4 right, T4 down, T2 left, up / down on Master and on the lone Left Row: focus stays, nothing swaps, nothing leaves the monitor. Control with `binds.focus` off: T4 right → M | PASS |
| `hook_failure` | `hookblocker.so` loaded first, holding `moveFocus`; then threecol | defaults | One notification: `[threecol] focus({ direction }) keeps Hyprland's behaviour: threecol could not hook it (x86_64 only, one plugin per hook)`. Focus right from T3 is Hyprland's (T2, its edge wrap), swap right from T3 still threecol's (with T4) | PASS |

Settings reset with `hyprctl reload` in the nested instance at the end; every `binds` and `wrap` switch read back `true`.

Found and fixed in the #83 commit:

1. The README said Hyprland's direction focus goes to the next monitor and stops there. It also wraps: with no window and no monitor that way, it takes the window nearest the screen's far edge, unless `general:no_focus_fallback` (`ConfigActions.cpp:487-534`). The README row now says so. Found when `focus_hyprland` first expected focus to stay at the edges.
2. With one hook failing, the notification read "focus({ direction }) keep Hyprland's behaviour: threecol could not hook them". It now says "keeps" and "it" for one; `hook_failure` was run again on the fixed build.

Not checked: several real monitors (the `edges` check uses one headless monitor).

## #84: threecol dispatchers off tiles, floating Step resize, looping moves (2026-11-10)

- Hyprland 0.57.2, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, nested instance.
- threecol built from `2d283da`, loaded from `build/threecol.so`. Default `plugin:threecol:*` values; `wrap.move` and `binds.focus` changed at runtime with `hl.config` and read back with `hyprctl getoption`; one check sets `left_rows = 0`.
- Run with [`live84.py`](live84.py). Setup: Master T1, Left T2 (Row limit 1), Stack T3 above T4 (Chain T2, T1, T3, T4); F (and G) floating. Positions and sizes from `hyprctl clients -j`. Expected places written out by hand from the README rules.
- `move_loops` and `move_no_wrap` send the same moves and expect opposite results, so each one shows the other's checks can fail.

**Result: 9 of 9 pass.**

| Check | Dispatcher | Seen | Result |
|---|---|---|---|
| `rows_on_a_tile` | `focus l/r/u/d`, `resize wider/narrower/taller/shorter`, `reset`, on tiles | Focus walks the Chain and loops (T2 left → T4, T4 right → T2, T3 up → T4); wider / taller change the zone or Row by one step (128 / 36 px), the other Row giving way; narrower / shorter undo them; `reset` puts everything back | PASS |
| `rows_on_a_floating_window` | the same, from floating F | `focus l` is Hyprland's (to floating G); each Step resize changes F by one step share (128 px wide, 36 px tall) with its centre kept to the pixel, tiles untouched, F still floating and focused; `reset` from F resets a resized tile layout | PASS |
| `floating_shrinks_to_one_step` | `resize narrower` ×12 on F, 800 px wide | Stops at 128 px (one step of 2560), centre kept: (1124, 173, 800, 300) → (1460, 173, 128, 300); one more does nothing | PASS |
| `focus_under_fullscreen` | `focus l/r/u/d` messages, T2 fullscreen | The same as Hyprland's `focus({ direction })` with `binds.focus` off, in every direction: focus stays on fullscreen T2, which stays fullscreen; not the Chain | PASS |
| `move_loops` | `window.move({ direction })`, `wrap.move` on | T2 left → bottom of the Stack, a Left Hole; T2 right → back into that Hole; T4 right → swaps with T2 (Left full); T4 left → bottom of the Stack (it has room), not a swap back; T4 down / T3 up swap with the other edge; up / down on Master and the lone Left Row do nothing; focus stays on the moved window | PASS |
| `move_no_wrap` | the same at the ends, `wrap.move` off | Nothing moves at the ends; T3 down inside the Stack still swaps | PASS |
| `move_message_loops` | `move l/r/u/d`, then with `noloop`, then `wrap.move` off | The same as `window.move` looping; `noloop` and `wrap.move` off each stop it at the ends | PASS |
| `move_left_missing` | `window.move`, `left_rows = 0` | Master T1 left → bottom of the Stack, a Master Hole; T1 right (Chain's right end) → fills the Master Hole; T3 right → swaps with Master | PASS |
| `move_floating_and_fullscreen` | `move l/r/u/d` on F; `window.move` and `move` under fullscreen | Tiles and F untouched; fullscreen holds | PASS |

No bugs found in the plugin. A first run expected T4 left (after swapping into the full Left) to swap back; it joins the Stack's bottom instead, as the rules say, since the Stack has room. The check was wrong and now expects that.

Not checked: the drag and mouse-resize rows (`window.drag`, `window.resize` as a mouse bind). They move the real pointer, so they wait for the author's yes.

## #85: the #81 rows, focus after close, One-off resize, drag and Drag resize (2026-11-10)

- Keyboard checks: Hyprland 0.57.2 (`11cbc6c5`) nested, threecol built at `10dd222` (no plugin changes since `fd66dfe`), run with [`live85.py`](live85.py): `python3 -I live85.py all` once, 15 of 15 pass. Setup as in #83: Chain T2, T1, T3, T4; F and G floating, opened after them, so the Cycle is T2, T1, T3, T4, F, G and Hyprland's window order T1, T2, T3, T4, F, G.
- Mouse checks: in the author's real session on its workspace 9 (Hyprland 0.57.1, `acc1aa0b`, with the hyprpm threecol build it has loaded, `centre_master = false`), with the author's own SUPER + left / right button binds, run with [`outer85.py`](outer85.py). This branch changes no drop or Drag resize code, so that build tests the same code. The nested harness can't run them: the outer session owns SUPER + mouse.

| Check | Dispatcher | Switches | Seen | Result |
|---|---|---|---|---|
| `swap_next_loops` | `window.swap({ next \| prev })`, 8 in a row | `binds.swap_next`, `wrap.swap_next` on | Each swaps with the next / previous on the Chain, looping; focus stays on the swapped window | PASS |
| `swap_next_no_wrap` | the same 8 | `wrap.swap_next` off | No swap past an end | PASS |
| `swap_next_hyprland` | swap next / prev | `binds.swap_next` off, `wrap.swap_next` on and off | Hyprland's, the same either way: from T1 next swaps with T2 (window order), not T3 (Chain) | PASS |
| `cycle_next_loops` | `window.cycle_next()`, both ways from all 6 windows | `binds.cycle_next`, `wrap.cycle_next` on | One step along the Cycle, from tiles and floating windows; G next → T2, T2 back → G | PASS |
| `cycle_next_no_wrap` | the same 12 | `wrap.cycle_next` off | Stops at T2 back and G next | PASS |
| `cycle_next_tiled_only` | `cycle_next({ tiled = true })` | `wrap.cycle_next` on and off | From a tile: the Chain alone, looping or not; from F / G: Hyprland's (T1, T4), the same with `binds.cycle_next` off | PASS |
| `cycle_next_floating_only` | `cycle_next({ floating = true })`; `tiled` and `floating` both | all switch combinations | `floating` alone: Hyprland's, identical every time. Both: the Cycle (T1 → T3, T4 → F, G → T2), as Hyprland reads both as neither (`ConfigActions.cpp:1789-1792`) | PASS |
| `cycle_next_hyprland` | `cycle_next()` | `binds.cycle_next` off, `wrap.cycle_next` on and off | Hyprland's, the same either way: from T1 next → T2 (window order), not T3 | PASS |
| `chain_messages` | `cyclenext` / `cycleprev`, `swapnext` / `swapprev`, with and without `noloop` | `wrap.cycle_next` / `wrap.swap_next` on and off | Step along the Chain, looping; `noloop` or the `wrap` switch off stops them at an end | PASS |
| `chain_messages_tiles_only` | the same four, from F; `cyclenext` from T4 | defaults | From F nothing happens; from T4 → T2, skipping F and G | PASS |
| `fullscreen` | cycle next / prev, swap next / prev, T2 fullscreen, each step from a fresh fullscreen | all switch combinations | Identical every time; cycle next → T3, Hyprland's | PASS |
| `other_layout` | cycle_next (also `tiled`), swap next / prev on a dwindle workspace | all switch combinations | Identical focus every time; swaps trade two windows, focus stays | PASS |
| `close_focus` | closing the focused window | defaults | T2 → T1, T1 → T3, T3 → T4, T4 (last) → T3 | PASS |
| `one_off_resize` | `window.resize({ x = 100, relative = true })` on T4, then on T2 | defaults | Moves the Divider right by 100: Right 100 narrower (Left mirrors it, Centred Master), Left 100 wider; `y = 60` on T3: T3 60 taller, T4 shorter | PASS |
| `ignored_more` | `rollnext`, `rollprev`, `rotatesplit`, `movetoroot`, `splitratio 0.1`, `splitratio exact 0.3`, on T1, T3, F | defaults | Nothing moves, focus stays, `ok`, no notification | PASS |
| `drop_swap` (`outer85.py`) | `window.drag()`, O4 dropped on O2 | – | They swap | PASS |
| `drop_new_row` (`outer85.py`) | O2 dropped on the Stack's bottom quarter | – | O2 joins the Stack's bottom; Master stays | PASS |
| `drop_empty_zone` (`outer85.py`) | O2 closed, O4 dropped into Left | – | O4 takes Left's place | PASS |
| `drag_resize_divider` (`outer85.py`) | `window.resize()` mouse bind, in Left, 10% right | `centre_master = false` | Left|Master follows the cursor, Right stays; `reset` puts it back | PASS |
| `drag_resize_row` (`outer85.py`) | `window.resize()` mouse bind, in O3, 60 px down | – | The Row edge follows; O4 gives way | PASS |

Found:

1. The glossary said a positive One-off resize makes the window bigger. It moves the Divider or Row edge by the amount instead, as a drag would, so `x > 0` narrows a Right window. The unit tests already expect this, and Hyprland's master layout does the same (`MasterAlgorithm.cpp:351-353`). The glossary and the README row now say so; no plugin change.
2. The README's `cycle_next` row said `next` / `prev`; Lua's `cycle_next` takes `{ next = false }`, with no `prev` (`LuaBindingsDispatchers.cpp:955-969`). Fixed.
3. Citations checked at `acc1aa0b`; fixed: `inDirection` pointed at the wrapper (`WindowQuery.cpp:23-47`, now `:49-257`), the dwindle range stopped at `preselect`'s first line (now `:681-768`), the three master-message cells shared one link (now one each), and `cyclenext` / `cycleprev` are known to the monocle layout too. The ignored table now lists `rollnext` / `rollprev`, `rotatesplit`, `movetoroot` and `splitratio`, which threecol ignored already.

4. `swap_next_hyprland` failed once in an earlier run, and that was the check, not Hyprland. Both runs made the same swap; only the tiles' heights differed, 0.98 against 0.99 of the output. The nested output's size had changed between the runs, and as gaps and borders are fixed pixels, a tile's share of it moved across a rounding step. `live85.py` now compares shares to within 0.02 (`alike`) instead of rounding them. Hyprland's own swap is the same on fresh windows: the last-swapped window it counts from (`ConfigActions.cpp:747-759`) is set only by `swapNext`, and nothing raises a tile in the window order. Run 15 times after the fix (6 alone, 3 after the other swap checks, then `all`): no failure.
5. Citations: `swapNext` now cites `:747-759`, which includes where it records the last-swapped window, and `masterResize` `:351-353`, the sign flip. The `cycle_next` row now says that `tiled` and `floating` both give the Cycle.

Left for the author:

- The drop highlight in the real session: `outer85.py` doesn't take screenshots there.
- Hook failure is checked live only for `moveFocus` (#83 `hook_failure`). The swap in direction, `swapNext` and `cycleNext` hooks share the code path but weren't failed live.
- `live85.py`'s Hyprland comparisons leave floating windows' places out (only their state counts), so they don't catch a floating window that moves.
- This section says the nested harness can't run the drop checks, but `live85.py --mouse` has them, with the nested ALT binds. They weren't run for #85; decide whether to keep them.

## #105: the Settings app, minimal (2026-12-02)

- Hyprland 0.57.2, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, nested instance on the outer workspace 9, default `plugin:threecol:*` values.
- The app from the #105 commit (on `576c250`), run as `python3 settings/app.py --config nest/s105/hyprland.lua`, so its Settings file is `nest/s105/threecol-settings.lua`.
- Run with [`live105.py`](live105.py). Controls are driven over AT-SPI; no key is pressed and the mouse doesn't move.

**Result: 6 of 6 pass.**

| Check | Seen | Result |
|---|---|---|
| `second_launch` | With T1 focused, a second launch exits, leaves one app window and puts focus on it | PASS |
| `save_and_read_back` | `left_width` 0.3: "Unsaved changes", Save enabled; after Save: "Saved", the file sets `left_width = 0.3,` and no defaults, `luac -p` passes; the next start shows 0.3 and is clean | PASS |
| `change_back_is_clean` | 0.25 → 0.4 → 0.25 leaves "Saved" and Save disabled | PASS |
| `out_of_range` | Setting 1.7 leaves at most 1.0; the range is 0 to 1 | PASS |
| `preview_and_revert` | **Settings file** opens a dialog and writes nothing; the revert button brings 0.35 back to 0.25 and the title to "Saved" | PASS |
| `search` | `swap_next` shows only Looping and Hyprland behaviour switches; `swapwithmaster child` only Hyprland dispatchers; clearing shows all six | PASS |

A second launch needs `hyprctl dispatch` for the focus. With GTK's `present()` alone, Hyprland only marked the window urgent (`urgent>>` on socket2, focus stayed on T1): it focuses on an xdg-activation request only with `misc:focus_on_activate` and a token from a recent input event (`src/protocols/XDGActivation.cpp`, `CWindow::activate` in `src/desktop/view/window/Window.cpp`). So the app also focuses its window by pid (`settings/hypr.py`).

Not checked live: the text inside the **Settings file** dialog, which GTK doesn't expose over AT-SPI; it is `settings_file.write()`, covered by `settings/tests/test_settings_file.py`. The look of the window wasn't checked from here: a screenshot needs the nested window on screen in the outer session.

## #117: the GIF in the inspector (2026-12-02)

- Hyprland 0.57.2, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, nested instance on the outer workspace 9.
- The app from the #117 branch (`ticket/117`), run as `python3 settings/app.py --config nest/s117/hyprland.lua`.
- Run with [`live117.py`](live117.py), read over AT-SPI; no key is pressed and the mouse doesn't move.

**Result: 3 of 3 pass.**

| Check | Seen | Result |
|---|---|---|
| `gif_in_inspector` | At start (`left_width` selected) one image, "Left width: animation", spans the inspector's width at 800:225 | PASS |
| `empty_gif_field` | `gif_view` gives the "No GIF yet" placeholder for an empty field and for a missing file | PASS |
| `gif_plays` | `GifPicture` alone in a nested window shows at least 30 frames in 2 s, then none in 1.5 s once hidden | PASS |

AT-SPI can't activate a list row, so `empty_gif_field` checks `gif_view` itself rather than selecting an entry with no GIF; the inspector passes the selected entry's field to it unchanged. The look of the GIF in the window wasn't checked from here: a screenshot needs the nested window on screen in the outer session.

## #107: warnings from the resolveSettings port (2026-12-02)

- Hyprland 0.57.2, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, nested instance on the outer workspace 9.
- The app from the #107 branch (`ticket/107`), run as `python3 settings/app.py --config nest/s107/hyprland.lua --select …`.
- Run with [`live107.py`](live107.py), read over AT-SPI; no key is pressed and the mouse doesn't move. `live105.py` and `live106.py` still pass on the branch.

**Result: 4 of 4 pass.**

| Check | Seen | Result |
|---|---|---|
| `badge_inline_links_count` | A saved `left_width` 0.2 and `right_width` 0.3 with Centred Master: "1 warning" by Save, which stays disabled while clean; badges on Centred Master, Left width and Right width only; the inline warning with links to the other two and "Use 0.25 each"; the Right width link opens Right width, which shows the same warning and links back | PASS |
| `fix_clears` | "Use 0.25 each" sets Left width to 0.25, and the badges, the warning and the count go; Save writes both widths back to the default | PASS |
| `live_and_never_blocks` | Setting Left width to 0.4 warns at once ("Use 0.325 each", "1 warning"), Save stays enabled and writes 0.4, and the warning stays after Save | PASS |
| `workspace_row` | Global `min_width` 0.3 with workspace 3's own `left_width` 0.2: "1 warning", badges on Left width and Smallest side width; in Left width the warning shows once, in the row right under Workspace 3, not under the All workspaces control; Smallest side width (global only) shows it under its control, and its "Use 0.3" sets workspace 3's override, leaving the global `min_width` at 0.3 | PASS |

The look of the warnings in the window wasn't checked from here: a screenshot needs the nested window on screen in the outer session.

## #111: import from the user's config (2026-12-02)

- Hyprland 0.57.2, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, nested instance on the outer workspace 9.
- The app from the #111 branch (on `bec9ddd`), run as `python3 settings/app.py --config nest/s111/hyprland.lua`. The nested instance runs that small user config, then the Settings file.
- Run with [`live111.py`](live111.py), over AT-SPI. `live105.py` (6/6) and `live106.py` (4/4) still pass.

**Result: 3 of 3 pass on `bec9ddd`.** After merging #107, #108 and #117 (`27e7637`), `reimport` and `real_config` still pass. `first_start` fails only on reading the Couldn't import dialog: the dialog opens, but none of its content reaches AT-SPI, not even its title. The **Settings file** preview dialog, which this merge didn't touch, shows the same, so the cause is in the merged app's accessibility tree, not in the import. The rest of `first_start` passes. Not yet resolved.

| Check | Seen | Result |
|---|---|---|
| `first_start` | No Settings file: "Unsaved changes", `left_width` 0.3 from Hyprland, "Also set in core/general.lua:7, overridden by Save", `min_width` 0.15 set through a function (taken from Hyprland, nothing to redo), **Couldn't import (2)** listing the looped rule at `core/workspaces.lua:5` and `stack_width` at `:7`. `left_width` back to 0.25 and Save: the file still writes `left_width = 0.25,`, `luac -p` passes, and after a reload Hyprland reports 0.25 | PASS |
| `reimport` | With a Settings file setting `left_width` 0.25 and the user's files 0.35: the start is clean at 0.25; **Re-import from my config** shows 0.35 and "Unsaved changes"; Save writes 0.35 and drops `step` | PASS |
| `real_config` | The author's own `~/.config/hypr/hyprland.lua` (17 files, read only): the app opens clean, with no Couldn't import, and no Settings file is written there | PASS |

**Found:** the Settings file's guard `if hl.plugin.threecol ~= nil then` is never true. threecol registers no Lua function, so `hl.plugin` holds only `load` (probed in the nested instance at load and after a reload), and Hyprland skips every global setting the app writes. Only the unguarded workspace rules apply. `live111.py` loads the Settings file with the guard replaced by `do`, so these checks don't cover the guard.

**Fixed (2026-12-02, branch `fix/settings-guard`):** the Settings file now writes `pcall(hl.config, { plugin = { threecol = { … } } })` with no guard, and `live111.py` loads the real file. Probed in the nested 0.57.2 with a file holding that call, a commented-out `-- threecol-settings: needs newer threecol: …` line, a workspace rule and a bind:

- threecol loaded: `pcall` returns `true`, `getoption` shows every value with `set: true`, no config errors, the rule and bind after it apply.
- threecol not loaded (load line taken out, plugin unloaded): `hl.config` does **not** raise. `pcall` returns `true`, and Hyprland lists `unknown config key 'plugin.threecol.<name>'` per key in `hyprctl configerrors` (the error overlay). The rule and bind after it still apply. So `pcall` can't hide a missing plugin; it only stops a Lua error from ending the file.

Rerun with the new file: `live111.py` `reimport` and `real_config` PASS, `first_start` fails only on the Couldn't import dialog's AT-SPI content, as above (its Save, `luac -p` and reload checks pass: Hyprland reports `left_width` 0.25 from the file). `live105.py` 6/6, `live106.py` 4/4, `live108.py` 3/3.

## #122: review fixes on the Settings app (2026-12-03)

- Hyprland 0.57.2, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, nested instance on the outer workspace 9.
- The app from branch `fix/review` (on `settings-app-103` at `73e489d`).

| Check | Seen | Result |
|---|---|---|
| `live110.py reimport_closes_the_toast` | A move's "SUPER + Y taken from Focus left · Undo" toast closes on **Re-import from my config**. Failed before the fix | PASS |
| `live110.py save_waits_for_the_reload` | With `misc.disable_autoreload` on and the Settings file loaded: after a Save drops SUPER + Y, its old bind is still live 2.5 s later; SUPER + Y typed for Focus right then gets no double-bind warning, `hyprctl reload` sends `configreloaded` on socket2, still no warning after it, and Save unbinds and binds SUPER + Y. Before the fix (a fixed 1.5 s wait) the chip warned "Also bound to focus; both run", still did after the reload, and Save wrote no unbind | PASS |
| `live111.py first_start` | Reads the Couldn't import list from `lua_import.import_config` instead of the dialog (see [README § Dialogs](README.md#dialogs)): the looped rule at `core/workspaces.lua:5` and `stack_width` at `:7`, and the **Couldn't import (2)** button | PASS |

A probe for the dialogs: a bare libadwaita app opening an `Adw.Dialog` or an `Adw.Window` with one row, three times each; the row reached AT-SPI in none of the six runs.

A probe for `hl.unbind`: after `hl.bind("SUPER + K", …)`, `hl.unbind` with `super + k`, `SUPER+K` or `SUPER + k` removes it; `MOD4 + K` doesn't, nor `SHIFT + SUPER + K` for a bind on `SUPER + SHIFT + K`. It ignores case and spaces, not modifier names or order, as `keys.key_string` says.

Also rerun, all PASS: `live109.py` 3/3, `live110.py` 5/5, `live111.py` 3/3, `live112.py` 2/2, `live117.py` 3/3, `live118.py` 2/2 (the new `widths.gif` included), `live108.py` 3/3, `live105.py` 6/6.

## #113: finding hyprland.lua and adding the require (2026-12-03)

- Hyprland 0.57.2, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, nested instance on the outer workspace 9.
- The app from branch `ticket/113` (on `settings-app-103-rest`), `live113.py all`.

| Check | Seen | Result |
|---|---|---|
| `finds_the_running_config` | No `--config`: "Config: …/nest/hyprland.lua · Settings file: …/nest/threecol-settings.lua", found from the nested instance's `/proc/<pid>/cmdline` (`--config …/nest/hyprland.lua`) | PASS |
| `written_first_then_loaded_and_watched` | First Save: the Settings file exists and `hyprland.lua` is unchanged while the consent dialog shows; **Add it for me** appends the marker and `require("threecol-settings")` last, same inode, after a backup in `nest/state/threecol-settings/`; `left_width` is 0.3 after the reload, no config errors; writing 0.35 into the Settings file reloads by itself | PASS |
| `no_errors_before_threecol_loads` | With the line in place and threecol unloaded (as when Hyprland first runs the config, before it loads plugins): no config errors; loaded again: 0.3 and no errors | PASS |
| `missing_line_banner` | The line taken out: the banner on start; its **Add the line…** opens the dialog; Add puts the line back and the banner goes | PASS |
| `warns_about_settings_after_the_line` | `hl.config` setting `right_width` after the line: the warning names `hyprland.lua:<line>` | PASS |
| `only_copy_when_it_cant_be_written` | `hyprland.lua` mode 0444: Add isn't a response, the file stays as it was | PASS |
| `move_rewrites_the_require` | Moving to `app/threecol.lua`: nothing changes before the consent; after it the line reads `require("app.threecol")`, same inode, the old file is gone, no config errors, 0.3 still applied, and the next start shows the new path | PASS |

**Found (and fixed):** the Settings file's `pcall(hl.config, { plugin = { threecol = … } })` lists an `unknown config key` per setting whenever threecol isn't loaded, and Hyprland runs the config once before it loads any plugin (`hl.plugin.load` and hyprpm both load after the config's first run, then reload). So the error overlay would show on every start until threecol loads. Probed in the nested instance: `hl.get_config("plugin.threecol.left_width")` (and its `:` form) gives 0.25 with threecol loaded and nil without, and an unknown option gives nil. The Settings file now wraps the `pcall` in `if hl.get_config("plugin.threecol.left_width") ~= nil then … end`: with threecol unloaded, 0 config errors over 3 s of polling, against an error on every poll with the bare `pcall`.

Also rerun, all PASS: `live105.py` 6/6, `live111.py` 3/3, `live119.py gif_plays_in_inspector` (it now starts the app with `config_locate.locate`).


## #114: Save applies, with reload and error sorting (2026-12-03)

- Hyprland 0.57.2, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, nested instance on the outer workspace 9.
- The app from branch `ticket/114` (on `settings-app-103-rest`), `live98.py all` and `live114.py all`.

| Check | Seen | Result |
|---|---|---|
| `live98.py one_save_one_reload` | With `hyprland.lua` requiring the Settings file: one Save (`left_width` 0.31) gives exactly one `configreloaded>>` on socket2 over 4 s, and `left_width` is 0.31 | PASS |
| `live98.py layout_opts_reach_a_live_workspace` | Left Row limit 0 saved for workspace 3: T2 moves from Left to Right of Master with no `hyprctl reload` | PASS |
| `live114.py saved_once_reloaded` | A clean Save: the **Saved** toast within the 3 s wait, no banner | PASS |
| `live114.py settings_file_errors_and_restore` | An override for workspace 7, which `extra.lua`'s wrapped `hl.workspace_rule` refuses: "Save caused 1 error in the Settings file (line …)", no yellow banner, no Saved toast; **Restore previous save** writes the earlier file back byte for byte, Hyprland lists no errors, the banner goes, Workspace 7 is gone and the header says Saved | PASS |
| `live114.py new_errors_elsewhere_and_old_ones` | An error in `extra.lua:1` from before Save and one at `extra.lua:2` that appears with it: the yellow banner names `extra.lua:2` only, no red banner, and the menu holds **Hyprland config has errors (2)** | PASS |
| `live114.py autoreload_off` | `misc.disable_autoreload`: "Saved, not applied yet", the "Autoreload is off" banner with **Copy command**, `left_width` not applied 2 s later; after `hyprctl reload` the header says Saved, the banner goes, 0.33 applied | PASS |
| `live114.py hyprland_not_running` | Started without `HYPRLAND_INSTANCE_SIGNATURE`: "Saved. Takes effect the next time Hyprland starts", the file written | PASS |

Probed in the nested instance: `hyprctl -j configerrors` names a file as `<path>:<line>:`, after `require("<module>"): ` for an error raised in a required file, and Lua cuts a long path to `...<its end>`; a syntax error in a required file is two entries, both naming the file. `misc:disable_autoreload` reads as `{"bool": …}`. `hyprctl dispatch` empties the error list, as `hyprctl eval` does, so `live114.py` reloads once after starting the app.

**Found (and fixed):** #113's `Window.moved(new, require)` hid the clash toast's `moved(move)`, so a combo taken from another target raised a TypeError and showed no "taken from · Undo" toast (`live110.py` 2/5). Renamed to `settings_moved`.

Also rerun, all PASS: `live110.py` 5/5, `live113.py` 7/7, `live105.py` 6/6, `live106.py` 4/4, `live108.py` 3/3, `live111.py` 3/3, `live112.py` 2/2.


## #115: history, Undo Save, Discard, closing and outside edits (2026-12-03)

- Hyprland 0.57.2, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, nested instance on the outer workspace 9.
- The app from branch `ticket/115` (on `settings-app-103-rest`), `live115.py all`.

| Check | Seen | Result |
|---|---|---|
| `undo_save_and_restore_come_in_unsaved` | Two Saves keep the defaults and then the 0.32 file in `nest/state/threecol-settings/history`; the Save toast has **Undo Save**; Undo Save brings 0.32 back as "Unsaved changes" and Restore of the oldest version brings 0.25, both leaving the 0.34 file on disk untouched | PASS |
| `menu_has_discard_and_restore` | The menu lists **Discard changes** and **Restore earlier version…**; Discard turns 0.31 back to the saved 0.25 and the header to Saved | PASS |
| `close_asks_with_unsaved_changes` | The header's Close with an unsaved change: a dialog; Cancel keeps the window and its change; Discard closes without writing; Save writes 0.33 and closes; with nothing unsaved it closes at once | PASS |
| `autoreload_off_saved_closes_without_asking` | `misc.disable_autoreload`, "Saved, not applied yet": Close closes with no dialog | PASS |
| `outside_edit_with_nothing_unsaved_reloads` | The file rewritten in place to 0.38: the app shows 0.38, Saved, the "changed outside the app; loaded it" toast, and keeps nothing in history | PASS |
| `outside_edit_with_unsaved_changes_keep_mine` | 0.31 unsaved, the file rewritten to 0.37: the **Reload** / **Keep mine** bar; Keep mine keeps 0.31 unsaved; Save writes 0.31 and the newest history copy is the outside 0.37 file | PASS |
| `outside_edit_with_unsaved_changes_reload` | 0.31 unsaved, the file rewritten to 0.36: Reload shows 0.36 and Saved | PASS |

**Found (and fixed):** a separate Undo Save toast queued in front of Save's own toast, so "Saved" showed only after its 10 s and `live114.py saved_once_reloaded` failed. Undo Save is now the button of the toast that says how the Save went.

Also rerun, all PASS: `live114.py` 5/5, `live113.py` 7/7, `live98.py` 2/2.


## #116: older or missing plugin builds (2026-12-03)

- Hyprland 0.57.2, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, nested instance on the outer workspace 9.
- The app from branch `ticket/116` (on `settings-app-103-rest`), `live116.py all`. The older build is threecol at `163eee8`, built outside the repo and passed in `LIVE116_OLD_SO`.

| Check | Seen | Result |
|---|---|---|
| `live116.py older_build_greys_out` | With the older build: "7 settings need a newer threecol" by Save, the Looping rows say "Needs a newer threecol", the `wrap.focus` inspector says "Your threecol build doesn't have this setting yet" with `hyprpm update` and "Saved as off, not applied until you update", its switch isn't sensitive, `left_width` is; a Save applies 0.31 and keeps `focus = false` and the `wrap = {` line commented out, with no config error | PASS |
| `live116.py newer_build_brings_the_value_back` | Loading the newer build under the running app takes the count away (its reload reruns detection), the switch is sensitive, the header says "Saved; your threecol build changed, Save updates the file" and Save is on; the Save writes `focus = false` as a setting and `wrap:focus` reads false | PASS |
| `live116.py check_again_and_after_save` | Through a `hyprctl` that hides threecol from `plugin list` while a flag file exists: the not-loaded banner stays 2 s after the flag goes (not polled), **Check again** takes it away, it stays away 2 s after the flag is back, and a Save's reload brings it back | PASS |
| `live116.py threecol_not_loaded` | threecol unloaded: the not-loaded banner, no count, nothing greyed out; its **Check again** keeps it; loading threecol takes it away | PASS |
| `live116.py hyprland_not_running` | Started without `HYPRLAND_INSTANCE_SIGNATURE`: "Hyprland isn't running: changes are saved and take effect the next time it starts" with **Check again**, nothing greyed out | PASS |

Probed in the nested instance: `hyprctl plugin load` and `plugin unload` each give one `configreloaded>>` on socket2, so the app redetects when a build is swapped. `hyprctl getoption plugin:threecol:<missing>` prints `no such option`, with or without `-j`.

**Found (and fixed):** builds before #81 have a bool `plugin:threecol:wrap`, so a `wrap = { }` table holding only commented-out lines gave "error setting 'plugin.threecol.wrap': boolean type requires a bool". A table whose settings the build all lacks is now commented out whole.

Also rerun, all PASS: `live98.py` 2/2, `live114.py` 5/5, `live113.py` 7/7, `live105.py` 6/6, `live106.py` 4/4.

## #120: install, update, uninstall (2026-12-03)

- The app from branch `ticket/120` (on `settings-app-103-rest`), `live120.py all`, into a throwaway HOME (`nest/s120/home`). hyprpm itself isn't run (it writes `/var/cache/hyprpm` with sudo); its build steps are run as hyprpm 0.57.2 runs them, per `live97.py`.

| Check | Seen | Result |
|---|---|---|
| `live120.py refresh_only_when_installed` | `hyprpm.toml`'s steps in a fresh clone: the cmake steps build `build/threecol.so`, and the last step, `settings/install.sh --if-installed \|\| true`, leaves a clean HOME empty; after `install.sh`, a rebuild of a newer commit re-stamps that commit and copies its new module, nothing else changed | PASS |
| `live120.py gone_offer_and_uninstall` | The installed app, threecol unloaded, a `hyprpm` that lists nothing: the banner says threecol "looks removed" with **Uninstall the app…**; listed again, **Check again** brings back the load step, and back again. **Uninstall** empties the HOME; the next dialog's **Remove it for me** takes out the marker and the `require`, the Settings file stays, the banner says the app is uninstalled, and a reload gives no config errors | PASS |
| `live120.py installed_app_with_threecol_listed` | threecol unloaded but listed by `hyprpm`: the load-step banner with **Check again**, no offer | PASS |
| `live120.py uninstall_command` | `threecol-settings --uninstall` in the nested instance: prints that the Settings file stays and the `require` to remove, empties the HOME, shows the consent dialog; its **Remove it for me** (`app.consent`) takes the line out, the Settings file stays, the command ends | PASS |

## Review fixes for #103's second half (2026-12-03)

- Hyprland 0.57.2, nested instance on the outer workspace 9. The app from branch `fix/review-103-rest` (on `settings-app-103-rest`), each file with `all`, `live116.py` with the build at `163eee8` in `LIVE116_OLD_SO`.

| Check | Seen | Result |
|---|---|---|
| `live113.py move_with_copy_line_writes_the_new_file` | New (review S1): **Copy line** on a move to `app/threecol.lua` writes the moved file with the same text, leaves `hyprland.lua` and the old file (its `require` still loads it), no config errors; the app uses the new path and shows the missing-line banner | PASS |
| `live114.py settings_file_errors_and_restore` | Now also (review S4): the Save that errors says "Saved, but Hyprland lists errors in the Settings file", with **Undo Save** | PASS |
| `live120.py no_offer_with_hyprland_down` | New (review S3): the installed app started with no Hyprland to reach, a `hyprpm` that lists nothing: the Hyprland-down banner, no plugin-gone offer | PASS |

Also rerun, all PASS: `live113.py` 8/8, `live114.py` 5/5, `live115.py` 7/7, `live116.py` 5/5, `live120.py` 5/5, `live98.py` 2/2.

## #127: saving a Monitor override (2026-12-03)

- Hyprland 0.57.2, nested instance on the outer workspace 9, the main checkout's `build/threecol.so` of 2026-12-02 (#124 changes no plugin code). `live124.py all`.

| Check | Seen | Result |
|---|---|---|
| `live124.py description` | `hyprctl monitors all -j`: `WAYLAND-1` and the headless `TEST-1` both have an empty description, so no `desc:` tells them apart | PASS (fallback below) |
| `live124.py wins` | Fallback: the app's Settings file for a Monitor override on "TEST-1", its `m[desc:TEST-1]` swapped for `m[TEST-1]`. Workspace 9 with three windows: 0.30 / 0.40 / 0.30 on `WAYLAND-1` (its Workspace override); moved to `TEST-1`, 0.15 / 0.70 / 0.15 right after the move and after a window opened and closed there (the Monitor override wins); moved back, 0.30 / 0.40 / 0.30 | PASS |
| `live124.py verbatim` | The app's Settings file unchanged, with `m[desc:Nobody 0xNONE]`: no config error, and workspace 9 on `TEST-1` keeps its Workspace override | PASS |

## #128: saving a Monitor workspace override (2026-12-03)

- Hyprland 0.57.2, nested instance on the outer workspace 9, the main checkout's `build/threecol.so` of 2026-12-02 (#124 changes no plugin code). `live124.py all`.
- Same fallback as #127: both outputs have an empty description, so the app's `m[desc:TEST-1]` and `r[9-9] m[desc:TEST-1]` are swapped for `m[TEST-1]` and `r[9-9] m[TEST-1]`. Matching a real description was not checked live.

| Check | Seen | Result |
|---|---|---|
| `live124.py rows_follow` | Workspace 9 with four windows, Workspace override 0.30 sides, Monitor override 0.15 sides on `TEST-1`, Monitor workspace override 0.20 sides with `left_rows = 2`, `right_rows = 1` for workspace 9 on `TEST-1`. On `WAYLAND-1`: 0.30 / 0.40 / 0.30, Rows 1 / 1 / 2 (global Row limits). Moved to `TEST-1`: 0.20 / 0.60 / 0.20, Rows 2 / 1 / 1, none floating, right after the move and after a window opened and closed there (the Monitor workspace override beats the Monitor override). Moved back: 0.30 / 0.40 / 0.30, Rows 1 / 1 / 2 | PASS |
| `live124.py reset` | `resize wider` on `WAYLAND-1`, moved to `TEST-1`: the Kept sizes still win there; `reset` gives 0.20 / 0.60 / 0.20 | PASS |
| `live124.py description`, `wins`, `verbatim` | As in #127 | PASS |
