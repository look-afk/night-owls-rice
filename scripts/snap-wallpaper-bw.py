#!/usr/bin/env python3
"""Change wallpaper from the queue in ~/.projects/Wallpapers while preserving original colors.

Replaces SNAP_WALLPAPER_COMMAND in snap-wallpaper.service.
Logic: like smooth-wallpaper-slideshow (next picture by name,
honors the wallpaper-paused.json pause), keeps original colors and does not call tone_sync.py.

  snap-wallpaper-bw.py            # next picture -> color version in GNOME and hyprpaper
  snap-wallpaper-bw.py --dry-run  # only show what comes next
  snap-wallpaper-bw.py --force    # manual change (snap): change even while paused

The pause (wallpaper-paused.json) blocks only automation (the timer).
A manual snap invocation is marked by the daemon with env RICE_WALLPAPER_FORCE=1
(or the --force flag) and changes the wallpaper once, without lifting the pause.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

WALL_DIR = Path.home() / ".projects/Wallpapers"
SLIDESHOW_DIR = WALL_DIR / "1-slideshow"  # folder of the "slideshow + snap" mode (interval in *.timer)
BW_DIR = WALL_DIR / "bw"
PAUSED = Path.home() / ".config/wallpaper-change/wallpaper-paused.json"
EXTS = {".jpg", ".jpeg", ".png", ".webp"}
SCHEMA = "org.gnome.desktop.background"
RICE_STATE = Path.home() / ".config/rice-wallpaper/state.json"


def state_brightness() -> int:
    """Brightness from the wallpaper setting: 0..150 (brighten only; 0 — as-is)."""
    try:
        return int(json.loads(RICE_STATE.read_text()).get("wallpaper_brightness", 0))
    except Exception:
        return 0


def state_grid_smooth() -> int:
    """Tone-grid smoothing from Super+Z: 0..100 (0 — as in the original)."""
    try:
        return int(json.loads(RICE_STATE.read_text()).get("wallpaper_grid_smooth", 0))
    except Exception:
        return 0


def is_paused() -> bool:
    try:
        return bool(json.loads(PAUSED.read_text()).get("paused", False))
    except Exception:
        return False


def list_wallpapers() -> list[Path]:
    # Slideshow-mode source — 1-slideshow/; if empty, falls back to the Wallpapers root
    folder = SLIDESHOW_DIR if SLIDESHOW_DIR.is_dir() else WALL_DIR
    files = sorted(
        (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in EXTS),
        key=lambda p: p.name,
    )
    if not files and folder != WALL_DIR:
        files = sorted(
            (p for p in WALL_DIR.iterdir() if p.is_file() and p.suffix.lower() in EXTS),
            key=lambda p: p.name,
        )
    return files


def get_uri(key: str) -> str:
    try:
        out = subprocess.check_output(["gsettings", "get", SCHEMA, key], text=True).strip()
    except Exception:
        return ""
    return out.strip("'\"")


def uri_to_path(uri: str) -> Path | None:
    if uri.startswith("file://"):
        uri = uri[7:]
    return Path(uri) if uri else None


def original_stem(path: Path) -> str:
    """cache/ushio-color.jpg -> 'ushio' (to find the position in the queue)."""
    stem = path.stem
    return re.sub(r"-(?:bw|color)[+-]?\d*(?:g\d+(?:nb\d*)?)?$", "", stem)


def find_current_index(wallpapers: list[Path]) -> int:
    cur = uri_to_path(get_uri("picture-uri")) or uri_to_path(get_uri("picture-uri-dark"))
    if cur is None:
        return -1
    for i, p in enumerate(wallpapers):
        if p.resolve() == cur.resolve():
            return i
    # Current picture is a cache copy: find the original by stem
    stem = original_stem(cur)
    for i, p in enumerate(wallpapers):
        if p.stem == stem:
            return i
    return -1


def render_color(src: Path) -> Path:
    BW_DIR.mkdir(parents=True, exist_ok=True)
    bright = max(0, min(150, state_brightness()))
    smooth = max(0, min(100, state_grid_smooth()))
    suffix = "-color" + (f"{bright:+d}" if bright else "") + (f"g{smooth}nb2" if smooth else "")
    dst = BW_DIR / f"{src.stem}{suffix}.jpg"
    # Cache: the timer fires often, no need to reconvert in a loop.
    if not (dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime):
        from PIL import Image, ImageEnhance

        with Image.open(src) as im:
            im = im.convert("RGB")
            if bright:
                factor = max(0.2, min(2.5, 1.0 + bright / 100.0))
                im = ImageEnhance.Brightness(im).enhance(factor)
            if smooth:
                # Median filter applies only to flat areas: outlines
                # stay sharp (mask from the Max/Min filter difference).
                from PIL import ImageChops, ImageFilter, ImageOps

                smoothed = im.filter(ImageFilter.MedianFilter(5))
                edges = ImageChops.difference(
                    im.filter(ImageFilter.MaxFilter(3)),
                    im.filter(ImageFilter.MinFilter(3)),
                ).convert("L").filter(ImageFilter.MaxFilter(5))
                flat = ImageOps.invert(edges).point(lambda p: p * smooth // 100)
                im = Image.composite(smoothed, im, flat)
            im.save(dst, quality=90)
    shutil.copy2(dst, BW_DIR / "current.jpg")
    return dst


def apply(dst: Path) -> None:
    uri = f"file://{dst}"
    for key in ("picture-uri", "picture-uri-dark"):
        subprocess.run(["gsettings", "set", SCHEMA, key, uri], check=False)
    if shutil.which("hyprctl"):
        subprocess.run(["hyprctl", "hyprpaper", "wallpaper", f",{dst}"],
                       capture_output=True, check=False)


def main() -> int:
    dry = "--dry-run" in sys.argv
    # Manual snap advance (daemon sets RICE_WALLPAPER_FORCE=1) or an
    # explicit --force overrides the pause for this one change; the
    # paused flag and the stopped timer are left untouched.
    force = "--force" in sys.argv or os.getenv("RICE_WALLPAPER_FORCE") == "1"
    if is_paused() and not dry and not force:
        return 0
    wallpapers = list_wallpapers()
    if not wallpapers:
        print("snap-wallpaper-bw: no pictures in ~/.projects/Wallpapers", file=sys.stderr)
        return 1
    idx = find_current_index(wallpapers)
    nxt = wallpapers[0] if idx == -1 else wallpapers[(idx + 1) % len(wallpapers)]
    print(f"next: {nxt.name} -> color processed version in {BW_DIR}")
    if dry:
        return 0
    apply(render_color(nxt))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
