from catalogue import load
from search import hits

CAT = load()


def names(found):
    return {group: [getattr(e, "name", None) or e.readme for e in entries] for group, entries in found.items()}


def test_an_empty_search_shows_every_section_with_every_entry():
    found = hits(CAT, "")

    assert list(found) == list(CAT.groups)
    assert sum(len(e) for e in found.values()) == len(CAT.settings) + len(CAT.dispatchers)


def test_matches_a_label_and_hides_the_sections_without_a_hit():
    assert names(hits(CAT, "fill first")) == {"Shape": ["fill_first"]}


def test_matches_a_setting_name():
    assert names(hits(CAT, "swap_next")) == {
        "Looping": ["wrap.swap_next"],
        "Hyprland behaviour switches": ["binds.swap_next"],
    }


def test_matches_a_description():
    assert names(hits(CAT, "one per row")) == {"Shape": ["left_rows", "right_rows"]}


def test_matches_a_bind_targets_lua():
    assert names(hits(CAT, '"swapwithmaster child"')) == {
        "Hyprland dispatchers": ['hl.dsp.layout("swapwithmaster")']}


def test_ignores_case_and_surrounding_spaces():
    assert names(hits(CAT, "  Master IN THE middle ")) == {"Shape": ["centre_master"]}


def test_no_hit_hides_every_section():
    assert hits(CAT, "zzz no such thing") == {}
