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


# ── Record mode ──────────────────────────────────────────────────────────

from keys import CANCEL, recorded  # noqa: E402

# GDK modifier bits, as a key event's modifier state carries them.
SHIFT, LOCK, CTRL, ALT = 1 << 0, 1 << 1, 1 << 2, 1 << 3
SUPER, HYPER, META = 1 << 26, 1 << 27, 1 << 28


@pytest.mark.parametrize("mask, base, want", [
    # The key is named by its unshifted name on the first layout: SHIFT + 1
    # arrives as exclam, but Hyprland binds it as 1.
    (SUPER | SHIFT, "1", "SUPER + SHIFT + 1"),
    (SUPER | SHIFT, "minus", "SUPER + SHIFT + minus"),
    (SUPER, "bracketleft", "SUPER + bracketleft"),
    (CTRL | ALT, "grave", "CTRL + ALT + grave"),
    (SUPER | ALT, "l", "SUPER + ALT + L"),
    (SUPER, "Return", "SUPER + Return"),
    (0, "F5", "F5"),
])
def test_a_recorded_key_is_named_from_its_base_layout_key(mask, base, want):
    assert recorded(mask, base) == want


def test_recorded_modifiers_take_the_one_order():
    every = SHIFT | ALT | CTRL | SUPER
    assert recorded(every, "h") == "SUPER + CTRL + ALT + SHIFT + H"


def test_super_reported_as_meta_or_hyper_is_super_once():
    assert recorded(SUPER | META, "h") == "SUPER + H"
    assert recorded(META, "h") == "SUPER + H"
    assert recorded(HYPER, "h") == "SUPER + H"


def test_caps_lock_being_on_is_not_part_of_the_combo():
    assert recorded(LOCK | SUPER, "h") == "SUPER + H"


@pytest.mark.parametrize("base", ["Super_L", "Shift_R", "Control_L", "Alt_L", "Caps_Lock", "ISO_Level3_Shift"])
def test_a_modifier_key_alone_keeps_the_field_recording(base):
    assert recorded(SUPER, base) is None


def test_escape_alone_cancels_but_escape_with_modifiers_is_a_combo():
    assert recorded(0, "Escape") is CANCEL
    assert recorded(LOCK, "Escape") is CANCEL
    assert recorded(SUPER, "Escape") == "SUPER + Escape"


from keys import clicked  # noqa: E402


@pytest.mark.parametrize("mask, button, want", [
    # GDK numbers buttons 1 left, 2 middle, 3 right, and from 8 on the rest
    # after the old 4-7 scroll ones (gdk/wayland/gdkseat-wayland.c: code -
    # (BTN_LEFT - 1) + 4), so BTN_SIDE (275) is 8 and BTN_EXTRA (276) is 9;
    # Hyprland binds the Linux codes.
    (SUPER, 1, "SUPER + mouse:272"),
    (SUPER, 3, "SUPER + mouse:273"),
    (ALT, 2, "ALT + mouse:274"),
    (SUPER | SHIFT, 8, "SUPER + SHIFT + mouse:275"),
    (SUPER, 9, "SUPER + mouse:276"),
])
def test_a_recorded_click_is_named_by_its_linux_button_code(mask, button, want):
    assert clicked(mask, button) == want


def test_a_click_without_modifiers_is_not_recorded():
    # A plain click is how the window is used, and a bind on it would take every click.
    assert clicked(0, 1) is None
    assert clicked(LOCK, 1) is None


def test_the_scroll_buttons_are_not_clicks():
    assert clicked(SUPER, 4) is None
    assert clicked(SUPER, 7) is None
