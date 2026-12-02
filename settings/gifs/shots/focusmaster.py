"""App GIF for Focus Master (focusmaster [auto|master|previous]): focus goes
to Master; on Master it goes to the first window after it in Fill order,
stays (master), or goes back where it came from (previous). Loops: the
last step goes back to the window the first one left."""
import timeline as tl
from model import WS
from timeline import Space, already_open, caption, hold, set_focus, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS()  # 1 Master, 2 Left, 3 4 the Stack
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3, 4), focus=4)


def focusmaster(label, code, mode):
    caption(label, "", code)
    hold(0.3)
    to = ws.focus_master(tl.focused, mode)
    if to is not None:
        set_focus(to)
    hold(0.75)


hold(0.3)
focusmaster("Focus Master, back from Master", "focusmaster previous: to Master", "previous")
focusmaster("Focus Master", "on Master: the first window after it", "auto")
focusmaster("Focus Master", "focusmaster: to Master", "auto")
focusmaster("Focus Master, stay on Master", "focusmaster master: on Master, stays", "master")
focusmaster("Focus Master, back from Master", "on Master: back where previous came from", "previous")
hold(0.2)
tl.save()
