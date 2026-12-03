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


# ---- under a monitor ----

LAPTOP, WIDE = "BOE 0x0BCA", "LG ULTRAWIDE"


def test_under_a_monitor_the_rows_are_its_workspaces_a_numbered_one_scoped_to_the_monitor():
    m = Model(CAT, {}, {(None, "2"): {"left_rows": 0}, (None, "name:web"): {"left_rows": 1},
                        (LAPTOP, "7"): {"left_rows": 2}, (WIDE, "8"): {"left_rows": 3},
                        (LAPTOP, None): {"left_rows": 1}, (LAPTOP, "2"): {"right_rows": 1}})

    got = rows(m, SETTINGS["left_rows"], LAYOUTS, LAPTOP)

    assert [(r.scope, r.settable) for r in got] == [
        ((LAPTOP, "2"), True), ((None, "name:web"), False), ((LAPTOP, "7"), True)]


def test_under_a_monitor_a_named_workspace_shows_what_applies_there_read_only():
    """A Monitor workspace override can't name a workspace, but the monitor's override still changes it."""
    m = Model(CAT, {"left_rows": 3}, {(None, "name:web"): {"left_rows": 0, "right_rows": 1},
                                      (LAPTOP, None): {"left_rows": 1}})

    on_laptop = rows(m, SETTINGS["left_rows"], LAYOUTS, LAPTOP)
    on_wide = rows(m, SETTINGS["left_rows"], LAYOUTS, WIDE)

    assert [(r.scope, r.text, r.source, r.overridden, r.settable) for r in on_laptop] == [
        ((None, "name:web"), "1", "from this monitor", False, False)]
    assert [(r.text, r.source) for r in on_wide] == [("0", "from All monitors")]


def test_under_a_monitor_a_row_shows_what_applies_there_and_where_it_comes_from():
    m = Model(CAT, {"left_rows": 3}, {(None, "1"): {"right_rows": 1}, (None, "2"): {"left_rows": 0},
                                      (None, "3"): {"left_rows": 0}, (LAPTOP, None): {"left_rows": 1},
                                      (LAPTOP, "3"): {"left_rows": 2}})

    on_laptop = rows(m, SETTINGS["left_rows"], LAYOUTS, LAPTOP)
    on_wide = rows(m, SETTINGS["left_rows"], LAYOUTS, WIDE)

    assert [(r.scope[1], r.text, r.source, r.overridden) for r in on_laptop] == [
        ("1", "1", "from this monitor", False),
        ("2", "1", "from this monitor", False),
        ("3", "2", "from this workspace on this monitor", True),
    ]
    assert [(r.scope[1], r.text, r.source) for r in on_wide] == [
        ("1", "3", "from global"), ("2", "0", "from All monitors"), ("3", "0", "from All monitors"),
    ]


def test_under_all_monitors_a_row_has_no_source():
    m = Model(CAT, {}, {(None, "2"): {"left_rows": 0}})

    [row] = rows(m, SETTINGS["left_rows"], LAYOUTS)

    assert row.source is None


def test_under_a_monitor_a_row_is_dirty_only_for_its_monitor_workspace_override():
    m = Model(CAT, {}, {(None, "2"): {"left_rows": 0}, (None, "5"): {"left_rows": 0}})
    m.set_override((None, "2"), "left_rows", 1)
    m.set_override((LAPTOP, "5"), "left_rows", 2)

    got = rows(m, SETTINGS["left_rows"], LAYOUTS, LAPTOP)

    assert [(r.scope, r.dirty) for r in got] == [((LAPTOP, "2"), False), ((LAPTOP, "5"), True)]
