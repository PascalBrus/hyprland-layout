"""threecol-settings: the Settings app's window (GTK 4 and libadwaita).

    python3 settings/app.py [--config PATH/hyprland.lua] [--select left_rows] [--uninstall]

The thin GTK layer over catalogue, model, controls, per_workspace, monitors, search,
settings_file, resolve, lua_import, clashes, config_locate, errors, saving,
history, detect and installer. It isn't unit-tested; it is checked by
running it.
"""

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import catalogue  # noqa: E402
import clashes  # noqa: E402
import history  # noqa: E402
import hypr  # noqa: E402
import installer  # noqa: E402
import lua_import  # noqa: E402
import monitors  # noqa: E402
import resolve  # noqa: E402
import saving  # noqa: E402
import settings_file  # noqa: E402
import config_locate  # noqa: E402
import detect  # noqa: E402
from controls import control  # noqa: E402
from gif_view import gif_view  # noqa: E402
from keys import CANCEL, DESCRIPTION, FIXED, SWITCHES, ComboError, clicked, recorded  # noqa: E402
from model import Model, text_of  # noqa: E402
from per_workspace import rows as workspace_rows, scope_note  # noqa: E402
from scope import workspace_title  # noqa: E402
from search import hits  # noqa: E402

APP_ID = installer.APP_ID
HERE = Path(__file__).resolve().parent
TITLE = "threecol settings"
DOT = "●"
AUTORELOAD_NOTE = "https://github.com/PascalBrus/hyprland-layout/blob/master/settings/README.md#autoreload-off"
LOAD_STEP = "https://github.com/PascalBrus/hyprland-layout#install-with-hyprpm"
UNINSTALL = "https://github.com/PascalBrus/hyprland-layout/blob/master/settings/README.md#uninstall"
NOT_LOADED = ("threecol isn't loaded: changes are saved but take effect once it is."
              f' Load it at start-up with <tt>hyprpm reload</tt>: <a href="{LOAD_STEP}">Install with hyprpm</a>')
UPDATE = "hyprpm update"
NEEDS_NEWER = "Needs a newer threecol"

CSS = """
.dirty-dot { color: @accent_color; font-size: 0.7em; }
.warning-badge { color: @warning_color; }
.rule-warning { padding: 8px 12px; }
.gif-placeholder { min-height: 180px; }
banner.save-errors > revealer > widget { background-color: alpha(@error_color, 0.35); }
banner.config-warnings > revealer > widget { background-color: alpha(@warning_color, 0.35); }
revealer.outside-edit > box { background-color: alpha(@warning_color, 0.35); }
"""


class App(Adw.Application):
    def __init__(self, located: config_locate.Located, select: str | None = None):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.located = located
        self.first = select
        self.choosing = False  # the file chooser for hyprland.lua shows

    def do_startup(self):
        Adw.Application.do_startup(self)
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.set_accels_for_action("win.save", ["<Control>s"])

    def do_activate(self):
        # A second launch lands here in the first copy: bring its window forward.
        window = self.props.active_window
        if window is not None:
            window.present()
            hypr.focus_window(os.getpid())
        elif self.located.entry is not None:
            self.open_window(self.located.entry, self.located.how)
        elif not self.choosing:
            self.choose_config()

    def open_window(self, entry: Path, how: str):
        Window(self, entry, settings_file_of(catalogue.load(), entry), how, self.first).present()

    def choose_config(self):
        """Nothing found, or several Hyprlands and none named: the user points to hyprland.lua."""
        self.choosing = True
        self.hold()
        lua = Gtk.FileFilter(name="Lua files")
        lua.add_pattern("*.lua")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(lua)
        dialog = Gtk.FileDialog(title=f"Choose your hyprland.lua ({self.located.how})", filters=filters,
                                default_filter=lua)

        def chosen(dialog, result):
            self.choosing = False
            try:
                file = dialog.open_finish(result)
            except GLib.Error:
                file = None
            if file is not None and file.get_path():
                self.open_window(Path(file.get_path()), f"chosen by you ({self.located.how})")
            self.release()

        dialog.open(None, None, chosen)


