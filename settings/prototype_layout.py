#!/usr/bin/env python3
"""PROTOTYPE, throwaway: what should the threecol Settings app look like?

Ticket: "Settings app layout: groups, toggles, key fields and workspace overrides"
(#95, on the map "threecol Settings app spec", #87).

Three structurally different variants of the one window, switchable from the
floating bar at the bottom (the arrows, or Alt+Left / Alt+Right), or started with
--variant A|B|C. Edits live in memory and survive switching variants.
Nothing is written to disk: Save prints the Settings file it would write, and the
"Settings file" button shows it.

  A  Sidebar pages        GNOME Settings style: groups in a sidebar, rows on a page,
                          GIF folded inside each row, Workspaces as its own page.
  B  Topic cards + scope  One scroll of cards by what you do (Focus, Swap, Move,
                          Cycle, Resize, Shape): each card puts the GIF, the
                          settings and the binds of that topic together. A scope
                          picker turns the page into one workspace's overrides.
  C  Search + inspector   A flat searchable list of every setting and dispatcher;
                          the inspector shows the big GIF, the control, and every
                          workspace's override of that one setting.

Every GIF is the same placeholder (prototype_placeholder.gif, cut from the README
GIF at the real 800x225 size). Key recording here uses a plain key controller: the
keyboard-shortcuts-inhibit part is not prototyped, so combos the running Hyprland
binds (most SUPER ones) won't reach the window. Use Type mode for those.

  python3 settings/prototype_layout.py [--variant B]
"""

import argparse
import copy
import json
import sys
import warnings
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

warnings.filterwarnings("ignore", category=DeprecationWarning)

HERE = Path(__file__).resolve().parent
GIF = HERE / "prototype_placeholder.gif"

# --------------------------------------------------------------------------
# Catalogue stand-in (the real one will be settings/catalogue.toml)
# --------------------------------------------------------------------------


def S(name, kind, default, per_ws, label, desc, group, topic):
    return dict(name=name, kind=kind, default=default, per_ws=per_ws,
                label=label, desc=desc, group=group, topic=topic)


SETTINGS = [
    S("left_width", "fraction", 0.25, True, "Left width",
      "How much of the screen the Left zone takes.", "shape", "shape"),
    S("right_width", "fraction", 0.25, True, "Right width",
      "How much of the screen the Right zone takes.", "shape", "shape"),
    S("left_rows", "row_limit", 1, True, "Left rows",
      "The most windows the Left zone holds. 0 means no Left zone; Unlimited makes it a Stack.",
      "shape", "shape"),
    S("right_rows", "row_limit", "unlimited", True, "Right rows",
      "The most windows the Right zone holds, the same way.", "shape", "shape"),
    S("fill_first", "side", "left", True, "Fill first",
      "The side new windows go to after Master, before the other side.", "shape", "shape"),
    S("centre_master", "bool", True, True, "Centred Master",
      "Keep Master in the middle: a sideways resize moves both sides together.",
      "shape", "shape"),
    S("min_width", "fraction", 0.10, False, "Smallest side width",
      "Left and Right never get narrower than this.", "limits", "resize"),
    S("min_master_width", "fraction", 0.20, False, "Smallest Master width",
      "Master never gets narrower than this.", "limits", "resize"),
    S("min_row_height", "fraction", 0.10, False, "Smallest Row height",
      "No Row gets shorter than this. It also caps how many Rows a zone can hold.",
      "limits", "resize"),
    S("step", "fraction", 0.05, False, "Resize step",
      "How far one Step resize moves a Divider or Row edge.", "limits", "resize"),
    S("persist", "bool", True, False, "Remember Dividers",
      "Keep Divider positions across reloads and reboots.", "limits", "resize"),
    S("wrap.focus", "bool", True, False, "Focus loops",
      "Focus by direction goes from one end of the Chain to the other.", "looping", "focus"),
    S("wrap.swap", "bool", True, False, "Swap loops",
      "Swap by direction loops the same way.", "looping", "swap"),
    S("wrap.move", "bool", True, False, "Move loops",
      "Moving past one end brings the window in past the other.", "looping", "move"),
    S("wrap.swap_next", "bool", True, False, "Swap next loops",
      "Swap next / previous goes from the Chain's end back to its start.", "looping", "swap"),
    S("wrap.cycle_next", "bool", True, False, "Cycle loops",
      "Cycle next loops along the Cycle, and cyclenext along the Chain.", "looping", "cycle"),
    S("binds.focus", "bool", True, False, "threecol focus",
      "Off: focus by direction behaves as in Hyprland.", "binds", "focus"),
    S("binds.swap", "bool", True, False, "threecol swap",
      "Off: swap by direction behaves as in Hyprland.", "binds", "swap"),
    S("binds.swap_next", "bool", True, False, "threecol swap next",
      "Off: swap next / previous behaves as in Hyprland.", "binds", "swap"),
    S("binds.cycle_next", "bool", True, False, "threecol cycle",
      "Off: cycle next behaves as in Hyprland.", "binds", "cycle"),
]
SET = {s["name"]: s for s in SETTINGS}


def T(label, lua, **opts):
    return dict(label=label, lua=lua, opts=opts)


def D(key, table, label, desc, topic, targets, switch=None, wrap=None):
    return dict(key=key, table=table, label=label, desc=desc, topic=topic,
                targets=targets, switch=switch, wrap=wrap)


def _dirs(fmt, names=("left", "right", "up", "down")):
    return [T(n.capitalize(), fmt.format(n)) for n in names]


