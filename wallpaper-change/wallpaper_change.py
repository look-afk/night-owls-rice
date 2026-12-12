#!/usr/bin/env python3
"""Advance a smooth GNOME wallpaper slideshow through ~/Wallpapers."""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf

WALLPAPER_DIRECTORY = Path.home() / "Wallpapers"
SCHEMA = "org.gnome.desktop.background"
PICTURE_URI_KEY = "picture-uri"
PICTURE_URI_DARK_KEY = "picture-uri-dark"
# Written by wallpaper_pause.py / the Super+Z GUI. Checked inline (no sibling
# import) because this file is also installed standalone as
# ~/.local/bin/smooth-wallpaper-slideshow.
PAUSED_STATE_PATH = (
    Path.home() / ".config" / "wallpaper-change" / "wallpaper-paused.json"
)


def is_paused() -> bool:
    try:
        data = json.loads(PAUSED_STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return bool(data.get("paused", False)) if isinstance(data, dict) else False

# Every image format recognized by GNOME's image loader is included. Other
# files in ~/Wallpapers are ignored.


def gsettings_get(key: str) -> str:
    result = subprocess.run(
        ["gsettings", "get", SCHEMA, key],
        check=True,
        capture_output=True,
        text=True,
    )
    value = result.stdout.strip()
    if not value:
        return ""

    try:
        parsed = ast.literal_eval(value)
    except (SyntaxError, ValueError):
        return value
    return parsed if isinstance(parsed, str) else ""


def gsettings_set(key: str, value: str) -> None:
    subprocess.run(
        ["gsettings", "set", SCHEMA, key, value],
        check=True,
    )


def is_supported_image(path: Path) -> bool:
    try:
        image_format, _width, _height = GdkPixbuf.Pixbuf.get_file_info(str(path))
    except (OSError, TypeError, ValueError):
        return False
    return image_format is not None


def list_wallpapers() -> list[Path]:
    try:
        entries = WALLPAPER_DIRECTORY.iterdir()
    except OSError:
        return []

    wallpapers = [
        path
        for path in entries
        if path.is_file() and is_supported_image(path)
    ]
    wallpapers.sort(key=lambda path: path.name)
    return wallpapers


def advance_wallpaper(force: bool = False) -> None:
    # Frozen via wallpaper_pause.py / the Super+Z freeze button: the
    # automatic (timer) advance is a no-op. A manual snap advance is
    # forced by the snap daemon (RICE_WALLPAPER_FORCE=1) or --force and
    # changes the wallpaper once without clearing the pause.
    if is_paused() and not force:
        return
    wallpapers = list_wallpapers()
    if not wallpapers:
        return

    current_uri = gsettings_get(PICTURE_URI_KEY) or gsettings_get(PICTURE_URI_DARK_KEY)
    current_index = -1

    for index, path in enumerate(wallpapers):
        if path.as_uri() == current_uri:
            current_index = index
            break

    next_index = 0 if current_index == -1 else (current_index + 1) % len(wallpapers)
    next_uri = wallpapers[next_index].as_uri()

    if gsettings_get(PICTURE_URI_KEY) != next_uri:
        gsettings_set(PICTURE_URI_KEY, next_uri)

    if gsettings_get(PICTURE_URI_DARK_KEY) != next_uri:
        gsettings_set(PICTURE_URI_DARK_KEY, next_uri)

    _sync_tone()


def _sync_tone() -> None:
    """Re-tint accent/Firefox/VS Code from the new wallpaper (best effort)."""
    script = Path.home() / "wallpaper-change" / "tone_sync.py"
    if not script.is_file():
        return
    try:
        subprocess.run([sys.executable, str(script), "apply"],
                       capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        pass


def main() -> int:
    force = "--force" in sys.argv or os.getenv("RICE_WALLPAPER_FORCE") == "1"
    try:
        advance_wallpaper(force=force)
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"smooth-wallpaper-slideshow: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
