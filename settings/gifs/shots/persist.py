"""App GIF for persist: resized Dividers stay put through a config reload
with it on, and go back to the settings with it off. Centred Master is on,
as by default. Loops: it ends where it starts."""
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


def drag_left_divider(to):
    at = ws.dividers()[0]
    mouse_drag(sp, at_frac(at, 0.75), [(at_frac(to, 0.75), 0.8)], lambda dx, dy: ws.move_left_divider(at, dx))


def reload(persist):
    value = "true" if persist else "false"
    caption("Keep Divider positions", "", f"persist = {value} · Hyprland reloads")
    hold(0.6)
    ws.config_loaded(persist)
    retile(sp, dur=0.6)
    hold(1.4)


caption("Keep Divider positions", "", "persist = true")
cursor_alpha.to(1.0, tl.T, 0.25)
hold(0.3)
drag_left_divider(0.35)
cursor_alpha.to(0.0, tl.T, 0.3)
hold(0.3)
reload(persist=True)  # the Dividers stay
reload(persist=False)  # back to left_width / right_width
caption("Keep Divider positions", "", "persist = true")
hold(0.4)
tl.save()
