"""App GIF for Swap with next or previous, shared by Swap with next or
previous tile (swapnext / swapprev), binds.swap_next and wrap.swap_next: the
focused window swaps with the next or previous one on the Chain, focus
staying on it, and the Chain's end loops to its start. Loops: the swaps are
undone in reverse."""
import timeline as tl
from model import WS
from timeline import Space, already_open, caption, hold, retile, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS()  # 1 Master, 2 Left, 3 the Stack: Chain 2, 1, 3
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3), focus=2, badges="BAC")


def swap(forward, code):
    caption("Swap with next or previous", "", code)
    hold(0.25)
    ws.slot_swap(2, ws.next(2, forward, True))
    retile(sp, dur=0.3)
    hold(0.6)


hold(0.4)
swap(True, "next = true")
swap(True, "next = true")
swap(True, "wrap.swap_next: the Chain's end loops to its start")
swap(False, "wrap.swap_next: the Chain's start loops to its end")
swap(False, "prev = true")
swap(False, "prev = true")
hold(0.3)
tl.save()
