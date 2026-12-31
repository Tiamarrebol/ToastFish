"""python3 -m toastfish"""

from __future__ import annotations

import argparse
import sys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="ToastFish for Ubuntu (GTK3 tray app)")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Headless: import app, open DB, list word banks, run recitation/quiz",
    )
    parser.add_argument("--db", help="SQLite database path (default: XDG copy of Resources/inami.db)")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Open the overlay briefly to verify GTK (requires a display)",
    )
    args = parser.parse_args(argv)

    if args.self_test:
        from toastfish.selftest import run

        return run(args.db)

    if args.smoke:
        return _smoke(args.db)

    from toastfish.app import run_app
    from pathlib import Path

    return run_app(Path(args.db) if args.db else None)


def _smoke(db_path: str | None) -> int:
    import os

    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        print("No display; skip GUI smoke.")
        return 0
    from pathlib import Path

    from gi.repository import GLib

    from toastfish.app import ToastFishApp
    from toastfish.paths import user_db_path

    app = ToastFishApp(db_path=Path(db_path) if db_path else user_db_path())

    def after_activate(*_args):
        def kick():
            app.start()
            return False

        def stop():
            app.quit()
            return False

        GLib.timeout_add(300, kick)
        GLib.timeout_add(2000, stop)

    app.gtk_app.connect("activate", after_activate)
    rc = app.run([])
    print("GUI smoke: overlay opened and closed.")
    return rc


if __name__ == "__main__":
    sys.exit(main())
