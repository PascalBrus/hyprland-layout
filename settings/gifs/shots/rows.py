"""App GIF for left_rows and right_rows (a mirrored pair shares one): the
same four windows on three workspaces with different Row limits: unlimited
is a Stack, 2 is two Rows, 0 removes the zone and Master takes its width.
Workspace slides cost the most bytes, so there are only three.
Loops: it ends where it starts."""
import timeline as tl
from model import WS
from timeline import Space, caption, hold, opened, spaces, switch_space

tl.show_keys = False
tl.text_scale = 1.7
LOOK = [  # workspace, caption title, code, Row limits
    ("1", "Right Row limit", 'right_rows = "unlimited"', dict(left_rows=1, right_rows=None)),
    ("2", "Left Row limit", "left_rows = 2", dict(left_rows=2)),
    ("3", "Left Row limit", "left_rows = 0", dict(left_rows=0)),
]
for n, (name, _, _, limits) in enumerate(LOOK):
    sp = spaces[name] = Space(name, WS(**limits))
    opened(sp, [10 * n + i for i in (1, 2, 3, 4)])
spaces["1"].visible = True

names = [look[0] for look in LOOK]
for k, (name, title, code, _) in enumerate(LOOK):
    caption(title, "", code)
    hold(1.3)
    switch_space(name, names[(k + 1) % len(names)])
tl.save()
