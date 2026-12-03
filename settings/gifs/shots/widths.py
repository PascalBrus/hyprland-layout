"""App GIF for left_width and right_width (a mirrored pair shares one): each
zone's width follows the setting, and Master gets the rest. Loops: it ends
where it starts. Shown with Centred Master off, as the caption says: with it
on (the default) the two widths must be equal, so only one could change."""
import timeline as tl
from model import WS
from timeline import Space, at_frac, caption, hold, open_win, retile, show_tags, shown_rect, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS(centre_master=False)
sp = spaces["1"] = Space("1", ws)
sp.visible = True
for i in (1, 2, 3, 4):
    open_win(sp, i)
for w in tl.wins.values():  # already open on the first frame
    w.alpha.set(1.0)
    w.scale.set(1.0)
    w.rect.set(w.rect.b)
tl.set_focus(None)


def width_tags():
    out = []
    for z, name in (("L", "left_width"), ("M", "Master"), ("R", "right_width")):
        i = ws.master if z == "M" else ws.win[z][0]
        x, _, w, _ = shown_rect(i)
        out.append(dict(text=f"{name} {w:.2f}", pos=at_frac(x + w / 2, 0.45), warn=False))
    return out


tl.tag_alpha.set(1.0)
show_tags(width_tags)


def setting(label, code, left, right):
    caption(label, "", code + OFF)
    hold(0.4)
    ws.lw0, ws.rw0 = left, right
    ws.reset()
    retile(sp, dur=0.6)
    hold(1.0)


OFF = ", centre_master = false"
caption("Left width", "", "left_width = 0.25" + OFF)
hold(0.8)
setting("Left width", "left_width = 0.15", 0.15, 0.25)
setting("Left width", "left_width = 0.25", 0.25, 0.25)
setting("Right width", "right_width = 0.35", 0.25, 0.35)
setting("Right width", "right_width = 0.25", 0.25, 0.25)
tl.save()
