"""The Settings file's history (#98): a copy before each Save, the last 10 kept,
each listed with what the Save after it changed."""

import time

from catalogue import load
from history import KEEP, History, changes, parsed, shown, stamp_of
from keys import Bind
from model import Model
import settings_file

CAT = load()


def at(day, second):
    return time.struct_time((2026, 12, day, 10, 0, second, 0, 0, -1))


def test_keeps_a_copy_named_by_the_time(tmp_path):
    history = History(tmp_path / "history")

    path = history.keep("old\n", at(3, 5))

    assert path == tmp_path / "history" / "20261203-100005"
    assert path.read_text() == "old\n"


def test_two_copies_in_one_second_both_stay(tmp_path):
    history = History(tmp_path)

    history.keep("one\n", at(3, 5))
    history.keep("two\n", at(3, 5))

    assert [v.text for v in history.versions()] == ["two\n", "one\n"]


def test_only_the_last_ten_are_kept(tmp_path):
    history = History(tmp_path)

    for second in range(12):
        history.keep(f"save {second}\n", at(3, second))

    assert KEEP == 10
    assert [v.text for v in history.versions()] == [f"save {s}\n" for s in range(11, 1, -1)]
    assert len(list(tmp_path.iterdir())) == 10


def test_rotation_orders_by_time_not_by_name(tmp_path):
    history = History(tmp_path)

    for n in range(12):  # 20261203-100005, -1, … -11: "-10" sorts before "-2" as text
        history.keep(f"save {n}\n", at(3, 5))
    history.keep("next day\n", at(4, 0))

    assert [v.text for v in history.versions()][:3] == ["next day\n", "save 11\n", "save 10\n"]
    assert len(history.versions()) == 10


def test_nothing_kept_yet(tmp_path):
    assert History(tmp_path / "missing").versions() == []


def lua(values=None, overrides=None, binds=None):
    return settings_file.write(CAT, values or {}, overrides, binds)


FOCUS_LEFT = 'hl.dsp.focus({ direction = "left" })'


def test_a_change_says_the_setting_with_its_old_and_new_value():
    assert changes(CAT, lua({"left_width": 0.3}), lua({"left_width": 0.25})) == "Left width 0.3 → 0.25"


def test_a_workspace_override_and_keys_are_named():
    before = lua()
    after = lua(overrides={(None, "2"): {"left_rows": 1}}, binds={FOCUS_LEFT: [Bind("SUPER + H", {})]})

    assert changes(CAT, before, after) == "Left Row limit on workspace 2, Focus left keys"


def test_a_monitor_override_is_named_by_the_monitor():
    before = lua(overrides={("BOE 0x0BCA", None): {"left_rows": 1}})
    after = lua(overrides={("BOE 0x0BCA", None): {"left_rows": 2}})

    assert changes(CAT, before, after) == "Left Row limit on monitor BOE 0x0BCA"


def test_a_monitor_workspace_override_is_named_by_the_workspace_and_the_monitor():
    before = lua(overrides={("BOE 0x0BCA", "3"): {"left_rows": 1}})
    after = lua(overrides={("BOE 0x0BCA", "3"): {"left_rows": 2}})

    assert changes(CAT, before, after) == "Left Row limit on workspace 3 on monitor BOE 0x0BCA"


def test_more_than_three_changes_are_counted():
    before = lua()
    after = lua({"left_width": 0.3, "right_width": 0.3, "step": 0.07, "fill_first": "right"})

    assert changes(CAT, before, after).endswith(" and 1 more")


def test_a_save_that_changed_no_setting():
    assert changes(CAT, lua() + "-- a comment\n", lua()) == "No setting changed"


def test_a_restored_version_comes_in_as_unsaved_changes(tmp_path):
    history = History(tmp_path)
    history.keep(lua({"left_width": 0.3}, {(None, "2"): {"left_rows": 1}}, {FOCUS_LEFT: [Bind("SUPER + H", {})]}))
    m = Model(CAT, *parsed(CAT, lua({"left_width": 0.4})))  # the file now

    m.take(*parsed(CAT, history.versions()[0].text))

    assert m.dirty
    assert m.value("left_width") == 0.3
    assert m.override((None, "2"), "left_rows") == 1
    assert [b.combo for b in m.combos(FOCUS_LEFT)] == ["SUPER + H"]
    assert m.changed_globals() == {"left_width"}


def test_each_kept_version_says_what_the_save_after_it_changed(tmp_path):
    history = History(tmp_path)
    history.keep(lua({"left_width": 0.3}), at(3, 1))
    history.keep(lua({"left_width": 0.35}), at(3, 2))
    now = lua({"left_width": 0.4})

    saves = history.saves(CAT, now)

    assert [(v.when, said) for v, said in saves] == [
        ("20261203-100002", "Left width 0.35 → 0.4"),
        ("20261203-100001", "Left width 0.3 → 0.35"),
    ]


def test_a_history_or_backup_name_gives_its_time_back():
    assert stamp_of("20261203-100005-2") == "20261203-100005"
    assert stamp_of("hyprland.lua.20261203-100005") == "20261203-100005"
    assert stamp_of("hyprland.lua") is None
    assert shown("20261203-100005") == "3 Dec 2026, 10:00:05"
