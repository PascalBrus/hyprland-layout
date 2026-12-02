"""App GIF for centre_master: on, dragging one Divider moves both, equal and
opposite; off, each moves alone; turned back on, unequal sides become equal
with Master keeping its width. Loops: it ends where it starts."""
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
show_tags(width_tags(ws, names=("Left", "Master", "Right")))
cursor.set(at_frac(0.5, 0.75))


def drag_left_divider(to):
    at = ws.dividers()[0]
    mouse_drag(sp, at_frac(at, 0.75), [(at_frac(to, 0.75), 0.8)], lambda dx, dy: ws.move_left_divider(at, dx))


def drag_right_divider(to):
    at = ws.dividers()[1]
    mouse_drag(sp, at_frac(1 - at, 0.75), [(at_frac(to, 0.75), 0.8)], lambda dx, dy: ws.move_right_divider(at, dx))


caption("Centred Master", "", "centre_master = true")
cursor_alpha.to(1.0, tl.T, 0.25)
hold(0.3)
drag_left_divider(0.35)  # both sides 0.35
hold(0.3)
caption("Centred Master", "", "centre_master = false")
ws.set_centre_master(False)
hold(0.3)
drag_right_divider(0.75)  # Right 0.25 alone
hold(0.3)
caption("Centred Master", "", "centre_master = true")
hold(0.3)
ws.set_centre_master(True)  # 0.30 each, Master keeps its width
retile(sp, dur=0.6)
hold(0.7)
drag_left_divider(0.25)
hold(0.2)
cursor_alpha.to(0.0, tl.T, 0.3)
hold(0.3)
tl.save()
