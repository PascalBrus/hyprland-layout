"""What the inspector's Per workspace list shows for a setting.

    for r in rows(model, setting, hypr.layouts()):
        r.scope, r.text, r.overridden, r.dirty, r.note   # r.scope: (None, workspace)
    scope_note(setting)   # GLOBAL_ONLY, or None for a per-workspace setting

A row per Workspace override's scope (model.Scope). Its text is "global" while the workspace follows the global value. The
note says when the workspace doesn't use threecol; the override is saved
anyway.
"""

from dataclasses import dataclass

from catalogue import Setting
from hypr import Layouts
from model import Model, Scope, text_of

GLOBAL = "global"
GLOBAL_ONLY = "Global only: this setting applies to every workspace and can't be set per workspace."


@dataclass(frozen=True)
class Row:
    scope: Scope
    text: str
    overridden: bool
    dirty: bool
    note: str | None


def rows(model: Model, setting: Setting, layouts: Layouts) -> list[Row]:
    changed = model.changed_overrides()
    out = []
    for scope in model.scopes():
        if scope[0] is not None:
            continue
        value = model.override(scope, setting.name)
        out.append(Row(scope, GLOBAL if value is None else text_of(value), value is not None,
                       (scope, setting.name) in changed, _note(scope[1], layouts)))
    return out


def _note(workspace: str, layouts: Layouts) -> str | None:
    if not layouts.not_threecol(workspace):
        return None
    name = f"Workspace {workspace}" if workspace.isdigit() else workspace
    return f"{name} uses {layouts.of(workspace)}, not threecol. The override is still saved."


def scope_note(setting: Setting) -> str | None:
    return None if setting.per_workspace else GLOBAL_ONLY
