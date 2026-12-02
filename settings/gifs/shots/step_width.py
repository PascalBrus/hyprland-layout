"""App GIF for Step resize width (resize wider / narrower): the focused zone
gets one step wider or narrower. With Centred Master, on by default, both
sides change together. Loops: two steps wider, two back."""
import timeline as tl
from model import STEP, WS
from timeline import Space, already_open, at_frac, caption, hold, retile, show_tags, shown_rect, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS(centre_master=True)  # 1 Master, 2 Left, 3 4 the Stack
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3, 4), focus=2)


def width_tags():
    out = []
    for i in (2, 1, 3):
        x, _, w, _ = shown_rect(i)
        out.append(dict(text=f"{w:.2f}", pos=at_frac(x + w / 2, 0.3), warn=False))
    return out


tl.tag_alpha.set(1.0)
show_tags(width_tags)


def resize(by, code):
    caption("Step resize width", "", code)
    hold(0.3)
    ws.resize("L", by)
    retile(sp, dur=0.3)
    hold(0.6)


hold(0.3)
resize(STEP, "resize wider: Centred Master widens both sides")
resize(STEP, "resize wider")
resize(-STEP, "resize narrower")
resize(-STEP, "resize narrower")
hold(0.2)
tl.save()
