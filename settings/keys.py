"""Combo naming: a combo as the user types it, in the one spelling the
Settings file writes.

    parse("shift + super + h")              # "SUPER + SHIFT + H"
    parse("SUPER + mouse:272", mouse=True)  # a drag / resize combo
    recorded(SUPER | SHIFT, "1")            # "SUPER + SHIFT + 1": a combo pressed in Record mode
    Bind("SUPER + H", {"repeating": True})  # a combo with its bind options

parse raises ComboError, whose message the app shows, for a combo hl.bind
would refuse or misread. hl.unbind matches its key string against what
hl.bind was given ignoring case and spaces, but not the modifier names (MOD4
isn't SUPER) or their order (key_string; checked live on 0.57.2), so every
combo is written one way: each modifier by one name in one order, then the
key by its xkb keysym name (single letters upper case, as in
examples/binds.lua).
"""

import ctypes
import ctypes.util
import re
from dataclasses import dataclass, field

# Hyprland's modifier names (HL/src/keybinds/Resolver.cpp), each with the
# one name written for it, in the order written.
MODIFIERS = {
    "SUPER": "SUPER", "WIN": "SUPER", "LOGO": "SUPER", "MOD4": "SUPER", "META": "SUPER",
    "CTRL": "CTRL", "CONTROL": "CTRL",
    "ALT": "ALT", "MOD1": "ALT",
    "SHIFT": "SHIFT",
    "CAPS": "CAPS",
    "MOD2": "MOD2",
    "MOD3": "MOD3",
    "MOD5": "MOD5",
}
ORDER = ("SUPER", "CTRL", "ALT", "SHIFT", "CAPS", "MOD2", "MOD3", "MOD5")

# The first mouse button's Linux code (BTN_LEFT).
FIRST_BUTTON = 272
WHEEL = ("mouse_up", "mouse_down", "mouse_left", "mouse_right")


class ComboError(ValueError):
    pass


@dataclass(frozen=True)
class Bind:
    """One combo of a Bind target, with its bind options.

    options: the switches (SWITCHES) that are on, a "description", and any
    other option kept as it was read (long_press, transparent, …).
    """
    combo: str  # in the one spelling parse gives
    options: dict = field(default_factory=dict)


# The bind options the app gives a switch, in the order they are written;
# mouse is fixed by the target and shown, never switched.
SWITCHES = ("repeating", "locked", "release", "non_consuming")
FIXED = ("mouse",)
DESCRIPTION = "description"


def parse(text: str, mouse: bool = False) -> str:
    """The combo `text` in the one spelling. `mouse`: the target needs a mouse button."""
    if not text.strip():
        raise ComboError("Type a combo, e.g. SUPER + H")
    parts = [p.strip() for p in text.split("+")]
    if any(not p for p in parts):
        raise ComboError(f"{text.strip()!r} has an empty part; join keys with a single +")
    mods, keys = [], []
    for part in parts:
        mod = MODIFIERS.get(part.upper())
        if mod is None:
            keys.append(part)
        elif mod in mods:
            raise ComboError(f"{mod} twice")
        else:
            mods.append(mod)
    if not keys:
        raise ComboError("A combo needs a key after its modifiers, e.g. SUPER + H")
    if len(keys) > 1:
        raise ComboError(f"A combo has one key, not two keys: {keys[0]} and {keys[1]}")
    key = _key(keys[0])
    if mouse and not key.startswith("mouse:"):
        raise ComboError(f"This target needs a mouse button, e.g. SUPER + mouse:{FIRST_BUTTON}")
    return " + ".join([*sorted(mods, key=ORDER.index), key])


def _key(name: str) -> str:
    low = name.lower()
    if low.startswith("mouse:"):
        number = low[len("mouse:"):]
        if not (number.isdigit() and int(number) >= FIRST_BUTTON):
            raise ComboError(f"mouse buttons start at mouse:{FIRST_BUTTON} (left), not {name}")
        return f"mouse:{int(number)}"
    if low in WHEEL:
        return low
    if low.startswith("code:"):
        if not low[len("code:"):].isdigit():
            raise ComboError(f"A keycode is code:<number>, not {name}")
        return low
    found = _keysym_name(name)
    if found is None:
        raise ComboError(f"unknown key {name!r}")
    return found.upper() if re.fullmatch(r"[a-z]", found) else found


# ── Record mode ──────────────────────────────────────────────────────────

