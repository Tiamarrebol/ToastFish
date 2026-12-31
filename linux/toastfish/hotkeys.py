"""Global (X11) and in-window hotkeys.

Ubuntu 22.04.5 defaults to GNOME 42 on Wayland. Keybinder can grab Alt+Q /
Alt+1-4 / Alt+` on X11. On Wayland a global grab usually fails; in-window
shortcuts on the recitation/quiz overlay still work.
"""

from __future__ import annotations

import os
from typing import Callable, Optional

EventCallback = Callable[[str], None]


def session_type() -> str:
    explicit = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if explicit:
        return explicit
    if os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return "unknown"


def try_bind_global(on_event: EventCallback) -> tuple[bool, str]:
    """Bind global accelerators. Returns (ok, note). Never raises."""
    kind = session_type()
    if kind == "wayland":
        return (
            False,
            "Wayland session: global hotkeys are not available. "
            "Focus the ToastFish window and use Alt+Q / Alt+1-4 / Alt+` "
            "(plain 1-4 and Q also work while it is focused).",
        )
    try:
        import gi

        gi.require_version("Keybinder", "3.0")
        from gi.repository import Keybinder
    except Exception as exc:
        return False, f"Keybinder not available ({exc}). In-window shortcuts still work."

    try:
        Keybinder.init()
    except Exception as exc:
        return False, f"Keybinder.init failed ({exc}). In-window shortcuts still work."

    mapping = {
        "<Alt>q": "Q",
        "<Alt>Q": "Q",
        "<Alt>1": "1",
        "<Alt>2": "2",
        "<Alt>3": "3",
        "<Alt>4": "4",
        "<Alt>grave": "S",
        "<Alt>quoteleft": "S",
    }
    bound = 0
    for accel, event in mapping.items():
        try:
            ok = Keybinder.bind(accel, lambda _key, ev=event: on_event(ev))
            if ok:
                bound += 1
        except Exception:
            continue
    if bound == 0:
        return False, "Could not grab global hotkeys. In-window shortcuts still work."
    return True, f"Global hotkeys bound on X11 ({bound} accelerators)."


def key_event_from_gtk(event) -> Optional[str]:
    """Map a Gtk key-press to a ToastFish hotkey event, Alt optional when focused."""
    try:
        from gi.repository import Gdk
    except Exception:
        return None
    name = Gdk.keyval_name(event.keyval) or ""
    name = name.lower()
    table = {
        "1": "1",
        "kp_1": "1",
        "2": "2",
        "kp_2": "2",
        "3": "3",
        "kp_3": "3",
        "4": "4",
        "kp_4": "4",
        "q": "Q",
        "grave": "S",
        "quoteleft": "S",
        "asciitilde": "S",
    }
    return table.get(name)
