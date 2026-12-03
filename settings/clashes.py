"""The key clash rules (#100): what happens when a combo is bound twice.

A clash is the same modifiers and key, whatever the bind options: two combos
in the one spelling keys.parse gives clash when they are equal.

    combos, move = take(combos, lua, bind)  # a managed target's combo moves
    combos = undo(combos, move)             # the Undo toast: both sides back

`combos` is Bind target Lua -> tuple of Bind, as the Model holds them.
"""

import re
from dataclasses import dataclass

from keys import Bind, ComboError, key_string, parse


@dataclass(frozen=True)
class Taken:
    """One target `take` took the combo from: its `bind`, and `index`, its place there."""
    lua: str
    bind: Bind
    index: int


@dataclass(frozen=True)
class Move:
    """A combo `take` moved to `to` from every other target holding it (import can leave it on several)."""
    combo: str
    to: str
    taken: tuple  # of Taken, in `combos` order

    @property
    def taken_from(self) -> tuple:
        return tuple(t.lua for t in self.taken)


def take(combos: dict, lua: str, bind: Bind) -> tuple[dict, Move | None]:
    """Add `bind` to `lua`. Every other target holding the combo loses it: the Move says which."""
    out = dict(combos)
    taken = []
    for other, binds in combos.items():
        if other == lua:
            continue
        for index, b in enumerate(binds):
            if b.combo == bind.combo:
                taken.append(Taken(other, b, index))
                out[other] = binds[:index] + binds[index + 1:]
                break
    out[lua] = out.get(lua, ()) + (bind,)
    return {k: v for k, v in out.items() if v}, Move(bind.combo, lua, tuple(taken)) if taken else None


def undo(combos: dict, move: Move) -> dict:
    """Undo a Move: the new target loses the combo and each old one gets it back, in its place."""
    out = dict(combos)
    out[move.to] = tuple(b for b in out.get(move.to, ()) if b.combo != move.combo)
    for t in move.taken:
        old = out.get(t.lua, ())
        if all(b.combo != move.combo for b in old):
            out[t.lua] = old[:t.index] + (t.bind,) + old[t.index:]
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
    key: str | None = None  # as written in the user's files; None when only hyprctl knows it
    by_hand: bool = False  # Save can't remove it and it may run the same: the user must
    target: str | None = None  # the Bind target it runs, when it runs one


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


def outside(live: list, own, files=(), unbound=()) -> dict:
    """The binds outside the app: combo -> [Other], from `hyprctl binds -j` and the user's files.

    `own`: the combos the loaded Settings file binds. It loads last, so the
    last live bind on each of them is the app's own and is left out. Binds
    in a submap and catch-alls never clash. A reserved (dont_inhibit) bind
    is like any other.

    `files`: the binds lua_import found (KeyBind). A Bind target's is the
    user's own for that target, not outside; while it is live (its key isn't
    in `unbound`, the keys the loaded Settings file unbinds) it accounts for
    one live bind on its combo. Any other is outside, named with what it runs
    and its file:line, even when the Settings file unbinds its key: it was
    added after that Save, and the next Save must keep it (#100). It
    accounts for one live bind if there is one. hyprctl names the live binds
    left over.
    """
    by_combo = {}
    for entry in live:
        combo = live_combo(entry)
        if entry.get("submap") or entry.get("catch_all") or combo is None:
            continue
        by_combo.setdefault(combo, []).append(Other(_what(entry)))
    for combo in own:
        if by_combo.get(combo):
            by_combo[combo].pop()
    gone = {key_string(k) for k in unbound}
    named = {}
    for b in files:
        if b.target is not None and key_string(b.key) in gone:
            continue
        if by_combo.get(b.combo):
            by_combo[b.combo].pop(0)
        if b.target is None:
            named.setdefault(b.combo, []).append(Other(b.what, b.where, b.key, by_hand=not b.read))
    out = {}
    for combo in [*named, *by_combo]:
        others = named.get(combo, []) + by_combo.get(combo, [])
        if others:
            out[combo] = others
    return out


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


def warning(others: list, target: str | None = None) -> str:
    """The chip's warning: what else the combo runs, with file:line when known.

    Louder for a bind Save can't remove (Other.by_hand): it says so, and
    that it must be removed by hand. One that runs the chip's own `target`
    runs instead of the app's (settings_file.write leaves the combo to it).
    """
    named = [o.what + (f" as {o.key}" if o.by_hand and o.key and not _one_spelling(o.key) else "")
             + (f" ({o.where})" if o.where else "") for o in others]
    instead = target is not None and any(o.by_hand and o.target == target for o in others)
    running = len(others) + (0 if instead else 1)
    run = "it runs instead of this one" if running == 1 else "both run" if running == 2 else "all run"
    loud = [o.what for o in others if o.by_hand]
    if not loud:
        return "Also bound to " + " and to ".join(named) + "; " + run
    subject = "it" if len(others) == 1 else " or ".join(loud)
    return ("Also bound to " + " and to ".join(named) + f"; Save can't remove {subject}, so {run}: remove"
            + (" it" if len(loud) == 1 else " them") + " by hand")


def _one_spelling(key: str) -> bool:
    try:
        return key_string(key) == key_string(parse(key))
    except ComboError:
        return False


# ── what Save can't override ─────────────────────────────────────────────

def kept(outside: dict) -> tuple[set, set]:
    """What Save must not unbind, for settings_file.write: (keep_bound, keep_keys).

    keep_bound: the combos with an outside bind only hyprctl knows, whose
    spelling isn't known; keep_keys: the spellings of those in the user's files.
    """
    return ({combo for combo, others in outside.items() if any(o.key is None for o in others)},
            {o.key for others in outside.values() for o in others if o.key is not None})


def stays(files, unbind, keep_bound, keep_keys) -> dict:
    """The user's own binds for the Bind targets that Save leaves in place: combo -> [Other].

    Save unbinds the keys import found (`unbind`) and each combo the app
    binds, in the one spelling, but none that an outside bind uses
    (keep_bound, keep_keys). hl.unbind matches the key string, so a bind
    spelt MOD4, or with its modifiers in another order, that import didn't
    find stays, and runs next to the app's.
    """
    keep = {key_string(k) for k in keep_keys}
    removed = {key_string(k) for k in unbind}
    out = {}
    for b in files:
        if b.target is None:
            continue
        key = key_string(b.key)
        gone = key not in keep and b.combo not in keep_bound and (key in removed or key == key_string(b.combo))
        if not gone:
            out.setdefault(b.combo, []).append(Other(b.what, b.where, b.key, by_hand=True, target=b.target))
    return out


@dataclass(frozen=True)
class Settled:
    """What Save does around the binds it doesn't own, and what each combo warns about."""
    keep_bound: set  # for settings_file.write
    keep_keys: set
    theirs: set  # (target Lua, combo): the user's own bind makes it and stays
    others: dict  # combo -> [Other]: the outside binds and the user's that stay, for doubles


def settle(outside: dict, files, unbind) -> Settled:
    """kept(), stays() and the combos left to the user's own binds, in one."""
    keep_bound, keep_keys = kept(outside)
    left = stays(files, unbind, keep_bound, keep_keys)
    return Settled(
        keep_bound=keep_bound,
        keep_keys=keep_keys,
        theirs={(o.target, combo) for combo, others in left.items() for o in others},
        others={combo: outside.get(combo, []) + left.get(combo, []) for combo in [*outside, *left]},
    )
