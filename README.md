# threecol

A three-zone tiling layout for Hyprland, built for ultrawide monitors. Three columns aren't forced: drop a zone, per workspace, for two columns or just one.

![threecol: windows filling the Left, Master and Stack zones, Holes, mouse and keyboard resize, drag-and-drop, then workspaces with two Left Rows, a mirrored shape, two columns and one column](docs/threecol.gif)

## What it is

threecol splits each workspace into three **Zones**, side by side. By default Left holds one window and Right is the **Stack**:

```
┌──────────┬────────────────────┬──────────┐
│          │                    │ Right 1  │
│   Left   │       Master       ├──────────┤
│          │                    │ Right 2  │
│          │                    ├──────────┤
│          │                    │ Right 3  │
└──────────┴────────────────────┴──────────┘
   ¼ wide          ½ wide          ¼ wide
```

Either side can be the Stack, or both: `left_rows = "unlimited"` with `right_rows = 1` mirrors the layout. A Row limit of `0` drops a side altogether, and Master takes its width: `left_rows = 0` gives two columns, and both sides at `0` gives one, with further windows floating (see [Settings](#settings)).

- **Fill order.** The first window goes to Master, then the `fill_first` side (Left by default) up to its **Row limit**, then the other side up to its own. New windows join a side at its bottom. By default that is Master, one window in Left, and the rest at the bottom of the Stack on the right. A lone window sits in the middle, not stretched across the whole screen.
- **No room.** With both sides limited, a window that finds no room (Master taken and both sides full) floats at its own size, centred. It stays floating when room frees up.
- **Holes.** Close the Master window and its place stays empty; nothing slides in. The next new window fills it.
- **Rows.** Each side holds one window per **Row**. A Stack holds any number; a side with a Row limit (`left_rows`, `right_rows`) holds up to that many. By default Left holds one and Right is the Stack; mirrored, it's the other way round.
- **Resizing.** Dragging with `window.resize` moves the **Dividers** between zones and the edges between Rows. The `resize` and `reset` [dispatchers](#threecol-dispatchers) do the same in steps and put them back. By default Master stays in the middle (**Centred Master**): every sideways resize moves both Dividers, equal and opposite. Each workspace keeps its own Dividers, saved across reboots.
- **Drag-and-drop.** Drag a window (`window.drag`) onto another to swap them, onto the bottom quarter of a zone to add it there, or into an empty zone to move it. A highlight shows where it will land.
- **Per workspace.** Zone widths, Row limits, `fill_first` and Centred Master can each be set for one workspace with a workspace rule: three columns on the ultrawide, two on a laptop screen, one on a vertical monitor. See [Workspace overrides](#workspace-overrides).
- **Your binds, the threecol way.** Hyprland's own focus, swap and cycle dispatchers follow the **Chain** on threecol windows: Left top → bottom, Master, Right top → bottom. The master layout's `focusmaster` and `swapwithmaster` work too. See [Binds](#binds) for what each dispatcher does.

The words in **bold** are defined in [`GLOSSARY.md`](GLOSSARY.md).

threecol needs **Hyprland 0.57** with the Lua config.

> [!IMPORTANT]
> In your config, set `general.layout = "threecol"` **before** any file that calls `hl.layout.register`. Otherwise every `hyprctl reload` briefly switches your threecol workspaces to dwindle. See [Selecting the layout](#selecting-the-layout).

## Install with hyprpm

1. **Build and enable threecol** (required):

   ```sh
   hyprpm update
   hyprpm add https://github.com/PascalBrus/hyprland-layout
   hyprpm enable threecol
   ```

   hyprpm builds the plugin (CMake, a C++23 compiler and `pkg-config`; no GoogleTest needed) and pins the threecol commit that matches your Hyprland.

   `hyprpm update` also builds Hyprland's headers from source, so it needs Hyprland's own build dependencies at the versions your Hyprland release asks for. An outdated one stops it with a CMake error. For example, 0.57.1 needs `hyprland-protocols` 0.8.0 or newer. Update the package it names and run `hyprpm update` again.

2. **Load it at start-up** (required). hyprpm doesn't load plugins on its own. Add this to your `hyprland.lua`:

   ```lua
   hl.on("hyprland.start", function()
       hl.exec_cmd("hyprpm reload")
   end)
   ```

   If you use `hl.permission`, also allow hyprpm to load plugins:

   ```lua
   hl.permission("/usr/(bin|local/bin)/hyprpm", "plugin", "allow")
   ```

3. **Install the Settings app** (optional). `threecol-settings` is a window for the settings, workspace overrides and binds below, with a GIF of each. See [`settings/README.md`](settings/README.md) to install it.

**The short dwindle fallback.** Hyprland reads your config before `hyprpm reload` has loaded threecol. Until it is loaded, workspaces that ask for `threecol` use dwindle. This lasts about a second at start-up. Once threecol loads, those workspaces switch to it, and any windows already open are placed in Fill order.

## Manual install

```sh
git clone https://github.com/PascalBrus/hyprland-layout ~/src/threecol
cd ~/src/threecol
cmake -B build -DCMAKE_BUILD_TYPE=Release -DTHREECOL_TESTS=OFF
cmake --build build -j
```

Then load it from your `hyprland.lua` with an **absolute path**:

```lua
hl.plugin.load("/home/you/src/threecol/build/threecol.so")
```

`hl.plugin.load` does **not** expand `~` or `$HOME`. Hyprland passes the path straight to `dlopen`, so `"~/src/…"` fails to load. Build the path in Lua if you don't want to write out your home directory:

```lua
hl.plugin.load(os.getenv("HOME") .. "/src/threecol/build/threecol.so")
```

## Updating

```sh
hyprpm update
hyprpm reload
```

`hyprpm update` rebuilds threecol when there is a new commit for your Hyprland, and also updates the Settings app if you installed it (see [`settings/README.md`](settings/README.md#updating)). After a Hyprland update, see [After a Hyprland update](#after-a-hyprland-update). With a manual install, pull and rebuild.

## Uninstalling

```sh
threecol-settings --uninstall
hyprpm remove threecol
```

Uninstall the Settings app first, if you installed it: it offers to remove the line that loads its Settings file (see [`settings/README.md`](settings/README.md#uninstall)). Then remove the `hyprpm reload` lines from your `hyprland.lua`, and any threecol settings and binds you wrote there.

## Selecting the layout

For every workspace:

```lua
hl.config({ general = { layout = "threecol" } })
```

For single workspaces only, with a workspace rule:

```lua
hl.workspace_rule({ workspace = "3", layout = "threecol" })
```

The name is plain `threecol`, without the `lua:` prefix that Lua layouts use. threecol acts only on workspaces that use it; all others behave as before.

**Set the layout before registering Lua layouts.** On `hyprctl reload`, Hyprland resets every setting, so `general.layout` is back to `dwindle` until your config sets it again. Each `hl.layout.register` call makes Hyprland re-check every workspace's layout on the spot. If one runs before `general.layout = "threecol"`, every threecol workspace switches to dwindle for a moment and then back to a new threecol. threecol carries its Zones, Rows, Holes and Row heights across that switch, but the windows may briefly jump while it happens. Put the `hl.config({ general = { layout = "threecol" } })` line (or the file that holds it) above any file that calls `hl.layout.register`:

```lua
require("core.general")   -- sets general.layout = "threecol"
require("custom.mylayout") -- calls hl.layout.register(...)
```

## Binds

threecol binds no keys, and the binds you already have keep working. Everything here is a **dispatcher**, as Hyprland calls its bind targets, and works the same from `hyprctl dispatch`, e.g. `hyprctl dispatch "hl.dsp.layout('reset')"`.

- **Hyprland dispatchers** are Hyprland's own. On a window threecol tiles, with nothing fullscreen, some behave the threecol way. Everywhere else (floating windows, fullscreen, other layouts) they behave exactly as in Hyprland.
- **threecol dispatchers** are new, sent with `hl.dsp.layout("…")`. Add the ones you want.

Hyprland's behaviour below is cited at Hyprland 0.57.1 ([`acc1aa0b`](https://github.com/hyprwm/Hyprland/tree/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9); the same lines in 0.57.0).

### Hyprland dispatchers threecol changes

Each block shows threecol's behaviour, with the `binds` switch (`true` by default) that gives the dispatcher back to Hyprland. The line under it is Hyprland's own behaviour.

```lua
-- One step along the Chain, looping from one end to the other.
-- With wrap.focus = false, at an end it does nothing (see Edges, Looping).
-- Switch: binds.focus
hl.dsp.focus({ direction = "left" })  -- left / right
```

Hyprland: focuses the nearest window in that direction, which can be on another monitor ([`ConfigActions.cpp:465`][moveFocus], [`WindowQuery.cpp:49-257`][inDirection]), else the next monitor ([`:484-485`][monitorFallback]), else wraps: the window nearest the screen's far edge, unless `general:no_focus_fallback` ([`:487-534`][focusWrap]).

```lua
-- The Row above or below, inside the same side zone, looping from the
-- bottom Row to the top. With wrap.focus = false, on the top or bottom Row
-- it does nothing. On Master and on a lone Row it does nothing.
-- Switch: binds.focus
hl.dsp.focus({ direction = "up" })  -- up / down
```

Hyprland: the same as left / right, up or down.

```lua
-- Swaps with the window focus in that direction goes to, looping as focus
-- does. With wrap.swap = false, at an end it does nothing. Where there is
-- none, e.g. up or down on Master, it does nothing.
-- Switch: binds.swap
hl.dsp.window.swap({ direction = "left" })  -- left / right / up / down
```

Hyprland: swaps with the window focus would find in that direction, else does nothing ([`ConfigActions.cpp:583-586`][swapInDirection]).

```lua
-- Swaps with the next or previous window on the Chain, focus staying on
-- the swapped one. It loops from one end of the Chain to the other; with
-- wrap.swap_next = false, at an end it does nothing (see Looping).
-- Switch: binds.swap_next
hl.dsp.window.swap({ next = true })  -- next / prev
```

Hyprland: swaps with the next or previous window in Hyprland's window order, counted from the window it last swapped with ([`ConfigActions.cpp:747-759`][swapNext]).

```lua
-- One step along the Cycle: the Chain, then the workspace's floating
-- windows in Hyprland's window order, then back to the start of the Chain.
-- From a tile or a floating window. It loops; with wrap.cycle_next = false,
-- at either end of the Cycle it does nothing (see Looping).
--   only tiled = true:    the Chain alone; from a floating window, Hyprland's
--   only floating = true: Hyprland's
--   both:                 the Cycle, as Hyprland reads both as neither
-- Switch: binds.cycle_next
hl.dsp.window.cycle_next()  -- { next = false } for previous,
                            -- optional tiled / floating
```

Hyprland: focuses the next window in Hyprland's window order, floating ones too ([`ConfigActions.cpp:1794-1800`][cycleNext], [`WindowQuery.cpp:310-314`][cycleOrder]). Arguments: [`LuaBindingsDispatchers.cpp:955-969`][cycleNextArgs]; both filters read as neither: [`ConfigActions.cpp:1789-1792`][cycleNextFilter].

```lua
-- Moves between Zones and Rows along the Chain: swaps only where there is
-- no room. It loops: past one end of the Chain it comes in past the other,
-- joining that side zone's far end as a new Row, swapping with the Row
-- there if the zone is full, or with that side missing, going to Master.
-- Up / down at a zone's edge swap with the Row at the other edge.
-- With wrap.move = false, at an end it does nothing (see Looping).
-- Switch: none, Hyprland leaves it to the layout
hl.dsp.window.move({ direction = "left" })  -- left / right / up / down
```

Hyprland: leaves the move to the layout ([`LayoutManager.cpp:136-147`][moveInDirection]).

```lua
-- Drops onto another window to swap, onto the bottom quarter of a zone to
-- add a Row, or into an empty zone. A highlight shows where it will land.
-- Switch: none, Hyprland leaves it to the layout
hl.dsp.window.drag()  -- as a mouse bind
```

Hyprland: leaves the drop to the layout ([`DragController.cpp:311-314`][dragDrop], [`LayoutManager.cpp:32-43`][floatingMode]).

```lua
-- Drag resize and One-off resize: moves the Dividers and Row edges.
-- A One-off resize moves them by the amount, as a drag would: x > 0 to the
-- right and y > 0 down, so it narrows a Right window, as the master layout
-- does.
-- Switch: none, Hyprland leaves it to the layout
hl.dsp.window.resize()  -- as a mouse bind, or as a One-off resize:
                        -- hl.dsp.window.resize({ x = …, y = … })
```

Hyprland: leaves the resize to the layout ([`LayoutManager.cpp:63-82`][resizeTarget]). The master layout's direction: [`MasterAlgorithm.cpp:351-353`][masterResize].

```lua
-- As in the master layout. From any other window, focuses Master.
-- On Master:
--   auto      focuses the first window after Master in Fill order
--   master    stays
--   previous  goes back to the window focusmaster previous came from
--             (else as auto)
-- Works from a floating window too.
-- Switch: none
hl.dsp.layout("focusmaster")  -- auto (default) / master / previous
```

Hyprland: only the master layout knows it ([`MasterAlgorithm.cpp:594-640`][focusmaster]).

```lua
-- As in the master layout. From another window, swaps it with Master
-- (into a Hole, it moves there); focus stays on it, or with child goes to
-- the old Master. On Master, swaps with the first window after Master in
-- Fill order; focus stays on the old Master, or with master goes to the
-- new one. ignoremaster does nothing on Master.
-- Switch: none
hl.dsp.layout("swapwithmaster")  -- auto (default) / master / child,
                                 -- and ignoremaster
```

Hyprland: only the master layout knows it ([`MasterAlgorithm.cpp:546-592`][swapwithmaster]).

```lua
-- Focuses the next or previous tile on the Chain, looping from one end to
-- the other. With wrap.cycle_next = false or noloop, at an end it does
-- nothing.
-- Switch: none
hl.dsp.layout("cyclenext")  -- and "cycleprev"; optional noloop
```

Hyprland: only the master and monocle layouts know them ([`MasterAlgorithm.cpp:641-654`][cyclenext], [`MonocleAlgorithm.cpp:192-197`][monocleCycle]).

```lua
-- Swaps with the next or previous tile on the Chain, focus staying on the
-- swapped one, looping from one end to the other. With
-- wrap.swap_next = false or noloop, at an end it does nothing.
-- Switch: none
hl.dsp.layout("swapnext")  -- and "swapprev"; optional noloop
```

Hyprland: only the master layout knows them ([`MasterAlgorithm.cpp:655-688`][swapnextMsg]).

Set a switch to `false` to get Hyprland's behaviour back for that dispatcher (see [Settings](#bind-switches)). Only dispatchers where Hyprland has a behaviour of its own have a switch: move, drop and resize are always threecol's, since Hyprland leaves them to the layout.

- <a id="edges"></a>**Edges.** threecol never hands over to Hyprland at its edges. Where focus, a direction swap or a move can't go further on a threecol tile (up or down on Master, a lone Row, or an end with looping off), it does nothing. So on a threecol workspace the direction keys don't reach another monitor; Hyprland's own would ([`WindowQuery.cpp:49-257`][inDirection], [`ConfigActions.cpp:484-485`][monitorFallback]). This is untested with several monitors.
- **Hooks.** Hyprland never asks threecol about direction focus, the swap partner or `cycle_next`: it picks the window itself ([`ConfigActions.cpp:465`][moveFocus], [`:583-586`][swapInDirection], [`:747-759`][swapNext], [`:1794-1800`][cycleNext]), and only the master and monocle layouts get `cycle_next({ tiled = true })` as `layout("cyclenext")` ([`:1770-1784`][cycleNextLayouts]). So threecol hooks four Hyprland functions to change them (see [ADR 0001](docs/adr/0001-hook-hyprland-dispatchers.md)). Hooks work on x86_64 only ([`HookSystem.cpp:147-149`][hookArch]), and only one plugin can hook a function ([`:151-155`][hookOnce]). If a hook can't be installed, threecol shows one notification at load and that dispatcher keeps Hyprland's behaviour. The threecol dispatchers below work without hooks.
- <a id="looping"></a>**Looping.** threecol's dispatchers loop by default: left / right from one end of the Chain to the other, up / down from a side zone's bottom Row to its top, the next / previous dispatchers from the far end of the Chain back to its start, and `cycle_next` from the last floating window back to the start of the Chain. threecol loops in more places than Hyprland: its direction swap and move loop too, where Hyprland's swap stops when it finds no window ([`ConfigActions.cpp:583-586`][swapInDirection]) and its move is the layout's. A looping move follows the normal move rules from the far end, so it fills a Hole only when the Hole is the next step. Global switches turn it off: `wrap.focus` for `focus({ direction })` and the `focus l` / `r` / `u` / `d` dispatchers, `wrap.swap` for `window.swap({ direction })`, `wrap.move` for `window.move({ direction })` and the `move l` / `r` / `u` / `d` dispatchers, `wrap.cycle_next` for `window.cycle_next()` and the `cyclenext` / `cycleprev` dispatchers, `wrap.swap_next` for `window.swap({ next | prev })` and `swapnext` / `swapprev`. Then at an end they do nothing. `noloop` on a `layout("…")` dispatcher stops just that bind; Hyprland's own dispatchers take no `noloop` ([`LuaBindingsDispatchers.cpp:930-944`][swapNextArgs], [`:955-969`][cycleNextArgs]). The `wrap` switches only change threecol's behaviour: with a `binds` switch `false`, under fullscreen or on another layout, Hyprland's runs unchanged.
- **Floating windows.** `window.cycle_next()` is the way to reach floating windows on a threecol workspace: it walks the tiles, then the floating windows. Every other next / previous dispatcher stays on the tiles.
- **Focus after close.** When a window closes, focus goes to the window after it on the Chain, or before it if it was last. Hyprland asks the layout, with `input:focus_on_close = 0` ([`Window.cpp:1690-1697`][closeFocus]); this isn't a dispatcher, so it has no switch.

### Ignored dispatchers

These master and dwindle layout dispatchers do nothing on threecol, with no warning:

```lua
-- master layout
hl.dsp.layout("addmaster")        -- and "removemaster"
hl.dsp.layout("orientationleft")  -- and the other orientation… ones
hl.dsp.layout("mfact …")
hl.dsp.layout("rollnext")         -- and "rollprev"

-- dwindle layout
hl.dsp.layout("togglesplit")      -- and "swapsplit", "rotatesplit",
                                  -- "movetoroot", "preselect …",
                                  -- "splitratio …"
```

Source: the master layout's [`MasterAlgorithm.cpp:689-751`][masterAdd], [`:752-775`][masterOrientation], [`:776-796`][masterMfact] and [`:797-876`][masterRoll]; the dwindle layout's [`DwindleAlgorithm.cpp:681-768`][dwindleMsgs].

### threecol dispatchers

```lua
-- Chain focus without hooks: l / r one step along the Chain, u / d the Row
-- above or below in a side zone, looping as focus({ direction }) does.
-- With wrap.focus = false or noloop ("focus l noloop"), it stops at the
-- Chain's ends and the zone's edges. On a floating or fullscreen window,
-- it runs Hyprland's direction focus.
hl.dsp.layout("focus l")  -- l / r / u / d

-- Moves the focused tile as window.move({ direction }) does, looping the
-- same way. With wrap.move = false or noloop ("move l noloop"), it stops
-- at the Chain's ends and the zone's edges. On a floating or fullscreen
-- window, it does nothing.
hl.dsp.layout("move l")  -- l / r / u / d

-- Step resize: the focused zone one step wider or narrower. On a floating
-- window, its width grows or shrinks by one step share of the workspace,
-- half on each side, so its centre stays put. It shrinks no smaller than
-- one step, so the last shrink can be less than a step, and a window
-- already smaller is left alone.
hl.dsp.layout("resize wider")  -- wider / narrower

-- Step resize of the focused Row; the other Rows give way. On a floating
-- window, its height, the same way.
hl.dsp.layout("resize taller")  -- taller / shorter

-- Puts the workspace's Dividers back to the settings and makes the Rows
-- equal, even with a floating or fullscreen window focused.
hl.dsp.layout("reset")
```

`hl.dsp.layout("…")` only reaches the layout of the focused monitor's workspace, or of its special workspace when one is open ([`LayoutManager.cpp:91-104`][layoutMsg]), so on a workspace with another layout these do nothing.

- **Resize keys** feel best with `{ repeating = true }`, so holding the key keeps resizing.
- **A ready-made set.** [`examples/binds.lua`](examples/binds.lua) binds the Step resize keys and `reset`, with Chain focus by `focus l` as a commented-out alternative. Pick your keys in its `keys` list at the top. It replaces whatever is on those keys, so read its header first.

[moveFocus]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/config/shared/actions/ConfigActions.cpp#L465
[monitorFallback]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/config/shared/actions/ConfigActions.cpp#L484-L485
[focusWrap]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/config/shared/actions/ConfigActions.cpp#L487-L534
[inDirection]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/desktop/state/WindowQuery.cpp#L49-L257
[swapInDirection]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/config/shared/actions/ConfigActions.cpp#L583-L586
[swapNext]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/config/shared/actions/ConfigActions.cpp#L747-L759
[cycleNext]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/config/shared/actions/ConfigActions.cpp#L1794-L1800
[cycleNextFilter]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/config/shared/actions/ConfigActions.cpp#L1789-L1792
[cycleNextLayouts]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/config/shared/actions/ConfigActions.cpp#L1770-L1784
[cycleNextArgs]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/config/lua/bindings/LuaBindingsDispatchers.cpp#L955-L969
[swapNextArgs]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/config/lua/bindings/LuaBindingsDispatchers.cpp#L930-L944
[cycleOrder]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/desktop/state/WindowQuery.cpp#L310-L314
[moveInDirection]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/LayoutManager.cpp#L136-L147
[dragDrop]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/supplementary/DragController.cpp#L311-L314
[floatingMode]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/LayoutManager.cpp#L32-L43
[resizeTarget]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/LayoutManager.cpp#L63-L82
[closeFocus]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/desktop/view/window/Window.cpp#L1690-L1697
[focusmaster]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/algorithm/tiled/master/MasterAlgorithm.cpp#L594-L640
[swapwithmaster]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/algorithm/tiled/master/MasterAlgorithm.cpp#L546-L592
[cyclenext]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/algorithm/tiled/master/MasterAlgorithm.cpp#L641-L654
[swapnextMsg]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/algorithm/tiled/master/MasterAlgorithm.cpp#L655-L688
[masterResize]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/algorithm/tiled/master/MasterAlgorithm.cpp#L351-L353
[monocleCycle]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/algorithm/tiled/monocle/MonocleAlgorithm.cpp#L192-L197
[masterAdd]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/algorithm/tiled/master/MasterAlgorithm.cpp#L689-L751
[masterOrientation]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/algorithm/tiled/master/MasterAlgorithm.cpp#L752-L775
[masterMfact]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/algorithm/tiled/master/MasterAlgorithm.cpp#L776-L796
[masterRoll]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/algorithm/tiled/master/MasterAlgorithm.cpp#L797-L876
[dwindleMsgs]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/algorithm/tiled/dwindle/DwindleAlgorithm.cpp#L681-L768
[hookArch]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/plugins/HookSystem.cpp#L147-L149
[hookOnce]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/plugins/HookSystem.cpp#L151-L155
[layoutMsg]: https://github.com/hyprwm/Hyprland/blob/acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9/src/layout/LayoutManager.cpp#L91-L104

## Settings

Set them like any plugin setting. Sizes are fractions of the workspace area (0 to 1); Master gets whatever Left and Right leave.

### Full example

Every global setting, at its default, plus workspace rules that override the per-workspace ones (see [Workspace overrides](#workspace-overrides)). Copy it and delete what you don't change:

```lua
hl.config({
    general = { layout = "threecol" },
    plugin = {
        threecol = {
            -- Zone widths (Master gets the rest)
            left_width       = 0.25,
            right_width      = 0.25,

            -- Row limits: a number, "unlimited" (a Stack) or 0 (no zone)
            left_rows        = 1,
            right_rows       = "unlimited",

            -- Side new windows go to after Master
            fill_first       = "left",

            -- Keep Master in the middle; resizing moves both Dividers
            centre_master    = true,

            -- Limits (global only)
            min_width        = 0.10,
            min_master_width = 0.20,
            min_row_height   = 0.10,

            -- Keyboard resize step (global only)
            step             = 0.05,

            -- Save Divider positions across reloads and reboots (global only)
            persist          = true,

            -- Dispatchers loop at the Chain's ends and a zone's edges;
            -- false stops them there (global only)
            wrap = { focus = true, swap = true, move = true },

            -- Hyprland dispatchers threecol changes; false gives one back to
            -- Hyprland (global only). Every switch: examples/bind-settings.lua
            binds = { focus = true, swap = true },
        },
    },
})

-- Workspace 2: mirrored, the Stack on the left
hl.workspace_rule({
    workspace   = "2",
    layout      = "threecol",
    layout_opts = { left_rows = "unlimited", right_rows = 1, fill_first = "right" },
})

-- Workspace 3: every per-workspace setting at once, two columns
hl.workspace_rule({
    workspace   = "3",
    layout      = "threecol",
    layout_opts = {
        left_width    = 0.30,
        right_width   = 0.20, -- ignored: right_rows = 0 removes the Right zone
        left_rows     = 2,
        right_rows    = 0,
        fill_first    = "left",
        centre_master = false, -- needed: Centred Master needs both sides
    },
})
```

> **`stack_width` is now `right_width`.** If your config or a `layout_opts` sets `stack_width`, rename it to `right_width` once. The old name is no longer read: globally Hyprland reports it as an unknown setting, and in `layout_opts` threecol warns about an unknown key. Saved Divider positions carry over unchanged.

### All settings

Every setting at its default. The comment above a setting says what it does; the one after it gives its type and whether a Workspace override can set it (`per workspace`) or not (`global`). "Centred Master:" marks where a setting [works differently with Centred Master](#centred-master).

```lua
hl.config({
    plugin = {
        threecol = {
            -- Left zone width.
            -- Centred Master: must equal right_width.
            left_width = 0.25,         -- float · per workspace

            -- Right zone width (was stack_width).
            -- Centred Master: must equal left_width.
            right_width = 0.25,        -- float · per workspace

            -- Row limit: most windows the Left zone holds, 0 for no Left
            -- zone, or "unlimited" for a Stack.
            -- Centred Master: not 0.
            left_rows = 1,             -- int or "unlimited" · per workspace

            -- Row limit of the Right zone, the same way.
            -- Centred Master: not 0.
            right_rows = "unlimited",  -- int or "unlimited" · per workspace

            -- The side new windows go to after Master, before the other.
            fill_first = "left",       -- "left" or "right" · per workspace

            -- Centred Master: keep Master in the middle, resizing both
            -- sides together.
            centre_master = true,      -- bool · per workspace

            -- Smallest Left / Right width.
            -- Centred Master: acts differently.
            min_width = 0.10,          -- float · global

            -- Smallest Master width.
            -- Centred Master: acts differently.
            min_master_width = 0.20,   -- float · global

            -- Smallest Row height (Left and Right); also caps both Row
            -- limits.
            min_row_height = 0.10,     -- float · global

            -- Keyboard resize step.
            -- Centred Master: acts differently.
            step = 0.05,               -- float · global

            -- Save Divider positions across reloads and reboots.
            persist = true,            -- bool · global

            -- Looping: false stops a dispatcher at the Chain's ends and a
            -- zone's edges.
            wrap = {
                -- focus({ direction }) and focus l / r / u / d loop along
                -- the Chain and inside a side zone.
                focus = true,          -- bool · global

                -- window.swap({ direction }) loops the same way.
                swap = true,           -- bool · global

                -- window.move({ direction }) and move l / r / u / d loop the
                -- same way: past one end, a window comes in past the other.
                move = true,           -- bool · global

                -- window.swap({ next | prev }) and swapnext / swapprev loop
                -- from the Chain's end back to its start.
                swap_next = true,      -- bool · global

                -- window.cycle_next() loops along the Cycle, and
                -- cyclenext / cycleprev along the Chain.
                cycle_next = true,     -- bool · global
            },

            -- Bind switches: false gives a dispatcher back to Hyprland.
            binds = {
                -- focus({ direction }) behaves the threecol way, in every
                -- direction.
                focus = true,          -- bool · global

                -- window.swap({ direction }) behaves the threecol way, in
                -- every direction.
                swap = true,           -- bool · global

                -- window.swap({ next | prev }) follows the Chain.
                swap_next = true,      -- bool · global

                -- window.cycle_next() walks the Cycle.
                cycle_next = true,     -- bool · global
            },
        },
    },
})
```

More on the `wrap` switches in [Looping](#looping), and on the `binds` switches in [Hyprland dispatchers threecol changes](#hyprland-dispatchers-threecol-changes) and [Bind switches](#bind-switches).

### Bind switches

Each switch in `binds` gives one of the [Hyprland dispatchers threecol changes](#hyprland-dispatchers-threecol-changes) back to Hyprland when it's `false`, in every direction; its `wrap` switch then has no effect on it. They're all `true` by default, so you need none of them in your config. They're global only, and take effect straight away, with no reload.

Paste the switches you want into `plugin.threecol` in your `hl.config`. For example, Hyprland's direction focus and swap, but threecol's next and cycle:

```lua
hl.config({
    plugin = {
        threecol = {
            binds = { focus = false, swap = false },
        },
    },
})
```

[`examples/bind-settings.lua`](examples/bind-settings.lua) holds the full block, every switch with the dispatcher it changes.

### Centred Master

`centre_master` (bool, default `true`, per workspace) keeps Master in the middle of the screen, with Left and Right equally wide: every sideways resize moves both Dividers by the same amount in opposite directions. Turned off, a resize moves one Divider. Up and down resizes (Row edges) are the same either way.

**Not supported: a missing side.** Centred Master needs both sides. With `left_rows = 0` or `right_rows = 0` and `centre_master` on (the default), the settings notice warns, for example `workspace 3: centre_master needs both side zones, but right_rows is 0; using centre_master = false`, and that workspace runs with it off. Set `centre_master = false` for two- or one-column workspaces to silence it.

What changes when Centred Master is on. Settings not listed (`fill_first`, `min_row_height`, Row limits other than `0`, Row edge resizes) work the same either way. The examples use a 1000 px screen at 250 | 500 | 250:

| Setting or dispatcher | Centred Master on | Centred Master off |
|---|---|---|
| Mouse resize (`window.resize`) | The grabbed Divider follows the cursor and the other mirrors it, whichever window or half of Master is grabbed. Master's left half dragged 100 px left: 150 \| 700 \| 150. A Left window dragged 100 px right: 350 \| 300 \| 350 | Only the grabbed Divider moves (on Master, the one nearer the grabbed half). Master's left half dragged 100 px left: 150 \| 600 \| 250 |
| Keyboard resize and `step` (`resize wider` / `narrower`) | On Left or Right, both sides change by `step`, so Master changes by twice that: `resize wider` on Left gives 300 \| 400 \| 300. On Master, each Divider moves half a step: 225 \| 550 \| 225 | On Left or Right, only that side's Divider moves: 300 \| 450 \| 250. On Master, each Divider moves half a step too, as Master has no side to grow towards |
| `left_width`, `right_width` | Must be equal. If not, the settings notice warns (`centre_master needs equal side widths, but left_width is 0.2 and right_width is 0.3; using 0.25 each`), Master keeps its width, and each side gets half of the rest: `0.20` / `0.30` gives 0.25 \| 0.50 \| 0.25 | Used as set: 0.20 \| 0.50 \| 0.30 |
| `min_width`, `min_master_width` | Both Dividers stop together when either side reaches `min_width` or Master reaches `min_master_width`. Settings that can't all fit still shrink both sides in proportion, so they stay equal | Each Divider stops on its own. Widening Master with one side at `min_width` still moves the other side |
| `persist` | Both Dividers are saved; they are always equal | Both Dividers are saved as they are |
| Reset (`reset`) | Back to the settings widths, centred by the `left_width` / `right_width` rule above (no new warning) | Back to the settings widths |

**Turning Centred Master on** centres what you had: unequal widths kept from resizing, or saved by `persist`, become equal, with Master keeping its width. The centred widths replace the kept and saved ones straight away, so turning it off again doesn't bring the old ones back. This happens on a config reload and at runtime with `hl.config`. A workspace that isn't open is centred, and its saved entry rewritten, the first time threecol lays it out.

## Workspace overrides

Every workspace can have its own shape. The six per-workspace settings, `left_width`, `right_width`, `left_rows`, `right_rows`, `fill_first` and `centre_master`, can be overridden with a workspace rule's `layout_opts`, using the same names and values as the global settings (`centre_master` as `true` or `false`, or `1` / `0`). The rest (`min_width`, `min_master_width`, `min_row_height`, `step`, `persist`) are global only.

```lua
-- Workspace 1: the defaults, three columns on the ultrawide (no rule needed)

-- Workspace 2: mirrored, the Stack on the left
hl.workspace_rule({
    workspace   = "2",
    layout      = "threecol",
    layout_opts = { left_rows = "unlimited", right_rows = 1, fill_first = "right" },
})

-- Workspace 3: wider Left with two Rows, narrower Right
hl.workspace_rule({
    workspace   = "3",
    layout      = "threecol",
    layout_opts = { left_width = 0.30, right_width = 0.20, left_rows = 2, centre_master = false },
})

-- Workspace 4: two columns, Master and a Right Stack
hl.workspace_rule({
    workspace   = "4",
    layout      = "threecol",
    layout_opts = { left_rows = 0, centre_master = false },
})

-- Workspace 5: one column, every further window floats
hl.workspace_rule({
    workspace   = "5",
    layout      = "threecol",
    layout_opts = { left_rows = 0, right_rows = 0, centre_master = false },
})
```

- **Unequal widths and missing sides need `centre_master = false`.** Otherwise threecol warns and centres the widths, or turns Centred Master off for that workspace (see [Centred Master](#centred-master)).
- **Which value wins.** A Divider you moved by hand wins until you `reset`. Then the `layout_opts` value, then the global setting.
- **Mistakes.** An unknown key or a bad value is ignored with a warning naming the workspace, and that workspace uses the global value.
- **Changes apply on reload**, the same as global settings: a lower Row limit pushes extra windows to the other side (see [Changing settings](#setting-details)).
- **Each workspace keeps its own Dividers**, and saves them under its name with `persist`.

### Monitor overrides

A workspace that isn't bound to a monitor goes wherever you are: docked, workspace 1 is on the ultrawide; undocked, it's on the laptop screen, where three zones are too narrow. Monitor overrides give a monitor its own settings, so the same workspace takes another shape there. They are ordinary workspace rules with Hyprland's `m[desc:…]` selector: Hyprland merges every rule that matches a workspace, and threecol reads the result as it reads any `layout_opts`, so threecol itself has nothing to set. The Settings app writes these rules for you; this part is for writing them by hand.

There are three kinds of rule. They win in this order, weakest first:

| | Applies to | `workspace` string | Wins over |
|---|---|---|---|
| Global setting | every workspace, on every monitor | (`plugin.threecol` in `hl.config`) | nothing |
| **Workspace override** | one workspace, on every monitor | `"1"`, `"name:web"` (as above) | the global setting |
| **Monitor override** | every workspace on one monitor | `"m[desc:<description>]"` | the global setting and every Workspace override |
| **Monitor workspace override** | one workspace while it is on one monitor | `"r[N-N] m[desc:<description>]"`, `N` the workspace number | everything else |

Each rule sets only the keys it names; every other key comes from a weaker one. The global settings and the Workspace overrides together are **All monitors**: what a monitor gets wherever it has no override of its own. Kept sizes still win over all four until `reset`, as on one monitor.

**Worked example.** On the ultrawide, workspace 1 has all three zones, with narrow side zones. On the laptop, no workspace has a Left zone, and workspace 1 gets a wider Right zone than the rest. The descriptions are made up: use your own (see below).

```lua
-- Workspace override: workspace 1, on every monitor, narrow sides
hl.workspace_rule({
    workspace   = "1",
    layout_opts = { left_width = 0.20, right_width = 0.20 },
})

-- Monitor override: every workspace on the laptop, no Left zone
hl.workspace_rule({
    workspace   = "m[desc:Lenovo Group Limited 0x8AB1]",
    layout_opts = { left_rows = 0, centre_master = false },
})

-- Monitor workspace override: workspace 1 on the laptop, a wider Right zone
hl.workspace_rule({
    workspace   = "r[1-1] m[desc:Lenovo Group Limited 0x8AB1]",
    layout_opts = { right_width = 0.40 },
})
```

With the default global settings, that gives:

| | On the ultrawide | On the laptop |
|---|---|---|
| Workspace 1 | Left 0.20 \| Master 0.60 \| Right 0.20, from its Workspace override | Master 0.60 \| Right 0.40: no Left zone from the Monitor override, `right_width` from the Monitor workspace override, which beats the Workspace override's 0.20 |
| Workspace 2 | Left 0.25 \| Master 0.50 \| Right 0.25, the global settings | Master 0.75 \| Right 0.25: no Left zone from the Monitor override |

The rules set `layout_opts` only. They don't set `layout`, which comes from `general.layout` (or a rule of its own), nor `monitor`: Hyprland never binds a workspace to a monitor from a rule whose selector has a `[`, so these rules don't move workspaces anywhere.

**Naming the monitor.** Write the monitor's description after `desc:`, not its connector name (`m[DP-1]`): the connector name can change with another dock or port, the description stays with the screen. `hyprctl monitors all` lists every monitor, disabled ones too (the laptop screen while docked), each with a `description:` line; copy the whole text after `description: `. `desc:` matches any monitor whose description *starts with* that text, so a shortened one such as `m[desc:Lenovo]` matches every Lenovo screen. A description containing `]` can't be written: the `]` would end the selector.

**Only the six per-workspace settings.** A monitor's rules take the same six keys as a Workspace override: `left_width`, `right_width`, `left_rows`, `right_rows`, `fill_first` and `centre_master`. `min_width`, `min_master_width`, `min_row_height`, `step`, `persist` and the `wrap` and `binds` switches stay global, the same on every monitor.

**Named workspaces.** A named workspace can have a Workspace override (`"name:web"`) and gets its monitor's Monitor overrides like any other. It can't have a Monitor workspace override: `r[N-N]` takes workspace numbers, and `name:` can't be combined with `m[…]`.

**Keep these rules last.** Hyprland merges the matching rules key by key in the order they appear in your config, the later winning. So the order in the table holds only if every Workspace override comes first, then the Monitor overrides, then the Monitor workspace overrides. A Workspace override written after a Monitor override would beat it on that workspace. Put these rules after any other workspace rule that sets `layout_opts`, including ones in files you `require` or `dofile` later. A rule with the same `workspace` string as an earlier one is merged into that earlier rule, in its place.

**A workspace that moves to another monitor**, on a dock or undock, takes the new monitor's settings at its next layout pass, or on a reload. Hyprland 0.57 lays a workspace out again when it moves, so in practice that is straight away. Its Kept sizes come along, and are saved under its name with `persist`, so they win over the new monitor's widths until you `reset` it. If the new monitor's Row limit is lower, the windows pushed out go where a lowered Row limit sends them: into a Stack on the other side, else into the other side's free Rows, else they float. Moving the workspace back doesn't put them back.

**Warnings name the workspace, not the monitor.** threecol sees only the merged settings, so a mistake in a Monitor override is reported as, for example, `workspace 1: centre_master needs both side zones, but left_rows is 0; using centre_master = false`, for each workspace on that monitor that lays out. Look for the cause in all the rules that match that workspace on the monitor it's on.

## Settings in pictures

### Settings at a glance

Every setting the GIF at the top doesn't show, one at a time:

![threecol settings: zone widths, the min_width, min_master_width and min_row_height limits, step, persist and reset, per-workspace widths, fill_first, a window floating when both sides are full, Two Stacks and no Right zone](docs/threecol-settings.gif)

Every setting, drawn on the screen it shapes:

```
  ◄── left_width ──► ◄────── Master: the rest ──────► ◄─ right_width ──►
 ┌──────────────────┬────────────────────────────────┬──────────────────┐
 │                  │                                │ Right 1          │
 │  Left 1          │                                ├──────────────────┤ ▲
 │                  │                                │ Right 2          │ │ each Row is at least
 ├──────────────────┤             Master             ├──────────────────┤ ▼ min_row_height tall
 │                  │                                │ Right 3          │
 │  Left 2          │                                ├──────────────────┤
 │                  │                                │ Right 4 …        │
 └──────────────────┴────────────────────────────────┴──────────────────┘
   left_rows = 2      at least                         right_rows = "unlimited"
   at least           min_master_width wide            at least
   min_width wide                                      min_width wide
                    ▲                                ▲
                    └── Dividers: mouse resize ──────┘
                       or keyboard resize by `step`; saved if `persist`;
                       with `centre_master`, they move together
```

`fill_first` doesn't change the shape, only which side new windows go to after Master. The numbers show the order windows arrive in:

```
 fill_first = "left" (default)          fill_first = "right"
 left_rows = 2, right_rows = 2          left_rows = 2, right_rows = 2
┌──────┬────────────┬──────┐           ┌──────┬────────────┬──────┐
│  2   │            │  4   │           │  4   │            │  2   │
├──────┤     1      ├──────┤           ├──────┤     1      ├──────┤
│  3   │            │  5   │           │  5   │            │  3   │
└──────┴────────────┴──────┘           └──────┴────────────┴──────┘
```

### Layout gallery

`left_rows` and `right_rows` decide what each side is: a number is a side with a Row limit, `"unlimited"` is a Stack, and `0` removes the side. Together with the widths, they give all of these:

**Default** · `left_rows = 1`, `right_rows = "unlimited"`

```
┌──────────┬────────────────────┬──────────┐
│          │                    │ Right 1  │
│   Left   │       Master       ├──────────┤
│          │                    │ Right 2  │
│          │                    ├──────────┤
│          │                    │ Right 3  │
└──────────┴────────────────────┴──────────┘
```

**Mirrored** · `left_rows = "unlimited"`, `right_rows = 1`, `fill_first = "right"`

```
┌──────────┬────────────────────┬──────────┐
│ Left 1   │                    │          │
├──────────┤       Master       │  Right   │
│ Left 2   │                    │          │
├──────────┤                    │          │
│ Left 3   │                    │          │
└──────────┴────────────────────┴──────────┘
```

**Two Stacks** · `left_rows = "unlimited"`, `right_rows = "unlimited"`

```
┌──────────┬────────────────────┬──────────┐
│ Left 1   │                    │ Right 1  │
├──────────┤       Master       ├──────────┤
│ Left 2   │                    │ Right 2  │
├──────────┤                    │          │
│ Left 3   │                    │          │
└──────────┴────────────────────┴──────────┘
```

With `fill_first = "left"`, the Left Stack takes every window after Master; move or drag windows to the Right Stack yourself.

**No Left zone** · `left_rows = 0`, `centre_master = false`

```
┌──────────────────────────────┬──────────┐
│                              │ Right 1  │
│            Master            ├──────────┤
│                              │ Right 2  │
│                              ├──────────┤
│                              │ Right 3  │
└──────────────────────────────┴──────────┘
```

**No Right zone** · `left_rows = "unlimited"`, `right_rows = 0`, `centre_master = false`

```
┌──────────┬──────────────────────────────┐
│ Left 1   │                              │
├──────────┤            Master            │
│ Left 2   │                              │
├──────────┤                              │
│ Left 3   │                              │
└──────────┴──────────────────────────────┘
```

**Master only** · `left_rows = 0`, `right_rows = 0`, `centre_master = false`

```
┌─────────────────────────────────────────┐
│                                         │
│                 Master                  │
│              ┌──────────┐               │
│              │ floating │               │
│              └──────────┘               │
│                                         │
└─────────────────────────────────────────┘
```

One tiled window fills the workspace; every other window floats.

**Both sides limited** · `left_rows = 1`, `right_rows = 2`

```
┌──────────┬────────────────────┬──────────┐
│          │                    │ Right 1  │
│   Left   │    ┌──────────┐    │          │
│          │    │ window 5 │    ├──────────┤
│          │    │ floats   │    │ Right 2  │
│          │    └──────────┘    │          │
└──────────┴────────────────────┴──────────┘
```

Four places; the fifth window and any later one float, centred, at their own size.

**Different widths** · `left_width = 0.15`, `right_width = 0.35`, `centre_master = false`

```
┌──────┬─────────────────────┬──────────────┐
│      │                     │ Right 1      │
│ Left │       Master        ├──────────────┤
│      │                     │ Right 2      │
│      │                     ├──────────────┤
│      │                     │ Right 3      │
└──────┴─────────────────────┴──────────────┘
```

Each of these can be set for one workspace only with `layout_opts` (see [Workspace overrides](#workspace-overrides)), so a workspace on a second monitor can have, say, no Left zone while the ultrawide keeps all three.

## Setting details

**Mirrored.** Make Left the Stack, give Right a Row limit, and fill Right first:

```lua
hl.config({
    plugin = {
        threecol = {
            left_rows  = "unlimited",
            right_rows = 1,
            fill_first = "right",
        },
    },
})
```

New windows then go to Master, one to Right, and the rest to the bottom of the Left Stack. Moves, drops, close rules and the Chain are the mirror image of the default. Both sides may be `"unlimited"` (two Stacks).

**`fill_first` and a Stack.** A Stack has no Row limit, so if the `fill_first` side is a Stack it takes every new window after Master. The other side then fills only when you move or drag a window there. That happens with `fill_first = "right"` on the default layout, or with the mirrored layout above if you leave out `fill_first`.

**No Left zone.** A Row limit of `0` makes a side a **Missing zone**: it has no width, no Divider and no place in the Chain, and Master reaches the screen edge:

```lua
hl.config({
    plugin = {
        threecol = {
            left_rows     = 0,
            centre_master = false, -- it needs both sides
        },
    },
})
```

```
┌──────────────────────────────┬──────────┐
│                              │ Right 1  │
│            Master            ├──────────┤
│                              │ Right 2  │
└──────────────────────────────┴──────────┘
              ¾ wide              ¼ wide
```

New windows go to Master, then the Right Stack. Centred Master needs both sides, hence `centre_master = false` (left on, it warns and is turned off for you). Resizing Master moves only the Master|Right Divider, `move l` from Master loops round to the bottom of the Stack (with `wrap.move = false` it does nothing), and a window dropped where Left would be lands on Master. The missing side's width setting is ignored: it isn't raised to `min_width`, counted against `min_master_width` or warned about. Its saved Divider is kept, so if the side comes back (by a reload or a `layout_opts` change) it returns where you left it. With both sides at `0`, Master fills the workspace, resizing does nothing, and every other window floats.

**Both sides limited.** Neither side has to be a Stack. Give both a Row limit and windows that find no room float instead:

```lua
hl.config({
    plugin = {
        threecol = {
            left_rows  = 1,
            right_rows = 2,
        },
    },
})
```

Here the fifth window floats at its own size, centred, as does any later one while all four places are taken. A floated window stays floating when a place frees up; toggle it back to tiled with `window.float` to place it.

**Mistakes are forgiven.**

- An unknown or bad `layout_opts` key or value is ignored; that workspace uses the global value.
- A global value out of range (a size outside 0 to 1, or a negative Row limit) is ignored; the default is used.
- A global value of the wrong type, such as text where a number belongs (`min_width = "abc"`), is dropped by Hyprland before threecol sees it. Neither Hyprland nor threecol warns about it; the default is used. `hyprctl getoption plugin:threecol:<name>` shows `set: false` for it.
- Settings that contradict Centred Master (a missing side, or unequal side widths) are resolved as [Centred Master](#centred-master) says, with a warning.
- Settings that can't all fit are made to fit: Master keeps its minimum, and Left and Right shrink in proportion. A side with a Row limit uses only as many Rows as fit `min_row_height`.
- Each config load shows one notification listing what was ignored or adjusted.

**Changing settings.** Changes to `plugin:threecol:*` apply as soon as the config reloads.

- Lowering a Row limit, setting it to `0`, or switching a side from `"unlimited"` to a number, pushes that side's extra bottom windows out to the other side, at its end nearest Master (the top of Right, the bottom of Left), keeping their order. A Stack takes them all; a side with a Row limit takes as many as it has free Rows, first in Chain order; the rest float. Raising a limit moves nothing.
- Tighter limits clamp the saved Dividers in use but don't rewrite the saved file, so loosening them again brings the old sizes back.

**Saved Dividers.** With `persist = true`, each workspace's Dividers are saved after every finished resize to `$XDG_STATE_HOME/threecol/dividers` (or `~/.local/state/threecol/dividers`), keyed by workspace name, and come back after a reboot. Row heights are not saved; they go back to equal after a reboot. `reset` always goes back to the workspace's `layout_opts`, or the global settings, and removes its saved entry.

With `persist = false` the file is hidden, renamed to `dividers.off` (replacing an older one), so nothing is lost; it is neither read nor written while off. Turning `persist` back on renames it to `dividers` again, unless a `dividers` file is already there, which then wins and `dividers.off` is left alone. To bring it back by hand, rename `dividers.off` to `dividers`. How the change shows depends on where it's made:

- In the config file, applied on reload: turning it off resets every workspace to its settings straight away; turning it on loads the saved Dividers.
- At runtime with `hl.config`: nothing moves. Turned off, Dividers you resize still last for the session (closing and reopening windows keeps them), but after a reboot or reload every workspace starts from its settings. Turned on, what is on screen is saved, along with the saved entries for workspaces that aren't open.

A state file threecol can't fully read (from a newer threecol, or hand-edited into something it doesn't understand) counts as nothing saved, or loses just the lines it can't read. The next save moves it aside to `dividers.bak` first (replacing an older `dividers.bak`), so nothing in it is lost; Windows (CRLF) line endings are fine. The file is replaced in one step, so a crash never leaves half a file, but it isn't forced to disk: after a power cut some filesystems may lose it, and threecol then starts with nothing saved. Two Hyprland sessions with the same `XDG_STATE_HOME` (or `HOME`), such as a nested one, share the file: the last one to save wins, and one starting with `persist = false` hides it from the other.

## After a Hyprland update

A plugin must be built for the exact Hyprland it runs in. After a Hyprland update, threecol refuses to start and shows a notification that stays until dismissed:

> [threecol] built for Hyprland abc1234, running def5678; run \`hyprpm update\` (or rebuild threecol), then reload. Using dwindle until then.

Your threecol workspaces use dwindle until you rebuild. Nothing crashes, and your saved Dividers are kept.

**With hyprpm:**

```sh
hyprpm update
hyprpm reload
```

`hyprpm update` picks the threecol commit pinned for your Hyprland. If there is no pin for it yet, it builds the latest commit, which may not compile; see the next section.

**Manual install:** pull, rebuild (`cmake --build build -j`), then restart Hyprland. A config reload doesn't retry a plugin path that is already in the config, so log out and back in, or load it once by hand:

```sh
hyprctl plugin load /home/you/src/threecol/build/threecol.so
```

## Building from source

```sh
cmake -B build
cmake --build build -j
ctest --test-dir build
```

The unit tests need GoogleTest. Turn them off with `-DTHREECOL_TESTS=OFF`. `-DTHREECOL_WERROR=ON` makes compiler warnings errors.

Before committing, turn on the pre-commit hook once per clone with `git config core.hooksPath .githooks`. On every commit, it checks that code names in backticks in the docs still exist, that the Settings app's Catalogue (`settings/catalogue.toml`) agrees with the registered settings, their defaults and the README's All settings and Binds blocks, that staged C++ lines follow `.clang-format` (fix them with `git clang-format`), that new comment lines fit 80 columns, and that no staged C++ file has two blank lines in a row. When a commit touches code, CMake files or examples, the hook builds in `build-check/` with warnings as errors, runs the unit tests, and checks `examples/*.lua` with `luac -p`. When a commit touches `settings/`, `tests/resolve_cases.json` or a source the Catalogue is checked against, it runs `pytest settings/`, which needs pytest. When a commit touches `src/core/`, `tests/core/` or `settings/gifs/`, it checks the GIFs: the GIF model against `tests/core`, each GIF against its shot and the engine, the model against the last checked core, and the 705 KB limit for the app's GIFs. `settings/gifs/build.sh` rebuilds stale GIFs; see `settings/gifs/README.md`.

To try a build on your live session, point `hl.plugin.load` at `build/threecol.so` (see [Manual install](#manual-install)).

The code has two parts:

- `src/core/`: all layout behaviour, in plain C++ with no Hyprland headers. The unit tests in `tests/core/` drive it. A test fails if a Hyprland header sneaks in.
- `src/plugin/`: a thin layer that turns Hyprland callbacks into core calls and core output into Hyprland actions.

### Release checklist

For a new Hyprland release:

1. Update Hyprland and restart it.
2. Fix any build errors against the new headers, then run `cmake --build build -j && ctest --test-dir build`.
3. Load the build on the live session and check that it works.
4. If the plugin's version changed, bump it in both `CMakeLists.txt` (`project(… VERSION …)`) and `src/plugin/main.cpp` (`PLUGIN_INIT`'s return value).
5. Commit and push.
6. Add a `commit_pins` entry to `hyprpm.toml`: `["<Hyprland commit>", "<threecol commit>"]`, with a comment naming the Hyprland version. The Hyprland commit is the full hash from `hyprctl version`. The threecol commit is the one from step 5. A commit can't pin itself, so the pin is a commit of its own. The pinned commit must contain `settings/install.sh` with `--if-installed`: hyprpm runs HEAD's build steps in the pinned tree, so without it the Settings app isn't refreshed on that Hyprland.
7. Push again, then check that `hyprpm update` on a clean machine builds and loads it.

## License

BSD-3-Clause. See [`LICENSE`](LICENSE).
