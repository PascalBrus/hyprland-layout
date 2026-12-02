"""App GIF for Step resize height (resize taller / shorter): the focused Row
gets one step taller or shorter and the zone's other Rows give way. Loops:
two steps taller, two back."""
import timeline as tl
from model import STEP, WS
from timeline import Space, already_open, at_frac, caption, hold, retile, show_tags, shown_rect, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS()  # 1 Master, 2 Left, 3 4 5 the Stack
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3, 4, 5), focus=4)


def height_tags():
    out = []
    for i in (3, 4, 5):
        x, y, w, h = shown_rect(i)
        out.append(dict(text=f"{h:.2f}", pos=at_frac(x + w / 2, y + h / 2), warn=False))
    return out


tl.tag_alpha.set(1.0)
show_tags(height_tags)


def resize(by, code):
    caption("Step resize height", "", code)
    hold(0.3)
    ws.resize_row(4, by)
    retile(sp, dur=0.3)
    hold(0.6)


hold(0.3)
resize(STEP, "resize taller: the other Rows give way")
resize(STEP, "resize taller")
resize(-STEP, "resize shorter")
resize(-STEP, "resize shorter")
hold(0.2)
tl.save()
