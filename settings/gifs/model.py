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

    def focus_step(s, i, d):
        c = s.chain()
        k = c.index(i) + (1 if d == "r" else -1)
        return c[k] if 0 <= k < len(c) else i

    def move(s, i, d):
        z = s.zone_of(i)
        fwd = d == "r"
        if z in "LR":
            ws = s.win[z]
            r = ws.index(i) + (1 if fwd else -1)
            if 0 <= r < len(ws):
                s.slot_swap(i, ws[r])
                return True
            master_fwd = z == "L"
            if master_fwd != fwd:
                return False
            s.to_master(i)
            return True
        side = "R" if fwd else "L"
        if s.has_room(side):
            s.join_near_master(side, i)
            return True
        ws = s.win[side]
        if not ws:
            return False
        s.slot_swap(i, ws[0] if s.end_nearest_master(side) == "top" else ws[-1])
        return True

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
