"""App GIF for Cycle through windows (cycle_next), shared by
binds.cycle_next and wrap.cycle_next: focus walks the Cycle, the Chain and
then the floating windows, and loops back to the Chain's start. Loops:
focus ends where it starts, on Left."""
import timeline as tl
from model import WS, cycle_step
from timeline import Space, already_open, caption, hold, set_focus, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS(right_rows=1)  # 1 Master, 2 Left, 3 Right; 4 finds no room and floats
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3, 4), focus=2)
FLOATING = [4]


def cycle(forward, code):
    caption("Cycle through windows", "", code)
    hold(0.2)
    set_focus(cycle_step(ws.chain(), FLOATING, tl.focused, forward, True))
    hold(0.6)


hold(0.4)
cycle(True, "cycle_next()")  # Master
cycle(True, "cycle_next()")  # Right
cycle(True, "the Chain, then the floating windows")
cycle(True, "wrap.cycle_next: back to the Chain's start")
cycle(False, "next = false: back past the start, to the end")  # the floating window
cycle(True, "wrap.cycle_next: back to the Chain's start")
hold(0.3)
tl.save()
