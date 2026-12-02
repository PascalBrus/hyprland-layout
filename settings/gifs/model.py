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
def leave_master_its_minimum(left, right, min_master):
    """Settings.cpp leaveMasterItsMinimum: Left and Right shrunk in
    proportion, if needed, so Master keeps min_master_width."""
    room, total = 1 - min_master, left + right
    if total <= room + 1e-9:
        return left, right
    return left * room / total, right * room / total


class WS:
    def __init__(s, left_width=0.25, right_width=0.25, left_rows=1, right_rows=None, fill_first="left",
                 centre_master=False, min_width=MIN_WIDTH, min_master_width=MIN_MASTER, min_row_height=MIN_ROW,
                 step=STEP):
        # centre_master defaults to off, unlike the plugin: the README shots
        # and the tests/core cases ported here predate it.
        s.lw0, s.rw0 = left_width, right_width
        s.centre_master = centre_master
        # Settings a shot may change mid-shot, as a config reload would.
        s.min_width, s.min_master, s.min_row, s.step = min_width, min_master_width, min_row_height, step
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

    def set_centre_master(s, on):
        """Workspace::centreKeptDividers: turned on, unequal kept Dividers
        become equal, Master keeping its width."""
        s.centre_master = on
        if on:
            s.dl = s.dr = (s.dl + s.dr) / 2

    def config_loaded(s, persist):
        """DividerStore::configLoaded: without persist, a reload puts the
        Dividers back to the settings; with it, they stay. Rows are kept."""
        if not persist:
            s.dl = s.lw0 if s.exists("L") else 0.0
            s.dr = s.rw0 if s.exists("R") else 0.0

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
    def dividers(s):
        """Workspace::currentDividers: the kept widths made to fit limits
        changed since, keeping s.dl and s.dr so a looser limit brings them
        back. A missing zone has no width."""
        left = max(s.dl, s.min_width) if s.exists("L") else 0.0
        right = max(s.dr, s.min_width) if s.exists("R") else 0.0
        return leave_master_its_minimum(left, right, s.min_master)

    def zone_rect(s, z):
        dl, dr = s.dividers()
        if z == "L":
            return (0.0, 0.0, dl, 1.0)
        if z == "M":
            return (dl, 0.0, 1 - dl - dr, 1.0)
        return (1 - dr, 0.0, dr, 1.0)

    def heights(s, z):
        """RowHeights::fitted: the zone's Row heights in use, none below
        min_row_height, or all equal when they can't all fit."""
        return _fit(s.h[z], 1, s.min_row)

    def row_rect(s, z, row, heights=None):
        hs = heights if heights is not None else s.heights(z)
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
        s.dl, s.dr = s.dividers()  # from what is shown
        if s.centre_master:
            # The focused window's width changes by `by`: on a side both sides
            # do, on Master each side gives or takes half of it.
            side = (s.dl + s.dr) / 2
            s.dl = s.dr = moved(side, -by / 2 if z == "M" else by, s.min_width, (1 - s.min_master) / 2)
            return
        if z == "L":
            s.dl = moved(s.dl, by, s.min_width, 1 - s.dr - s.min_master)
        elif z == "R":
            s.dr = moved(s.dr, by, s.min_width, 1 - s.dl - s.min_master)
        else:
            count = int(s.exists("L")) + int(s.exists("R"))
            if count == 0:
                return
            if by > 0:
                if s.exists("L"):
                    s.dl = moved(s.dl, -by / count, s.min_width, s.dl)
                if s.exists("R"):
                    s.dr = moved(s.dr, -by / count, s.min_width, s.dr)
            else:
                share = min(-by, max(0.0, 1 - s.dl - s.dr - s.min_master)) / count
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
        hs, n, row = s.heights(z), len(s.h[z]), s.win[z].index(i)
        if n * s.min_row > 1 + 1e-9:
            return  # crowded: the Rows share the height equally
        h = hs[row]
        if by > 0:
            grown = h + max(0.0, min(by, 1 - h - (n - 1) * s.min_row))
        else:
            grown = h - max(0.0, min(-by, h - s.min_row))
        rest = _fit(hs[:row] + hs[row + 1:], 1 - grown, s.min_row)
        s.h[z] = rest[:row] + [grown] + rest[row:]

    def narrower_master(s):
        s.resize("M", -s.step)

    def _mirrored(s, side):
        """Centred Master: the grabbed Divider follows, the other mirrors it."""
        s.dl = s.dr = max(s.min_width, min(side, (1 - s.min_master) / 2))

    def move_left_divider(s, at, by):
        if s.centre_master:
            return s._mirrored(at + by)
        s.dl = max(s.min_width, min(at + by, 1 - s.min_master - s.dividers()[1]))

    def move_right_divider(s, at, by):
        """`by` is the cursor's move: right makes the Right zone narrower."""
        if s.centre_master:
            return s._mirrored(at - by)
        s.dr = max(s.min_width, min(at - by, 1 - s.min_master - s.dividers()[0]))

    def move_edge(s, z, at, edge, by):
        a, b = at[edge - 1], at[edge]
        by = max(s.min_row - a, min(by, b - s.min_row))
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
