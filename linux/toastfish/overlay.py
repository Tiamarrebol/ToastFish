"""Small always-on-top recitation / quiz window."""

from __future__ import annotations

from typing import Callable, Optional

from toastfish.hotkeys import key_event_from_gtk
from toastfish.paths import ICON_PNG
from toastfish.session import Screen

CSS = b"""
window.toastfish {
  background-color: #2b2b2b;
}
.toastfish-title {
  font-size: 18px;
  font-weight: bold;
  color: #f5f5f5;
}
.toastfish-body {
  font-size: 14px;
  color: #eeeeee;
}
.toastfish-extra {
  font-size: 12px;
  color: #c8c8c8;
}
.toastfish-hint {
  font-size: 11px;
  color: #9a9a9a;
}
"""


class Overlay:
    def __init__(self, on_event: Callable[[str], None]):
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk, Pango

        self._Gtk = Gtk
        self._on_event = on_event
        self.window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        self.window.set_title("ToastFish")
        self.window.set_default_size(380, 260)
        self.window.set_keep_above(True)
        self.window.set_skip_taskbar_hint(False)
        self.window.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.window.set_urgency_hint(True)
        self.window.set_resizable(True)
        self.window.get_style_context().add_class("toastfish")
        if ICON_PNG.exists():
            try:
                self.window.set_icon_from_file(str(ICON_PNG))
            except Exception:
                pass

        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        self.window.connect("delete-event", self._on_delete)
        self.window.connect("key-press-event", self._on_key)

        self._box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._box.set_margin_top(12)
        self._box.set_margin_bottom(12)
        self._box.set_margin_start(14)
        self._box.set_margin_end(14)
        self.window.add(self._box)

        self._title = Gtk.Label(label="ToastFish")
        self._title.set_line_wrap(True)
        self._title.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self._title.set_xalign(0)
        self._title.get_style_context().add_class("toastfish-title")
        self._body = Gtk.Label(label="")
        self._body.set_line_wrap(True)
        self._body.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self._body.set_xalign(0)
        self._body.get_style_context().add_class("toastfish-body")
        self._extra = Gtk.Label(label="")
        self._extra.set_line_wrap(True)
        self._extra.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self._extra.set_xalign(0)
        self._extra.get_style_context().add_class("toastfish-extra")
        self._hint = Gtk.Label(
            label="窗口内快捷键：1-4 答题 / Q 开始 / ` 发音（Linux 无 TTS）"
        )
        self._hint.set_xalign(0)
        self._hint.get_style_context().add_class("toastfish-hint")
        self._buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

        self._box.pack_start(self._title, False, False, 0)
        self._box.pack_start(self._body, False, False, 0)
        self._box.pack_start(self._extra, False, False, 0)
        self._box.pack_start(self._buttons, False, False, 4)
        self._box.pack_end(self._hint, False, False, 0)
        self._visible_wanted = False

    def _on_delete(self, *_args):
        self.window.hide()
        return True

    def _on_key(self, _widget, event):
        mapped = key_event_from_gtk(event)
        if mapped:
            self._on_event(mapped)
            return True
        return False

    def present(self) -> None:
        self._visible_wanted = True
        self.window.show_all()
        self.window.present()
        try:
            self.window.set_keep_above(True)
        except Exception:
            pass

    def hide(self) -> None:
        self._visible_wanted = False
        self.window.hide()

    def show_screen(self, screen: Screen) -> None:
        Gtk = self._Gtk
        if screen.kind == "idle":
            self.hide()
            return
        self._title.set_text(screen.title or "ToastFish")
        self._body.set_text(screen.body or "")
        extra = screen.extra or ""
        if screen.feedback:
            extra = (extra + "\n" + screen.feedback).strip()
        self._extra.set_text(extra)
        for child in list(self._buttons.get_children()):
            self._buttons.remove(child)
        for label, event in screen.buttons:
            btn = Gtk.Button(label=label)
            btn.set_hexpand(True)
            btn.connect("clicked", lambda _b, ev=event: self._on_event(ev))
            self._buttons.pack_start(btn, False, False, 0)
        self.present()
