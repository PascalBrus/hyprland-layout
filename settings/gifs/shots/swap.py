"""App GIF for Swap by direction, shared by binds.swap and wrap.swap: the
focused window swaps with the one focus would go to, and focus stays on it.
Past the Chain's end it loops. Loops: the swaps are undone in reverse."""
import timeline as tl
from model import WS
from timeline import Space, already_open, caption, hold, retile, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS()  # 1 Master, 2 Left, 3 4 the Stack
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3, 4), focus=2, badges="BACD")


def swap(d, code):
    caption("Swap by direction", "", code)
    hold(0.25)
    other = ws.in_direction(2, d, True)
    ws.slot_swap(2, other)
    retile(sp, dur=0.3)
    hold(0.55)


hold(0.4)
swap("l", "wrap.swap: the Chain's start loops to its end")
swap("u", 'direction = "up"')
swap("l", 'direction = "left"')
swap("r", 'direction = "right"')
swap("d", 'direction = "down"')
swap("r", "wrap.swap: the Chain's end loops to its start")
hold(0.3)
tl.save()