# GDK's modifier bits (GdkModifierType), each with the one name written for
# it. Super can arrive as SUPER, HYPER or META, depending on the keymap;
# Hyprland has one SUPER. Caps Lock (LOCK) being on is a state, not part of
# a combo, and GDK doesn't report NumLock.
_GDK_MODIFIERS = (
    (1 << 26 | 1 << 27 | 1 << 28, "SUPER"),
    (1 << 2, "CTRL"),
    (1 << 3, "ALT"),
    (1 << 0, "SHIFT"),
)

# Keys that only modify: while one of these is pressed, the combo isn't done.
MODIFIER_KEYS = {
    "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Meta_L", "Meta_R",
    "Super_L", "Super_R", "Hyper_L", "Hyper_R", "Caps_Lock", "Shift_Lock", "Num_Lock",
    "ISO_Level3_Shift", "ISO_Level5_Shift", "ISO_Level3_Latch", "ISO_Level5_Latch", "Mode_switch",
}

CANCEL = "cancel"  # recorded(): Esc pressed on its own; recording stops with no combo


def _modifier_names(mask: int) -> list[str]:
    return [name for bits, name in _GDK_MODIFIERS if mask & bits]


def recorded(mask: int, base: str) -> str | None:
    """The combo a key press in Record mode makes, in the one spelling.

    mask: the press's GDK modifier state. base: the key's keysym name on the
    first layout with no modifiers applied (gdk_display_translate_key with
    state 0 and group 0), which is how Hyprland matches a bind, so SHIFT + 1
    is `1`, not `exclam`. None while only modifier keys are down; CANCEL for
    Esc on its own.
    """
    if base in MODIFIER_KEYS:
        return None
    mods = _modifier_names(mask)
    if base == "Escape" and not mods:
        return CANCEL
    return parse(" + ".join([*mods, base]))


# GDK's button numbers for BTN_LEFT, BTN_MIDDLE and BTN_RIGHT. Every other
# button goes after the old 4-7 scroll ones: its Linux code - (BTN_LEFT - 1)
# + 4 (gdk/wayland/gdkseat-wayland.c), so BTN_SIDE (275) is 8.
_GDK_BUTTONS = {1: FIRST_BUTTON, 2: FIRST_BUTTON + 2, 3: FIRST_BUTTON + 1}
_GDK_OTHER_BUTTONS = 8
_GDK_TO_CODE = FIRST_BUTTON - 1 - 4


def clicked(mask: int, button: int) -> str | None:
    """The combo a click in Record mode makes for a mouse target, or None.

    A click needs a modifier: a bind on a plain click would take every click.
    """
    mods = _modifier_names(mask)
    if button in _GDK_BUTTONS:
        code = _GDK_BUTTONS[button]
    elif button >= _GDK_OTHER_BUTTONS:
        code = button + _GDK_TO_CODE
    else:
        return None
    if not mods or code < FIRST_BUTTON:
        return None
    return parse(" + ".join([*mods, f"mouse:{code}"]), mouse=True)


# ── xkbcommon ────────────────────────────────────────────────────────────

_CASE_INSENSITIVE = 1  # XKB_KEYSYM_CASE_INSENSITIVE
_NO_SYMBOL = 0


def _load():
    path = ctypes.util.find_library("xkbcommon")
    if path is None:
        return None
    try:
        lib = ctypes.CDLL(path)
    except OSError:
        return None
    lib.xkb_keysym_from_name.argtypes = [ctypes.c_char_p, ctypes.c_int]
    lib.xkb_keysym_from_name.restype = ctypes.c_uint32
    lib.xkb_keysym_get_name.argtypes = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t]
    lib.xkb_keysym_get_name.restype = ctypes.c_int
    return lib


_XKB = _load()


def _keysym_name(name: str) -> str | None:
    """The keysym's own name, looked up as Hyprland does (any case), or None.

    Without libxkbcommon the name is taken as typed.
    """
    if _XKB is None:
        return name
    sym = _XKB.xkb_keysym_from_name(name.encode(), _CASE_INSENSITIVE)
    if sym == _NO_SYMBOL:
        return None
    buf = ctypes.create_string_buffer(64)
    if _XKB.xkb_keysym_get_name(sym, buf, len(buf)) < 0:
        return None
    return buf.value.decode()


def key_string(text: str) -> str:
    """A key string as hl.unbind matches it: case and spaces ignored, but
    not the modifier names (MOD4 isn't SUPER) or their order."""
    return "".join(text.split()).upper()