DISPATCHERS = [
    D("focus", "hypr", "Focus by direction",
      "Left / right step along the Chain; up / down go to the Row above or below.",
      "focus", _dirs('hl.dsp.focus({{ direction = "{}" }})'), "binds.focus", "wrap.focus"),
    D("focus_tc", "threecol", "Chain focus (no hooks)",
      "The same as focus by direction, without hooking Hyprland.",
      "focus", [T(n, f'hl.dsp.layout("focus {c}")') for n, c in
                (("Left", "l"), ("Right", "r"), ("Up", "u"), ("Down", "d"))], None, "wrap.focus"),
    D("swap", "hypr", "Swap by direction",
      "Swaps with the window focus would go to.",
      "swap", _dirs('hl.dsp.window.swap({{ direction = "{}" }})'), "binds.swap", "wrap.swap"),
    D("swap_next", "hypr", "Swap next / previous",
      "Swaps with the next or previous window on the Chain.",
      "swap", [T("Next", "hl.dsp.window.swap({ next = true })"),
               T("Previous", "hl.dsp.window.swap({ prev = true })")],
      "binds.swap_next", "wrap.swap_next"),
    D("swapnext_tc", "hypr", "swapnext / swapprev",
      "Swaps with the next or previous tile on the Chain (layout message).",
      "swap", [T("Next", 'hl.dsp.layout("swapnext")'), T("Previous", 'hl.dsp.layout("swapprev")')],
      None, "wrap.swap_next"),
    D("swapwithmaster", "hypr", "Swap with Master",
      "Swaps the focused window with Master; on Master, with the next window.",
      "swap", [T("Auto", 'hl.dsp.layout("swapwithmaster")'),
               T("Focus the old Master", 'hl.dsp.layout("swapwithmaster child")')]),
    D("move", "hypr", "Move by direction",
      "Moves the window between Zones and Rows; swaps only where there is no room.",
      "move", _dirs('hl.dsp.window.move({{ direction = "{}" }})'), None, "wrap.move"),
    D("move_tc", "threecol", "Move (layout message)",
      "The same move, sent to the layout.",
      "move", [T(n, f'hl.dsp.layout("move {c}")') for n, c in
               (("Left", "l"), ("Right", "r"), ("Up", "u"), ("Down", "d"))], None, "wrap.move"),
    D("drag", "hypr", "Drag a window",
      "Drop onto a window to swap, onto a zone's bottom quarter to add a Row.",
      "move", [T("Drag", "hl.dsp.window.drag()", mouse=True)]),
    D("cycle_next", "hypr", "Cycle next",
      "Walks the Chain, then the floating windows, then back.",
      "cycle", [T("Next", "hl.dsp.window.cycle_next()"),
                T("Previous", "hl.dsp.window.cycle_next({ next = false })")],
      "binds.cycle_next", "wrap.cycle_next"),
    D("cyclenext_tc", "hypr", "cyclenext / cycleprev",
      "Focuses the next or previous tile on the Chain.",
      "cycle", [T("Next", 'hl.dsp.layout("cyclenext")'), T("Previous", 'hl.dsp.layout("cycleprev")')],
      None, "wrap.cycle_next"),
    D("focusmaster", "hypr", "Focus Master",
      "Focuses Master; on Master, the first window after it.",
      "cycle", [T("Auto", 'hl.dsp.layout("focusmaster")'),
                T("Previous", 'hl.dsp.layout("focusmaster previous")')]),
    D("resize_mouse", "hypr", "Drag resize",
      "Drag a window's edge to move the Dividers and Row edges.",
      "resize", [T("Resize", "hl.dsp.window.resize()", mouse=True)]),
    D("resize_w", "threecol", "Step resize: width",
      "The focused zone one step wider or narrower.",
      "resize", [T("Wider", 'hl.dsp.layout("resize wider")', repeating=True),
                 T("Narrower", 'hl.dsp.layout("resize narrower")', repeating=True)]),
    D("resize_h", "threecol", "Step resize: height",
      "The focused Row one step taller or shorter; the other Rows give way.",
      "resize", [T("Taller", 'hl.dsp.layout("resize taller")', repeating=True),
                 T("Shorter", 'hl.dsp.layout("resize shorter")', repeating=True)]),
    D("reset", "threecol", "Reset",
      "Puts the Dividers back to the settings and makes the Rows equal.",
      "resize", [T("Reset", 'hl.dsp.layout("reset")')]),
]
DSP = {d["key"]: d for d in DISPATCHERS}
TARGETS = {t["lua"]: (d, t) for d in DISPATCHERS for t in d["targets"]}

TOPICS = [
    ("shape", "Shape", "How a workspace is split: widths, Rows, which side fills first."),
    ("focus", "Focus", "Moving focus between windows."),
    ("swap", "Swap", "Swapping windows along the Chain or with Master."),
    ("move", "Move", "Moving windows between Zones and Rows, by key or mouse."),
    ("cycle", "Cycle", "Walking every window, tiled and floating."),
    ("resize", "Resize", "Dividers, Row edges and the limits they stop at."),
]

GROUPS = [
    ("shape", "Shape", "view-grid-symbolic"),
    ("limits", "Limits & resizing", "object-flip-horizontal-symbolic"),
    ("looping", "Looping", "media-playlist-repeat-symbolic"),
    ("hypr", "Hyprland dispatchers", "input-keyboard-symbolic"),
    ("threecol", "threecol dispatchers", "input-keyboard-symbolic"),
    ("workspaces", "Workspaces", "view-dual-symbolic"),
]

# Where the user's own files also set something (shown as "also set in ...").
ALSO_SET = {
    "left_width": "core/general.lua:28",
    'hl.dsp.focus({ direction = "left" })': "core/binds.lua:14",
}

# --------------------------------------------------------------------------
# State (stand-in for "imported on first start")
# --------------------------------------------------------------------------

STATE = {
    "values": {s["name"]: s["default"] for s in SETTINGS} | {"left_width": 0.22, "right_width": 0.22},
    "overrides": {
        "2": {"left_rows": "unlimited", "right_rows": 1, "fill_first": "right"},
        "3": {"left_width": 0.30, "right_width": 0.20, "left_rows": 2, "centre_master": False},
        "4": {"left_rows": 0, "centre_master": False},
    },
    "binds": {
        'hl.dsp.focus({ direction = "left" })': [{"combo": "SUPER + H", "opts": {}}],
        'hl.dsp.focus({ direction = "right" })': [{"combo": "SUPER + L", "opts": {}}],
        'hl.dsp.focus({ direction = "up" })': [{"combo": "SUPER + K", "opts": {}}],
        'hl.dsp.focus({ direction = "down" })': [{"combo": "SUPER + J", "opts": {}}],
        'hl.dsp.window.move({ direction = "left" })': [{"combo": "SUPER + SHIFT + H", "opts": {}}],
        'hl.dsp.layout("resize wider")': [{"combo": "SUPER + CTRL + L", "opts": {"repeating": True}}],
        'hl.dsp.layout("reset")': [{"combo": "SUPER + CTRL + R", "opts": {}}],
        "hl.dsp.window.drag()": [{"combo": "SUPER + mouse:272", "opts": {"mouse": True}}],
    },
}
SAVED = copy.deepcopy(STATE)


