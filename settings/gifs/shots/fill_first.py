"""App GIF for fill_first: after Master, new windows fill the first side's
Rows, then the other side's. Both Row limits are 2 here, so each side fills
in turn; numbered badges show the order. The five windows open with "left",
then move to where "right" puts them. Loops: it ends empty, as it starts."""
import timeline as tl
from model import WS
from timeline import Space, caption, hold, open_win, retile, spaces

tl.show_keys = False
tl.text_scale = 1.7
IDS = (1, 2, 3, 4, 5)
sp = spaces["1"] = Space("1", WS(left_rows=2, right_rows=2, fill_first="left"))
sp.visible = True

caption("Fill first", "", 'fill_first = "left"')
hold(0.3)
for n, i in enumerate(IDS, 1):
    open_win(sp, i, badge=str(n))
    hold(0.35)
hold(0.9)

caption("Fill first", "", 'fill_first = "right"')
hold(0.3)
sp.model = WS(left_rows=2, right_rows=2, fill_first="right")
for i in IDS:  # the same windows, as "right" would have placed them
    sp.model.add(i)
retile(sp, dur=0.5)
tl.set_focus(None)
hold(2.0)

for i in IDS:  # all close at once
    w = tl.wins[i]
    w.alpha.to(0.0, tl.T, 0.3)
    w.scale.to(0.9, tl.T, 0.3)
    w.gone_at = tl.T + 0.35
hold(0.5)
tl.save()
