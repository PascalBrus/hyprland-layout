"""The GIF at the top of the inspector (GTK 4).

GTK 4's Picture shows only a GIF's first frame, so GifPicture steps a
GdkPixbufAnimation itself, and only while it is on screen. Part of the thin
GTK layer: checked live (reference/bind-dispatchers-live/live117.py).
"""

from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

HERE = Path(__file__).parent


def gif_view(gif: str, label: str) -> Gtk.Widget:
    """The Catalogue's GIF (a path relative to settings/) at full width, or a
    placeholder when the field is empty or the file is missing."""
    path = HERE / gif if gif else None
    if path is None or not path.is_file():
        return Gtk.Label(label="No GIF yet", css_classes=["card", "dim-label", "gif-placeholder"])
    picture = GifPicture(path)
    picture.update_property([Gtk.AccessibleProperty.LABEL], [f"{label}: animation"])
    return picture


class GifPicture(Gtk.Picture):
    def __init__(self, path: Path):
        super().__init__(can_shrink=True, content_fit=Gtk.ContentFit.CONTAIN, hexpand=True)
        self.frames = GdkPixbuf.PixbufAnimation.new_from_file(str(path)).get_iter(None)
        self.timer = 0
        self._show_frame()
        self.connect("map", lambda *_: self._schedule())
        self.connect("unmap", lambda *_: self._stop())

    def _show_frame(self):
        pixbuf = self.frames.get_pixbuf()
        fmt = Gdk.MemoryFormat.R8G8B8A8 if pixbuf.get_has_alpha() else Gdk.MemoryFormat.R8G8B8
        self.set_paintable(Gdk.MemoryTexture.new(pixbuf.get_width(), pixbuf.get_height(), fmt,
                                                 pixbuf.read_pixel_bytes(), pixbuf.get_rowstride()))

    def _schedule(self):
        self._stop()
        delay = self.frames.get_delay_time()
        if delay >= 0:  # -1: a still image
            self.timer = GLib.timeout_add(delay, self._next)

    def _next(self):
        self.timer = 0
        self.frames.advance(None)
        self._show_frame()
        self._schedule()
        return GLib.SOURCE_REMOVE

    def _stop(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
