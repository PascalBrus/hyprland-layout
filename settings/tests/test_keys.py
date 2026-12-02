import pytest

from keys import ComboError, parse


def test_a_typed_combo_comes_back_in_the_one_spelling():
    assert parse("super + h") == "SUPER + H"


@pytest.mark.parametrize("typed, want", [
    ("SUPER+H", "SUPER + H"),
    ("  SUPER  +  h ", "SUPER + H"),
    ("shift + super + 1", "SUPER + SHIFT + 1"),
    ("ALT + SHIFT + CTRL + SUPER + L", "SUPER + CTRL + ALT + SHIFT + L"),
    ("MOD4 + H", "SUPER + H"),
    ("WIN + LOGO + J", None),  # two names for one modifier
    ("META + H", "SUPER + H"),
    ("CONTROL + H", "CTRL + H"),
    ("MOD1 + H", "ALT + H"),
    ("H", "H"),
])
def test_modifiers_take_one_name_and_one_order(typed, want):
    if want is None:
        with pytest.raises(ComboError, match="twice"):
            parse(typed)
    else:
        assert parse(typed) == want


@pytest.mark.parametrize("typed, want", [
    ("SUPER + return", "SUPER + Return"),
    ("SUPER + RETURN", "SUPER + Return"),
    ("SUPER + f1", "SUPER + F1"),
    ("SUPER + left", "SUPER + Left"),
    ("SUPER + space", "SUPER + space"),
    ("SUPER + Exclam", "SUPER + exclam"),
])
def test_named_keys_take_their_keysym_spelling(typed, want):
    assert parse(typed) == want


@pytest.mark.parametrize("typed, want", [
    ("SUPER + mouse:272", "SUPER + mouse:272"),
    ("super + MOUSE:273", "SUPER + mouse:273"),
    ("SUPER + mouse_down", "SUPER + mouse_down"),
    ("SUPER + code:43", "SUPER + code:43"),
])
def test_mouse_buttons_and_keycodes(typed, want):
    assert parse(typed) == want


@pytest.mark.parametrize("typed, error", [
    ("", "Type a combo"),
    ("   ", "Type a combo"),
    ("SUPER +", "empty part"),
    ("SUPER + + H", "empty part"),
    ("SUPER", "needs a key"),
    ("SUPER + SHIFT", "needs a key"),
    ("SUPER + H + J", "two keys: H and J"),
    ("SUPER + SUPER + H", "SUPER twice"),
    ("SUPER + nosuchkey", "unknown key 'nosuchkey'"),
    ("SUPER + mouse:12", "mouse buttons start at mouse:272"),
    ("SUPER + mouse:x", "mouse buttons start at mouse:272"),
    ("SUPER + code:x", "code:<number>"),
])
def test_what_a_typed_combo_can_get_wrong(typed, error):
    with pytest.raises(ComboError, match=error):
        parse(typed)


def test_a_mouse_target_takes_only_a_mouse_button():
    assert parse("SUPER + mouse:272", mouse=True) == "SUPER + mouse:272"
    with pytest.raises(ComboError, match="needs a mouse button"):
        parse("SUPER + H", mouse=True)
    with pytest.raises(ComboError, match="needs a mouse button"):
        parse("SUPER + mouse_down", mouse=True)
