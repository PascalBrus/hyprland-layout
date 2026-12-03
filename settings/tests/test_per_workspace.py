from catalogue import load
from hypr import Layouts
from model import Model
from per_workspace import GLOBAL_ONLY, rows, scope_note

CAT = load()
SETTINGS = {s.name: s for s in CAT.settings}
LAYOUTS = Layouts("threecol", [{"workspaceString": "5", "layout": "dwindle"}], [])


def test_a_row_per_listed_workspace_shows_global_or_its_value():
    m = Model(CAT, {}, {(None, "2"): {"left_rows": 0}, (None, "5"): {"fill_first": "right"}})

    got = rows(m, SETTINGS["left_rows"], LAYOUTS)

    assert [(r.scope, r.text, r.overridden) for r in got] == [((None, "2"), "0", True), ((None, "5"), "global", False)]


def test_a_row_is_dirty_only_for_its_own_unsaved_override():
    m = Model(CAT, {}, {(None, "2"): {"left_rows": 0}, (None, "5"): {"left_rows": 2}})
    m.set_override((None, "5"), "left_rows", "unlimited")

    got = rows(m, SETTINGS["left_rows"], LAYOUTS)

    assert [(r.scope, r.text, r.dirty) for r in got] == [((None, "2"), "0", False), ((None, "5"), "Unlimited", True)]


def test_the_not_threecol_note_shows_only_on_a_workspace_that_doesnt_use_threecol():
    m = Model(CAT, {}, {(None, "5"): {"left_rows": 0}})
    m.add_scope((None, "2"))

    got = {r.scope: r.note for r in rows(m, SETTINGS["left_rows"], LAYOUTS)}

    assert got[(None, "5")] == "Workspace 5 uses dwindle, not threecol. The override is still saved."
    assert got[(None, "2")] is None


def test_the_note_names_a_string_workspace_as_written():
    m = Model(CAT, {}, {(None, "name:web"): {"left_rows": 0}})

    [row] = rows(m, SETTINGS["left_rows"], Layouts("master", [], []))

    assert row.note == "name:web uses master, not threecol. The override is still saved."


def test_no_note_when_the_layout_is_unknown():
    m = Model(CAT, {}, {(None, "5"): {"left_rows": 0}})

    [row] = rows(m, SETTINGS["left_rows"], Layouts.unknown())

    assert row.note is None


def test_global_only_settings_say_so_and_per_workspace_ones_dont():
    assert scope_note(SETTINGS["min_width"]) == GLOBAL_ONLY
    assert scope_note(SETTINGS["wrap.focus"]) == GLOBAL_ONLY
    assert scope_note(SETTINGS["left_width"]) is None
