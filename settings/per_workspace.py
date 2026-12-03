"""What the inspector's Per workspace list shows for a setting.

    for r in rows(model, setting, hypr.layouts()):           # under All monitors
        r.scope, r.text, r.overridden, r.dirty, r.note       # r.scope: (None, workspace)
    for r in rows(model, setting, hypr.layouts(), monitor):  # under a monitor (its description)
        r.scope, r.text, r.source, r.settable, ...           # r.scope: (monitor, workspace) if settable
    scope_note(setting)   # GLOBAL_ONLY, or None for a per-workspace setting

Under All monitors: a row per Workspace override's scope (scope.Scope). Its
text is "global" while the workspace follows the global value; its source is
None.

Under a monitor: a row per workspace that has a Workspace override or a
Monitor workspace override on that monitor. Its text is the value that
applies to that workspace on that monitor (model.applies), its source where
that comes from: this workspace on this monitor, this monitor, All monitors
(the Workspace override) or global. A numbered workspace's row is scoped
(monitor, workspace), and overridden and dirty are about that Monitor
workspace override only. Any other workspace (name:web) can't have a
Monitor workspace override: its row keeps its Workspace override's scope,
(None, workspace), and is read-only (settable False, never overridden or
dirty), though the monitor's override still changes its value.

The note says when the workspace doesn't use threecol; the override is saved
anyway.
"""

from dataclasses import dataclass

from catalogue import Setting
from hypr import Layouts
from model import Model, text_of
from scope import MONITOR, MONITOR_WORKSPACE, WORKSPACE, Scope, numbered

GLOBAL = "global"
# Where a value under a monitor comes from, by the kind of scope that sets it (None: the global value).
SOURCES = {MONITOR_WORKSPACE: "from this workspace on this monitor", MONITOR: "from this monitor",
           WORKSPACE: "from All monitors", None: "from global"}
GLOBAL_ONLY = "Global only: this setting applies to every workspace and can't be set per workspace."


@dataclass(frozen=True)
class Row:
    scope: Scope
    text: str
    overridden: bool
    dirty: bool
    note: str | None
    source: str | None = None
    settable: bool = True  # False: shown under a monitor, but it can't have a value of its own there


def rows(model: Model, setting: Setting, layouts: Layouts, monitor: str | None = None) -> list[Row]:
    if monitor is not None:
        return _on_monitor(model, setting, layouts, monitor)
    changed = model.changed_overrides()
    out = []
    for scope in model.scopes():
        if scope[0] is not None:
            continue
        value = model.override(scope, setting.name)
        out.append(Row(scope, GLOBAL if value is None else text_of(value), value is not None,
                       (scope, setting.name) in changed, _note(scope[1], layouts)))
    return out


def _on_monitor(model: Model, setting: Setting, layouts: Layouts, monitor: str) -> list[Row]:
    changed = model.changed_overrides()
    workspaces = [w for m, w in model.scopes() if m in (None, monitor) and w is not None]
    out = []
    for workspace in dict.fromkeys(workspaces):
        settable = numbered(workspace)
        scope = Scope(monitor if settable else None, workspace)
        value, source = model.applies(setting.name, monitor, workspace)
        own = settable and source == scope
        out.append(Row(scope, text_of(value), own, settable and (scope, setting.name) in changed,
                       _note(workspace, layouts), SOURCES[source and Scope(*source).kind], settable))
    return out


def _note(workspace: str, layouts: Layouts) -> str | None:
    if not layouts.not_threecol(workspace):
        return None
    name = f"Workspace {workspace}" if workspace.isdigit() else workspace
    return f"{name} uses {layouts.of(workspace)}, not threecol. The override is still saved."


def scope_note(setting: Setting) -> str | None:
    return None if setting.per_workspace else GLOBAL_ONLY
