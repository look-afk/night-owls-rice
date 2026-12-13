#!/usr/bin/env python3
"""Wallpaper processing that preserves color: source -> ~/.projects/Wallpapers/bw/<name>-color.jpg

Applies the result in GNOME (gsettings) and, if Hyprland is running, in hyprpaper.
Your colorful anime wallpapers stay as they are, while the desktop keeps the original colors.

Examples:
  wallpaper-bw.py                          # current GNOME wallpaper
  wallpaper-bw.py ~/.projects/Wallpapers/friren.png  # a specific file
  wallpaper-bw.py --random                 # a random one from ~/.projects/Wallpapers
  wallpaper-bw.py --no-apply               # convert only, do not apply
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

BW_DIR = Path.home() / ".projects/Wallpapers" / "bw"
CURRENT = BW_DIR / "current.jpg"
EXTS = {".jpg", ".jpeg", ".png", ".webp"}
STATE_PATH = Path.home() / ".config/rice-wallpaper/state.json"


def state_brightness() -> int:
    """Brightness from the wallpaper setting: 0..150 (brighten only; 0 — as-is)."""
    try:
        return int(json.loads(STATE_PATH.read_text()).get("wallpaper_brightness", 0))
    except Exception:
        return 0


def state_grid_smooth() -> int:
    """Tone-grid smoothing from Super+Z: 0..100 (0 — as in the original)."""
    try:
        return int(json.loads(STATE_PATH.read_text()).get("wallpaper_grid_smooth", 0))
    except Exception:
        return 0


def current_gnome_wallpaper() -> Path | None:
    try:
        out = subprocess.check_output(
            ["gsettings", "get", "org.gnome.desktop.background", "picture-uri"],
            text=True,
        ).strip()
    except Exception:
        return None
    uri = out.strip("'\"")
    if uri.startswith("file://"):
        uri = uri[len("file://"):]
    p = Path(uri)
    # Do not reconvert the cache copy itself in an endless loop
    if p.resolve() == CURRENT.resolve() if CURRENT.exists() else False:
        return None
    return p if p.is_file() else None


def pick_random() -> Path | None:
    wall = Path.home() / ".projects/Wallpapers"
    files = [p for p in wall.iterdir() if p.is_file() and p.suffix.lower() in EXTS]
    # Do not recurse into bw/: it already holds a cache of processed images
    return random.choice(files) if files else None


def render_color(src: Path, brightness: int | None = None, grid_smooth: int | None = None) -> Path:
    BW_DIR.mkdir(parents=True, exist_ok=True)
    # Do not process a cache file again
    if BW_DIR.resolve() in src.resolve().parents:
        shutil.copy2(src, CURRENT)
        return src
    bright = state_brightness() if brightness is None else int(brightness)
    bright = max(0, min(150, bright))
    smooth = state_grid_smooth() if grid_smooth is None else int(grid_smooth)
    smooth = max(0, min(100, smooth))
    suffix = "-color" + (f"{bright:+d}" if bright else "") + (f"g{smooth}nb2" if smooth else "")
    dst = BW_DIR / f"{src.stem}{suffix}.jpg"
    if dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime:
        shutil.copy2(dst, CURRENT)
        return dst
    try:
        from PIL import Image, ImageEnhance

        with Image.open(src) as im:
            im = im.convert("RGB")
            if bright:
                factor = max(0.2, min(2.5, 1.0 + bright / 100.0))
                im = ImageEnhance.Brightness(im).enhance(factor)
            if smooth:
                # Halftone grid/raster smoothing ONLY on flat areas:
                # lines and outlines stay original, so the wallpaper does not look
                # blurred even at 100% slider. The mask is built from the difference
                # of dilation/erosion — where there is an outline, smoothing is off.
                from PIL import ImageChops, ImageFilter, ImageOps

                smoothed = im.filter(ImageFilter.MedianFilter(5))
                edges = ImageChops.difference(
                    im.filter(ImageFilter.MaxFilter(3)),
                    im.filter(ImageFilter.MinFilter(3)),
                ).convert("L").filter(ImageFilter.MaxFilter(5))
                flat = ImageOps.invert(edges).point(lambda p: p * smooth // 100)
                im = Image.composite(smoothed, im, flat)
            im.save(dst, quality=90)
    except ImportError:
        # Fallback without Pillow: ffmpeg if available; otherwise a plain copy
        if shutil.which("ffmpeg"):
            eq = f"eq=brightness={max(0.0, min(1.0, bright / 100.0)):.2f}"
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(src), "-vf", eq, str(dst)],
                check=True, capture_output=True,
            )
        else:
            print("Pillow required: pip install --user Pillow — copying as-is", file=sys.stderr)
            shutil.copy2(src, dst)
    shutil.copy2(dst, CURRENT)
    return dst


def apply(dst: Path) -> None:
    uri = f"file://{dst}"
    for key in ("picture-uri", "picture-uri-dark"):
        subprocess.run(
            ["gsettings", "set", "org.gnome.desktop.background", key, uri],
            check=False,
        )
    # Hyprland: if hyprpaper is running it picks this up without a restart — via hyprctl
    if shutil.which("hyprctl"):
        subprocess.run(
            ["hyprctl", "hyprpaper", "wallpaper", f",{dst}"],
            capture_output=True, check=False,
        )
    print(f"Wallpaper (color): {dst}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Wallpaper processing that preserves original colors")
    ap.add_argument("path", nargs="?", help="image file (by default — the current GNOME wallpaper)")
    ap.add_argument("--random", action="store_true", help="random wallpaper from ~/.projects/Wallpapers")
    ap.add_argument("--no-apply", action="store_true", help="convert only, do not apply")
    ap.add_argument("--brightness", type=int, default=None,
                    help="brightness calibration 0..150 (brighten only) (default — from state.json / Super+Z)")
    ap.add_argument("--grid-smooth", type=int, default=None,
                    help="tone-grid smoothing 0..100 (default — from state.json / Super+Z)")
    args = ap.parse_args()

    src = None
    if args.path:
        src = Path(args.path).expanduser()
    elif args.random:
        src = pick_random()
    else:
        src = current_gnome_wallpaper()

    if not src or not Path(src).is_file():
        print("Source wallpaper not found. Specify a file explicitly: wallpaper-bw.py ~/.projects/Wallpapers/xxx.png", file=sys.stderr)
        return 1

    dst = render_color(Path(src), brightness=args.brightness, grid_smooth=args.grid_smooth)
    if not args.no_apply:
        apply(dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
