"""App GIF for Drag a window (window.drag()): a drop onto another window
swaps the two, onto the bottom quarter of a zone adds a Row there, and into
an empty zone moves the window in. A highlight shows where it lands. Loops:
the third drop puts every window back."""
import timeline as tl
from model import WS
from timeline import Space, already_open, at_frac, caption, cursor, cursor_alpha, dnd, hold, move_cursor, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS(left_width=0.2, right_width=0.2)  # 1 Master, 2 Left (one Row), 3 4 the Stack
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3, 4), focus=2)
HOME = at_frac(0.1, 0.35)  # on A, in Left
cursor.set(HOME)
cursor_alpha.set(1.0)

caption("Drag a window", "", "onto a zone's bottom quarter: a new Row")
hold(0.3)
dnd(sp, 2, [HOME, (at_frac(0.9, 0.93), 0.45)], settle=0.3)
hold(0.15)
caption("Drag a window", "", "into an empty zone")
dnd(sp, 4, [at_frac(0.9, 0.5), (at_frac(0.1, 0.5), 0.45)], settle=0.3)
hold(0.15)
caption("Drag a window", "", "onto another window: they swap")
dnd(sp, 2, [at_frac(0.9, 0.83), (at_frac(0.1, 0.35), 0.45)], settle=0.3)
hold(0.3)
tl.save()
