"""A small Python port of threecol's core rules (src/core/Workspace.cpp),
enough for the shots in the GIF. Rects are fractions of the workspace area."""
import copy

MIN_WIDTH, MIN_MASTER, MIN_ROW, STEP = 0.10, 0.20, 0.10, 0.05
ADD_AREA = 0.25


def _fit(heights, total, lo):
    """RowHeights.cpp fit(): scaled to share `total`, none below `lo`."""
    n = len(heights)
    if n == 0:
        return []
    if n * lo > total + 1e-9:
        return [total / n] * n
    at_min = [False] * n
    while True:
        free = total - lo * sum(at_min)
        share = sum(h for h, m in zip(heights, at_min) if not m)
        out, clamped = [], False
        for h, m in zip(heights, at_min):
            out.append(lo if m else (h * free / share if share > 0 else free / at_min.count(False)))
        for k in range(n):
            if not at_min[k] and out[k] < lo - 1e-9:
                at_min[k] = clamped = True
        if not clamped:
            return out


def step(order, frm, forward, wrap):
    """Cycle.hpp step(): the one after `frm` in `order` (`forward`) or before
    it. None at an end unless `wrap`, alone, or if `frm` isn't there."""
    if frm not in order or len(order) < 2:
        return None
    k = order.index(frm) + (1 if forward else -1)
    if 0 <= k < len(order):
        return order[k]
    return (order[0] if forward else order[-1]) if wrap else None


def cycle_step(chain, floating, frm, forward, wrap):
    """Cycle.hpp cycleStep(): along the Cycle, the Chain then the floating
    windows, for cycle_next."""
    return step(list(chain) + list(floating), frm, forward, wrap)


