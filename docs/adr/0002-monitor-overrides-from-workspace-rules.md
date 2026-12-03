# Monitor overrides are Hyprland workspace rules, with no plugin change

Each monitor can have its own settings (a **Monitor override**) and its own per-workspace settings (a **Monitor workspace override**), on top of the global settings and the Workspace overrides. Hyprland 0.57 already merges every workspace rule that matches a workspace, key by key in config order, and its `m[...]` selector matches the workspace's current monitor, including by `desc:`. So the Settings app writes these overrides as ordinary rules, after the Workspace overrides: `m[desc:…]` for a Monitor override, then `r[N-N] m[desc:…]` for a Monitor workspace override. The plugin keeps reading the merged `layout_opts` from `getWorkspaceRuleFor` and doesn't know about monitors at all. People who don't use the app can write the same rules by hand.

## Considered Options

- **Monitor-aware plugin**: monitor settings in the plugin, a hook on Hyprland's workspace-move event to apply them at once, and Kept sizes (and `persist` entries) per workspace per monitor. Rejected: workspaces change monitor only on a dock or undock, which is rare, and a reload or `reset` after it is acceptable.
- **The global-only settings per monitor** (`min_width`, `min_master_width`, `min_row_height`, `step`): they are fractions of the screen, so they could differ per monitor, but the plugin doesn't read them from `layout_opts`. Rejected for now: the defaults are fine on every monitor.

## Consequences

- A workspace that moves to another monitor takes that monitor's settings at its next layout pass. Hyprland 0.57 lays a workspace out again when it moves, so in practice they apply straight away. Its Kept sizes come along and win over the new monitor's widths until `reset`. Windows pushed out by a lower Row limit go where a lowered Row limit sends them: into a Stack on the other side, else into the other side's free Rows, else they float.
- Named workspaces can't have a Monitor workspace override: Hyprland can't combine `name:` with `m[...]`. They still get Workspace and Monitor overrides.
- A monitor is matched by its description, which `desc:` matches as a prefix. A description containing `]` can't be matched. Rules naming the connector (`m[DP-1]`) aren't imported by the app.
- The order wins only while the app's `require` stays last in `hyprland.lua`, as for every other setting it writes.