def lua_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return f'"{v}"'
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def settings_file():
    out = ["-- Written by threecol-settings; edits here are overwritten on Save.", ""]
    top, nested = [], {}
    for s in SETTINGS:
        v = STATE["values"][s["name"]]
        if v == s["default"]:
            continue
        if "." in s["name"]:
            a, b = s["name"].split(".")
            nested.setdefault(a, []).append(f"{b} = {lua_value(v)}")
        else:
            top.append(f"{s['name']} = {lua_value(v)}")
    for a, items in nested.items():
        top.append(f"{a} = {{ {', '.join(items)} }}")
    if top:
        out.append("hl.config({ plugin = { threecol = {")
        out += [f"    {t}," for t in top]
        out += ["} } })", ""]
    for ws, ov in STATE["overrides"].items():
        if ov:
            opts = ", ".join(f"{k} = {lua_value(v)}" for k, v in ov.items())
            out.append(f'hl.workspace_rule({{ workspace = "{ws}", layout_opts = {{ {opts} }} }})')
    if any(STATE["overrides"].values()):
        out.append("")
    for lua, combos in STATE["binds"].items():
        for c in combos:
            opts = {k: v for k, v in c["opts"].items() if v not in (False, "", None)}
            o = "" if not opts else ", { " + ", ".join(f"{k} = {lua_value(v)}" for k, v in opts.items()) + " }"
            out.append(f'hl.unbind("{c["combo"]}")')
            out.append(f'hl.bind("{c["combo"]}", {lua}{o})')
    return "\n".join(out) + "\n"


def summary(name, ws=None):
    v = STATE["overrides"][ws].get(name, STATE["values"][name]) if ws else STATE["values"][name]
    if isinstance(v, bool):
        return "on" if v else "off"
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v).capitalize() if isinstance(v, str) else str(v)


def keys_summary(dsp):
    combos = [c["combo"] for t in dsp["targets"] for c in STATE["binds"].get(t["lua"], [])]
    return ", ".join(combos) if combos else "no keys"


# --------------------------------------------------------------------------
# Shared small widgets: GIF, setting editor, bind field
# --------------------------------------------------------------------------

_ANIM = None


class GifView(Gtk.Picture):
    """Animated GIF (GTK4's Picture shows only the first frame on its own)."""

    def __init__(self, width=400, caption=None):
        super().__init__()
        global _ANIM
        if _ANIM is None:
            _ANIM = GdkPixbuf.PixbufAnimation.new_from_file(str(GIF))
        self.set_size_request(width, int(width * 225 / 800))
        self.set_can_shrink(True)
        self.set_content_fit(Gtk.ContentFit.CONTAIN)
        self.add_css_class("gif")
        self.set_tooltip_text(f"Placeholder GIF{': ' + caption if caption else ''}")
        self._it = None
        self._src = 0
        self.connect("map", self._start)
        self.connect("unmap", self._stop)

    def _start(self, *_):
        self._it = _ANIM.get_iter(None)
        self._show()

    def _show(self):
        self.set_paintable(Gdk.Texture.new_for_pixbuf(self._it.get_pixbuf()))
        d = self._it.get_delay_time()
        self._src = GLib.timeout_add(d if d > 0 else 100, self._tick)

    def _tick(self):
        self._src = 0
        self._it.advance(None)
        self._show()
        return False

    def _stop(self, *_):
        if self._src:
            GLib.source_remove(self._src)
            self._src = 0


def editor(app, name, ws=None, compact=False):
    """The control for one setting, globally or for one workspace."""
    s = SET[name]
    guard = [False]

    def current():
        if ws is not None:
            return STATE["overrides"][ws].get(name, STATE["values"][name])
        return STATE["values"][name]

    box = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
    inherited = Gtk.Label(label="global", css_classes=["dim-label", "caption"])
    reset = Gtk.Button(icon_name="edit-undo-symbolic", css_classes=["flat", "circular"],
                       tooltip_text="Use the global value")

    def refresh():
        if ws is None:
            return
        over = name in STATE["overrides"][ws]
        inherited.set_visible(not over)
        reset.set_visible(over)

    def set_(v):
        if guard[0] or v == current():
            return
        if ws is not None:
            STATE["overrides"][ws][name] = v
        else:
            STATE["values"][name] = v
        refresh()
        app.changed()

    cur = current()
    if s["kind"] == "bool":
        w = Gtk.Switch(active=cur, valign=Gtk.Align.CENTER)
        w.connect("notify::active", lambda w, _: set_(w.get_active()))
        put = w.set_active
    elif s["kind"] == "fraction":
        adj = Gtk.Adjustment(value=cur, lower=0, upper=1, step_increment=0.01, page_increment=0.05)
        w = Gtk.Box(spacing=6)
        if not compact and s["group"] == "shape":
            scale = Gtk.Scale(adjustment=adj, digits=2, draw_value=False, hexpand=True)
            scale.set_size_request(140, -1)
            w.append(scale)
        sb = Gtk.SpinButton(adjustment=adj, digits=2, valign=Gtk.Align.CENTER)
        w.append(sb)
        adj.connect("value-changed", lambda a: set_(round(a.get_value(), 2)))
        put = adj.set_value
    elif s["kind"] == "row_limit":
        w = Gtk.Box(spacing=0, css_classes=["linked"])
        sb = Gtk.SpinButton.new_with_range(0, 12, 1)
        sb.set_valign(Gtk.Align.CENTER)
        tb = Gtk.ToggleButton(label="Unlimited", valign=Gtk.Align.CENTER)
        w.append(sb)
        w.append(tb)

        def put(v):
            tb.set_active(v == "unlimited")
            sb.set_sensitive(v != "unlimited")
            if v != "unlimited":
                sb.set_value(v)

        put(cur)
        sb.connect("value-changed", lambda b: set_(int(b.get_value())))
        tb.connect("toggled", lambda b: (sb.set_sensitive(not b.get_active()),
                                         set_("unlimited" if b.get_active() else int(sb.get_value()))))
    else:  # side
        w = Adw.ToggleGroup(valign=Gtk.Align.CENTER)
        for n in ("left", "right"):
            w.add(Adw.Toggle(name=n, label=n.capitalize()))
        w.set_active_name(cur)
        w.connect("notify::active-name", lambda g, _: set_(g.get_active_name()))
        put = w.set_active_name

    def on_reset(_):
        guard[0] = True
        put(STATE["values"][name])
        guard[0] = False
        STATE["overrides"][ws].pop(name, None)
        refresh()
        app.changed()

    reset.connect("clicked", on_reset)
    if ws is not None:
        box.append(inherited)
        box.append(reset)
    box.append(w)
    refresh()
    return box