class WS:
    def __init__(s, left_width=0.25, right_width=0.25, left_rows=1, right_rows=None, fill_first="left",
                 centre_master=False):
        s.lw0, s.rw0 = left_width, right_width
        # Off unless asked: the README shots and most core tests predate it.
        s.centre_master = centre_master
        s.rows = {"L": left_rows, "R": right_rows}  # None = unlimited (Stack)
        s.fill_first = fill_first
        s.before_master = None  # where `focusmaster previous` last came from
        s.master = None
        s.win = {"L": [], "R": []}
        s.h = {"L": [], "R": []}
        s.reset()

    # -- shape --
    def exists(s, z):
        return z == "M" or s.rows[z] != 0

    def reset(s):
        s.dl = s.lw0 if s.exists("L") else 0.0
        s.dr = s.rw0 if s.exists("R") else 0.0
        for z in "LR":
            n = len(s.win[z])
            s.h[z] = [1 / n] * n if n else []

    def has_room(s, z):
        if z == "M":
            return s.master is None
        return s.exists(z) and (s.rows[z] is None or len(s.win[z]) < s.rows[z])

    def next_zone(s):
        if s.master is None:
            return "M"
        order = "LR" if s.fill_first == "left" else "RL"
        for z in order:
            if s.has_room(z):
                return z
        return None

    def zone_of(s, i):
        if s.master == i:
            return "M"
        for z in "LR":
            if i in s.win[z]:
                return z
        return None

    def windows(s):
        out = list(s.win["L"])
        if s.master is not None:
            out.append(s.master)
        return out + list(s.win["R"])

    # -- rows --
    def _insert(s, z, row, i):
        n = len(s.h[z]) + 1
        s.h[z] = [x * (n - 1) / n for x in s.h[z]]
        s.h[z].insert(row, 1 / n)
        s.win[z].insert(row, i)

    def take_out(s, i):
        if s.master == i:
            s.master = None
        for z in "LR":
            if i in s.win[z]:
                r = s.win[z].index(i)
                s.win[z].pop(r)
                s.h[z].pop(r)
                t = sum(s.h[z])
                if t > 0:
                    s.h[z] = [x / t for x in s.h[z]]

    def add(s, i):
        z = s.next_zone()
        if z == "M":
            s.master = i
        elif z:
            s._insert(z, len(s.win[z]), i)
        return z

    remove = take_out

    def end_nearest_master(s, z):
        return "bottom" if z == "L" else "top"

    def join_near_master(s, z, i):
        s.take_out(i)
        s._insert(z, 0 if s.end_nearest_master(z) == "top" else len(s.win[z]), i)

    def join_bottom(s, z, i):
        s.take_out(i)
        s._insert(z, len(s.win[z]), i)

    def slot_swap(s, a, b):
        za, zb = s.zone_of(a), s.zone_of(b)
        def put(z, old, new):
            if z == "M":
                s.master = new
            else:
                s.win[z][s.win[z].index(old)] = new
        # swap via a placeholder
        put(za, a, -1)
        put(zb, b, a)
        if za == "M":
            s.master = b
        else:
            s.win[za][s.win[za].index(-1)] = b

    def to_master(s, i):
        if s.master is not None:
            s.slot_swap(i, s.master)
        else:
            s.take_out(i)
            s.master = i

    # -- geometry --
    def zone_rect(s, z):
        if z == "L":
            return (0.0, 0.0, s.dl, 1.0)
        if z == "M":
            return (s.dl, 0.0, 1 - s.dl - s.dr, 1.0)
        return (1 - s.dr, 0.0, s.dr, 1.0)

    def row_rect(s, z, row, heights=None):
        hs = heights if heights is not None else s.h[z]
        x, _, w, _ = s.zone_rect(z)
        top = sum(hs[:row])
        return (x, top, w, hs[row])

    def rect_of(s, i):
        z = s.zone_of(i)
        if z == "M":
            return s.zone_rect("M")
        return s.row_rect(z, s.win[z].index(i))

    def rects(s):
        return {i: s.rect_of(i) for i in s.windows()}

    # -- chain --
    def chain(s):
        return s.windows()

    def next(s, i, forward, wrap):
        """Workspace::next: along the Chain, Holes skipped."""
        return step(s.chain(), i, forward, wrap)

    def row_neighbour(s, i, down, wrap=False):
        """Workspace::rowNeighbour: the Row below or above in i's side zone,
        looping past the top and bottom Rows if `wrap`; None on Master or a
        lone Row."""
        z = s.zone_of(i)
        return step(s.win[z], i, down, wrap) if z in ("L", "R") else None

    def in_direction(s, i, d, wrap):
        """Workspace::inDirection: where focus by direction goes, and what
        swap by direction swaps with. l / r along the Chain, u / d inside the
        side zone."""
        if d in "lr":
            return s.next(i, d == "r", wrap)
        return s.row_neighbour(i, d == "d", wrap)

    def focus_step(s, i, d):
        c = s.chain()
        k = c.index(i) + (1 if d == "r" else -1)
        return c[k] if 0 <= k < len(c) else i

    def move(s, i, d, wrap=False):
        """Workspace::applyMove: one step along the Chain (l, r) or inside the
        zone (u, d), swapping only where there is no room. Past the Chain's
        ends and the zone's edges it loops if `wrap`."""
        z = s.zone_of(i)
        if not z:
            return False
        fwd = d in "rd"
        vertical = d in "ud"
        other = s.row_neighbour(i, fwd, wrap and vertical)
        if other is not None:
            s.slot_swap(i, other)
            return True
        if vertical:
            return False
        if z != "M":
            master_fwd = z == "L"
            if master_fwd != fwd:
                return wrap and s._loop_around(i, fwd)
            s.to_master(i)
            return True
        side = "R" if fwd else "L"
        if not s.exists(side):
            return wrap and s._loop_around(i, fwd)
        return s._arrive_at(side, s.end_nearest_master(side), i)

    def _loop_around(s, i, fwd):
        """Workspace::loopAround: in past the Chain's other end."""
        side = "L" if fwd else "R"
        if s.exists(side):
            far = "top" if s.end_nearest_master(side) == "bottom" else "bottom"
            return s._arrive_at(side, far, i)
        if s.zone_of(i) == "M":
            return False
        s.to_master(i)
        return True

    def _arrive_at(s, z, end, i):
        """Workspace::arriveAt: into a free Row at `end`, else a swap with the
        Row there."""
        if s.has_room(z):
            s.take_out(i)
            s._insert(z, 0 if end == "top" else len(s.win[z]), i)
            return True
        ws = s.win[z]
        if not ws:
            return False
        s.slot_swap(i, ws[0] if end == "top" else ws[-1])
        return True

    # -- Master messages --
    def first_after_master(s):
        """Workspace::firstAfterMaster: the top Row of the first side zone in
        Fill order that holds a window."""
        for z in ("LR" if s.fill_first == "left" else "RL"):
            if s.win[z]:
                return s.win[z][0]
        return None

    def focus_master(s, focused, mode="auto"):
        """Workspace::focusMaster: where `focusmaster MODE` sends focus from
        `focused` (None: a floating window). None: focus stays."""
        if s.master is None:
            return None
        if focused != s.master:
            if mode == "previous":
                s.before_master = focused
            return s.master
        if mode == "master":
            return None
        b = s.before_master
        if mode == "previous" and b is not None and b != s.master and s.zone_of(b):
            return b
        return s.first_after_master()

    def swap_with_master(s, focused, mode="auto", ignoremaster=False):
        """`swapwithmaster MODE [ignoremaster]` from the tile `focused`: where
        focus goes, or None when nothing changed."""
        if s.zone_of(focused) != "M":
            old = s.master
            s.to_master(focused)
            return old if mode == "child" and old is not None else focused
        other = s.first_after_master()
        if ignoremaster or other is None:
            return None
        s.slot_swap(focused, other)
        return other if mode == "master" else focused

    # -- resize --
    def resize(s, z, by):
        """Workspace::resize: the zone wider (by > 0) or narrower, stopping at
        min_width and min_master_width."""
        def moved(w, by, lo, hi):
            return max(w, min(w + by, hi)) if by > 0 else min(w, max(w + by, lo))
        if s.centre_master:
            # Centred Master: both sides change by the step, or on Master
            # each gives or takes half of it.
            side = (s.dl + s.dr) / 2
            s.dl = s.dr = moved(side, -by / 2 if z == "M" else by, MIN_WIDTH, (1 - MIN_MASTER) / 2)
            return
        if z == "L":
            s.dl = moved(s.dl, by, MIN_WIDTH, 1 - s.dr - MIN_MASTER)
        elif z == "R":
            s.dr = moved(s.dr, by, MIN_WIDTH, 1 - s.dl - MIN_MASTER)
        else:
            count = int(s.exists("L")) + int(s.exists("R"))
            if count == 0:
                return
            if by > 0:
                if s.exists("L"):
                    s.dl = moved(s.dl, -by / count, MIN_WIDTH, s.dl)
                if s.exists("R"):
                    s.dr = moved(s.dr, -by / count, MIN_WIDTH, s.dr)
            else:
                share = min(-by, max(0.0, 1 - s.dl - s.dr - MIN_MASTER)) / count
                if s.exists("L"):
                    s.dl += share
                if s.exists("R"):
                    s.dr += share

    def resize_row(s, i, by):
        """RowHeights::resize: the window's Row taller or shorter, the others
        giving way in proportion, no Row below min_row_height."""
        z = s.zone_of(i)
        if z not in ("L", "R") or len(s.h[z]) < 2:
            return
        hs, n, row = list(s.h[z]), len(s.h[z]), s.win[z].index(i)
        h = hs[row]
        if by > 0:
            grown = h + max(0.0, min(by, 1 - h - (n - 1) * MIN_ROW))
        else:
            grown = h - max(0.0, min(-by, h - MIN_ROW))
        rest = _fit(hs[:row] + hs[row + 1:], 1 - grown, MIN_ROW)
        s.h[z] = rest[:row] + [grown] + rest[row:]

    def narrower_master(s):
        s.resize("M", -STEP)

    def _centred_drag(s, side):
        """Workspace::moveDivider with Centred Master: the other Divider
        mirrors the grabbed one. `side` is the grabbed side's new width, from
        a press with the Dividers centred, as with Centred Master they are."""
        s.dl = s.dr = max(MIN_WIDTH, min(side, (1 - MIN_MASTER) / 2))

    def move_left_divider(s, at, by):
        if s.centre_master:
            return s._centred_drag(at + by)
        s.dl = max(MIN_WIDTH, min(at + by, 1 - MIN_MASTER - s.dr))

    def move_right_divider(s, at, by):
        """`by` is the cursor's move: right makes the Right zone narrower."""
        if s.centre_master:
            return s._centred_drag(at - by)
        s.dr = max(MIN_WIDTH, min(at - by, 1 - MIN_MASTER - s.dl))

    def move_edge(s, z, at, edge, by):
        a, b = at[edge - 1], at[edge]
        by = max(MIN_ROW - a, min(by, b - MIN_ROW))
        hs = list(at)
        hs[edge - 1] = a + by
        hs[edge] = b - by
        s.h[z] = hs

    # -- drag and drop --
    def zone_at(s, x, y):
        if not (0 <= x < 1 and 0 <= y < 1):
            return None
        if x < s.zone_rect("M")[0]:
            return "L"
        if x < s.zone_rect("R")[0]:
            return "M"
        return "R"

    def row_at(s, z, y):
        ws = s.win[z]
        for r in range(len(ws) - 1):
            _, ry, _, rh = s.row_rect(z, r)
            if y < ry + rh:
                return r
        return len(ws) - 1

    def apply_drop(s, i, x, y):
        z = s.zone_at(x, y)
        if not z or not s.zone_of(i):
            return False
        if z == "M":
            if s.master == i:
                return False
            s.to_master(i)
            return True
        ws = s.win[z]
        if not ws:
            s.join_bottom(z, i)
            return True
        r = s.row_at(z, y)
        onto = ws[r]
        if onto == i:
            return False
        rr = s.row_rect(z, r)
        if r + 1 == len(ws) and y >= rr[1] + rr[3] * (1 - ADD_AREA):
            if i in ws:
                ws.remove(i)
                ws.append(i)
                return True
            if s.has_room(z):
                s.join_bottom(z, i)
                return True
        s.slot_swap(i, onto)
        return True

    def drop_indicator(s, i, x, y):
        after = copy.deepcopy(s)
        if not after.apply_drop(i, x, y):
            return None
        return after.rect_of(i)

    def window_at(s, x, y):
        for i, r in s.rects().items():
            if r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]:
                return i
        return None
