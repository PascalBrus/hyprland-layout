"""The key clash rules (#100): what happens when a combo is bound twice.

A clash is the same modifiers and key, whatever the bind options: two combos
in the one spelling keys.parse gives clash when they are equal.

    combos, move = take(combos, lua, bind)  # a managed target's combo moves
    combos = undo(combos, move)             # the Undo toast: both sides back

`combos` is Bind target Lua -> tuple of Bind, as the Model holds them.
"""

from dataclasses import dataclass

from keys import Bind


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
