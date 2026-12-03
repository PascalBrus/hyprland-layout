from pathlib import Path

from errors import listed, places, sort

SETTINGS = Path("/home/me/.config/hypr/threecol-settings.lua")


def test_no_errors_is_a_list_of_one_empty_string():
    assert listed([""]) == []
    assert listed(["", "a.lua:1: bad"]) == ["a.lua:1: bad"]


def test_no_answer_is_no_errors():
    assert listed(None) == []
    assert listed({"error": "x"}) == []


# As Hyprland 0.57.2 lists them (probed live for #114): Lua cuts a long path to "...<its end>".
UNKNOWN_KEY = f"{SETTINGS}:12: unknown config key 'plugin.threecol.bogus'"
RUNTIME = 'require("threecol-settings"): ...nfig/hypr/threecol-settings.lua:30: attempt to call a nil value'
SYNTAX = [f"require(\"threecol-settings\"): error loading module 'threecol-settings' from file '{SETTINGS}':",
          "...nfig/hypr/threecol-settings.lua:41: ')' expected (to close '(' at line 40) near <eof>"]
MINE = "/home/me/.config/hypr/hyprland.lua:22: unknown config key 'general.nonsense'"
MY_BINDS = 'require("binds"): .../me/.config/hypr/binds.lua:3: attempt to call a nil value'


def test_errors_from_the_settings_file_are_the_saves():
    found = sort([], [UNKNOWN_KEY, RUNTIME, MINE], SETTINGS)

    assert found.settings_file == (UNKNOWN_KEY, RUNTIME)
    assert found.lines == (12, 30)


def test_a_syntax_error_names_the_file_twice_and_one_line():
    found = sort([], SYNTAX, SETTINGS)

    assert found.settings_file == tuple(SYNTAX)
    assert found.lines == (41,)


def test_new_errors_elsewhere_and_old_ones():
    found = sort([MINE], [MINE, MY_BINDS], SETTINGS)

    assert found.settings_file == ()
    assert found.elsewhere == (MY_BINDS,)
    assert found.old == (MINE,)


def test_an_error_the_settings_file_still_has_after_save_is_still_the_saves():
    # Save wrote the whole file: whatever it holds now came from that Save.
    assert sort([UNKNOWN_KEY], [UNKNOWN_KEY], SETTINGS).settings_file == (UNKNOWN_KEY,)


def test_another_file_ending_in_the_same_name_is_elsewhere():
    other = "/home/me/old-threecol-settings.lua:4: unknown config key 'x'"

    assert sort([], [other], SETTINGS).elsewhere == (other,)


def test_no_errors_after_save():
    found = sort([MINE], [], SETTINGS)

    assert (found.settings_file, found.elsewhere, found.old, found.lines) == ((), (), (), ())


def test_places_are_file_and_line_as_hyprland_wrote_them():
    assert places([MINE, MY_BINDS, "no place here"]) == [
        "/home/me/.config/hypr/hyprland.lua:22", ".../me/.config/hypr/binds.lua:3", "no place here"]


def test_the_banners_say_how_many_errors_and_where():
    path = Path("/home/me/.config/hypr/threecol-settings.lua")
    found = sort([], [f"{path}:3: bad", f"{path}:9: worse", MY_BINDS], path)

    assert found.red() == "Save caused 2 errors in the Settings file (lines 3, 9)"
    assert found.yellow() == "New errors in your config since Save: .../me/.config/hypr/binds.lua:3"
