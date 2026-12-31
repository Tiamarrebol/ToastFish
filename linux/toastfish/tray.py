"""Ayatana AppIndicator tray menu."""

from __future__ import annotations

from typing import Callable, Optional

from toastfish.models import ENGLISH_BOOKS, JP_BOOKS
from toastfish.paths import ICON32_PNG, ICON_PNG


def _icon_path() -> str:
    for path in (ICON32_PNG, ICON_PNG):
        if path.exists():
            return str(path)
    return "utilities-terminal"


class Tray:
    def __init__(self, callbacks: dict):
        import gi

        try:
            gi.require_version("AyatanaAppIndicator3", "0.1")
            from gi.repository import AyatanaAppIndicator3 as AppIndicator
        except ValueError:
            gi.require_version("AppIndicator3", "0.1")
            from gi.repository import AppIndicator3 as AppIndicator
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk

        self._Gtk = Gtk
        self._callbacks = callbacks
        self._book_items = {}
        self._building = True

        self.indicator = AppIndicator.Indicator.new(
            "toastfish",
            _icon_path(),
            AppIndicator.IndicatorCategory.APPLICATION_STATUS,
        )
        self.indicator.set_status(AppIndicator.IndicatorStatus.ACTIVE)
        self.indicator.set_title("ToastFish")
        self.indicator.set_menu(self._build_menu(Gtk))
        self._building = False

    def _build_menu(self, Gtk):
        menu = Gtk.Menu()

        start = Gtk.MenuItem(label="开始！")
        start.connect("activate", lambda *_: self._callbacks["start"]())
        menu.append(start)

        show = Gtk.MenuItem(label="显示窗口")
        show.connect("activate", lambda *_: self._callbacks["show"]())
        menu.append(show)

        import_item = Gtk.MenuItem(label="导入单词")
        import_item.connect("activate", lambda *_: self._callbacks["import"]())
        menu.append(import_item)

        eng = Gtk.MenuItem(label="英语词汇")
        eng_menu = Gtk.Menu()
        eng.set_submenu(eng_menu)
        group = []
        for table, label in ENGLISH_BOOKS.items():
            item = Gtk.RadioMenuItem.new_with_label(group, label)
            group = item.get_group()
            item.connect("activate", self._on_book, table)
            self._book_items[table] = item
            eng_menu.append(item)
        menu.append(eng)

        jp = Gtk.MenuItem(label="日语词汇")
        jp_menu = Gtk.Menu()
        jp.set_submenu(jp_menu)
        for table, label in JP_BOOKS.items():
            item = Gtk.RadioMenuItem.new_with_label(group, label)
            group = item.get_group()
            item.connect("activate", self._on_book, table)
            self._book_items[table] = item
            jp_menu.append(item)
        menu.append(jp)

        rnd = Gtk.MenuItem(label="随机测试")
        rnd_menu = Gtk.Menu()
        rnd.set_submenu(rnd_menu)
        for label, key in (
            ("随机单词测试", "random_en"),
            ("随机五十音测试", "random_goin"),
            ("随机日语单词测试", "random_jp"),
        ):
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _w, k=key: self._callbacks[k]())
            rnd_menu.append(item)
        menu.append(rnd)

        settings = Gtk.MenuItem(label="参数设置")
        settings_menu = Gtk.Menu()
        settings.set_submenu(settings_menu)
        for label, key in (
            ("单词个数", "set_number"),
            ("英标类型", "set_eng_type"),
            ("自动日志", "toggle_auto_log"),
            ("重置进度", "reset"),
        ):
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _w, k=key: self._callbacks[k]())
            settings_menu.append(item)
        self._auto_log_item = settings_menu.get_children()[2]
        menu.append(settings)

        help_item = Gtk.MenuItem(label="使用说明")
        help_menu = Gtk.Menu()
        help_item.set_submenu(help_menu)
        shortcuts = Gtk.MenuItem(label="快捷键")
        shortcuts.connect("activate", lambda *_: self._callbacks["shortcuts"]())
        howto = Gtk.MenuItem(label="使用说明")
        howto.connect("activate", lambda *_: self._callbacks["howto"]())
        help_menu.append(shortcuts)
        help_menu.append(howto)
        menu.append(help_item)

        quit_item = Gtk.MenuItem(label="退出")
        quit_item.connect("activate", lambda *_: self._callbacks["quit"]())
        menu.append(quit_item)

        menu.show_all()
        return menu

    def _on_book(self, item, table: str) -> None:
        if self._building:
            return
        if hasattr(item, "get_active") and not item.get_active():
            return
        self._callbacks["select_book"](table)

    def set_book(self, table: str) -> None:
        item = self._book_items.get(table)
        if item is None:
            return
        self._building = True
        item.set_active(True)
        self._building = False
