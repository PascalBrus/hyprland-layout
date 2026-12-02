"""App GIF for focus by direction: Focus left or right, Focus up or down and
Chain focus share it, as do binds.focus and wrap.focus. Left and right walk
the Chain, up and down a side zone's Rows, and both loop at the ends. Loops:
focus ends where it starts, on Left."""
import timeline as tl
from model import WS
from timeline import Space, already_open, caption, hold, set_focus, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS()  # 1 Master, 2 Left, 3 4 5 the Stack: Chain 2, 1, 3, 4, 5
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3, 4, 5), focus=2)


def focus(d, wrap=True):
    to = ws.in_direction(tl.focused, d, wrap)
    assert to is not None, (tl.focused, d)
    set_focus(to)
    hold(0.6)


caption("Focus left or right", "", 'direction = "right"')
hold(0.6)
focus("r")  # Master
focus("r")  # the Stack's top Row
caption("Focus up or down", "", 'direction = "down"')
hold(0.2)
focus("d")
focus("d")
caption("Focus up or down", "", "wrap.focus: the bottom Row loops to the top")
hold(0.2)
focus("d")
caption("Focus up or down", "", "wrap.focus: the top Row loops to the bottom")
hold(0.2)
focus("u")
caption("Focus left or right", "", "wrap.focus: the Chain's end loops to its start")
hold(0.2)
focus("r")  # Left
hold(0.2)
tl.save()