MODIFIER_KEYS = {"Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Super_L",
                 "Super_R", "Meta_L", "Meta_R", "Hyper_L", "Hyper_R", "ISO_Level3_Shift"}


def mods_of(state):
    m = []
    for mask, n in ((Gdk.ModifierType.SUPER_MASK, "SUPER"), (Gdk.ModifierType.CONTROL_MASK, "CTRL"),
                    (Gdk.ModifierType.ALT_MASK, "ALT"), (Gdk.ModifierType.SHIFT_MASK, "SHIFT")):
        if state & mask:
            m.append(n)
    return m


class BindField(Gtk.Box):
    """The combos bound to one Bind target, with Record / Type modes."""

    def __init__(self, app, lua, show_mode=True):
        super().__init__(spacing=6, valign=Gtk.Align.CENTER)
        self.app, self.lua = app, lua
        self.dsp, self.target = TARGETS[lua]
        self.mouse = bool(self.target["opts"].get("mouse"))
        self.chips = Adw.WrapBox(child_spacing=4, line_spacing=4, valign=Gtk.Align.CENTER)
        self.append(self.chips)
        self.mode = Adw.ToggleGroup(valign=Gtk.Align.CENTER, css_classes=["round"])
        self.mode.add(Adw.Toggle(name="record", icon_name="media-record-symbolic", tooltip="Record the next combo"))
        self.mode.add(Adw.Toggle(name="type", icon_name="document-edit-symbolic", tooltip="Type the combo"))
        self.mode.set_active_name(app.bind_mode)
        self.mode.connect("notify::active-name", lambda g, _: setattr(app, "bind_mode", g.get_active_name()))
        if show_mode:
            self.append(self.mode)
        self.redraw()

    def combos(self):
        return STATE["binds"].setdefault(self.lua, [])

    def redraw(self):
        while (c := self.chips.get_first_child()) is not None:
            self.chips.remove(c)
        for i, c in enumerate(self.combos()):
            self.chips.append(self._chip(i, c))
        add = Gtk.Button(icon_name="list-add-symbolic", css_classes=["flat", "circular"],
                         tooltip_text="Add a combo", valign=Gtk.Align.CENTER)
        add.connect("clicked", self._add)
        self.chips.append(add)

    def _chip(self, i, c):
        chip = Gtk.Box(css_classes=["chip"], valign=Gtk.Align.CENTER)
        chip.append(Gtk.Label(label=c["combo"]))
        pop = Gtk.Popover()
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=6, margin_bottom=6,
                      margin_start=6, margin_end=6)
        col.append(Gtk.Label(label="Options", css_classes=["heading"], xalign=0))
        for opt in ("repeating", "locked", "release", "non_consuming", "mouse"):
            if opt == "mouse" and not self.mouse:
                continue
            r = Gtk.Box(spacing=12)
            r.append(Gtk.Label(label=opt, hexpand=True, xalign=0))
            sw = Gtk.Switch(active=bool(c["opts"].get(opt)))
            if opt == "mouse":
                sw.set_sensitive(False)
            sw.connect("notify::active", lambda s, _, o=opt: (c["opts"].__setitem__(o, s.get_active()),
                                                              self.app.changed()))
            r.append(sw)
            col.append(r)
        desc = Gtk.Entry(placeholder_text="description", text=c["opts"].get("description", ""))
        desc.connect("changed", lambda e: (c["opts"].__setitem__("description", e.get_text()), self.app.changed()))
        col.append(desc)
        pop.set_child(col)
        chip.append(Gtk.MenuButton(icon_name="view-more-symbolic", popover=pop,
                                   css_classes=["flat", "circular"], tooltip_text="Bind options"))
        rm = Gtk.Button(icon_name="window-close-symbolic", css_classes=["flat", "circular"],
                        tooltip_text="Remove this combo")
        rm.connect("clicked", lambda _: (self.combos().pop(i), self.redraw(), self.app.changed()))
        chip.append(rm)
        return chip

    def _add(self, btn):
        if self.app.bind_mode == "type":
            return self._typed(btn)
        btn.set_child(Gtk.Label(label="Click with mods…" if self.mouse else "Press a combo… (Esc cancels)"))
        btn.add_css_class("recording")
        self.app.recording = self

    def _typed(self, btn):
        e = Gtk.Entry(placeholder_text="SUPER + mouse:272" if self.mouse else "SUPER + H",
                      width_chars=16, valign=Gtk.Align.CENTER)
        e.connect("activate", lambda e: self.finish(e.get_text().strip() or None))
        self.chips.remove(btn)
        self.chips.append(e)
        e.grab_focus()

    def finish(self, combo):
        self.app.recording = None
        if combo:
            self.combos().append({"combo": combo, "opts": {k: v for k, v in self.target["opts"].items()}})
            clash = self.app.clash(combo, self.lua)
            if clash:
                self.app.toast(f"{combo} is also bound to {clash}")
            self.app.changed()
        self.redraw()


# --------------------------------------------------------------------------
# Variant A: sidebar pages
# --------------------------------------------------------------------------


