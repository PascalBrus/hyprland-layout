"""App GIF for Reset: the workspace's Dividers go back to the settings and
its Rows become equal. Loops: the kept sizes fade back in."""
import timeline as tl
from model import WS
from timeline import Space, already_open, caption, hold, px, retile, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS(centre_master=True)  # 1 Master, 2 Left, 3 4 5 the Stack
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3, 4, 5), focus=4)


def kept_sizes():
    """Sizes a few resizes left: wider sides, a taller middle Row."""
    ws.resize("L", 0.1)
    ws.resize_row(4, 0.2)


kept_sizes()
for i, r in ws.rects().items():
    tl.wins[i].rect.set(px(r))

caption("Reset", "", "Dividers back to the settings, Rows equal")
hold(1.2)
ws.reset()
retile(sp, dur=0.45)
hold(1.6)
for w in tl.wins.values():
    w.alpha.to(0.0, tl.T, 0.3)
hold(0.35)
kept_sizes()
for i, r in ws.rects().items():
    tl.wins[i].rect.set(px(r))
for w in tl.wins.values():
    w.alpha.to(1.0, tl.T, 0.3)
hold(0.4)
tl.save()
