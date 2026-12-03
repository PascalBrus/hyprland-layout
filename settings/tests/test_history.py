"""The Settings file's history (#98): a copy before each Save, the last 10 kept,
each listed with what the Save after it changed."""

import time

from catalogue import load
from history import KEEP, History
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
