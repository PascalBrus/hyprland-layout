"""App GIF for step: each Step resize of the focused Left window changes its
width by the step, then a larger step makes larger jumps. Centred Master is
on, as by default, so both sides change. Loops: it ends where it starts."""
import timeline as tl
from model import WS
from timeline import Space, caption, hold, opened, retile, set_focus, show_tags, spaces, width_tags

tl.show_keys = False
tl.text_scale = 1.7
ws = WS(centre_master=True)
sp = spaces["1"] = Space("1", ws)
sp.visible = True
opened(sp, (1, 2, 3))
set_focus(2)
tl.tag_alpha.set(1.0)
show_tags(width_tags(ws, y=0.3, names=("", "Master", ""), say_limit=False))


def presses(n, wider):
    for _ in range(n):
        ws.resize("L", ws.step if wider else -ws.step)
        retile(sp, dur=0.25)
        hold(0.55)


def step(v):
    caption("Resize step", "", f"step = {v:.2f}")
    ws.step = v
    hold(0.5)


caption("Resize step", "", "step = 0.05")
hold(0.5)
presses(2, wider=True)  # 0.25 -> 0.35
step(0.10)
presses(2, wider=False)  # 0.35 -> 0.15
presses(1, wider=True)  # back to 0.25
step(0.05)
tl.save()