class Window(Adw.ApplicationWindow):
    def __init__(self, app: App, entry: Path, path: Path, how: str, select: str | None = None):
        super().__init__(application=app, default_width=1150, default_height=760)
        self.entry = entry
        self.path = path
        self.how = _confirmed(entry, how)
        self.state = config_locate.state_dir(os.environ)
        self.require = None  # the config_locate.Require that loads the Settings file, once checked
        self.uninstalled = False  # by the plugin-gone offer: the window stays until closed
        self.consent = None  # the Consent while a dialog answered through answer() shows
        self.cat = catalogue.load()
        saved, saved_overrides, saved_binds, unreadable, first_start = {}, {}, {}, None, False
        # What the saved Settings file unbinds and binds once Hyprland loads it.
        saved_unbind, self.unbound, self.bound = [], [], []
        self.saved_text = None  # the Settings file as read or last saved
        try:
            text = self.saved_text = path.read_text()
            saved = settings_file.read(self.cat, text)
            saved_overrides = settings_file.read_overrides(self.cat, text)
            saved_binds = settings_file.read_binds(self.cat, text)
            saved_unbind = settings_file.read_unbinds(text)
            self.unbound, self.bound = settings_file.read_unbound(text), settings_file.read_bound(text)
        except FileNotFoundError:
            first_start = True
        except (OSError, UnicodeDecodeError) as e:
            unreadable = f"Couldn't read {path.name}, starting from the defaults: {_why(e)}"
        self.model = Model(self.cat, saved, saved_overrides, saved_binds, saved_unbind)
        # The user's own files are read on every start, for "also set in", the
        # rules' layouts and the binds that clash; their values and binds are
        # taken only on first start and Re-import.
        if first_start:
            self.take_import(set())
        else:
            found = lua_import.read(self.cat, entry, skip=path)
            self.also_set = {name: s.where for name, s in found.settings.items()}
            self.couldnt, self.rules, self.found_binds = [], found.rules, found.binds
        self.layouts = hypr.layouts(self.rules)
        self.move_toast = None  # the "taken from · Undo" toast while it shows
        # What a saved Settings file unbinds and binds, until Hyprland has loaded it.
        self.pending_binds = None
        self.saving = saving.Saving(hypr, history.History(self.state / "history"))
        self.known = self.saved_text  # the Settings file as the app last knew it on disk
        self.monitor = None  # the Gio.FileMonitor on the Settings file
        self.undo_offer = False  # the next Save toast has Undo Save
        self.detected = detect.detect(self.cat, hypr)  # which settings the running threecol build has
        self.timer = None  # the GLib source of the wait for a Save's reload
        self.events = self._watch_reloads()
        self.read_live_binds()
        self.settings = {s.name: s for s in self.cat.settings}
        self.entries = {**self.settings, **{d.readme: d for d in self.cat.dispatchers}}
        self.selected = self.entries.get(select, self.cat.settings[0])
        # The monitor selector: its choices, and the one being viewed (None: All monitors).
        self.found_monitors = hypr.monitors()
        self.monitor_choices = monitors.choices(self.found_monitors, self.model)
        self.viewing = self.monitor_choices[0]
        self.expanded = {group: True for group in self.cat.groups}  # for the session
        self.searching = False
        self.key_mode = "type"  # the Keys group's Record / Type switch, for the session
        self.recording = None  # (target, its record button) while one records
        self.grab = hypr.KeyGrab([], None)
        self.grab_for = None  # the (dispatcher, key mode) self.grab was asked for
        self._record_controllers()

        self.save_action = Gio.SimpleAction.new("save", None)
        self.save_action.connect("activate", lambda *_: self.save())
        self.add_action(self.save_action)
        # win.open("<setting name or dispatcher readme>") opens that entry's
        # inspector. The switch ↔ dispatcher links use it, and it is on
        # D-Bus (org.gtk.Actions), which the live checks call: a list row has
        # no AT-SPI action.
        open_action = Gio.SimpleAction.new("open", GLib.VariantType.new("s"))
        open_action.connect("activate", lambda _a, name: self.select(self.entries[name.get_string()])
                            if name.get_string() in self.entries else None)
        self.add_action(open_action)
        # The consent dialog's buttons, also on D-Bus for the live checks: an
        # Adw dialog's content doesn't reach AT-SPI in the nested session.
        answer = Gio.SimpleAction.new("consent", GLib.VariantType.new("s"))
        answer.connect("activate", lambda _a, choice: self.answer(choice.get_string()))
        self.add_action(answer)
        move = Gio.SimpleAction.new("move-settings", None)
        move.connect("activate", lambda *_: self.choose_settings_place())
        self.add_action(move)
        move_to = Gio.SimpleAction.new("move-settings-to", GLib.VariantType.new("s"))
        move_to.connect("activate", lambda _a, where: self.move_settings(Path(where.get_string())))
        self.add_action(move_to)
        # #115: Discard changes, Undo Save, Restore earlier version… and the
        # outside-edit bar's buttons; restore-version-at (a history path) and
        # outside ("reload"/"keep") are for the live checks too.
        self.discard_action = Gio.SimpleAction.new("discard", None)
        self.discard_action.connect("activate", lambda *_: self.discard())
        self.add_action(self.discard_action)
        self.undo_save_action = Gio.SimpleAction.new("undo-save", None)
        self.undo_save_action.connect("activate", lambda *_: self.undo_save())
        self.undo_save_action.set_enabled(False)
        self.add_action(self.undo_save_action)
        versions = Gio.SimpleAction.new("restore-version", None)
        versions.connect("activate", lambda *_: self.show_versions())
        self.add_action(versions)
        version_at = Gio.SimpleAction.new("restore-version-at", GLib.VariantType.new("s"))
        version_at.connect("activate", lambda _a, at: self.restore_version(Path(at.get_string())))
        self.add_action(version_at)
        outside = Gio.SimpleAction.new("outside", GLib.VariantType.new("s"))
        outside.connect("activate", lambda _a, choice: self.answer_outside(choice.get_string()))
        self.add_action(outside)
        config_errors = Gio.SimpleAction.new("config-errors", None)
        config_errors.connect("activate", lambda *_: self.show_config_errors())
        self.add_action(config_errors)
        check_again = Gio.SimpleAction.new("check-again", None)
        check_again.connect("activate", lambda *_: self.check_again())
        self.add_action(check_again)
        about = Gio.SimpleAction.new("about", None)
        about.connect("activate", lambda *_: self.show_about())
        self.add_action(about)
        # #120: the plugin-gone offer, the banner's button; on D-Bus for the live checks.
        uninstall = Gio.SimpleAction.new("uninstall", None)
        uninstall.connect("activate", lambda *_: self.ask_uninstall())
        self.add_action(uninstall)
        # #126: the state of the monitor selector's radio items: a description,
        # "" for All monitors.
        self.view_action = Gio.SimpleAction.new_stateful("view-monitor", GLib.VariantType.new("s"),
                                                         GLib.Variant("s", ""))
        self.view_action.connect("change-state", lambda _a, to: self.view_monitor(to.get_string() or None))
        self.add_action(self.view_action)
        unavailable = Gio.SimpleAction.new("monitor-unavailable", None)
        unavailable.set_enabled(False)  # greys out the monitors that can't be picked
        self.add_action(unavailable)
        # #129: the selector's Add a monitor… asks for a description.
        add_monitor = Gio.SimpleAction.new("add-monitor", None)
        add_monitor.connect("activate", lambda *_: self.ask_monitor())
        self.add_action(add_monitor)

        self.title = Adw.WindowTitle(title=TITLE)
        header = Adw.HeaderBar(title_widget=self.title)
        save = Gtk.Button(label="Save", action_name="win.save", tooltip_text="Save (Ctrl+S)")
        save.add_css_class("suggested-action")
        header.pack_end(save)
        # Beside Save, which a warning never disables.
        self.warning_count = Gtk.Label(css_classes=["warning"], visible=False)
        header.pack_end(self.warning_count)
        self.missing_count = Gtk.Label(css_classes=["dim-label"], visible=False,
                                       tooltip_text=f"Your threecol build lacks them: {UPDATE}, then Check again")
        header.pack_end(self.missing_count)
        self.monitor_button = Gtk.MenuButton(label=monitors.ALL, always_show_arrow=True,
                                             menu_model=self._monitor_menu(),
                                             tooltip_text="Which monitor's settings you're looking at")
        header.pack_start(self.monitor_button)
        preview = Gtk.Button(label="Settings file", tooltip_text="What Save would write")
        preview.connect("clicked", lambda *_: self.show_file())
        header.pack_start(preview)
        reimport = Gtk.Button(label="Re-import from my config",
                              tooltip_text=f"Start again from {entry} and the files it requires")
        reimport.connect("clicked", lambda *_: self.reimport())
        header.pack_start(reimport)
        self.couldnt_button = Gtk.Button(tooltip_text="What import couldn't read, to redo by hand")
        self.couldnt_button.add_css_class("warning")
        self.couldnt_button.connect("clicked", lambda *_: self.show_couldnt())
        header.pack_start(self.couldnt_button)
        menu = Gio.Menu()
        menu.append("Discard changes", "win.discard")
        menu.append("Restore earlier version…", "win.restore-version")
        menu.append("Move Settings file…", "win.move-settings")
        menu.append("Check threecol again", "win.check-again")
        menu.append("About threecol settings", "win.about")
        self.errors_menu = Gio.Menu()  # "Hyprland config has errors", while it has
        menu.append_section(None, self.errors_menu)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu"))

        # What detection found (#101): Hyprland down, or threecol not loaded.
        self.down_banner = Adw.Banner(title="Hyprland isn't running: changes are saved and take effect the next"
                                            " time it starts", button_label="Check again", use_markup=False)
        self.down_banner.connect("button-clicked", lambda *_: self.check_again())
        self.plugin_banner = Adw.Banner(title=NOT_LOADED, button_label="Check again", use_markup=True)
        self.plugin_banner.connect("button-clicked", lambda *_: self.ask_uninstall() if self.offer_uninstall()
                                   else self.check_again())
        # The paths in use, always shown.
        self.where_label = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE, selectable=True,
                                     css_classes=["dim-label", "caption"], margin_start=12, margin_end=12,
                                     margin_top=4, margin_bottom=4)
        self.require_banner = Adw.Banner(button_label="Add the line…", use_markup=False)
        self.require_banner.connect("button-clicked", lambda *_: self.ask_to_add())
        self.after_banner = Adw.Banner(use_markup=False)
        # What the last Save did (#98): errors in the Settings file, new errors elsewhere, autoreload off.
        self.save_banner = Adw.Banner(button_label="Restore previous save", use_markup=False,
                                      css_classes=["save-errors"])
        self.save_banner.connect("button-clicked", lambda *_: self.restore_previous())
        self.new_errors_banner = Adw.Banner(use_markup=False, css_classes=["config-warnings"])
        self.apply_banner = Adw.Banner(
            title="Autoreload is off. Run <tt>hyprctl reload</tt> to apply."
                  f' <a href="{AUTORELOAD_NOTE}">Autoreload off</a>',
            button_label="Copy command", use_markup=True)
        self.apply_banner.connect("button-clicked", lambda *_: self.copy("hyprctl reload", "Copied the command"))
        self.outside_bar = self._outside_bar()

        self.toasts = Adw.ToastOverlay(child=self._body())
        view = Adw.ToolbarView(content=self.toasts)
        view.add_top_bar(header)
        view.add_top_bar(self.where_label)
        view.add_top_bar(self.down_banner)
        view.add_top_bar(self.plugin_banner)
        view.add_top_bar(self.require_banner)
        view.add_top_bar(self.after_banner)
        view.add_top_bar(self.save_banner)
        view.add_top_bar(self.new_errors_banner)
        view.add_top_bar(self.apply_banner)
        view.add_top_bar(self.outside_bar)
        self.set_content(view)
        self.show_where()
        self.show_detected()
        self.refresh()
        self.show_inspector()
        self.check_require()
        self.show_save_result()
        self.watch_file()
        self.connect("close-request", lambda *_: self.on_close())
        if unreadable:
            self.toasts.add_toast(Adw.Toast(title=unreadable, timeout=0))
        if first_start:
            self.toasts.add_toast(Adw.Toast(title=f"Imported from {entry.name}: nothing is saved yet"))

    # ── import ───────────────────────────────────────────────────────────

    def take_import(self, settings_file_sets):
        """Start the model again from the user's files (and Hyprland's live values)."""
        got = lua_import.import_config(self.cat, self.entry, hypr, skip=self.path,
                                       settings_file_sets=settings_file_sets)
        self.model.take(got.values, got.overrides, got.binds, got.unbind)
        self.also_set, self.couldnt, self.rules = got.also_set, got.couldnt, got.rules
        self.found_binds = got.found_binds

    def reimport(self):
        self.end_move()  # its Undo would act on the imported binds
        try:
            sets = set(settings_file.read(self.cat, self.path.read_text()))
        except (OSError, UnicodeDecodeError):
            sets = set()
        self.take_import(sets)
        self.layouts = hypr.layouts(self.rules)
        self.read_live_binds()
        self.show_inspector()
        self.refresh()
        self.toasts.add_toast(Adw.Toast(title=f"Imported again from {self.entry.name}"))

    def show_couldnt(self):
        group = Adw.PreferencesGroup(
            description="Redo these by hand in the app. A value that couldn't be read uses the default.")
        for problem in self.couldnt:
            group.add(Adw.ActionRow(title=problem.what, subtitle=problem.where, use_markup=False,
                                    subtitle_selectable=True))
        page = Adw.PreferencesPage()
        page.add(group)
        header = Adw.HeaderBar(title_widget=Adw.WindowTitle(title="Couldn't import", subtitle=str(self.entry)))
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(header)
        Adw.Dialog(child=view, content_width=720, content_height=480).present(self)

    # ── the list ─────────────────────────────────────────────────────────

    def _body(self):
        self.search = Gtk.SearchEntry(placeholder_text="Search settings and dispatchers", margin_start=12,
                                      margin_end=12, margin_top=12, margin_bottom=6)
        self.search.connect("search-changed", lambda *_: self.apply_search())

        sections = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, margin_start=12, margin_end=12,
                               margin_bottom=12, valign=Gtk.Align.START)
        sections.add_css_class("boxed-list")
        self.sections = {}  # group -> (expander, count label, dot label)
        self.rows = {}  # entry key -> (row, value label, dot label)
        self.badges = {}  # setting name or dispatcher readme -> its warning badge
        self.monitor_marks = {}  # setting name -> its mark: the monitor viewed overrides it
        for group in self.cat.groups:
            expander = Adw.ExpanderRow(title=group, expanded=True, use_markup=False)
            count = Gtk.Label(css_classes=["dim-label"])
            dot = Gtk.Label(label=DOT, css_classes=["dirty-dot"], tooltip_text="Holds unsaved changes")
            expander.add_suffix(dot)
            expander.add_suffix(count)
            expander.connect("notify::expanded", self.on_expanded, group)
            self.sections[group] = (expander, count, dot)
            sections.append(expander)
        for entry in (*self.cat.settings, *self.cat.dispatchers):
            row = Adw.ActionRow(title=entry.label, activatable=True, use_markup=False)
            value = Gtk.Label(css_classes=["dim-label"], ellipsize=Pango.EllipsizeMode.END, max_width_chars=22)
            dot = Gtk.Label(label=DOT, css_classes=["dirty-dot"], tooltip_text="Unsaved change")
            row.add_suffix(value)
            row.add_suffix(dot)
            if isinstance(entry, catalogue.Setting) and entry.per_workspace:
                mark = Gtk.Image(icon_name="video-display-symbolic", css_classes=["dim-label"], visible=False,
                                 tooltip_text="Set on this monitor")
                mark.update_property([Gtk.AccessibleProperty.LABEL], ["Set on this monitor"])
                row.add_suffix(mark)
                self.monitor_marks[entry.name] = mark
            badge = Gtk.Image(icon_name="dialog-warning-symbolic", css_classes=["warning-badge"], visible=False,
                              tooltip_text="Involved in a warning")
            badge.update_property([Gtk.AccessibleProperty.LABEL], ["Warning"])
            row.add_prefix(badge)
            self.badges[entry.name if isinstance(entry, catalogue.Setting) else entry.readme] = badge
            row.connect("activated", lambda _row, e=entry: self.select(e))
            self.sections[entry.group][0].add_row(row)
            self.rows[_key(entry)] = (row, value, dot)

        scroll = Gtk.ScrolledWindow(child=sections, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        left.append(self.search)
        left.append(scroll)

        self.inspector = Adw.Bin()
        right = Gtk.ScrolledWindow(child=self.inspector, hexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        # A tall inspector would otherwise get its minimum height, and the GIF,
        # which may shrink, would give up the difference.
        right.get_child().set_vscroll_policy(Gtk.ScrollablePolicy.NATURAL)
        self.inspector_scroll = right
        paned = Gtk.Paned(start_child=left, end_child=right, position=430, shrink_start_child=False,
                          shrink_end_child=False)
        return paned

    def on_expanded(self, expander, _pspec, group):
        if not self.searching:
            self.expanded[group] = expander.get_expanded()
        self.refresh()

    def apply_search(self):
        query = self.search.get_text()
        was_searching, self.searching = self.searching, bool(query.strip())
        found = hits(self.cat, query)
        shown = {_key(e) for entries in found.values() for e in entries}
        for key, (row, _value, _dot) in self.rows.items():
            row.set_visible(key in shown)
        for group, (expander, _count, _dot) in self.sections.items():
            expander.set_visible(group in found)
            if not self.searching:
                expander.set_expanded(self.expanded[group])
            elif not was_searching:
                expander.set_expanded(True)
        self.refresh()

    def select(self, entry):
        if entry is not self.selected:
            self.end_move()  # leaving the screen makes a move final
        self.selected = entry
        self.show_inspector()

    # ── the monitor selector ─────────────────────────────────────────────

    def _monitor_menu(self):
        menu = Gio.Menu()
        for c in self.monitor_choices:
            label = c.label.replace("_", "__")  # a menu label's _ marks a mnemonic
            if c.why_not:
                menu.append(f"{label} ({c.why_not})", "win.monitor-unavailable")
            else:
                item = Gio.MenuItem.new(label, None)
                item.set_action_and_target_value("win.view-monitor", GLib.Variant("s", c.monitor or ""))
                menu.append_item(item)
        add = Gio.Menu()
        add.append("Add a monitor…", "win.add-monitor")
        menu.append_section(None, add)
        return menu

    def update_monitor_choices(self):
        """The selector's choices again, now that the model's monitors may have changed (Save, Discard,
        a monitor added); back to All monitors if the one viewed has left. False if it has."""
        now = monitors.choices(self.found_monitors, self.model)
        if now != self.monitor_choices:
            self.monitor_choices = now
            self.monitor_button.set_menu_model(self._monitor_menu())
        viewing = next((c for c in now if c.monitor == self.viewing.monitor and not c.why_not), None)
        if viewing is None:
            self.view_monitor(None)
            return False
        self.viewing = viewing
        return True

    def ask_monitor(self):
        """Add a monitor…: a description typed by hand, refused with the reason while it can't be used."""
        entry = Gtk.Entry(placeholder_text="Description, as hyprctl monitors all shows it", activates_default=True)
        dialog = Adw.AlertDialog(heading="Add a monitor",
                                 body="Its overrides match the monitor whose description starts with this,"
                                      " connected or not.",
                                 extra_child=entry)
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("add", "Add")
        dialog.set_response_appearance("add", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("add")
        dialog.set_close_response("cancel")
        dialog.set_response_enabled("add", False)
        body = dialog.get_body()

        def check(*_):
            try:
                monitors.typed(entry.get_text())
            except ValueError as e:
                dialog.set_body(body if not entry.get_text().strip() else f"{e}.")
                dialog.set_response_enabled("add", False)
                return
            dialog.set_body(body)
            dialog.set_response_enabled("add", True)
        entry.connect("changed", check)
        dialog.connect("response", lambda _d, choice: choice == "add" and self.add_monitor(entry.get_text()))
        dialog.present(self)

    def add_monitor(self, text):
        """A monitor by its typed description: listed (not connected, unless Hyprland knows it) and viewed."""
        try:
            description = monitors.typed(text)
        except ValueError as e:
            self.toasts.add_toast(Adw.Toast(title=str(e), use_markup=False))
            return
        if not any(c.monitor == description for c in self.monitor_choices):
            self.model.add_scope((description, None))  # empty until set; Save drops it again
            self.update_monitor_choices()
        self.view_monitor(description)

    def view_monitor(self, monitor):
        """Look at `monitor`'s settings (a description; None: All monitors), keeping the selection,
        search and both lists' scroll."""
        choice = next((c for c in self.monitor_choices if c.monitor == monitor and not c.why_not), None)
        if choice is None:
            return
        self.end_move()
        self.view_action.set_state(GLib.Variant("s", monitor or ""))
        self.viewing = choice
        self.monitor_button.set_label(choice.short)
        scroll = self.inspector_scroll.get_vadjustment()
        at = scroll.get_value()
        self.show_inspector()
        self.refresh()
        # The rebuilt inspector has its height once laid out.
        GLib.idle_add(lambda: scroll.set_value(at) and False)

    # ── state shown everywhere ───────────────────────────────────────────

    def refresh(self):
        if not self.update_monitor_choices():
            return  # view_monitor(None) refreshed
        changed = self.model.changed()
        # With nothing unsaved, Save may still write another file: a bind in the
        # user's files came or went, so a key is now kept or left to theirs.
        lua = None if self.model.dirty or self.saved_text is None else self.settings_lua()
        stale = lua is not None and settings_file.binds_part(lua) != settings_file.binds_part(self.saved_text)
        # The running build gained or lost a setting the file writes commented out.
        build = lua is not None and (settings_file.needs_newer(self.cat, lua)
                                     != settings_file.needs_newer(self.cat, self.saved_text))
        stale = stale or build
        self.title.set_subtitle("Unsaved changes" if self.model.dirty
                                else "Saved; your binds changed, Save updates the file" if stale and not build
                                else "Saved; your threecol build changed, Save updates the file" if stale
                                else "Saved, not applied yet" if self.saving.unapplied else "Saved")
        self.title.set_title(TITLE if self.viewing.monitor is None else f"{TITLE} on {self.viewing.short}")
        self.title.set_tooltip_text(self.viewing.label)
        self.couldnt_button.set_label(f"Couldn't import ({len(self.couldnt)})")
        self.couldnt_button.set_visible(bool(self.couldnt))
        self.save_action.set_enabled(self.model.dirty or stale)
        self.discard_action.set_enabled(self.model.dirty)
        marked = monitors.overridden(self.model, self.viewing.monitor)
        for entry in self.cat.settings:
            row, value, dot = self.rows[_key(entry)]
            value.set_label(monitors.shown(self.model, entry, self.viewing.monitor).text)
            dot.set_visible(entry.name in changed)
            if entry.name in self.monitor_marks:
                self.monitor_marks[entry.name].set_visible(entry.name in marked)
            lacks = entry.name in self.detected.missing  # greyed out in place, still searchable
            row.set_subtitle(NEEDS_NEWER if lacks else "")
            (row.add_css_class if lacks else row.remove_css_class)("dim-label")
        targets = self.model.changed_targets()
        for entry in self.cat.dispatchers:
            _row, value, dot = self.rows[_key(entry)]
            value.set_label(self.model.keys_text(entry))
            value.set_tooltip_text(self.model.keys_text(entry))
            dot.set_visible(any(t.lua in targets for t in entry.targets))
        self.refresh_warnings()
        groups = self.model.changed_groups()
        for group, (expander, count, dot) in self.sections.items():
            collapsed = not expander.get_expanded()
            rows = [row for key, (row, _v, _d) in self.rows.items() if self._group(key) == group]
            count.set_label(str(sum(row.get_visible() for row in rows)))
            count.set_visible(collapsed)
            dot.set_visible(collapsed and group in groups)
        if getattr(self, "monitor_back", None) and isinstance(self.selected, catalogue.Setting):
            s = monitors.shown(self.model, self.selected, self.viewing.monitor)
            self.monitor_row.set_subtitle(s.source or "")
            self.monitor_back.set_visible(s.source is None)
        if getattr(self, "reset_button", None) and isinstance(self.selected, catalogue.Setting):
            self.reset_button.set_visible(self.selected.name in self.model.changed_globals())
        if isinstance(self.selected, catalogue.Setting) and self.selected.per_workspace:
            for r in workspace_rows(self.model, self.selected, self.layouts, self.viewing.monitor):
                if r.scope in getattr(self, "workspace_widgets", {}):
                    text, dot, row, note = self.workspace_widgets[r.scope]
                    text.set_label(r.text)
                    dot.set_visible(r.dirty)
                    row.set_subtitle(_joined(r.source, note))

    # ── key clashes ──────────────────────────────────────────────────────

    def read_live_binds(self):
        """The binds outside the app, from what Hyprland holds now and the user's files."""
        self.outside = clashes.outside(hypr.binds(), self.bound, self.found_binds, self.unbound)

    def settled(self):
        return clashes.settle(self.outside, self.found_binds, self.model.unbind())

    def doubles(self):
        """Each chip's other binds: outside ones, and the user's own that Save can't remove."""
        return clashes.doubles(self.model.binds(), self.settled().others, self.model.label)

    def moved(self, move):
        """A combo was taken from other targets: say so, with Undo, until the screen is left or Saved."""
        self.end_move()
        labels = " and ".join(self.model.label(lua) for lua in move.taken_from)
        toast = Adw.Toast(title=f"{move.combo} taken from {labels}",
                          button_label="Undo", timeout=0, use_markup=False)
        toast.connect("button-clicked", lambda *_: self.undo_move(move))
        toast.connect("dismissed", lambda t: setattr(self, "move_toast", None) if self.move_toast is t else None)
        self.move_toast = toast
        self.toasts.add_toast(toast)

    def undo_move(self, move):
        self.move_toast = None
        self.model.undo_move(move)
        self.show_inspector()
        self.refresh()

    def end_move(self):
        """Close the Undo toast: the move is final."""
        if self.move_toast is not None:
            toast, self.move_toast = self.move_toast, None
            toast.dismiss()

    def refresh_warnings(self):
        """Recomputed on every change: the badges, the count by Save, the inspector's warnings."""
        found = resolve.warnings(self.model.values(), self.model.overrides())
        involved = {name for w in found for name in w.settings}
        for name, badge in self.badges.items():
            if name in self.settings:
                badge.set_visible(name in involved)
        doubles = self.doubles()
        for d in self.cat.dispatchers:
            n = sum(1 for (lua, _combo) in doubles if any(t.lua == lua for t in d.targets))
            text = f"{n} double bind{'' if n == 1 else 's'}"
            self.badges[d.readme].set_visible(n > 0)
            self.badges[d.readme].set_tooltip_text(text)
            self.badges[d.readme].update_property([Gtk.AccessibleProperty.LABEL], [text])
        count = len(found) + len(doubles)
        self.warning_count.set_label(f"{count} warning{'' if count == 1 else 's'}")
        self.warning_count.set_visible(bool(count))
        setting = self.selected
        if not isinstance(setting, catalogue.Setting) or getattr(self, "control_warnings", None) is None:
            return
        # A warning goes on the control of the scope it belongs to: the global
        # control, or under a monitor its Monitor override's, or a workspace's
        # row. A global-only setting has no rows, so it shows them under its control.
        monitor = self.viewing.monitor
        if monitor is None:
            here = [w for w in found if w.scope is None or not setting.per_workspace]
        else:
            here = [w for w in found if w.scope == (monitor, None)
                    or not setting.per_workspace and w.scope is not None and w.scope[0] == monitor]
        self._fill_warnings(self.control_warnings, setting, [w for w in here if setting.name in w.settings])
        for scope, (row, box) in self.workspace_warnings.items():
            mine = [w for w in found if w.scope == scope and setting.name in w.settings]
            self._fill_warnings(box, setting, mine)
            row.set_visible(bool(mine))

    def _fill_warnings(self, box, setting, found):
        if getattr(box, "shown", None) == found:
            return  # unchanged: keep the widgets
        box.shown = found
        while child := box.get_first_child():
            box.remove(child)
        for w in found:
            box.append(self._warning(setting, w))
        box.set_visible(bool(found))

    def _warning(self, setting, w):
        """An inline warning: what is wrong, links to the other settings, and the fix."""
        labels = {s.name: s.label for s in self.cat.settings}
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["rule-warning"])
        top = Gtk.Box(spacing=8)
        top.append(Gtk.Image(icon_name="dialog-warning-symbolic", css_classes=["warning-badge"],
                             valign=Gtk.Align.START))
        names = {c.monitor: c.short for c in self.monitor_choices if c.monitor is not None}
        top.append(Gtk.Label(label=resolve.describe(w, labels, names), xalign=0, wrap=True, hexpand=True))
        card.append(top)
        actions = Gtk.Box(spacing=6)
        for other in w.settings:
            if other == setting.name:
                continue
            link = Gtk.Button(label=labels[other], css_classes=["flat"], tooltip_text=f"Go to {labels[other]}")
            link.connect("clicked", lambda *_, name=other: self.select(self.settings[name]))
            actions.append(link)
        fix = Gtk.Button(label=resolve.fix_label(w), halign=Gtk.Align.END, hexpand=True,
                         tooltip_text="Set what threecol would use anyway")
        fix.connect("clicked", lambda *_: self.fix(w))
        actions.append(fix)
        card.append(actions)
        return card

    def fix(self, warning):
        resolve.apply_fix(self.model, warning)
        self.show_inspector()
        self.refresh()

    def _group(self, key):
        kind, name = key
        if kind == "setting":
            return self.settings[name].group
        return next(d.group for d in self.cat.dispatchers if d.readme == name)

    # ── the inspector ────────────────────────────────────────────────────

    def show_inspector(self):
        entry = self.selected
        if self.recording:
            self.stop_recording()  # its button is about to go
        self.workspace_widgets = {}
        self.monitor_back = None
        self.control_warnings = None
        self.workspace_warnings = {}  # Scope -> (its warning row, the box in it)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_start=18, margin_end=18,
                      margin_top=18, margin_bottom=18)
        box.append(gif_view(entry.gif, entry.label))
        box.append(Gtk.Label(label=entry.label, xalign=0, css_classes=["title-2"]))
        box.append(Gtk.Label(label=entry.description, xalign=0, wrap=True))
        if isinstance(entry, catalogue.Setting):
            scope = "per workspace" if entry.per_workspace else "global only"
            line = f"{entry.name} · default {text_of(entry.default)} · {scope}"
            box.append(Gtk.Label(label=line, xalign=0, selectable=True, css_classes=["dim-label", "monospace"]))
            lacks = entry.name in self.detected.missing
            if lacks:
                box.append(self._needs_newer(entry))
            if entry.name in self.also_set:
                box.append(Gtk.Label(label=f"Also set in {self.also_set[entry.name]}, overridden by Save", xalign=0,
                                     wrap=True, selectable=True, css_classes=["dim-label"]))
            under_monitor = self.viewing.monitor is not None
            box.append(self._monitor_setting_group(entry) if under_monitor else self._setting_group(entry))
            self.control_warnings = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                                            css_classes=["card"], visible=False)
            box.append(self.control_warnings)
            if entry.per_workspace:
                box.append(self._workspace_group(entry))
                box.get_last_child().set_sensitive(not lacks)  # its rows' buttons and Add a workspace too
            elif not under_monitor:  # under a monitor, the control's subtitle says it already
                box.append(Gtk.Label(label=scope_note(entry), xalign=0, wrap=True, css_classes=["dim-label"]))
            if dispatchers := catalogue.switched(self.cat, entry.name):
                box.append(self._dispatchers_group(dispatchers))
        else:
            box.append(Gtk.Label(label=entry.readme, xalign=0, selectable=True,
                                 css_classes=["dim-label", "monospace"]))
            under_monitor = self.viewing.monitor is not None
            if under_monitor:
                box.append(Gtk.Label(label=monitors.BINDS_EVERY_MONITOR, xalign=0, wrap=True,
                                     css_classes=["dim-label"]))
            if switches := catalogue.switches(self.cat, entry):
                box.append(self._switches_group(switches))  # its links still open the switches
            box.append(self._keys_group(entry))
            box.get_last_child().set_sensitive(not under_monitor)
        self.inspector.set_child(box)
        self.refresh_warnings()

    def _dispatchers_group(self, dispatchers):
        """A switch's dispatchers, each a link to its inspector."""
        group = Adw.PreferencesGroup(title="Changes these dispatchers")
        for d in dispatchers:
            row = Adw.ActionRow(title=d.label, subtitle=d.readme, use_markup=False)
            link = self._link(d.label, d.readme)
            row.add_suffix(link)
            row.set_activatable_widget(link)
            group.add(row)
        return group

    def _link(self, label, name):
        """A → button that opens the entry `name` (win.open)."""
        link = Gtk.Button(icon_name="go-next-symbolic", valign=Gtk.Align.CENTER, css_classes=["flat"],
                          tooltip_text=f"Open {label}", action_name="win.open",
                          action_target=GLib.Variant("s", name))
        link.update_property([Gtk.AccessibleProperty.LABEL], [f"Open {label}"])
        return link

    def _switches_group(self, switches):
        """A dispatcher's binds.* / wrap.* switches, each with a link to its own inspector."""
        group = Adw.PreferencesGroup(title="Switches")
        for setting in switches:
            lacks = setting.name in self.detected.missing
            row = Adw.ActionRow(title=setting.label, subtitle=f"{setting.name} · {NEEDS_NEWER}" if lacks
                                else setting.name, use_markup=False)
            for widget in self._control(setting, self.model.value(setting.name),
                                        lambda v, name=setting.name: self.change(name, v)):
                widget.set_sensitive(widget.get_sensitive() and self.viewing.monitor is None)  # global only
                row.add_suffix(widget)
            row.add_suffix(self._link(setting.label, setting.name))
            group.add(row)
        return group

    # ── Keys ─────────────────────────────────────────────────────────────

    def _keys_group(self, dispatcher):
        group = Adw.PreferencesGroup(title="Keys")
        # Three hyprctl calls: asked again when another dispatcher opens, the
        # mode changes or Hyprland reloads, not on every rebuild.
        if self.grab_for != (dispatcher.readme, self.key_mode):
            self.grab = hypr.key_grab(os.getpid())
            self.grab_for = (dispatcher.readme, self.key_mode)
        recording = self.key_mode == "record" and not self.grab.blocked
        record = Gtk.ToggleButton(label="Record", active=recording,
                                  tooltip_text="Press a combo to add it, even one Hyprland already binds")
        typed = Gtk.ToggleButton(label="Type", active=not recording, group=record)
        record.connect("toggled", lambda w: self.set_key_mode("record" if w.get_active() else "type"))
        mode = Gtk.Box(css_classes=["linked"], valign=Gtk.Align.CENTER)
        mode.append(record)
        mode.append(typed)
        group.set_header_suffix(mode)
        if self.grab.blocked:
            record.set_sensitive(False)
            record.set_tooltip_text(f"Record can't work: {self.grab.blocked}")
            group.set_description(f"Record can't catch keys: {self.grab.blocked}. Type the combo instead.")
        elif recording and self.grab.reserved:
            group.set_description("Reserved: Hyprland runs these even while Record is on (dont_inhibit), "
                                  "so Type them: " + ", ".join(self.grab.reserved))
        for target in dispatcher.targets:
            row = Adw.ActionRow(title=target.label, subtitle=target.lua, use_markup=False,
                                subtitle_selectable=True)
            chips = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.CENTER,
                                max_children_per_line=3, column_spacing=6, row_spacing=6)
            doubles = self.doubles()
            for index, bind in enumerate(self.model.combos(target.lua)):
                chips.append(self._chip(target, index, bind, doubles.get((target.lua, bind.combo))))
            if not self.model.combos(target.lua):
                chips.append(Gtk.Label(label="no keys", css_classes=["dim-label"]))
            row.add_suffix(chips)
            row.add_suffix(self._record_button(target) if recording else self._add_button(target))
            group.add(row)
            for bind in self.model.combos(target.lua):
                if others := doubles.get((target.lua, bind.combo)):
                    # Inline under the target, like a Validation warning.
                    loud = any(o.by_hand for o in others)
                    warning = Adw.ActionRow(title=f"{bind.combo}: {clashes.warning(others, target.lua)}",
                                            use_markup=False,
                                            css_classes=["error" if loud else "warning"])
                    warning.add_prefix(Gtk.Image(icon_name="dialog-error-symbolic" if loud
                                                 else "dialog-warning-symbolic"))
                    group.add(warning)
        return group

    def set_key_mode(self, mode):
        if mode == self.key_mode:
            return
        self.stop_recording()
        self.key_mode = mode
        # Rebuilt after the toggle's handler, not from inside it.
        GLib.idle_add(lambda: self.show_inspector() and False)

    # ── Record mode ──────────────────────────────────────────────────────
    #
    # While a target records, the window inhibits Hyprland's shortcuts
    # (keyboard-shortcuts-inhibit), so a combo Hyprland binds reaches the app
    # instead of running. It is restored as soon as recording stops: on a
    # combo, on Esc, on a second press of the button, or when the window
    # loses focus. The inhibitor belongs to the window's own surface, so the
    # record button sits in the window and not in a popover.

    def _record_button(self, target):
        mouse = bool(target.options.get("mouse"))
        tip = (f"Record a combo for {target.label}: click with a modifier held" if mouse
               else f"Record a combo for {target.label}: press it, Esc cancels")
        button = Gtk.ToggleButton(icon_name="media-record-symbolic", valign=Gtk.Align.CENTER,
                                  tooltip_text=tip, css_classes=["flat"])
        button.update_property([Gtk.AccessibleProperty.LABEL], [f"Record a combo for {target.label}"])
        button.connect("toggled", lambda w: self.start_recording(target, w) if w.get_active()
                       else self.stop_recording())
        return button

    def _record_controllers(self):
        """Window-wide, in the capture phase: while recording they see every key and click first."""
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_record_key)
        self.add_controller(keys)
        clicks = Gtk.GestureClick(button=0, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        clicks.connect("pressed", self.on_record_click)
        self.add_controller(clicks)
        self.connect("notify::is-active", lambda *_: self.is_active() or self.stop_recording())

    def start_recording(self, target, button):
        if self.recording and self.recording[1] is not button:
            self.stop_recording()
        self.recording = (target, button)
        self.get_surface().inhibit_system_shortcuts(None)
        button.set_icon_name("media-playback-stop-symbolic")

    def stop_recording(self, combo=None):
        """Stop recording and restore Hyprland's shortcuts; add `combo` if one was recorded."""
        if self.recording is None:
            return
        target, button = self.recording
        self.recording = None
        self.get_surface().restore_system_shortcuts()
        button.set_active(False)
        button.set_icon_name("media-record-symbolic")
        if combo is None:
            return
        try:
            move = self.model.add_combo(target.lua, combo)
        except ComboError as e:
            self.toasts.add_toast(Adw.Toast(title=str(e)))
            return
        if move:
            self.moved(move)
        GLib.idle_add(lambda: (self.show_inspector(), self.refresh()) and False)

    def on_record_key(self, _controller, _keyval, keycode, state):
        if self.recording is None:
            return False
        target, _button = self.recording
        # Named from the hardware key on the first layout with no modifiers,
        # as Hyprland matches a bind: SHIFT + 1 is 1, not exclam.
        found, keyval, *_ = self.get_display().translate_key(keycode, 0, 0)
        name = Gdk.keyval_name(keyval) if found else None
        try:
            combo = recorded(int(state), name) if name else None
        except ComboError:
            combo = None
        if combo == CANCEL:
            self.stop_recording()
        elif combo and not target.options.get("mouse"):
            self.stop_recording(combo)
        return True  # while recording, no key reaches the window's own shortcuts

    def on_record_click(self, gesture, _n, _x, _y):
        if self.recording is None or not self.recording[0].options.get("mouse"):
            return
        combo = clicked(int(gesture.get_current_event_state()), gesture.get_current_button())
        if combo:
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)
            self.stop_recording(combo)

    def _chip(self, target, index, bind, others=None):
        """SUPER + H, its ⋮ options menu and ×; ⚠ when the combo is bound twice (others)."""
        chip = Gtk.Box(css_classes=["linked"], valign=Gtk.Align.CENTER)
        chip.append(Gtk.Button(label=bind.combo, css_classes=["monospace"], can_focus=False,
                               tooltip_text=bind.options.get(DESCRIPTION) or None))
        if others:
            text = clashes.warning(others, target.lua)
            # Louder for a bind Save can't remove: it must be removed by hand.
            loud = any(o.by_hand for o in others)
            icon = Gtk.Button(icon_name="dialog-error-symbolic" if loud else "dialog-warning-symbolic",
                              css_classes=["flat", "error" if loud else "warning-badge"],
                              can_focus=False, tooltip_text=text)
            icon.update_property([Gtk.AccessibleProperty.LABEL], [f"Double bind on {bind.combo}: {text}"])
            chip.append(icon)
        menu = Gtk.MenuButton(icon_name="view-more-symbolic", tooltip_text=f"Options for {bind.combo}",
                              popover=Gtk.Popover(child=self._options(target, index, bind)))
        menu.update_property([Gtk.AccessibleProperty.LABEL], [f"Options for {bind.combo}"])
        chip.append(menu)
        remove = Gtk.Button(icon_name="window-close-symbolic", tooltip_text=f"Remove {bind.combo}")
        remove.update_property([Gtk.AccessibleProperty.LABEL], [f"Remove {bind.combo}"])
        remove.connect("clicked", lambda *_: self.change_keys(lambda: self.model.remove_combo(target.lua, index)))
        chip.append(remove)
        return chip

    def _options(self, target, index, bind):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=6, margin_end=6,
                      margin_top=6, margin_bottom=6)
        for name in FIXED:
            if bind.options.get(name):
                box.append(self._option_row(name, Gtk.Switch(active=True, sensitive=False,
                                                             tooltip_text="Fixed on for this target")))
        for name in SWITCHES:
            switch = Gtk.Switch(active=bool(bind.options.get(name)))
            switch.update_property([Gtk.AccessibleProperty.LABEL], [name])
            switch.connect("notify::active",
                           lambda w, _p, n=name: self.change_option(target.lua, index, n, w.get_active()))
            box.append(self._option_row(name, switch))
        entry = Gtk.Entry(text=bind.options.get(DESCRIPTION, ""), placeholder_text="description")
        entry.update_property([Gtk.AccessibleProperty.LABEL], [DESCRIPTION])
        entry.connect("changed", lambda w: self.change_option(target.lua, index, DESCRIPTION, w.get_text()))
        box.append(entry)
        kept = {n: v for n, v in bind.options.items() if n not in (*FIXED, *SWITCHES, DESCRIPTION)}
        for name, value in sorted(kept.items()):
            box.append(self._option_row(name, Gtk.Label(label=str(value).lower(), css_classes=["dim-label"],
                                                        tooltip_text="Kept as read; not changed here")))
        return box

    def _option_row(self, name, widget):
        row = Gtk.Box(spacing=12)
        row.append(Gtk.Label(label=name, xalign=0, hexpand=True))
        widget.set_valign(Gtk.Align.CENTER)
        row.append(widget)
        return row

    def _add_button(self, target):
        """+: type a combo, Enter or Add adds it, a mistake is said under the field."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=6, margin_end=6,
                      margin_top=6, margin_bottom=6)
        hint = "SUPER + mouse:272" if target.options.get("mouse") else "SUPER + H"
        entry = Gtk.Entry(placeholder_text=hint, width_chars=24)
        entry.update_property([Gtk.AccessibleProperty.LABEL], [f"Combo for {target.label}"])
        error = Gtk.Label(xalign=0, wrap=True, max_width_chars=30, css_classes=["error"], visible=False)
        add = Gtk.Button(label="Add", css_classes=["suggested-action"])
        box.append(entry)
        box.append(error)
        box.append(add)
        popover = Gtk.Popover(child=box)
        button = Gtk.MenuButton(icon_name="list-add-symbolic", valign=Gtk.Align.CENTER, popover=popover,
                                tooltip_text=f"Add a combo to {target.label}", css_classes=["flat"])
        button.update_property([Gtk.AccessibleProperty.LABEL], [f"Add a combo to {target.label}"])

        def submit(*_):
            try:
                move = self.model.add_combo(target.lua, entry.get_text())
            except ComboError as e:
                error.set_label(str(e))
                error.set_visible(True)
                return
            popover.popdown()
            if move:
                self.moved(move)
            # Rebuilt after the popover has closed, not from inside its handler.
            GLib.idle_add(lambda: (self.show_inspector(), self.refresh()) and False)

        entry.connect("activate", submit)
        add.connect("clicked", submit)
        return button

    def change_keys(self, edit):
        edit()
        self.show_inspector()
        self.refresh()

    def change_option(self, lua, index, name, value):
        self.model.set_option(lua, index, name, value)
        self.refresh()

    def _setting_group(self, setting):
        group = Adw.PreferencesGroup()
        row = Adw.ActionRow(title="All workspaces")
        self.reset_button = Gtk.Button(icon_name="edit-undo-symbolic", valign=Gtk.Align.CENTER,
                                       tooltip_text="Back to the saved value", css_classes=["flat"])
        self.reset_button.connect("clicked", lambda *_: self.revert(setting.name))
        self.reset_button.update_property([Gtk.AccessibleProperty.LABEL], ["Back to the saved value"])
        row.add_suffix(self.reset_button)
        for widget in self._control(setting, self.model.value(setting.name),
                                    lambda v, name=setting.name: self.change(name, v)):
            row.add_suffix(widget)
        group.add(row)
        self.refresh()
        return group

    def _monitor_setting_group(self, setting):
        """Under a monitor: the control edits its Monitor override, ↺ removes it again; the
        subtitle says where an inherited value comes from (kept current by refresh()).

        A global-only setting keeps its control, greyed out: it applies on every monitor.
        """
        self.reset_button = None
        self.monitor_back = None
        monitor = self.viewing.monitor
        s = monitors.shown(self.model, setting, monitor)
        group = Adw.PreferencesGroup()
        row = Adw.ActionRow(title=f"All workspaces on {self.viewing.short}", subtitle=s.source or "",
                            use_markup=False)
        if s.editable:
            scope = (monitor, None)
            back = Gtk.Button(icon_name="edit-undo-symbolic", valign=Gtk.Align.CENTER, visible=s.source is None,
                              tooltip_text=f"Back to {monitors.ALL}", css_classes=["flat"])
            back.update_property([Gtk.AccessibleProperty.LABEL], [f"Back to {monitors.ALL}"])
            back.connect("clicked", lambda *_: self.clear_override(scope, setting.name))
            row.add_suffix(back)
            # Shows what applies; the first change makes it the monitor's own value.
            value, _source = self.model.applies(setting.name, monitor)
            for widget in self._control(setting, value,
                                        lambda v: self.change_override(scope, setting.name, v)):
                row.add_suffix(widget)
            self.monitor_row, self.monitor_back = row, back
        else:
            for widget in self._widgets(setting, self.model.value(setting.name), lambda _v: None):
                widget.set_sensitive(False)
                row.add_suffix(widget)
        group.add(row)
        return group

    def _workspace_group(self, setting):
        """The Per workspace list: a row per workspace, then Add a workspace.

        Under a monitor each row shows what applies there and where it comes from
        (subtitle); its control and ↺ edit the Monitor workspace override only.
        A named workspace's row there is read-only.
        """
        monitor = self.viewing.monitor
        group = Adw.PreferencesGroup(title="Per workspace" if monitor is None
                                     else f"Per workspace on {self.viewing.short}")
        # Scope -> (value label, dirty dot, row, note), kept current by refresh()
        self.workspace_widgets = {}
        saved = settings_file.read_overrides(self.cat, self.saved_text or "")
        for r in workspace_rows(self.model, setting, self.layouts, monitor):
            title = workspace_title(r.scope[1])
            note = r.note or ""
            if setting.name in self.detected.missing and setting.name in saved.get(r.scope, {}):
                note = _not_applied(saved[r.scope][setting.name])
            row = Adw.ActionRow(title=title, subtitle=_joined(r.source, note), use_markup=False)
            text = Gtk.Label(label=r.text, css_classes=["dim-label"])
            dot = Gtk.Label(label=DOT, css_classes=["dirty-dot"], visible=r.dirty, tooltip_text="Unsaved change")
            self.workspace_widgets[r.scope] = (text, dot, row, note)
            if not r.settable:
                # A named workspace: the monitor's override changes it, but it can't have its own value there.
                row.set_tooltip_text(f"A named workspace can't have its own value on {self.viewing.short}: "
                                     "change its Workspace override under All monitors")
                row.add_suffix(text)
                group.add(row)
                continue
            if r.overridden:
                # ↺ goes back to what is under it; the control edits the scope's own value.
                tip = "Back to global" if monitor is None else f"Back to what applies on {self.viewing.short}"
                back = Gtk.Button(icon_name="edit-undo-symbolic", valign=Gtk.Align.CENTER,
                                  tooltip_text=tip, css_classes=["flat"])
                back.update_property([Gtk.AccessibleProperty.LABEL], [tip])
                back.connect("clicked", lambda *_, scope=r.scope: self.clear_override(scope, setting.name))
                row.add_suffix(back)
                for widget in self._control(setting, self.model.override(r.scope, setting.name),
                                            lambda v, scope=r.scope: self.change_override(scope, setting.name, v)):
                    row.add_suffix(widget)
            else:
                # Following what is under it: no control, so it can't go stale when that moves.
                row.add_suffix(text)
                own = Gtk.Button(label="Set its own", valign=Gtk.Align.CENTER, css_classes=["flat"],
                                 tooltip_text="Give this workspace its own value, starting from the global one"
                                 if monitor is None else f"Give this workspace its own value on "
                                 f"{self.viewing.short}, starting from what applies there")
                own.connect("clicked", lambda *_, scope=r.scope: self.own_value(scope, setting.name))
                row.add_suffix(own)
            row.add_suffix(dot)
            group.add(row)
            warnings = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            warning_row = Gtk.ListBoxRow(child=warnings, activatable=False, selectable=False, visible=False)
            group.add(warning_row)
            self.workspace_warnings[r.scope] = (warning_row, warnings)
        # The text is kept exactly as typed: it is the rule's workspace string.
        add = Adw.EntryRow(title="Add a workspace")
        add.set_tooltip_text("A workspace as a rule names it: 3, name:web, special:scratch" if monitor is None
                             else "A workspace number: Hyprland can't match a named workspace on one monitor")
        button = Gtk.Button(label="Add", valign=Gtk.Align.CENTER, sensitive=False, css_classes=["flat"])
        add.connect("changed", lambda row: button.set_sensitive(bool(row.get_text().strip())))
        add.connect("entry-activated", lambda row: self.add_workspace(row.get_text()))
        button.connect("clicked", lambda *_: self.add_workspace(add.get_text()))
        add.add_suffix(button)
        group.add(add)
        return group

    def _control(self, setting, value, on_change):
        widgets = self._widgets(setting, value, on_change)
        if setting.name in self.detected.missing:  # greyed out: the running build lacks it
            for widget in widgets:
                widget.set_sensitive(False)
        return widgets

    def _widgets(self, setting, value, on_change):
        c = control(setting)
        if c.widget == "switch":
            switch = Gtk.Switch(active=value, valign=Gtk.Align.CENTER)
            switch.connect("notify::active", lambda w, _p: on_change(w.get_active()))
            return [switch]
        if c.widget == "side":
            left = Gtk.ToggleButton(label="Left", active=value == "left")
            right = Gtk.ToggleButton(label="Right", active=value == "right", group=left)
            left.connect("toggled", lambda w: w.get_active() and on_change("left"))
            right.connect("toggled", lambda w: w.get_active() and on_change("right"))
            linked = Gtk.Box(css_classes=["linked"], valign=Gtk.Align.CENTER)
            linked.append(left)
            linked.append(right)
            return [linked]
        # Turning Unlimited off starts from one Row, not 0, which removes the zone.
        number = max(c.low, 1) if value == "unlimited" else value
        adjustment = Gtk.Adjustment(value=number, lower=c.low, upper=c.high, step_increment=c.step,
                                    page_increment=c.step * 10)
        spin = Gtk.SpinButton(adjustment=adjustment, digits=c.digits, numeric=True, valign=Gtk.Align.CENTER,
                              update_policy=Gtk.SpinButtonUpdatePolicy.IF_VALID)
        if c.widget == "rows" and not c.unlimited:
            adjustment.connect("value-changed", lambda a: on_change(int(a.get_value())))
            return [spin]
        if c.widget == "rows":
            unlimited = Gtk.ToggleButton(label="Unlimited", active=value == "unlimited", valign=Gtk.Align.CENTER)
            spin.set_sensitive(value != "unlimited")

            def rows_changed(*_):
                spin.set_sensitive(not unlimited.get_active())
                on_change("unlimited" if unlimited.get_active() else int(spin.get_value()))

            unlimited.connect("toggled", rows_changed)
            adjustment.connect("value-changed", rows_changed)
            return [spin, unlimited]
        adjustment.connect("value-changed", lambda a: on_change(a.get_value()))
        if c.widget == "slider":
            scale = Gtk.Scale(adjustment=adjustment, digits=c.digits, draw_value=False, width_request=220,
                              valign=Gtk.Align.CENTER)
            return [scale, spin]
        return [spin]

    def change(self, name, value):
        self.model.set(name, value)
        self.refresh()

    def change_override(self, scope, name, value):
        self.model.set_override(scope, name, value)
        self.refresh()

    def own_value(self, scope, name):
        self.model.set_override(scope, name, self.model.applies(name, *scope)[0])
        self.show_inspector()
        self.refresh()

    def clear_override(self, scope, name):
        self.model.clear_override(scope, name)
        self.show_inspector()
        self.refresh()

    def add_workspace(self, workspace):
        monitor = self.viewing.monitor
        try:
            self.model.add_scope((None, workspace) if monitor is None else (monitor, workspace.strip()))
        except ValueError as e:
            why = str(e)
            self.toasts.add_toast(Adw.Toast(title=why[:1].upper() + why[1:]))
            return
        self.show_inspector()
        self.refresh()

    def revert(self, name):
        self.model.revert(name)
        self.show_inspector()
        self.refresh()

    # ── the Settings file ────────────────────────────────────────────────

    def show_file(self):
        text = Gtk.TextView(editable=False, monospace=True, cursor_visible=False, top_margin=12,
                            bottom_margin=12, left_margin=12, right_margin=12)
        text.get_buffer().set_text(self.settings_lua())
        header = Adw.HeaderBar(title_widget=Adw.WindowTitle(title="Settings file", subtitle=str(self.path)))
        view = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=text, vexpand=True))
        view.add_top_bar(header)
        Adw.Dialog(child=view, content_width=720, content_height=560).present(self)

    def settings_lua(self):
        at = self.settled()
        missing = self.detected.commented(settings_file.needs_newer(self.cat, self.saved_text or ""))
        return settings_file.write(self.cat, self.model.values(), self.model.overrides(), self.model.binds(),
                                   always=set(self.also_set), keep_bound=at.keep_bound, keep_keys=at.keep_keys,
                                   unbind=self.model.unbind(), theirs=at.theirs, missing=missing)

    def save(self):
        self.end_move()
        lua = self.settings_lua()
        first = not self.path.exists()
        try:
            toast = self.saving.save(self.path, lua)
        except OSError as e:
            self.toasts.add_toast(Adw.Toast(title=f"Couldn't save: {_why(e)}", timeout=0))
            return
        self.model.mark_saved()
        self.offer_undo()
        self.saved(lua, toast)
        # The Settings file is written: now the line that loads it, if it's missing.
        self.check_require()
        if self.require is None:
            self.stop_waiting()  # nothing loads the file, so no reload comes until the line is there
            self.show_save_result(self.saving.unloaded())
        if first and self.require is None:
            self.ask_to_add()

    def saved(self, lua, toast):
        """`lua` is in the Settings file: wait for Hyprland's reload and say what Save did."""
        self.saved_text = self.known = lua
        self.outside_bar.set_reveal_child(False)  # Save wrote over the outside version, now in history
        # The live binds are the old file's until Hyprland reloads it, which
        # may be late or, with misc.disable_autoreload, only on hyprctl reload:
        # the new file's binds count as the app's own from then on.
        self.pending_binds = (settings_file.read_unbound(lua), settings_file.read_bound(lua))
        if self.events is None:
            self.after_reload()
        self.stop_waiting()
        if self.saving.waiting == saving.Waiting.RELOAD:
            self.timer = GLib.timeout_add_seconds(saving.TIMEOUT, self.on_timeout)
        self.layouts = hypr.layouts(self.rules)
        self.show_inspector()
        self.refresh()
        self.show_save_result(toast)

    def stop_waiting(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None

    def on_timeout(self):
        self.timer = None
        self.show_save_result(self.saving.timed_out())
        return GLib.SOURCE_REMOVE

    def on_reloaded(self):
        """configreloaded: sort the errors a Save brought, and take its binds as live."""
        toast = self.saving.reloaded()
        if self.saving.waiting is None:
            self.stop_waiting()
        self.redetect()
        self.after_reload()
        self.refresh()
        self.show_save_result(toast)

    def show_save_result(self, toast=None):
        """The banners and the menu item from the last Save's errors, and its toast."""
        found = self.saving.found
        self.save_banner.set_title(found.red())
        self.save_banner.set_tooltip_text("\n".join(found.settings_file))
        self.save_banner.set_button_label("Restore previous save" if self.saving.previous is not None else None)
        self.save_banner.set_revealed(bool(found.settings_file))
        self.new_errors_banner.set_title(found.yellow())
        self.new_errors_banner.set_tooltip_text("\n".join(found.elsewhere))
        self.new_errors_banner.set_revealed(bool(found.elsewhere))
        self.apply_banner.set_revealed(self.saving.unapplied)
        self.errors_menu.remove_all()
        if self.saving.errors:
            self.errors_menu.append(f"Hyprland config has errors ({len(self.saving.errors)})", "win.config-errors")
        if toast:
            self.toasts.add_toast(self.save_toast(toast))

    def restore_previous(self):
        """The red banner's Restore previous save: the file before the last Save, written back and loaded."""
        text = self.saving.previous
        if text is None:
            return
        try:
            toast = self.saving.restore()
        except OSError as e:
            self.toasts.add_toast(Adw.Toast(title=f"Couldn't restore: {_why(e)}", timeout=0))
            return
        self.end_move()
        self.undo_offer = False
        self.model = Model(self.cat, settings_file.read(self.cat, text), settings_file.read_overrides(self.cat, text),
                           settings_file.read_binds(self.cat, text), settings_file.read_unbinds(text))
        self.saved(text, toast)

    def show_config_errors(self):
        """Hyprland's whole error list, errors from before a Save included."""
        group = Adw.PreferencesGroup(description="Hyprland lists these errors in your config now.")
        for entry in self.saving.errors:
            group.add(Adw.ActionRow(title=entry, use_markup=False, title_selectable=True))
        page = Adw.PreferencesPage()
        page.add(group)
        header = Adw.HeaderBar(title_widget=Adw.WindowTitle(title="Hyprland config has errors",
                                                            subtitle=str(self.entry)))
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(header)
        Adw.Dialog(child=view, content_width=720, content_height=480).present(self)

    def after_reload(self):
        """Hyprland loaded its config again: a saved file's binds are live now, so ask for them."""
        if self.pending_binds is None:
            return
        (self.unbound, self.bound), self.pending_binds = self.pending_binds, None
        self.grab_for = None
        self.read_live_binds()
        self.show_inspector()
        self.refresh()

    def _watch_reloads(self):
        """Read Hyprland's events (socket2) for configreloaded; None when it can't be reached."""
        path = hypr.events_socket()
        if path is None:
            return None
        try:
            conn = Gio.SocketClient().connect(Gio.UnixSocketAddress.new(path), None)
        except GLib.Error:
            return None
        events = Gio.DataInputStream.new(conn.get_input_stream())
        events.connection = conn  # kept open as long as the stream
        events.read_line_async(GLib.PRIORITY_DEFAULT, None, self._on_event)
        return events

    def _on_event(self, events, result):
        try:
            line, _ = events.read_line_finish(result)
        except GLib.Error:
            line = None
        if line is None:  # Hyprland closed it: nothing more will say it reloaded
            self.events = None
            self.after_reload()
            return
        if hypr.reloaded(line.decode(errors="replace")):
            self.on_reloaded()
        events.read_line_async(GLib.PRIORITY_DEFAULT, None, self._on_event)

    # ── which threecol build runs (#101) ─────────────────────────────────

    def redetect(self):
        """Ask Hyprland again which settings the build has: on each reload and from Check again, never polled."""
        found = detect.detect(self.cat, hypr)
        changed, self.detected = found != self.detected, found
        self.show_detected()
        if changed:
            self.show_inspector()
            self.refresh()

    def check_again(self):
        self.redetect()
        self.toasts.add_toast(Adw.Toast(
            title="Hyprland isn't running" if not self.detected.running
            else "threecol isn't loaded" if not self.detected.loaded
            else self.detected.lacking(still=True) if self.detected.missing
            else "Your threecol build has every setting"))

    def show_detected(self):
        """The banners and the count by Save from what detection found."""
        self.down_banner.set_revealed(not self.detected.running)
        if self.uninstalled:
            self.plugin_banner.set_title("The Settings app is uninstalled: close this window when you're done")
            self.plugin_banner.set_button_label(None)
            self.plugin_banner.set_revealed(True)
        elif self.offer_uninstall():
            self.plugin_banner.set_title("threecol isn't loaded, and <tt>hyprpm list</tt> doesn't name it: it looks"
                                         f' removed. <a href="{UNINSTALL}">Uninstalling</a>')
            self.plugin_banner.set_button_label("Uninstall the app…")
            self.plugin_banner.set_revealed(True)
        else:
            self.plugin_banner.set_title(NOT_LOADED)
            self.plugin_banner.set_button_label("Check again")
            self.plugin_banner.set_revealed(self.detected.running and not self.detected.loaded)
        self.missing_count.set_label(self.detected.lacking())
        self.missing_count.set_visible(bool(self.detected.missing))

    def offer_uninstall(self) -> bool:
        """threecol is gone and this is the installed app: the banner offers to uninstall it (#96)."""
        return self.detected.gone and not self.uninstalled and _installed_copy()

    def ask_uninstall(self):
        self.check_require()
        dialog = Adw.AlertDialog(heading="Uninstall the Settings app?",
                                 body=installer.offer(installer.Places(os.environ), self.path, self.require))
        dialog.add_response("cancel", "Not now")
        dialog.add_response("uninstall", "Uninstall")
        dialog.set_response_appearance("uninstall", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_close_response("cancel")
        dialog.connect("response", lambda _d, choice: self.answer(choice))
        self.consent = Consent(dialog, {"uninstall": self.uninstall})
        dialog.present(self)

    def uninstall(self):
        """Remove the installed app; then, if a require loads the Settings file, offer to remove it."""
        try:
            removed = installer.uninstall(installer.Places(os.environ))
        except OSError as e:
            self.toasts.add_toast(Adw.Toast(title=f"Couldn't uninstall: {_why(e)}", timeout=0))
            return
        self.uninstalled = True
        self.show_detected()
        self.toasts.add_toast(Adw.Toast(title=f"Uninstalled: removed {len(removed)} files. Your Settings file stays",
                                        timeout=0))
        if self.require is None:
            return

        def removed_line(backup):
            self.check_require()
            self.toasts.add_toast(Adw.Toast(title=f"Removed the line; the old file is in {backup}"))
        self.consent = remove_line_dialog(self.require, self.state, self.answer, removed_line,
                                          lambda why: self.toasts.add_toast(Adw.Toast(title=why, timeout=0)))
        line = self.require.call
        self.consent.choices["copy"] = lambda: self.copy(line)
        self.consent.dialog.present(self)

    def show_about(self):
        commit = installer.stamp(HERE)
        Adw.AboutDialog(
            application_name=TITLE, application_icon=APP_ID, developer_name="Pascal B.",
            version=commit[:12] if commit else "not installed",
            comments=(f"Installed from threecol commit {commit}" if commit
                      else f"Running from {HERE}, not installed"),
            website="https://github.com/PascalBrus/hyprland-layout", license_type=Gtk.License.BSD_3).present(self)

    def _needs_newer(self, setting):
        """The inspector's note for a setting the build lacks: the update command and Check again."""
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["card", "rule-warning"])
        card.append(Gtk.Label(label="Your threecol build doesn't have this setting yet", xalign=0, wrap=True,
                              css_classes=["heading"]))
        saved = settings_file.read(self.cat, self.saved_text or "")
        if setting.name in saved:
            card.append(Gtk.Label(label=_not_applied(saved[setting.name]), xalign=0, wrap=True))
        actions = Gtk.Box(spacing=6)
        actions.append(Gtk.Label(label=UPDATE, selectable=True, css_classes=["monospace"], hexpand=True, xalign=0))
        copy = Gtk.Button(label="Copy command", tooltip_text=f"Update threecol: {UPDATE}")
        copy.connect("clicked", lambda *_: self.copy(UPDATE, "Copied the command"))
        actions.append(copy)
        actions.append(Gtk.Button(label="Check again", action_name="win.check-again",
                                  tooltip_text="Ask Hyprland again which settings threecol has"))
        card.append(actions)
        return card

    # ── history, Discard, outside edits and closing (#115) ───────────────

    def offer_undo(self):
        """Save replaced a file: the next toast that says how the Save went has Undo Save."""
        self.undo_offer = self.saving.previous is not None
        self.undo_save_action.set_enabled(self.undo_offer)

    def save_toast(self, title):
        """A toast for what Save did, with Undo Save once after a Save (one toast at a time shows)."""
        toast = Adw.Toast(title=title, use_markup=False)
        if self.undo_offer:
            self.undo_offer = False
            toast.set_button_label("Undo Save")
            toast.set_action_name("win.undo-save")
            toast.set_timeout(10)
        return toast

    def undo_save(self):
        if self.saving.previous is not None:
            self.take_unsaved(self.saving.previous, "The file before that Save is back as unsaved changes")

    def take_unsaved(self, text, toast):
        """An earlier Settings file as unsaved changes: the file on disk stays until Save."""
        self.end_move()
        self.model.take(*history.parsed(self.cat, text))
        self.show_inspector()
        self.refresh()
        self.toasts.add_toast(Adw.Toast(title=toast, use_markup=False))

    def discard(self):
        self.end_move()
        self.model.discard()
        self.show_inspector()
        self.refresh()
        self.toasts.add_toast(Adw.Toast(title="Discarded your changes"))

    def show_versions(self):
        """Restore earlier version…: the last saves, newest first, each with what it changed."""
        try:
            now = self.path.read_text()
        except (OSError, UnicodeDecodeError):
            now = self.saved_text or ""
        saves = self.saving.history.saves(self.cat, now)
        group = Adw.PreferencesGroup(
            description="The Settings file before each of your last saves. Restoring one brings it in as"
                        " unsaved changes; Save writes it." if saves else "No earlier saves yet.")
        dialog = Adw.Dialog(content_width=720, content_height=480)
        for version, said in saves:
            row = Adw.ActionRow(title=f"Before the Save of {history.shown(version.when)}", subtitle=said,
                                use_markup=False)
            button = Gtk.Button(label="Restore", valign=Gtk.Align.CENTER, action_name="win.restore-version-at",
                                action_target=GLib.Variant.new_string(str(version.path)))
            button.connect("clicked", lambda *_: dialog.close())
            row.add_suffix(button)
            group.add(row)
        page = Adw.PreferencesPage()
        page.add(group)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar(title_widget=Adw.WindowTitle(title="Restore earlier version",
                                                                    subtitle=str(self.path))))
        dialog.set_child(view)
        dialog.present(self)

    def restore_version(self, path):
        try:
            text = path.read_text()
        except (OSError, UnicodeDecodeError) as e:
            self.toasts.add_toast(Adw.Toast(title=f"Couldn't read it: {_why(e)}"))
            return
        when = history.shown(history.stamp_of(path.name) or path.name)
        self.take_unsaved(text, f"The version from before the Save of {when} is back as unsaved changes")

    def _outside_bar(self):
        """Reload / Keep mine, when the Settings file changed on disk with changes unsaved here."""
        label = Gtk.Label(label="The Settings file changed outside the app, and you have unsaved changes.",
                          wrap=True, hexpand=True, xalign=0)
        reload = Gtk.Button(label="Reload", action_name="win.outside",
                            action_target=GLib.Variant.new_string("reload"),
                            tooltip_text="Take the file on disk and drop your unsaved changes")
        keep = Gtk.Button(label="Keep mine", action_name="win.outside",
                          action_target=GLib.Variant.new_string("keep"),
                          tooltip_text="Keep your changes; Save keeps the outside version in history")
        box = Gtk.Box(spacing=6, margin_start=12, margin_end=12, margin_top=6, margin_bottom=6)
        box.append(label)
        box.append(reload)
        box.append(keep)
        return Gtk.Revealer(child=box, reveal_child=False, css_classes=["outside-edit"])

    def watch_file(self):
        """Watch the Settings file for edits from outside the app."""
        if self.monitor is not None:
            self.monitor.cancel()
        self.monitor = Gio.File.new_for_path(str(self.path)).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self.monitor.connect("changed", self.on_file_changed)

    def on_file_changed(self, _monitor, _file, _other, event):
        if event not in (Gio.FileMonitorEvent.CHANGES_DONE_HINT, Gio.FileMonitorEvent.CREATED):
            return
        try:
            disk = self.path.read_text()
        except (OSError, UnicodeDecodeError):
            disk = None
        what = saving.outside_edit(disk, self.known, self.model.dirty)
        if what is None:
            return
        self.known = disk
        if what == saving.Outside.RELOAD:
            self.take_saved(disk)
            self.toasts.add_toast(Adw.Toast(title=f"{self.path.name} changed outside the app; loaded it"))
        else:
            self.outside_bar.set_reveal_child(True)

    def answer_outside(self, choice):
        """Reload takes the outside version; Keep mine keeps the unsaved changes, and Save keeps it in history."""
        self.outside_bar.set_reveal_child(False)
        if choice == "reload" and self.known is not None:
            self.take_saved(self.known)
            self.toasts.add_toast(Adw.Toast(title=f"Loaded {self.path.name} as changed outside the app"))

    def take_saved(self, text):
        """The Settings file on disk is the saved state now; Hyprland reloads it on its own."""
        self.end_move()
        self.saved_text = text
        self.model = Model(self.cat, *history.parsed(self.cat, text))
        self.pending_binds = (settings_file.read_unbound(text), settings_file.read_bound(text))
        if self.events is None:
            self.after_reload()
        self.show_inspector()
        self.refresh()

    def on_close(self):
        """Closing with unsaved changes asks Save / Discard / Cancel; True keeps the window."""
        if not self.model.dirty:
            return False
        dialog = Adw.AlertDialog(heading="Save your changes?",
                                 body="Closing without saving throws away your unsaved changes.")
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("discard", "Discard")
        dialog.add_response("save", "Save")
        dialog.set_response_appearance("discard", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("save")
        dialog.set_close_response("cancel")
        dialog.connect("response", lambda _d, choice: self.answer(choice))
        # Through answer(), like the consent dialog, so win.consent answers it too.
        self.consent = Consent(dialog, {"save": self.save_and_close, "discard": self.discard_and_close})
        dialog.present(self)
        return True

    def save_and_close(self):
        self.save()
        if not self.model.dirty and self.consent is None:  # saved, and no dialog asks for the require
            self.destroy()

    def discard_and_close(self):
        self.model.discard()
        self.destroy()

    # ── hyprland.lua and the require ─────────────────────────────────────

    def show_where(self):
        self.where_label.set_label(f"Config: {self.entry}  ·  Settings file: {self.path}")
        self.where_label.set_tooltip_text(f"hyprland.lua: {self.how}")

    def check_require(self):
        """Find the require that loads the Settings file; a banner when it's missing or something comes after it."""
        self.require = require_of(self.cat, self.entry, self.path)
        self.require_banner.set_title(f"{self.entry.name} doesn't load the Settings file, so Hyprland doesn't use"
                                      " what you save")
        self.require_banner.set_revealed(self.require is None and self.path.exists())
        after = self.require is not None and bool(self.require.after)
        if after:
            self.after_banner.set_title("Your config sets threecol settings or binds after the line that loads the"
                                        f" Settings file, so they win over Save: {self.require.named_after()}")
        self.after_banner.set_revealed(after)

    def ask_to_add(self):
        line = config_locate.require_line(self.entry, self.path)
        why = config_locate.cant_edit(self.entry)
        body = (f"Hyprland loads the Settings file through one line at the end of {self.entry.resolve()}:\n\n"
                f"{config_locate.MARKER}\n{line}\n\n")
        body += config_locate.consent_note("add", why, self.state)
        self.ask("Load the Settings file from your config?", body, f"{config_locate.MARKER}\n{line}",
                 None if why else self.add_require)

    def add_require(self):
        try:
            backup = config_locate.add_require(self.entry, self.path, self.state)
        except (OSError, ValueError) as e:
            self.toasts.add_toast(Adw.Toast(title=f"Couldn't add the line: {_why(e)}",
                                            timeout=0))
            return
        self.check_require()
        self.toasts.add_toast(Adw.Toast(title=f"Added the line to {self.entry.name}; the old file is in {backup}"))

    def ask(self, heading, body, text, act, act_label="Add it for me", copy=None):
        """The consent dialog: Add it for me (act; None when the app can't) or Copy line (text).

        Copy line runs `copy` first, when given, and copies the line only once it returns True.
        """
        self.consent = consent_dialog(heading, body, act, act_label, self.answer)
        self.consent.choices["copy"] = lambda: (copy is None or copy()) and self.copy(text)
        self.consent.dialog.present(self)

    def answer(self, choice):
        if self.consent is not None:
            consent, self.consent = self.consent, None
            consent.answer(choice)

    def copy(self, text, toast="Copied the line"):
        self.get_clipboard().set(text)
        self.toasts.add_toast(Adw.Toast(title=toast))

    def choose_settings_place(self):
        lua = Gtk.FileFilter(name="Lua files")
        lua.add_pattern("*.lua")
        dialog = Gtk.FileDialog(title=f"Move the Settings file, under {self.entry.parent}",
                                initial_folder=Gio.File.new_for_path(str(self.path.parent)),
                                initial_name=self.path.name, default_filter=lua)

        def chosen(dialog, result):
            try:
                file = dialog.save_finish(result)
            except GLib.Error:
                return
            if file is not None and file.get_path():
                self.move_settings(Path(file.get_path()))

        dialog.save(self, None, chosen)

    def move_settings(self, new: Path):
        """Move the Settings file under hyprland.lua's folder; its require is rewritten with consent."""
        new = new.absolute()
        problem = config_locate.place_problem(self.entry, new)
        if problem:
            self.toasts.add_toast(Adw.Toast(title=f"Can't put the Settings file there. {problem}.", timeout=0))
            return
        if new == self.path:
            return
        self.check_require()
        if self.require is None:
            self.settings_moved(new, None)  # nothing loads it yet: Save asks for the line
            return
        line = config_locate.require_line(self.entry, new)
        why = config_locate.cant_edit(self.require.file)
        body = f"The line on {self.require.where} that loads it becomes:\n\n{line}\n\n"
        body += config_locate.consent_note("change", why, self.state, self.require.file.resolve())
        body += f" Copy line writes the Settings file to {new} too, and keeps {self.path.name} until the line changes."
        require = self.require
        self.ask(f"Move the Settings file to {new.name}?", body, line,
                 None if why else lambda: self.settings_moved(new, require),
                 copy=lambda: self.settings_moved(new, require, edit=False))

    def settings_moved(self, new, require, edit=True) -> bool:
        """Move the Settings file to `new`; with `edit` False (Copy line) its require is the user's to change."""
        try:
            config_locate.move_settings(self.entry, self.path, new, require, self.state, edit=edit)
        except (OSError, ValueError) as e:
            self.toasts.add_toast(Adw.Toast(title=f"Couldn't move it: {_why(e)}",
                                            timeout=0))
            return False
        self.path = new
        self.watch_file()
        self.show_where()
        self.check_require()
        if edit:  # else the Copied the line toast follows
            self.toasts.add_toast(Adw.Toast(title=f"Moved the Settings file to {new}"))
        return True


def settings_file_of(cat, entry: Path) -> Path:
    """The Settings file `entry` and the files it requires use: the window's and --uninstall's."""
    return config_locate.settings_file_in(entry, lua_import.read(cat, entry))


def require_of(cat, entry: Path, settings: Path):
    """The config_locate.Require in `entry` and its files that loads `settings`; None if none does."""
    return config_locate.find_require(lua_import.read(cat, entry, skip=settings), settings)


def _installed_copy() -> bool:
    """This app runs from the install installer.Places names, not from a clone."""
    where = installer.Places(os.environ)
    return installer.installed(where) and where.share.resolve() == HERE


@dataclass
class Consent:
    """A dialog that shows, and what each of its responses does."""
    dialog: Adw.AlertDialog
    choices: dict  # response -> what it does

    def answer(self, choice: str):
        self.dialog.force_close()
        if choice in self.choices:
            self.choices[choice]()


def consent_dialog(heading, body, act, act_label, answer) -> Consent:
    """An Adw.AlertDialog with Not now, Copy line and, when `act` isn't None, `act_label`.

    Its choices leave out "copy" (the caller's). Every response goes through
    `answer(response)`, which is also what the consent action calls for the
    live checks.
    """
    dialog = Adw.AlertDialog(heading=heading, body=body)
    dialog.add_response("cancel", "Not now")
    dialog.add_response("copy", "Copy line")
    choices = {}
    if act is not None:
        dialog.add_response("add", act_label)
        dialog.set_response_appearance("add", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("add")
        choices["add"] = act
    dialog.set_close_response("cancel")
    dialog.connect("response", lambda _d, choice: answer(choice))
    return Consent(dialog, choices)


def remove_line_dialog(require, state, answer, removed, failed) -> Consent:
    """The consent dialog that offers to remove the require on uninstall (#96)."""
    why = config_locate.cant_edit(require.file)
    body = (f"{require.where} loads the Settings file, which stays, with:\n\n{config_locate.MARKER}\n"
            f"{require.call}\n\nWhile it is there Hyprland keeps applying the app's settings, and"
            " deleting the Settings file would stop Hyprland reading the rest of your config. ")
    body += config_locate.consent_note("remove", why, state)

    def remove():
        try:
            removed(config_locate.remove_require(require, state))
        except (OSError, ValueError) as e:
            failed(f"Couldn't remove the line: {_why(e)}")
    return consent_dialog("Remove the line that loads the Settings file?", body, None if why else remove,
                          "Remove it for me", answer)


class Uninstaller(Adw.Application):
    """threecol-settings --uninstall's consent dialog, in a window of its own."""

    def __init__(self, require, state):
        super().__init__(application_id=APP_ID + ".Uninstall", flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.require, self.state = require, state
        self.consent = None  # the Consent while its dialog shows
        self.asked = False  # it showed: a second activation doesn't show it again
        self.copied = False
        # Its responses, also on D-Bus for the live checks (README § Dialogs).
        answer = Gio.SimpleAction.new("consent", GLib.VariantType.new("s"))
        answer.connect("activate", lambda _a, choice: self.answer(choice.get_string()))
        self.add_action(answer)

    def do_activate(self):
        if self.asked:
            return
        self.asked = True
        self.hold()
        line = self.require.call
        self.consent = remove_line_dialog(self.require, self.state, self.answer,
                                          lambda backup: print(f"Removed the line; the old file is in {backup}"),
                                          lambda why: print(why, file=sys.stderr))
        self.consent.choices["copy"] = lambda: self.copy(line)
        self.consent.dialog.present(None)

    def answer(self, choice):
        if self.consent is None:
            return
        consent, self.consent = self.consent, None
        consent.answer(choice)
        if not self.copied:
            self.release()

    def copy(self, line):
        """Copy the line, and stay until something else takes the clipboard (Wayland's copy lives in its owner)."""
        clipboard = Gdk.Display.get_default().get_clipboard()
        clipboard.set(line)
        print(f"Copied {line}: remove it from {self.require.where} by hand")
        self.copied = True
        clipboard.connect("changed", lambda c: None if c.is_local() else self.release())
        GLib.timeout_add_seconds(120, lambda: self.release() or False)


def uninstall(environ, config: str | None = None) -> int:
    """threecol-settings --uninstall [--config PATH]: remove the installed app, then offer to remove the require."""
    where = installer.Places(environ)
    if not installer.installed(where):
        print(f"threecol-settings isn't installed in {where.share}: nothing to remove", file=sys.stderr)
        return 1
    settings, require = None, None
    located = config_locate.locate(config, environ)
    if located.entry is not None and located.entry.exists():
        cat = catalogue.load()
        settings = settings_file_of(cat, located.entry)
        require = require_of(cat, located.entry, settings)
    removed = installer.uninstall(where)
    print(f"Uninstalled the Settings app: removed {len(removed)} files.")
    print(installer.left_behind(settings, require), flush=True)
    if require is None:
        return 0
    if environ.get("WAYLAND_DISPLAY") or environ.get("DISPLAY"):
        Uninstaller(require, config_locate.state_dir(environ)).run([sys.argv[0]])
    else:
        print("No display to show the consent dialog on, so your config is unchanged: remove the line by hand.")
    return 0


def _why(e: Exception) -> str:
    """An error as a toast says it: an OSError's strerror ("Permission denied"), else its message."""
    return getattr(e, "strerror", None) or str(e)


def _joined(source, note) -> str:
    """A Per workspace row's subtitle: where its value comes from, then its note."""
    return "\n".join(part for part in (source, note) if part)


def _not_applied(value) -> str:
    return f"Saved as {text_of(value)}, not applied until you update"


def _key(entry):
    if isinstance(entry, catalogue.Setting):
        return ("setting", entry.name)
    return ("dispatcher", entry.readme)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="threecol-settings", description="Settings for the threecol layout")
    parser.add_argument("--config", metavar="PATH",
                        help="the hyprland.lua to use instead of the running Hyprland's")
    parser.add_argument("--select", metavar="NAME", help="open on this setting, such as left_rows")
    parser.add_argument("--uninstall", action="store_true",
                        help="remove the installed app; the Settings file stays, and the app offers to remove"
                             " the line that loads it")
    args = parser.parse_args(argv)
    GLib.set_prgname("threecol-settings")
    GLib.set_application_name(TITLE)
    if args.uninstall:
        return uninstall(os.environ, args.config)
    return App(config_locate.locate(args.config, os.environ), args.select).run([sys.argv[0]])


def _confirmed(entry: Path, how: str) -> str:
    """`how`, with what Hyprland's own package.path says about hyprland.lua's folder."""
    folder = config_locate.config_folder(hypr.package_path())
    if folder is None:
        return how
    if folder.resolve() == entry.parent.resolve():
        return how + ", confirmed by Hyprland"
    return how + f"; but the running Hyprland loads its config from {folder}"


if __name__ == "__main__":
    sys.exit(main())
