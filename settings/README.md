# threecol settings

`threecol-settings` is a window for threecol's settings, its per-workspace overrides and its binds. Each setting and dispatcher has a GIF of what it does and a plain description. The app warns about settings that clash and keys that are taken, and writes everything to one file, the **Settings file**, that your `hyprland.lua` loads.

The app is optional: threecol works the same with settings you write by hand (see the [threecol README](../README.md#settings)). The words in **bold** are defined in [`GLOSSARY.md`](../GLOSSARY.md).

## Dependencies

- Python 3.11 or newer (Arch: `python`)
- PyGObject (Arch: `python-gobject`)
- GTK 4 (Arch: `gtk4`)
- libadwaita (Arch: `libadwaita`)

On other distributions, install their equivalents. The installer checks all four and names any that is missing. It never runs a package manager.

The app needs Hyprland 0.57 with the Lua config and works best with threecol loaded, but it opens without either. You can edit and save at any time; what you save takes effect once Hyprland runs with threecol loaded.

## Install

Install threecol with hyprpm first (see the [threecol README](../README.md#install-with-hyprpm)). Then, from a clone of this repository:

```sh
git clone https://github.com/PascalBrus/hyprland-layout
hyprland-layout/settings/install.sh
```

`install.sh` installs for your user only, with no `sudo`. It copies these files:

| What | Where |
|---|---|
| The app, its Catalogue and its GIFs | `~/.local/share/threecol-settings/` |
| The command `threecol-settings` | `~/.local/bin/threecol-settings` |
| A menu entry and its icon | `~/.local/share/applications/`, `~/.local/share/icons/` |
| The commit it was installed from | `~/.local/share/threecol-settings/commit`, shown in the app's **About** |

It copies rather than links, so you can delete the clone afterwards. `$XDG_DATA_HOME` replaces `~/.local/share` when it is set. If `~/.local/bin` isn't on your `PATH`, the installer says so: add it, or start the app from your launcher. The installer doesn't install, enable or load the plugin, and never writes to `~/.config/hypr`. If threecol isn't in `hyprctl plugin list`, it warns and installs anyway.

Running `install.sh` again re-installs: it removes the earlier install first, so no file from an older version stays behind.

## Updates with hyprpm

Once the app is installed, hyprpm keeps it up to date. Each time `hyprpm update` rebuilds threecol, its last build step runs `settings/install.sh --if-installed`, which re-installs the app from the same commit as the plugin. `--if-installed` does nothing unless the app is already installed, so hyprpm never installs the app on its own.

This works only when hyprpm builds a commit that has `settings/install.sh`. hyprpm builds the commit pinned for your Hyprland, and the pins for Hyprland 0.57.0 and 0.57.1 are older than the app. On those versions, update the app by running `install.sh` again from a fresh clone.

## The require

Hyprland loads the Settings file, `threecol-settings.lua`, through one line at the end of your `hyprland.lua`:

```lua
-- threecol Settings app: keep this line last
require("threecol-settings")
```

The app finds the `hyprland.lua` your running Hyprland uses, as Hyprland does: `--config` on its command line, then `$HYPRLAND_CONFIG`, then `$XDG_CONFIG_HOME/hypr`, `~/.config/hypr`, `$XDG_CONFIG_DIRS` and `/etc/xdg/hypr`. To use another file, start the app with `threecol-settings --config PATH/hyprland.lua`. The file in use is always shown under the title.

On your first Save, the app writes the Settings file next to `hyprland.lua` and then asks before it adds the line. **Add it for me** appends the line, after a backup in `~/.local/state/threecol-settings/`. **Copy line** copies it, for you to add by hand. If `hyprland.lua` can't be written, for example on NixOS, only **Copy line** is offered. The app never edits your own files in any other way.

Keep the line last. If something after it sets a threecol setting or bind, that wins over the app, and the app names it with its `file:line`. If the line goes missing, a banner offers to add it again. **Move Settings file…** in the menu moves the file to another place under the folder of `hyprland.lua`, and rewrites the line with your consent. With **Copy line** it writes the file in the new place too, and keeps the old one, which the line still loads, until you change the line.

## Using the app

Start it from your launcher, or run `threecol-settings`. Running it a second time brings the open window forward.

- **Find a setting.** Search above the list, or open a section. The inspector on the right shows the GIF, the description, the default, a control for every workspace and, for a per-workspace setting, a **Per workspace** list with **Add a workspace**. **Add a workspace** there takes the workspace as a rule names it, but not an `m[…]` selector: for a monitor's settings, pick the monitor (below).
- **Pick a monitor.** The dropdown at the left of the header bar picks whose settings you look at: **All monitors** (every setting, as above), or one of the monitors Hyprland knows, connected or disabled, each shown by its connector name (`DP-1`), its description, and "disabled" where it is. The window title names the monitor you're looking at. Under a monitor, a per-workspace setting shows the value it inherits, marked "from All monitors". Changing it gives that monitor its own value, a **Monitor override**, which wins over every Workspace override on that monitor; ↺ takes it away again, back to what All monitors gives. The list marks the settings set on that monitor, for all its workspaces or for one, with a monitor icon. Its **Per workspace** list shows, for each workspace with an override, the value that applies on that monitor and where it comes from: this workspace on this monitor, this monitor, All monitors (the workspace's Workspace override) or global. A named workspace's row is read-only there, as it can't have a value of its own on one monitor. On a numbered workspace, **Set its own** gives the workspace its own value on that monitor, a **Monitor workspace override**, which wins over everything else; ↺ clears only that, back to what applies on the monitor. **Add a workspace** under a monitor takes a workspace number only: Hyprland can't match a named workspace on one monitor, so give a named workspace a Workspace override under **All monitors** instead. Save writes each monitor's overrides as an `m[desc:…]` workspace rule, after the Workspace overrides, then each Monitor workspace override as an `r[N-N] m[desc:…]` rule (see [Monitor overrides](../README.md#monitor-overrides)), and drops a monitor with none left. Global-only settings and binds are read-only there: they apply on every monitor, so change them under **All monitors**. Switching keeps the selected setting, the search and the scroll. A monitor whose description contains `]` is greyed out, with the reason: a workspace rule's `m[desc:…]` can't hold it.
- **Monitors that aren't connected.** A monitor your Settings file has overrides for but Hyprland doesn't know is listed too, after the others, by its description and marked "not connected", so nothing you set disappears from view. To set up a monitor that isn't plugged in, pick **Add a monitor…** at the end of the dropdown and type its description, as `hyprctl monitors all` shows it when it is connected; a description containing `]` is refused, with the reason. The app then shows that monitor, ready for its overrides. A monitor Hyprland doesn't know drops out of the dropdown on Save once it has no overrides left.
- **Binds.** Each dispatcher lists its Bind targets. Add a key combo with **+**, by typing it or by pressing it in Record mode. A combo another Bind target had moves over, with **Undo** on the toast. A combo bound outside the app is kept, with a warning naming its `file:line`.
- **Warnings.** Settings that clash get a badge in the list and a warning under the control, often with a one-click fix. The count by Save adds them up. Save stays enabled. The clashes are checked for every workspace with a Workspace override, and again under each monitor with overrides, so a workspace that's fine under **All monitors** but clashes on one monitor is flagged, named with both: "Workspace 3 on eDP-1". A warning shows on the control of the strongest override that set one of its settings, under the monitor it belongs to for a Monitor override or a Monitor workspace override, and its fix sets the value there. A clash no override caused stays on the global control.
- **Save** (Ctrl+S) writes the Settings file. Hyprland reloads it and the app reports back: **Saved**, a red banner if the Settings file caused errors (with **Restore previous save**), or a yellow banner for new errors in your own files. Every Save that changed the file has **Undo Save** on its toast, errors or not. **Restore earlier version…** in the menu lists the last 10 saves.
- **First start.** The app imports the threecol settings, overrides and binds it finds in your config, your `m[desc:…]` rules as Monitor overrides and your `r[N-N] m[desc:…]` rules as Monitor workspace overrides. Any other rule with `m[…]`, such as `m[DP-1]` or `r[1-5] m[desc:…]`, stays yours: Hyprland still applies it, and the app lists it under **Couldn't import**. What it can't read goes in a **Couldn't import** list with `file:line`. **Re-import from my config** starts again from your files.
- **An older threecol build.** Settings your build doesn't have yet are greyed out, counted by Save, and kept in the Settings file as commented-out lines. Run `hyprpm update`, then **Check again**.

## Autoreload off

With `misc.disable_autoreload = true`, Hyprland doesn't reload when the Settings file changes, so a Save isn't applied yet. The title says "Saved, not applied yet", and a banner offers **Copy command** for:

```sh
hyprctl reload
```

The app never reloads Hyprland itself. Once Hyprland reloads, by that command or any other way, the app reports the result as for any Save.

## Updating

With hyprpm, `hyprpm update` updates the app along with threecol (see [Updates with hyprpm](#updates-with-hyprpm)). Otherwise, run `install.sh` again from a fresh clone. Your Settings file and its history aren't touched.

## Uninstall

Uninstall the app before threecol:

```sh
threecol-settings --uninstall
hyprpm remove threecol
```

`--uninstall` removes exactly the files `install.sh` installed and needs no clone. It doesn't remove your Settings file, which holds your settings, nor the backups and history in `~/.local/state/threecol-settings/`. It then offers, in the consent dialog, to remove the line that loads the Settings file: **Remove it for me** takes out the line and the marker above it, after a backup, and **Copy line** copies it for you to remove by hand. Run without a display, from a TTY or over SSH, it shows no dialog and leaves your config unchanged: it prints the line and where it is, for you to remove by hand. Like the app, it finds the running Hyprland's `hyprland.lua`; `--config PATH` names another.

If you remove threecol first, the app notices on its next start: threecol isn't loaded and `hyprpm list` doesn't name it. Its threecol banner then offers **Uninstall the app…**, which does the same as `--uninstall`.

> [!WARNING]
> **Remove the leftover `require`.** While the line is in your `hyprland.lua`, Hyprland keeps applying the Settings file. If you then delete the Settings file, the `require` can't find it, and Hyprland stops reading your config at that line. Remove the line first, then the file if you no longer want it.
