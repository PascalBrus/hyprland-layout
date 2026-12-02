"""App GIF for Swap with Master (swapwithmaster [auto|master|child]): the
focused window swaps with Master; on Master it swaps with the first window
after it in Fill order. master and child choose where focus goes after.
Loops: four swaps put both windows and focus back."""
import timeline as tl
from model import WS
from timeline import Space, already_open, caption, hold, retile, set_focus, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS()  # 1 Master, 2 Left, 3 the Stack
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3), focus=1, badges="BAC")


def swap(label, code, mode):
    caption(label, "", code)
    hold(0.3)
    set_focus(ws.swap_with_master(tl.focused, mode))
    retile(sp, dur=0.3)
    hold(0.7)


hold(0.2)
swap("Swap with Master", "on Master: with the first window after it", "auto")
swap("Swap with Master, focus the old Master", "swapwithmaster child", "child")
swap("Swap with Master", "swapwithmaster: focus stays on the window", "auto")
swap("Swap with Master, focus the new Master", "swapwithmaster master", "master")
hold(0.2)
tl.save()
