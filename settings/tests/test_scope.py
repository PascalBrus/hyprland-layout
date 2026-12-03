import pytest

from scope import MONITOR, MONITOR_WORKSPACE, WORKSPACE, Scope, layers, parse

BOE = "BOE 0x0BCA"


@pytest.mark.parametrize("scope, kind, selector, title", [
    (Scope(None, "3"), WORKSPACE, "3", "Workspace 3"),
    (Scope(None, "name:web"), WORKSPACE, "name:web", "name:web"),
    (Scope(BOE, None), MONITOR, f"m[desc:{BOE}]", "eDP-1"),
    (Scope(BOE, "3"), MONITOR_WORKSPACE, f"r[3-3] m[desc:{BOE}]", "Workspace 3 on eDP-1"),
])
def test_each_kind_of_scope_has_its_rule_and_its_title(scope, kind, selector, title):
    assert scope.kind == kind
    assert scope.selector == selector
    assert scope.title({BOE: "eDP-1"}) == title
    assert parse(selector) == scope


def test_a_monitor_without_a_connector_name_is_titled_by_its_description():
    assert Scope(BOE, "3").title({}) == f"Workspace 3 on {BOE}"


def test_a_scope_is_the_plain_tuple_it_holds():
    assert Scope(BOE, "3") == (BOE, "3")
    assert {(BOE, "3"): 1}[Scope(BOE, "3")] == 1


@pytest.mark.parametrize("selector", ["m[DP-1]", f"r[1-3] m[desc:{BOE}]", f"m[desc:{BOE}] r[3-3]",
                                      f"m[desc:{BOE}]]", "m[desc: ]"])
def test_any_other_monitor_rule_writes_no_scope(selector):
    assert parse(selector) is None


def test_the_scopes_on_a_workspace_and_monitor_apply_workspace_then_monitor_then_both():
    assert layers(BOE, "3") == [(None, "3"), (BOE, None), (BOE, "3")]
    assert layers(None, "3") == [(None, "3")]
    assert layers(BOE, None) == [(BOE, None)]
