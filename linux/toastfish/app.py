"""GTK application: tray + overlay + session."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

from toastfish.excel import import_excel
from toastfish.hotkeys import session_type, try_bind_global
from toastfish.models import TABLE_LABELS
from toastfish.overlay import Overlay
from toastfish.paths import CUSTOM_TEMPLATE, RESOURCES_DIR, user_db_path
from toastfish.session import Session
from toastfish.store import Store
from toastfish.tray import Tray

WORD_NUMBER_CHOICES = (5, 10, 15, 20)


class ToastFishApp:
    def __init__(self, db_path: Optional[Path] = None):
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gio, Gtk

        self._Gtk = Gtk
        self.store = Store(db_path or user_db_path())
        self.session = Session(self.store)
        self.gtk_app = Gtk.Application(
            application_id="com.toastfish.linux",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )
        self.gtk_app.connect("activate", self._on_activate)
        self.overlay: Optional[Overlay] = None
        self.tray: Optional[Tray] = None
        self.hotkey_note = ""
        self.hotkeys_ok = False

    def run(self, argv=None) -> int:
        return self.gtk_app.run(argv if argv is not None else sys.argv)

    def _on_activate(self, _app) -> None:
        if self.overlay is not None:
            self.overlay.present()
            return
        self.overlay = Overlay(self._on_hotkey)
        self.gtk_app.add_window(self.overlay.window)
        self.tray = Tray(
            {
                "start": self.start,
                "show": self._show_window,
                "import": self.import_words,
                "select_book": self.select_book,
                "random_en": lambda: self._start_mode("random_en"),
                "random_jp": lambda: self._start_mode("random_jp"),
                "random_goin": lambda: self._start_mode("random_goin"),
                "set_number": self.set_number,
                "set_eng_type": self.set_eng_type,
                "toggle_auto_log": self.toggle_auto_log,
                "reset": self.reset_progress,
                "shortcuts": self.show_shortcuts,
                "howto": self.show_howto,
                "quit": self.quit,
            }
        )
        self.tray.set_book(self.store.config.book_name)
        self.hotkeys_ok, self.hotkey_note = try_bind_global(self._on_hotkey)
        print(
            "ToastFish tray is running.",
            TABLE_LABELS.get(self.store.config.book_name, self.store.config.book_name),
            self.hotkey_note,
            f"session={session_type()}",
            flush=True,
        )

    def _on_hotkey(self, event: str) -> None:
        from gi.repository import GLib

        def apply():
            if event == "Q":
                self.start()
                return False
            if not self.session.active and self.session.screen.kind in ("idle", "done"):
                return False
            screen = self.session.handle(event)
            if self.overlay:
                self.overlay.show_screen(screen)
            return False

        GLib.idle_add(apply)

    def _refresh(self) -> None:
        if self.overlay:
            self.overlay.show_screen(self.session.screen)

    def _show_window(self) -> None:
        if self.overlay:
            if self.session.screen.kind == "idle":
                self.overlay.show_screen(self.session.screen)
                self.overlay.present()
            else:
                self.overlay.present()

    def start(self) -> None:
        self.session.start_begin()
        self._refresh()

    def _start_mode(self, mode: str) -> None:
        if mode == "random_en":
            self.session.start_random_english()
        elif mode == "random_jp":
            self.session.start_random_jp()
        elif mode == "random_goin":
            self.session.start_random_goin()
        self._refresh()

    def select_book(self, table: str) -> None:
        self.store.update_book_name(table)
        self.store.update_table_count(table)
        current, total = self.store.select_count(table)
        label = TABLE_LABELS.get(table, table)
        self._info(f"当前词库：{label}\n当前进度：{current}/{total}")

    def set_number(self) -> None:
        Gtk = self._Gtk
        dialog = Gtk.Dialog(title="这次要背多少个？", flags=0)
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OK, Gtk.ResponseType.OK)
        combo = Gtk.ComboBoxText()
        for n in WORD_NUMBER_CHOICES:
            combo.append_text(str(n))
        try:
            combo.set_active(WORD_NUMBER_CHOICES.index(self.store.config.word_number))
        except ValueError:
            combo.set_active(1)
        box = dialog.get_content_area()
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(10)
        box.set_margin_end(10)
        box.add(combo)
        dialog.show_all()
        response = dialog.run()
        if response == Gtk.ResponseType.OK:
            text = combo.get_active_text()
            if text and text.isdigit():
                self.store.update_number(int(text))
                self._info(f"已设置单词数量为：{text}")
        dialog.destroy()

    def set_eng_type(self) -> None:
        Gtk = self._Gtk
        dialog = Gtk.Dialog(title="请选择发音类型？", flags=0)
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OK, Gtk.ResponseType.OK)
        combo = Gtk.ComboBoxText()
        combo.append("1", "美国")
        combo.append("2", "英国")
        combo.set_active_id(str(self.store.config.eng_type))
        box = dialog.get_content_area()
        box.add(combo)
        dialog.show_all()
        response = dialog.run()
        if response == Gtk.ResponseType.OK:
            choice = combo.get_active_id()
            if choice:
                self.store.config.eng_type = int(choice)
                self.store.update_global_config()
                label = "美国" if choice == "1" else "英国"
                self._info(f"已设置英语类型为：{label}")
        dialog.destroy()

    def toggle_auto_log(self) -> None:
        self.store.config.auto_log = 0 if self.store.config.auto_log else 1
        self.store.update_global_config()
        state = "开" if self.store.config.auto_log else "关"
        self._info(f"自动日志：{state}")

    def reset_progress(self) -> None:
        Gtk = self._Gtk
        table = self.store.config.book_name
        label = TABLE_LABELS.get(table, table)
        dialog = Gtk.MessageDialog(
            flags=0,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=f"是否要重置“{label}”的学习进度?",
        )
        response = dialog.run()
        dialog.destroy()
        if response == Gtk.ResponseType.YES:
            try:
                self.store.reset_table_count(table)
                self._info(f"重置{label}完成！")
            except Exception:
                self._info(f"重置{label}出错！")

    def import_words(self) -> None:
        Gtk = self._Gtk
        dialog = Gtk.FileChooserDialog(
            title="导入单词",
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        filt = Gtk.FileFilter()
        filt.set_name("Excel")
        filt.add_pattern("*.xlsx")
        filt.add_pattern("*.xls")
        dialog.add_filter(filt)
        if CUSTOM_TEMPLATE.exists():
            dialog.set_current_folder(str(CUSTOM_TEMPLATE.parent))
        response = dialog.run()
        filename = dialog.get_filename()
        dialog.destroy()
        if response != Gtk.ResponseType.OK or not filename:
            return
        try:
            items = import_excel(Path(filename))
        except Exception as exc:
            self._info(f"导入文件出错！\n{exc}")
            return
        self.session.start_import(items)
        self._refresh()

    def show_shortcuts(self) -> None:
        extra = self.hotkey_note
        self._info(
            "ALT+Q     ：开始内置单词学习\n"
            "ALT+1 到 4：对应按钮 1 到 4\n"
            "ALT+`     ：英语发音（Linux 版已去掉 TTS）\n"
            "词卡窗口聚焦时，不按 Alt 的 1-4 / Q / ` 同样有效。\n\n"
            + extra
        )

    def show_howto(self) -> None:
        html = RESOURCES_DIR / "使用说明.html"
        if html.exists():
            subprocess.Popen(["xdg-open", str(html)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            self._info("未找到 Resources/使用说明.html")

    def _info(self, text: str) -> None:
        Gtk = self._Gtk
        dialog = Gtk.MessageDialog(
            flags=0,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text=text,
        )
        dialog.run()
        dialog.destroy()

    def quit(self) -> None:
        self.store.close()
        self.gtk_app.quit()


def run_app(db_path: Optional[Path] = None) -> int:
    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        print("No display available. Use: python3 -m toastfish --self-test", file=sys.stderr)
        return 2
    app = ToastFishApp(db_path=db_path)
    return app.run()
