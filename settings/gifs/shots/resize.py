"""App GIF for Drag resize (window.resize()): the Divider or Row edge nearest
the grabbed point follows the cursor. With Centred Master, on by default,
the other Divider mirrors it. Loops: each drag goes back where it began."""
import timeline as tl
from model import WS
from timeline import Space, already_open, at_frac, caption, cursor, cursor_alpha, hold, mouse_drag, move_cursor, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS(centre_master=True)  # 1 Master, 2 Left, 3 4 the Stack
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3, 4), focus=2)
HOME = at_frac(0.2, 0.3)  # in Left, near Left|Master
cursor.set(HOME)
cursor_alpha.set(1.0)


def divider(dx, dy):
    ws.move_left_divider(0.25, dx)


def row_edge(dx, dy):
    ws.move_edge("R", [0.5, 0.5], 1, dy)


caption("Drag resize", "", "a Divider: with Centred Master both move")
hold(0.3)
mouse_drag(sp, HOME, [(at_frac(0.32, 0.32), 0.7), (at_frac(0.12, 0.3), 0.8), (HOME, 0.5)], divider)
hold(0.2)
caption("Drag resize", "", "a Row edge: the Rows on either side follow")
mouse_drag(sp, at_frac(0.9, 0.4), [(at_frac(0.9, 0.7), 0.6), (at_frac(0.9, 0.4), 0.6)], row_edge)
hold(0.2)
move_cursor(HOME, 0.5)  # focus follows the cursor back to Left
hold(0.2)
tl.save()