def setting_row_a(app, name):
    s = SET[name]
    sub = s["desc"]
    if name in ALSO_SET:
        sub += f"\nAlso set in {ALSO_SET[name]}, overridden by Save"
    row = Adw.ExpanderRow(title=s["label"], subtitle=sub)
    row.add_suffix(editor(app, name))
    inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=12, margin_bottom=12,
                    margin_start=12, margin_end=12)
    inner.append(GifView(480, s["label"]))
    inner.append(Gtk.Label(label=f"{s['name']}  ·  default {lua_value(s['default'])}"
                           + ("  ·  per workspace" if s["per_ws"] else ""),
                           css_classes=["dim-label", "caption", "monospace"], xalign=0))
    row.add_row(inner)
    return row


def dispatcher_group_a(app, d):
    g = Adw.PreferencesGroup(title=d["label"], description=d["desc"])
    if d["switch"]:
        sw = editor(app, d["switch"])
        sw.set_tooltip_text(SET[d["switch"]]["desc"])
        hb = Gtk.Box(spacing=6)
        hb.append(Gtk.Label(label="threecol way", css_classes=["dim-label"]))
        hb.append(sw)
        g.set_header_suffix(hb)
    for t in d["targets"]:
        r = Adw.ActionRow(title=t["label"])
        if t["lua"] in ALSO_SET:
            r.set_subtitle(f"Also bound in {ALSO_SET[t['lua']]}")
        r.add_suffix(BindField(app, t["lua"]))
        g.add(r)
    ex = Adw.ExpanderRow(title="What it does")
    box = Gtk.Box(margin_top=12, margin_bottom=12, halign=Gtk.Align.CENTER)
    box.append(GifView(480, d["label"]))
    ex.add_row(box)
    if d["wrap"]:
        ex.set_subtitle(f"Loops unless “{SET[d['wrap']]['label']}” is off (Looping page)")
    g.add(ex)
    return g


def workspaces_page_a(app, rebuild):
    page = Adw.PreferencesPage()
    intro = Adw.PreferencesGroup(
        description="A workspace can have its own shape. Unset values follow the global Shape settings.")
    add = Adw.EntryRow(title="Add a workspace (name or id)", show_apply_button=True)
    add.connect("apply", lambda r: (STATE["overrides"].setdefault(r.get_text().strip(), {}),
                                    app.changed(), rebuild()))
    intro.add(add)
    page.add(intro)
    for ws in STATE["overrides"]:
        g = Adw.PreferencesGroup(title=f"Workspace {ws}")
        rm = Gtk.Button(icon_name="user-trash-symbolic", css_classes=["flat"], tooltip_text="Remove this override")
        rm.connect("clicked", lambda _, w=ws: (STATE["overrides"].pop(w), app.changed(), rebuild()))
        g.set_header_suffix(rm)
        for s in SETTINGS:
            if s["per_ws"]:
                r = Adw.ActionRow(title=s["label"])
                r.add_suffix(editor(app, s["name"], ws))
                g.add(r)
        page.add(g)
    return page


def variant_a(app):
    root = Gtk.Box()
    side = Gtk.ListBox(css_classes=["navigation-sidebar"])
    sw = Gtk.ScrolledWindow(child=side, hscrollbar_policy=Gtk.PolicyType.NEVER)
    sw.set_size_request(220, -1)
    stack = Gtk.Stack(hexpand=True, transition_type=Gtk.StackTransitionType.CROSSFADE)
    root.append(sw)
    root.append(Gtk.Separator())
    root.append(stack)

    def build(key):
        if key == "workspaces":
            def rebuild():
                old = stack.get_child_by_name(key)
                stack.remove(old)
                stack.add_named(build(key), key)
                stack.set_visible_child_name(key)
            return workspaces_page_a(app, rebuild)
        page = Adw.PreferencesPage()
        if key in ("hypr", "threecol"):
            for d in DISPATCHERS:
                if d["table"] == key:
                    page.add(dispatcher_group_a(app, d))
        else:
            g = Adw.PreferencesGroup()
            if key == "shape":
                g.set_description("Every workspace's shape, unless it has its own on the Workspaces page.")
            for s in SETTINGS:
                if s["group"] == key:
                    g.add(setting_row_a(app, s["name"]))
            page.add(g)
        return page

    for key, title, icon in GROUPS:
        row = Gtk.Box(spacing=12, margin_top=6, margin_bottom=6)
        row.append(Gtk.Image(icon_name=icon))
        row.append(Gtk.Label(label=title, xalign=0))
        lr = Gtk.ListBoxRow(child=row)
        lr.key = key
        side.append(lr)
        stack.add_named(build(key), key)
    side.connect("row-selected", lambda _, r: r and stack.set_visible_child_name(r.key))
    side.select_row(side.get_row_at_index(0))
    return root


# --------------------------------------------------------------------------
# Variant B: topic cards + scope
# --------------------------------------------------------------------------


