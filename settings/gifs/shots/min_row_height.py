"""App GIF for min_row_height: dragging a Row edge stops when a Row reaches
it, and raising it lifts Rows already shorter. Loops: it ends where it
starts."""
import timeline as tl
from model import WS
from timeline import Space, at_frac, caption, cursor, cursor_alpha, hold, mouse_drag, opened, retile, row_tags, show_tags, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS()
sp = spaces["1"] = Space("1", ws)
sp.visible = True
opened(sp, (1, 2, 3, 4))  # 3 and 4 share the Right Stack
tl.tag_alpha.set(1.0)
show_tags(row_tags(ws, "R", say_limit=False))
cursor.set(at_frac(0.6, 0.5))
X = 0.83  # the drag's x, in the Right Stack


def drag_top_edge(to, dur):
    at = ws.heights("R")
    mouse_drag(sp, at_frac(X, at[0]), [(at_frac(X, to), dur)], lambda dx, dy: ws.move_edge("R", at, 1, dy))


def min_row_height(v):
    caption("Smallest Row height", "", f"min_row_height = {v:.2f}")
    hold(0.3)
    ws.min_row = v
    retile(sp, dur=0.6)


caption("Smallest Row height", "", "min_row_height = 0.10")
cursor_alpha.to(1.0, tl.T, 0.25)
hold(0.3)
drag_top_edge(0.0, 1.0)  # the top Row stops at 0.10
hold(0.6)
min_row_height(0.25)  # and grows to 0.25
hold(1.0)
drag_top_edge(0.5, 0.7)
hold(0.2)
min_row_height(0.10)
cursor_alpha.to(0.0, tl.T, 0.3)
hold(0.6)
tl.save()
