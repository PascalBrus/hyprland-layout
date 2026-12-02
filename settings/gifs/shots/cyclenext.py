"""App GIF for Next or previous tile (cyclenext / cycleprev), which
wrap.cycle_next also loops: focus walks the Chain only, skipping the
floating windows, and loops at its ends. Loops: focus ends where it starts,
on Left."""
import timeline as tl
from model import WS
from timeline import Space, already_open, caption, hold, set_focus, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS(right_rows=1)  # 1 Master, 2 Left, 3 Right; 4 finds no room and floats
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3, 4), focus=2)


def cycle(forward, code):
    caption("Next or previous tile", "", code)
    hold(0.2)
    set_focus(ws.next(tl.focused, forward, True))
    hold(0.6)


hold(0.4)
cycle(True, "cyclenext")  # Master
cycle(True, "cyclenext")  # Right
cycle(True, "wrap.cycle_next: skips floating windows, loops")  # Left
cycle(False, "cycleprev: the Chain's start loops to its end")  # Right
cycle(False, "cycleprev")  # Master
cycle(False, "cycleprev")  # Left
hold(0.3)
tl.save()