def variant_b(app):
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    bar = Gtk.Box(spacing=12, margin_top=8, margin_bottom=8, margin_start=12, margin_end=12)
    scopes = ["All workspaces"] + [f"Workspace {w}" for w in STATE["overrides"]] + ["Add a workspace…"]
    dd = Gtk.DropDown.new_from_strings(scopes)
    dd.set_selected(app.b_scope_index if app.b_scope_index < len(scopes) - 1 else 0)
    bar.append(Gtk.Label(label="Editing", css_classes=["dim-label"]))
    bar.append(dd)
    jumps = Gtk.Box(css_classes=["linked"], halign=Gtk.Align.END, hexpand=True)
    bar.append(jumps)
    outer.append(bar)
    outer.append(Gtk.Separator())
    scroll = Gtk.ScrolledWindow(vexpand=True)
    outer.append(scroll)

    def ws_of(i):
        return None if i == 0 else list(STATE["overrides"])[i - 1]

    def fill(ws):
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=18, margin_bottom=80,
                      margin_start=18, margin_end=18)
        clamp = Adw.Clamp(maximum_size=1100, child=col)
        scroll.set_child(clamp)
        while (c := jumps.get_first_child()) is not None:
            jumps.remove(c)
        if ws is not None:
            banner = Adw.Banner(title=f"Workspace {ws}: only the Shape can differ per workspace. "
                                      "Unset values follow All workspaces.", revealed=True)
            col.append(banner)
        for key, title, blurb in TOPICS:
            if ws is not None and key != "shape":
                continue
            card = Gtk.Box(spacing=18, css_classes=["card", "topic"])
            left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=16, margin_start=16,
                           margin_bottom=16)
            left.append(GifView(360, title))
            left.append(Gtk.Label(label=blurb, wrap=True, xalign=0, max_width_chars=40,
                                  css_classes=["dim-label"]))
            card.append(left)
            right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, hexpand=True,
                            margin_top=16, margin_end=16, margin_bottom=16)
            right.append(Gtk.Label(label=title, css_classes=["title-2"], xalign=0))
            sets = [s for s in SETTINGS if s["topic"] == key]
            if sets:
                lb = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
                for s in sets:
                    r = Adw.ActionRow(title=s["label"], subtitle=s["desc"])
                    if name_note := ALSO_SET.get(s["name"]):
                        r.set_subtitle(s["desc"] + f"\nAlso set in {name_note}")
                    r.add_suffix(editor(app, s["name"], ws))
                    lb.append(r)
                right.append(lb)
            dsps = [d for d in DISPATCHERS if d["topic"] == key]
            if dsps:
                right.append(Gtk.Label(label="Binds", css_classes=["heading"], xalign=0, margin_top=6))
                lb = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
                for d in dsps:
                    head = Adw.ActionRow(title=d["label"], subtitle=d["desc"], css_classes=["dsp-head"])
                    if d["table"] == "threecol":
                        head.add_suffix(Gtk.Label(label="threecol", css_classes=["tag"]))
                    lb.append(head)
                    for t in d["targets"]:
                        r = Adw.ActionRow(title=t["label"], css_classes=["target"])
                        r.add_suffix(BindField(app, t["lua"], show_mode=False))
                        lb.append(r)
                right.append(lb)
            card.append(right)
            col.append(card)
            jb = Gtk.Button(label=title)
            jb.connect("clicked", lambda _, c=card: scroll.get_vadjustment().set_value(
                c.compute_point(col, Graphene_point())[1].y - 18))
            jumps.append(jb)
        if ws is None:
            mode = Gtk.Box(spacing=6, halign=Gtk.Align.END)
            mode.append(Gtk.Label(label="New combos:", css_classes=["dim-label"]))
            tg = Adw.ToggleGroup()
            tg.add(Adw.Toggle(name="record", label="Record"))
            tg.add(Adw.Toggle(name="type", label="Type"))
            tg.set_active_name(app.bind_mode)
            tg.connect("notify::active-name", lambda g, _: setattr(app, "bind_mode", g.get_active_name()))
            mode.append(tg)
            bar.insert_child_after(mode, dd)

    def on_scope(d, _):
        i = d.get_selected()
        if i == len(scopes) - 1:
            dlg = Adw.AlertDialog(heading="Add a workspace", body="Its name or id, as in your workspace rules.")
            e = Gtk.Entry()
            dlg.set_extra_child(e)
            dlg.add_response("cancel", "Cancel")
            dlg.add_response("add", "Add")
            dlg.set_default_response("add")

            def resp(_d, r):
                if r == "add" and e.get_text().strip():
                    STATE["overrides"].setdefault(e.get_text().strip(), {})
                    app.b_scope_index = list(STATE["overrides"]).index(e.get_text().strip()) + 1
                    app.changed()
                app.show_variant()
            dlg.connect("response", resp)
            dlg.present(app.win)
            return
        app.b_scope_index = i
        # remove the mode toggle that fill() put in the bar, then refill
        c = dd.get_next_sibling()
        if c is not jumps:
            bar.remove(c)
        fill(ws_of(i))

    dd.connect("notify::selected", on_scope)
    fill(ws_of(dd.get_selected()))
    return outer


def Graphene_point():
    gi.require_version("Graphene", "1.0")
    from gi.repository import Graphene
    return Graphene.Point()


# --------------------------------------------------------------------------
# Variant C: search + inspector
# --------------------------------------------------------------------------

C_SECTIONS = {"shape": "Shape", "limits": "Limits & resizing", "looping": "Looping",
              "binds": "Hyprland behaviour switches", "hypr": "Hyprland dispatchers",
              "threecol": "threecol dispatchers"}


