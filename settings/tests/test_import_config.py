from textwrap import dedent

from catalogue import load
import clashes
from clashes import Other
from keys import Bind
from lua_import import import_config
from model import Model
from settings_file import write

CAT = load()
DEFAULTS = {s.name: s.default for s in CAT.settings}

USER = """\
hl.config({ plugin = { threecol = {
    left_width = some_width(),
    right_width = 2,
    step = 0.1,
    left_rows = 2,
} } })
hl.workspace_rule({ workspace = "3", layout = "threecol", layout_opts = { fill_first = "right" } })
"""


class FakeHypr:
    """Hyprland as import sees it: the live value of each option, None where the build lacks it."""

    def __init__(self, live):
        self.live = live

    def running(self):
        return True

    def option(self, name):
        return self.live.get(name)


class NotRunning:
    def running(self):
        return False

    def option(self, name):
        raise AssertionError("asked Hyprland while it isn't running")


def config(tmp_path, text=USER):
    entry = tmp_path / "hyprland.lua"
    entry.write_text(dedent(text))
    return entry


def test_values_come_from_hyprland_and_the_files_give_their_lines(tmp_path):
    live = {**DEFAULTS, "left_width": 0.35, "step": 0.1, "left_rows": 2, "persist": False}
    live.pop("wrap.cycle_next")  # an older build

    got = import_config(CAT, config(tmp_path), FakeHypr(live))

    assert got.values == {**live, "wrap.cycle_next": True}
    assert got.also_set == {"left_width": "hyprland.lua:2", "right_width": "hyprland.lua:3",
                            "step": "hyprland.lua:4", "left_rows": "hyprland.lua:5"}
    assert got.overrides == {(None, "3"): {"fill_first": "right"}}
    assert got.rules == [{"workspaceString": "3", "layout": "threecol"}]
    # The invalid value goes to Couldn't import and the default is used; the call Hyprland worked out.
    assert [(p.where, p.what) for p in got.couldnt] == [
        ("hyprland.lua:3", "right_width: 2 is not a value right_width can take; using the default 0.25")]


def test_without_hyprland_the_files_alone_give_the_values(tmp_path):
    got = import_config(CAT, config(tmp_path), NotRunning())

    assert got.values == {**DEFAULTS, "step": 0.1, "left_rows": 2}
    assert got.also_set == {"left_width": "hyprland.lua:2", "right_width": "hyprland.lua:3",
                            "step": "hyprland.lua:4", "left_rows": "hyprland.lua:5"}
    assert [(p.where, p.what) for p in got.couldnt] == [
        ("hyprland.lua:2", "left_width: the result of some_width(); using the default 0.25"),
        ("hyprland.lua:3", "right_width: 2 is not a value right_width can take; using the default 0.25")]


def test_a_setting_the_settings_file_sets_comes_from_the_users_files_not_hyprland(tmp_path):
    # Hyprland's live value already holds the Settings file's: re-import starts again from the user's files.
    live = {**DEFAULTS, "step": 0.2, "min_width": 0.3}

    got = import_config(CAT, config(tmp_path), FakeHypr(live), settings_file_sets={"step", "min_width"})

    assert got.values["step"] == 0.1
    assert got.values["min_width"] == DEFAULTS["min_width"]


FOCUS_LEFT = 'hl.dsp.focus({ direction = "left" })'
FOCUS_DOWN = 'hl.dsp.focus({ direction = "down" })'


def test_binds_for_the_bind_targets_and_the_keys_to_unbind_in_the_users_spelling(tmp_path):
    got = import_config(CAT, config(tmp_path, """\
        hl.bind("MOD4 + h", hl.dsp.focus({ direction = "left" }), { long_press = true })
        hl.bind("SUPER + Left", hl.dsp.focus({ direction = "left" }))
        hl.bind("SUPER + H", hl.dsp.focus({ direction = "left" }))  -- the same combo again: one is enough
        hl.bind("SUPER + J", hl.dsp.focus({ direction = "down" }))
        hl.bind("SUPER + Return", hl.dsp.exec_cmd("kitty"))
        """), NotRunning())

    assert got.binds == {FOCUS_LEFT: [Bind("SUPER + H", {"long_press": True}), Bind("SUPER + Left")],
                         FOCUS_DOWN: [Bind("SUPER + J")]}
    assert got.unbind == ["MOD4 + h", "SUPER + Left", "SUPER + H", "SUPER + J"]
    assert [b.key for b in got.found_binds] == ["MOD4 + h", "SUPER + Left", "SUPER + H", "SUPER + J",
                                                "SUPER + Return"]


def test_doubles_from_before_import_are_flagged_not_changed(tmp_path):
    got = import_config(CAT, config(tmp_path, """\
        hl.bind("SUPER + J", hl.dsp.focus({ direction = "left" }))
        hl.bind("SUPER + J", hl.dsp.focus({ direction = "down" }))
        hl.bind("SUPER + K", hl.dsp.focus({ direction = "down" }))
        hl.bind("SUPER + K", hl.dsp.exec_cmd("kitty"))
        """), NotRunning())
    m = Model(CAT, {})

    m.take(got.values, got.overrides, got.binds, got.unbind)
    at = clashes.settle(clashes.outside([], own=[], files=got.found_binds), got.found_binds, m.unbind())

    assert m.binds() == {FOCUS_LEFT: [Bind("SUPER + J")], FOCUS_DOWN: [Bind("SUPER + J"), Bind("SUPER + K")]}
    kitty = Other('hl.dsp.exec_cmd("kitty")', "hyprland.lua:4", "SUPER + K")
    mine = Other(FOCUS_DOWN, "hyprland.lua:3", "SUPER + K", by_hand=True, target=FOCUS_DOWN)
    assert clashes.doubles(m.binds(), at.others, m.label) == {
        (FOCUS_LEFT, "SUPER + J"): [Other("Focus down")],
        (FOCUS_DOWN, "SUPER + J"): [Other("Focus left")],
        (FOCUS_DOWN, "SUPER + K"): [kitty, mine],
    }
    # Both binds on SUPER + J stay. kitty keeps SUPER + K, so the user's own
    # Focus down on it stays too, and the app leaves the combo to it.
    assert write(CAT, m.values(), binds=m.binds(), unbind=m.unbind(), keep_bound=at.keep_bound,
                 keep_keys=at.keep_keys, theirs=at.theirs).endswith("""
hl.unbind("SUPER + J") -- found by import
-- hl.unbind("SUPER + K") -- found by import; kept: a bind outside the app uses it
hl.unbind("SUPER + J")
hl.bind("SUPER + J", hl.dsp.focus({ direction = "left" }))
hl.bind("SUPER + J", hl.dsp.focus({ direction = "down" }))
-- hl.bind("SUPER + K", hl.dsp.focus({ direction = "down" })) -- your own bind makes it; Save can't remove that
""")
