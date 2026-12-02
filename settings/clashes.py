"""The key clash rules (#100): what happens when a combo is bound twice.

A clash is the same modifiers and key, whatever the bind options: two combos
in the one spelling keys.parse gives clash when they are equal.

    combos, move = take(combos, lua, bind)  # a managed target's combo moves
    combos = undo(combos, move)             # the Undo toast: both sides back

`combos` is Bind target Lua -> tuple of Bind, as the Model holds them.
"""

import re
from dataclasses import dataclass

from keys import Bind, ComboError, parse


@dataclass(frozen=True)
class Move:
    """A combo `take` moved from `taken_from` to `to`; `index` was its place there."""
    combo: str
    to: str
    taken_from: str
    bind: Bind
    index: int


def take(combos: dict, lua: str, bind: Bind) -> tuple[dict, Move | None]:
    """Add `bind` to `lua`. Another target holding the combo loses it: the Move says which."""
    out = dict(combos)
    move = None
    for other, binds in combos.items():
        for index, b in enumerate(binds):
            if other != lua and b.combo == bind.combo:
                move = Move(bind.combo, lua, other, b, index)
                out[other] = binds[:index] + binds[index + 1:]
                break
        if move:
            break
    out[lua] = out.get(lua, ()) + (bind,)
    return {k: v for k, v in out.items() if v}, move


def undo(combos: dict, move: Move) -> dict:
    """Undo a Move: the new target loses the combo and the old one gets it back, in its place."""
    out = dict(combos)
    out[move.to] = tuple(b for b in out.get(move.to, ()) if b.combo != move.combo)
    old = out.get(move.taken_from, ())
    if all(b.combo != move.combo for b in old):
        out[move.taken_from] = old[:move.index] + (move.bind,) + old[move.index:]
    return {k: v for k, v in out.items() if v}


# ── binds outside the app ────────────────────────────────────────────────

@dataclass(frozen=True)
class Other:
    """Another bind on a combo: what it runs, and its file:line when known.

    hyprctl knows only the dispatcher's name (exec_cmd, not the command) and
    no file; the import of the user's files can give both.
    """
    what: str
    where: str | None = None


# Hyprland's modifier mask bits (HL/src/devices/IKeyboard.hpp), in the order
# keys.parse writes them.
_MASKS = (("SUPER", 64), ("CTRL", 4), ("ALT", 8), ("SHIFT", 1), ("CAPS", 2), ("MOD2", 16), ("MOD3", 32),
          ("MOD5", 128))


def live_combo(entry: dict) -> str | None:
    """A bind's combo as Hyprland reports it, in the one spelling keys.parse gives, or None.

    `entry`: one bind of `hyprctl binds -j` (numbers) or of the text form
    (the same fields as strings).
    """
    try:
        mask, keycode = int(entry.get("modmask") or 0), int(entry.get("keycode") or 0)
        key = f"code:{keycode}" if keycode else entry.get("key", "")
        return parse(" + ".join([*(name for name, bit in _MASKS if mask & bit), key]))
    except (ValueError, ComboError):
        return None


def _what(entry: dict) -> str:
    if entry.get("has_description") and entry.get("description"):
        return entry["description"]
    dispatcher = entry.get("dispatcher", "")
    if m := re.fullmatch(r"HL\.Dispatcher\((.*)\)", dispatcher):
        return m[1]
    if dispatcher.startswith("function"):
        return "a Lua function"
    return dispatcher


def outside(live: list, own) -> dict:
    """The binds outside the app: combo -> [Other], from `hyprctl binds -j`.

    `own`: the combos the loaded Settings file binds. It loads last, so the
    last live bind on each of them is the app's own and is left out. Binds
    in a submap and catch-alls never clash. A reserved (dont_inhibit) bind
    is like any other.
    """
    by_combo = {}
    for entry in live:
        combo = live_combo(entry)
        if entry.get("submap") or entry.get("catch_all") or combo is None:
            continue
        by_combo.setdefault(combo, []).append(Other(_what(entry)))
    for combo in set(own):
        if combo in by_combo:
            by_combo[combo].pop()
    return {combo: others for combo, others in by_combo.items() if others}


# ── the double-bind warning ──────────────────────────────────────────────

def doubles(binds: dict, outside: dict, label) -> dict:
    """The chips with a double-bind warning: (target Lua, combo) -> [Other], in binds' order.

    binds: Bind target Lua -> [Bind], unsaved edits included (Model.binds).
    outside: combo -> [Other], the binds outside the app (outside(), or
    the import's). label: a target's Lua -> its label, to name another
    managed target holding the same combo, as an import can find it.
    """
    found = {}
    for lua, combos in binds.items():
        for b in combos:
            others = [Other(label(o)) for o, oc in binds.items()
                      if o != lua and any(x.combo == b.combo for x in oc)]
            others += outside.get(b.combo, [])
            if others:
                found[(lua, b.combo)] = others
    return found


def warning(others: list) -> str:
    """The chip's warning: what else the combo runs, with file:line when known."""
    named = [f"{o.what} ({o.where})" if o.where else o.what for o in others]
    return "Also bound to " + " and to ".join(named) + ("; both run" if len(named) == 1 else "; all run")