def variant_c(app):
    paned = Gtk.Paned(position=320, shrink_start_child=False)
    left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    search = Gtk.SearchEntry(placeholder_text="Search settings and binds", margin_top=8, margin_bottom=8,
                             margin_start=8, margin_end=8)
    left.append(search)
    lb = Gtk.ListBox(css_classes=["navigation-sidebar"])
    left.append(Gtk.ScrolledWindow(child=lb, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
    paned.set_start_child(left)
    insp = Gtk.ScrolledWindow(hexpand=True)
    paned.set_end_child(insp)

    items = [("set", s["name"], s["group"]) for s in SETTINGS] + \
            sorted([("dsp", d["key"], d["table"]) for d in DISPATCHERS], key=lambda i: i[2] == "threecol")
    value_labels = {}

    collapsed = app.c_collapsed
    heads = {}

    def head_row(sect):
        box = Gtk.Box(spacing=6, margin_top=10, margin_bottom=2)
        arrow = Gtk.Image(icon_name="pan-down-symbolic")
        box.append(arrow)
        box.append(Gtk.Label(label=C_SECTIONS[sect], xalign=0, hexpand=True, css_classes=["heading"]))
        count = Gtk.Label(css_classes=["dim-label", "caption"],
                          label=str(sum(1 for i in items if i[2] == sect)))
        box.append(count)
        lr = Gtk.ListBoxRow(child=box, selectable=False, activatable=True,
                            tooltip_text="Collapse or expand")
        lr.item = ("head", sect, sect)
        lr.arrow, lr.count = arrow, count
        heads[sect] = lr
        return lr

    def paint_heads():
        for sect, lr in heads.items():
            c = sect in collapsed
            lr.arrow.set_from_icon_name("pan-end-symbolic" if c else "pan-down-symbolic")
            lr.count.set_visible(c)

    for kind, key, sect in items:
        if sect not in heads:
            lb.append(head_row(sect))
        row = Gtk.Box(spacing=8, margin_top=4, margin_bottom=4, margin_start=18)
        title = SET[key]["label"] if kind == "set" else DSP[key]["label"]
        row.append(Gtk.Label(label=title, xalign=0, hexpand=True, ellipsize=3))
        val = Gtk.Label(css_classes=["dim-label", "caption"], ellipsize=3, max_width_chars=14)
        val.set_label(summary(key) if kind == "set" else keys_summary(DSP[key]))
        value_labels[(kind, key)] = val
        row.append(val)
        lr = Gtk.ListBoxRow(child=row)
        lr.item = (kind, key, sect)
        lr.haystack = " ".join([title, key] + ([t["lua"] + t["label"] for t in DSP[key]["targets"]]
                                               if kind == "dsp" else [SET[key]["desc"]])).lower()
        lb.append(lr)

    def visible(r):
        q = search.get_text().lower()
        kind, _, sect = r.item
        if q:  # searching opens every section, and hides headings with no match
            if kind == "head":
                return any(q in i.haystack for i in rows if i.item[2] == sect)
            return q in r.haystack
        return kind == "head" or sect not in collapsed

    rows = []
    i = 0
    while (r := lb.get_row_at_index(i)) is not None:
        if r.item[0] != "head":
            rows.append(r)
        i += 1

    def toggle(_, r):
        if r.item[0] == "head" and not search.get_text():
            collapsed.symmetric_difference_update({r.item[1]})
            paint_heads()
            lb.invalidate_filter()

    lb.connect("row-activated", toggle)
    lb.set_filter_func(visible)
    search.connect("search-changed", lambda _: lb.invalidate_filter())
    paint_heads()

    def refresh_values():
        for (kind, key), lab in value_labels.items():
            lab.set_label(summary(key) if kind == "set" else keys_summary(DSP[key]))
    app.on_changed = refresh_values

    def show(kind, key):
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=18, margin_bottom=80,
                      margin_start=24, margin_end=24)
        clamp = Adw.Clamp(maximum_size=760, child=col)
        insp.set_child(clamp)
        if kind == "set":
            s = SET[key]
            col.append(GifView(700, s["label"]))
            col.append(Gtk.Label(label=s["label"], css_classes=["title-1"], xalign=0))
            col.append(Gtk.Label(label=s["desc"], wrap=True, xalign=0))
            meta = f"{s['name']}  ·  default {lua_value(s['default'])}"
            if s["name"] in ALSO_SET:
                meta += f"  ·  also set in {ALSO_SET[s['name']]}, overridden by Save"
            col.append(Gtk.Label(label=meta, css_classes=["dim-label", "caption"], xalign=0, wrap=True))
            g = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
            r = Adw.ActionRow(title="All workspaces")
            r.add_suffix(editor(app, key))
            g.append(r)
            col.append(g)
            if s["per_ws"]:
                col.append(Gtk.Label(label="Per workspace", css_classes=["heading"], xalign=0, margin_top=12))
                g = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
                for ws in STATE["overrides"]:
                    r = Adw.ActionRow(title=f"Workspace {ws}")
                    r.add_suffix(editor(app, key, ws, compact=True))
                    g.append(r)
                add = Adw.EntryRow(title="Add a workspace", show_apply_button=True)
                add.connect("apply", lambda e: (STATE["overrides"].setdefault(e.get_text().strip(), {}),
                                                app.changed(), show(kind, key)))
                g.append(add)
                col.append(g)
            elif s["group"] in ("looping", "binds"):
                uses = [d["label"] for d in DISPATCHERS if key in (d["switch"], d["wrap"])]
                col.append(Gtk.Label(label="Changes: " + ", ".join(uses), css_classes=["dim-label"],
                                     xalign=0, wrap=True))
            else:
                col.append(Gtk.Label(label="Global only: the same on every workspace.",
                                     css_classes=["dim-label"], xalign=0))
        else:
            d = DSP[key]
            col.append(GifView(700, d["label"]))
            col.append(Gtk.Label(label=d["label"], css_classes=["title-1"], xalign=0))
            col.append(Gtk.Label(label=d["desc"], wrap=True, xalign=0))
            if d["switch"] or d["wrap"]:
                g = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
                for n in filter(None, (d["switch"], d["wrap"])):
                    r = Adw.ActionRow(title=SET[n]["label"], subtitle=SET[n]["desc"])
                    r.add_suffix(editor(app, n))
                    g.append(r)
                col.append(g)
            head = Gtk.Box(spacing=6, margin_top=12)
            head.append(Gtk.Label(label="Keys", css_classes=["heading"], xalign=0, hexpand=True))
            tg = Adw.ToggleGroup()
            tg.add(Adw.Toggle(name="record", label="Record"))
            tg.add(Adw.Toggle(name="type", label="Type"))
            tg.set_active_name(app.bind_mode)
            tg.connect("notify::active-name", lambda g, _: setattr(app, "bind_mode", g.get_active_name()))
            head.append(tg)
            col.append(head)
            g = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
            for t in d["targets"]:
                r = Adw.ActionRow(title=t["label"], subtitle=t["lua"], subtitle_lines=1)
                r.add_css_class("target")
                r.add_suffix(BindField(app, t["lua"], show_mode=False))
                g.append(r)
            col.append(g)

    lb.connect("row-selected", lambda _, r: r and show(r.item[0], r.item[1]))
    lb.select_row(rows[0])
    return paned


# --------------------------------------------------------------------------
# App shell: header, Save, Settings file preview, floating variant switcher
# --------------------------------------------------------------------------

VARIANTS = [("A", "Sidebar pages", variant_a), ("B", "Topic cards + scope", variant_b),
            ("C", "Search + inspector", variant_c)]

CSS = """
.chip { background: alpha(currentColor, 0.08); border-radius: 999px; padding: 0 2px 0 10px; }
.chip > label { font-family: monospace; font-size: 0.9em; }
.recording { background: alpha(@accent_bg_color, 0.3); }
.gif { border-radius: 8px; background: #1e1e1e; }
.switcher { background: #111; color: #fff; border-radius: 999px; padding: 4px 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,.5); }
.switcher button { color: #fff; }
.tag { font-size: 0.8em; padding: 1px 6px; border-radius: 6px; background: alpha(@accent_bg_color, .2); }
row.target { padding-left: 24px; }
.monospace { font-family: monospace; }
"""


class App(Adw.Application):
    def __init__(self, variant):
        super().__init__(application_id="dev.threecol.SettingsPrototype",
                         flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.vi = [v[0] for v in VARIANTS].index(variant)
        self.recording = None
        self.bind_mode = "record"
        self.b_scope_index = 0
        self.c_collapsed = {"limits", "looping", "binds"}
        self.on_changed = None

    def do_activate(self):
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 800)
        self.win = Adw.ApplicationWindow(application=self, default_width=1200, default_height=820)
        self.title = Adw.WindowTitle(title="threecol Settings")
        hb = Adw.HeaderBar(title_widget=self.title)
        self.save = Gtk.Button(label="Save", css_classes=["suggested-action"])
        self.save.connect("clicked", self.on_save)
        hb.pack_end(self.save)
        preview = Gtk.Button(label="Settings file", tooltip_text="What Save would write")
        preview.connect("clicked", self.on_preview)
        hb.pack_end(preview)
        reimp = Gtk.Button(icon_name="document-revert-symbolic", tooltip_text="Re-import from my config")
        reimp.connect("clicked", lambda _: self.toast("Prototype: re-import isn't built"))
        hb.pack_start(reimp)
        self.tv = Adw.ToolbarView()
        self.tv.add_top_bar(hb)
        ov = Gtk.Overlay(child=self.tv)
        ov.add_overlay(self._switcher())
        self.toasts = Adw.ToastOverlay(child=ov)
        self.win.set_content(self.toasts)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        self.win.add_controller(keys)
        click = Gtk.GestureClick(button=0, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        click.connect("pressed", self.on_click)
        self.win.add_controller(click)

        self.show_variant()
        self.changed()
        self.win.present()
        if shot := __import__("os").environ.get("PROTO_SHOT"):
            GLib.timeout_add(2500, self._shot, shot)

    def _shot(self, path):
        w, h = self.win.get_width(), self.win.get_height()
        snap = Gtk.Snapshot()
        Gtk.WidgetPaintable(widget=self.win).snapshot(snap, w, h)
        self.win.get_renderer().render_texture(snap.to_node(), None).save_to_png(path)
        self.quit()
        return False

    def _switcher(self):
        box = Gtk.Box(spacing=4, css_classes=["switcher"], halign=Gtk.Align.CENTER,
                      valign=Gtk.Align.END, margin_bottom=16)
        prev = Gtk.Button(icon_name="go-previous-symbolic", css_classes=["flat", "circular"])
        nxt = Gtk.Button(icon_name="go-next-symbolic", css_classes=["flat", "circular"])
        self.vlabel = Gtk.Label(margin_start=8, margin_end=8)
        prev.connect("clicked", lambda _: self.cycle(-1))
        nxt.connect("clicked", lambda _: self.cycle(1))
        for w in (prev, self.vlabel, nxt):
            box.append(w)
        return box

    def cycle(self, step):
        self.vi = (self.vi + step) % len(VARIANTS)
        self.show_variant()

    def show_variant(self):
        key, name, build = VARIANTS[self.vi]
        self.recording = None
        self.on_changed = None
        self.vlabel.set_label(f"PROTOTYPE  {key} ({name})")
        self.tv.set_content(build(self))
        print(f"[variant {key}: {name}]", file=sys.stderr)

    # state surfacing
    def changed(self):
        def norm(st):
            return json.dumps(st | {"binds": {k: v for k, v in st["binds"].items() if v}}, sort_keys=True)

        dirty = norm(STATE) != norm(SAVED)
        self.title.set_subtitle("Unsaved changes" if dirty else "Saved")
        self.save.set_sensitive(dirty)
        if self.on_changed:
            self.on_changed()

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=3))

    def clash(self, combo, lua):
        for other, combos in STATE["binds"].items():
            if other != lua and any(c["combo"] == combo for c in combos):
                d, t = TARGETS[other]
                return f"{d['label']}: {t['label']}"
        return None

    def on_save(self, _):
        global SAVED
        print("----- Settings file (not written; prototype) -----")
        print(settings_file())
        SAVED = copy.deepcopy(STATE)
        self.changed()
        self.toast("Saved (prototype: printed to the terminal, nothing written)")

    def on_preview(self, _):
        dlg = Adw.Dialog(title="Settings file", content_width=760, content_height=560)
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        view = Gtk.TextView(editable=False, monospace=True, top_margin=12, left_margin=12)
        view.get_buffer().set_text(settings_file())
        tv.set_content(Gtk.ScrolledWindow(child=view))
        dlg.set_child(tv)
        dlg.present(self.win)

    # key capture
    def on_key(self, ctrl, keyval, keycode, state):
        if self.recording:
            name = Gdk.keyval_name(keyval) or ""
            if name == "Escape":
                self.recording.finish(None)
                return True
            if name in MODIFIER_KEYS:
                return True
            if self.recording.mouse:
                return True
            # name the key unshifted, from the keycode
            ok, base, *_ = Gdk.Display.get_default().translate_key(keycode, 0, 0)
            key = Gdk.keyval_name(base if ok else keyval) or name
            key = key.upper() if len(key) == 1 else key
            self.recording.finish(" + ".join(mods_of(state) + [key]))
            return True
        if state & Gdk.ModifierType.ALT_MASK and keyval in (Gdk.KEY_Left, Gdk.KEY_Right):
            self.cycle(-1 if keyval == Gdk.KEY_Left else 1)
            return True
        return False

    def on_click(self, gesture, n, x, y):
        if self.recording and self.recording.mouse:
            btn = gesture.get_current_button()
            state = gesture.get_current_event_state()
            self.recording.finish(" + ".join(mods_of(state) + [f"mouse:{271 + btn}"]))
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="A", choices=[v[0] for v in VARIANTS])
    args = ap.parse_args()
    sys.exit(App(args.variant).run([sys.argv[0]]))
