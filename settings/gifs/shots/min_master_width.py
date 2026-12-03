"""App GIF for min_master_width: a drag stops when Master reaches it, and
raising it shrinks the sides to fit. Centred Master is on, as by default.
Loops: it ends where it starts."""
import timeline as tl
from model import WS
from timeline import Space, at_frac, caption, cursor, cursor_alpha, hold, mouse_drag, opened, retile, show_tags, spaces, width_tags

tl.show_keys = False
tl.text_scale = 1.7
ws = WS(centre_master=True)
sp = spaces["1"] = Space("1", ws)
sp.visible = True
opened(sp, (1, 2, 3))
tl.tag_alpha.set(1.0)
show_tags(width_tags(ws, y=0.3, names=("", "Master", ""), say_limit=False))
cursor.set(at_frac(0.5, 0.75))


def drag_left_divider(to, dur):
    at = ws.dividers()[0]
    mouse_drag(sp, at_frac(at, 0.75), [(at_frac(to, 0.75), dur)], lambda dx, dy: ws.move_left_divider(at, dx))


def min_master_width(v):
    caption("Smallest Master width", "", f"min_master_width = {v:.2f}")
    hold(0.3)
    ws.min_master = v
    retile(sp, dur=0.6)


caption("Smallest Master width", "", "min_master_width = 0.20")
cursor_alpha.to(1.0, tl.T, 0.25)
hold(0.3)
drag_left_divider(0.6, 1.1)  # Master stops at 0.20
hold(0.6)
min_master_width(0.40)  # the sides shrink to 0.30
hold(1.0)
drag_left_divider(0.25, 0.7)
hold(0.2)
min_master_width(0.20)
cursor_alpha.to(0.0, tl.T, 0.3)
hold(0.6)
tl.save()
