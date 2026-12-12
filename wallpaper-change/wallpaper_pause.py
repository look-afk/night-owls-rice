#!/usr/bin/env python3
"""Freeze/unfreeze the automatic wallpaper slideshow.

Usage: wallpaper_pause.py [toggle|on|off|status]   (default: toggle)

"on" freezes the current wallpaper: stops smooth-wallpaper-slideshow.timer
and sets the paused flag the wallpaper scripts check, so the wallpaper on
the first workspace does not change automatically until it is toggled off
again. A manual snap advance still works once while frozen (forced by
the snap daemon); it does not clear this pause.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from snap_action_config import (  # noqa: E402
    apply_wallpaper_pause,
    is_wallpaper_paused,
    set_wallpaper_paused,
    toggle_wallpaper_pause,
)


def _report(paused: bool) -> None:
    if paused:
        print("Wallpaper paused: slideshow timer stopped, current wallpaper frozen.")
    else:
        print("Wallpaper resumed: slideshow timer runs again.")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    command = args[0] if args else "toggle"
    if command == "toggle":
        _report(toggle_wallpaper_pause())
    elif command in ("on", "pause", "freeze"):
        set_wallpaper_paused(True)
        apply_wallpaper_pause(True)
        _report(True)
    elif command in ("off", "resume"):
        set_wallpaper_paused(False)
        apply_wallpaper_pause(False)
        _report(False)
    elif command == "status":
        print("paused" if is_wallpaper_paused() else "running")
    else:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
