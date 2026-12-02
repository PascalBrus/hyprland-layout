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
    assert option_value({"option": "plugin:threecol:wrap.focus", "bool": False, "set": True}) is False
    assert option_value(None) is None  # "no such option" isn't JSON: the build lacks it
