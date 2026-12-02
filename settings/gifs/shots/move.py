"""App GIF for Move by direction, shared by Chain move and wrap.move: the
focused window steps along the Chain and through a side zone's Rows. It
moves into room where there is some, leaving a Hole, and swaps only where
there is none. Past the Chain's end it comes in at the other end. Loops:
every move is undone."""
import timeline as tl
from model import WS
from timeline import Space, already_open, caption, hold, retile, spaces

tl.show_keys = False
tl.text_scale = 1.7
ws = WS()  # 1 Master, 2 Left (one Row), 3 4 the Stack
sp = spaces["1"] = Space("1", ws)
sp.visible = True
already_open(sp, (1, 2, 3, 4), focus=2, badges="BACD")


def move(d, code):
    caption("Move by direction", "", code)
    hold(0.2)
    assert ws.move(2, d, True), d
    retile(sp, dur=0.3)
    hold(0.55)


hold(0.3)
move("r", 'direction = "right": swaps with Master')
move("r", "into the Stack's top, leaving a Hole")
move("l", "back into the Hole")
move("l", "Left is full: swaps")
move("l", "wrap.move: in at the Chain's other end")
move("u", 'direction = "up"')
move("d", 'direction = "down"')
move("r", "wrap.move: in at the Chain's start")
hold(0.3)
tl.save()
