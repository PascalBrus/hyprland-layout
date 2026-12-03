from hypr import Layouts, option_value

RULES = [
    {"workspaceString": "2", "enabled": True, "layout": "threecol"},
    {"workspaceString": "3", "enabled": True},
    {"workspaceString": "name:web", "layout": "threecol"},
    {"workspaceString": "name:web", "layout": "master"},
]
LIVE = [
    {"id": 4, "name": "4", "tiledLayout": "threecol"},
    {"id": 7, "name": "notes", "tiledLayout": "dwindle"},
]


def test_a_live_workspace_uses_its_own_layout():
    layouts = Layouts("dwindle", RULES, LIVE)

    assert layouts.of("4") == "threecol"
    assert layouts.of("name:notes") == "dwindle"


def test_a_workspace_rule_with_a_layout_wins_over_the_general_layout():
    layouts = Layouts("dwindle", RULES, LIVE)

    assert layouts.of("2") == "threecol"
    assert layouts.of("name:web") == "master"  # the last rule for the string


def test_otherwise_the_general_layout():
    layouts = Layouts("threecol", RULES, LIVE)

    assert layouts.of("3") == "threecol"
    assert layouts.of("r[1-3]") == "threecol"


def test_not_threecol_only_when_known():
    assert Layouts("dwindle", RULES, LIVE).not_threecol("3")
    assert not Layouts("dwindle", RULES, LIVE).not_threecol("2")
    assert not Layouts.unknown().not_threecol("3")


def test_option_value_reads_getoption_replies():
    # As hyprctl -j getoption gives them on 0.57.2.
    assert option_value({"option": "plugin:threecol:left_width", "float": 0.300000, "set": True}) == 0.3
    assert option_value({"option": "plugin:threecol:left_rows", "int": 2, "set": True}) == 2
    assert option_value({"option": "plugin:threecol:right_rows", "int": -9223372036854775808, "set": False}) \
        == "unlimited"
    assert option_value({"option": "plugin:threecol:fill_first", "str": "left", "set": False}) == "left"
    assert option_value({"option": "plugin:threecol:wrap:focus", "bool": False, "set": True}) is False
    assert option_value(None) is None  # "no such option" isn't JSON: the build lacks it


def test_option_asks_for_a_dotted_name_with_colons(monkeypatch):
    # The plugin registers plugin:threecol:wrap:focus (src/plugin/Config.cpp);
    # the Catalogue names it wrap.focus.
    import hypr
    asked = []
    monkeypatch.setattr(hypr, "_json", lambda *args: asked.append(args) or {"bool": True})

    assert hypr.option("wrap.focus") is True
    assert hypr.option("left_rows") is True
    assert asked == [("getoption", "plugin:threecol:wrap:focus"), ("getoption", "plugin:threecol:left_rows")]


# ── Record mode ──────────────────────────────────────────────────────────

from hypr import KeyGrab  # noqa: E402


def _bind(flags, modmask, key, keycode=0):
    """One bind as `hyprctl binds` (Hyprland 0.57.2) prints it. Its -j form
    leaves out dont_inhibit, so the flags come from the text form."""
    return (f"bind\n\tflags: {flags}\n\tmodmask: {modmask}\n\tsubmap: \n\tkey: {key}\n"
            f"\tkeycode: {keycode}\n\tcatchall: false\n\tdescription: \n"
            "\tdispatcher: HL.Dispatcher(exec_cmd)\n\targ: 10\n\n")


BINDS = "".join([
    _bind("", 64, "Return"),
    _bind("locked, dont_inhibit", 72, "l"),
    _bind("dont_inhibit, mouse", 64, "mouse:274"),
    _bind("dont_inhibit", 5, "code:43", keycode=43),
    _bind("repeat", 65, "XF86AudioRaiseVolume"),
    _bind("dont_inhibit", 72, "L"),  # the same combo again
])

GRABBING = {"option": "binds:disable_keybind_grabbing", "bool": False, "set": False}
NO_RULE = {"no_shortcuts_inhibit": False}


def test_dont_inhibit_binds_are_reserved_in_the_one_spelling():
    grab = KeyGrab.from_hyprctl(BINDS, GRABBING, NO_RULE)

    assert grab.reserved == ["SUPER + ALT + L", "SUPER + mouse:274", "CTRL + SHIFT + code:43"]


def test_record_works_when_nothing_turns_the_inhibitor_off():
    assert KeyGrab.from_hyprctl(BINDS, GRABBING, NO_RULE).blocked is None


def test_disable_keybind_grabbing_blocks_record():
    on = {**GRABBING, "bool": True, "set": True}

    blocked = KeyGrab.from_hyprctl(BINDS, on, NO_RULE).blocked

    assert "binds.disable_keybind_grabbing" in blocked


def test_a_no_shortcuts_inhibit_rule_on_the_app_blocks_record():
    blocked = KeyGrab.from_hyprctl(BINDS, GRABBING, {"no_shortcuts_inhibit": True}).blocked

    assert "no_shortcuts_inhibit" in blocked


def test_outside_hyprland_nothing_is_reserved_or_blocked():
    grab = KeyGrab.from_hyprctl(None, None, None)

    assert grab.reserved == [] and grab.blocked is None


# ── events ───────────────────────────────────────────────────────────────

from hypr import events_socket, reloaded  # noqa: E402


def test_the_events_socket_is_the_instances_socket2():
    env = {"XDG_RUNTIME_DIR": "/run/user/1000", "HYPRLAND_INSTANCE_SIGNATURE": "abc_123"}

    assert events_socket(env) == "/run/user/1000/hypr/abc_123/.socket2.sock"
    assert events_socket({"XDG_RUNTIME_DIR": "/run/user/1000"}) is None


def test_a_config_reload_is_the_configreloaded_event():
    assert reloaded("configreloaded>>")
    assert reloaded("configreloaded>>\n")
    assert not reloaded("workspace>>2")
    assert not reloaded("configreloadedx>>")


# ── which threecol build runs (#101) ─────────────────────────────────────

from hypr import threecol_in, threecol_in_hyprpm  # noqa: E402


def test_threecol_is_loaded_when_the_plugin_list_names_it():
    # As hyprctl -j plugin list gives it on 0.57.2.
    assert threecol_in([{"name": "threecol", "author": "Pascal B.", "handle": "55fd14b7c060",
                         "version": "0.1.0", "description": "A three-zone tiling layout"}])
    assert not threecol_in([{"name": "hyprexpo", "version": "0.1"}])
    assert not threecol_in([])
    assert not threecol_in(None)  # no plugins, or no Hyprland: not a JSON list


def test_hyprpm_list_names_threecol():
    # As hyprpm list prints it on 0.57.2, colours and all.
    listed = ("\x1b[0m\u2192\x1b[0m Repository threecol (by PascalBrus):\n  \u2502 Plugin threecol\n"
              "  \u2514\u2500 enabled: \x1b[32mtrue\n\x1b[0m\n")
    assert threecol_in_hyprpm(listed)
    assert threecol_in_hyprpm(listed.replace("true", "false"))  # installed, only disabled
    assert not threecol_in_hyprpm(listed.replace("Plugin threecol", "Plugin hyprexpo"))
    assert not threecol_in_hyprpm("")
    assert not threecol_in_hyprpm(None)  # no hyprpm
