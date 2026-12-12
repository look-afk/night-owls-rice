#!/usr/bin/env python3
"""Чёрно-белая версия обоев: исходник -> ~/Wallpapers/bw/<name>-bw.jpg

Ставит результат в GNOME (gsettings) и, если запущен Hyprland, в hyprpaper.
Так твои цветные аниме-обои остаются как есть, а рабочий стол всегда монохромный.

Примеры:
  wallpaper-bw.py                          # текущий обои из GNOME
  wallpaper-bw.py ~/Wallpapers/friren.png  # конкретный файл
  wallpaper-bw.py --random                 # случайный из ~/Wallpapers
  wallpaper-bw.py --no-apply               # только сконвертировать
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

BW_DIR = Path.home() / "Wallpapers" / "bw"
CURRENT = BW_DIR / "current.jpg"
EXTS = {".jpg", ".jpeg", ".png", ".webp"}
STATE_PATH = Path.home() / ".config/rice-wallpaper/state.json"


def state_brightness() -> int:
    """Калибровка яркости из Super+Z: -60..150 (0 — как есть)."""
    try:
        return int(json.loads(STATE_PATH.read_text()).get("wallpaper_brightness", 0))
    except Exception:
        return 0


def state_dim() -> int:
    """Прозрачность затемнения из Super+Z: 0..100 (100 — светлая картинка)."""
    try:
        return int(json.loads(STATE_PATH.read_text()).get("wallpaper_dim", 0))
    except Exception:
        return 0


def state_grid_smooth() -> int:
    """Сглаживание сетки тона из Super+Z: 0..100 (0 — как в оригинале)."""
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
    # Не конвертируем саму bw-копию повторно в бесконечный цикл
    if p.resolve() == CURRENT.resolve() if CURRENT.exists() else False:
        return None
    return p if p.is_file() else None


def pick_random() -> Path | None:
    wall = Path.home() / "Wallpapers"
    files = [p for p in wall.iterdir() if p.is_file() and p.suffix.lower() in EXTS]
    # bw/ не рекурсивим: там уже монохром
    return random.choice(files) if files else None


def to_bw(src: Path, brightness: int | None = None, grid_smooth: int | None = None) -> Path:
    BW_DIR.mkdir(parents=True, exist_ok=True)
    # Уже ч/б копия (например, установка запускалась после ротации) — не плодим -bw-bw
    if BW_DIR in src.resolve().parents:
        shutil.copy2(src, CURRENT)
        return src
    bright = state_brightness() if brightness is None else int(brightness)
    bright = max(-60, min(150, bright))
    dim = state_dim()
    bright = max(-60, min(150, bright + round(dim * 0.9)))
    smooth = state_grid_smooth() if grid_smooth is None else int(grid_smooth)
    smooth = max(0, min(100, smooth))
    suffix = "-bw" + (f"{bright:+d}" if bright else "") + (f"g{smooth}" if smooth else "") + (f"d{dim}" if dim else "")
    dst = BW_DIR / f"{src.stem}{suffix}.jpg"
    if dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime:
        shutil.copy2(dst, CURRENT)
        return dst
    try:
        from PIL import Image, ImageEnhance, ImageOps

        with Image.open(src) as im:
            im = ImageOps.autocontrast(ImageOps.grayscale(im.convert("RGB")))
            if bright:
                factor = max(0.2, min(2.5, 1.0 + bright / 100.0))
                im = ImageEnhance.Brightness(im).enhance(factor)
            if smooth:
                # Сглаживание полутоновой сетки/растра в арте: медиана + лёгкий блюр,
                # бленд по слайдеру (0 — оригинал, 100 — сетки нет, мягче картинка).
                from PIL import ImageFilter

                smoothed = im.filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.GaussianBlur(1.5))
                im = Image.blend(im, smoothed, smooth / 100.0)
            im.save(dst, quality=90)
    except ImportError:
        # Фолбэк без Pillow: ffmpeg, если есть; иначе просто копия
        if shutil.which("ffmpeg"):
            eq = f"hue=s=0,eq=contrast=1.05:brightness={max(-0.6, min(1.0, bright / 100.0)):.2f}"
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(src), "-vf", eq, str(dst)],
                check=True, capture_output=True,
            )
        else:
            print("Нужен Pillow: pip install --user Pillow — копирую как есть", file=sys.stderr)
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
    # Hyprland: если hyprpaper запущен, подхватит без перезапуска — через hyprctl
    if shutil.which("hyprctl"):
        subprocess.run(
            ["hyprctl", "hyprpaper", "wallpaper", f",{dst}"],
            capture_output=True, check=False,
        )
    print(f"Обои (ч/б): {dst}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Чёрно-белые обои из цветных")
    ap.add_argument("path", nargs="?", help="файл картинки (по умолчанию — текущие обои GNOME)")
    ap.add_argument("--random", action="store_true", help="случайные обои из ~/Wallpapers")
    ap.add_argument("--no-apply", action="store_true", help="только сконвертировать, не ставить")
    ap.add_argument("--brightness", type=int, default=None,
                    help="калибровка яркости -60..150 (по умолчанию — из state.json / Super+Z)")
    ap.add_argument("--grid-smooth", type=int, default=None,
                    help="сглаживание сетки тона 0..100 (по умолчанию — из state.json / Super+Z)")
    args = ap.parse_args()

    src = None
    if args.path:
        src = Path(args.path).expanduser()
    elif args.random:
        src = pick_random()
    else:
        src = current_gnome_wallpaper()

    if not src or not Path(src).is_file():
        print("Не нашёл исходные обои. Укажи файл явно: wallpaper-bw.py ~/Wallpapers/xxx.png", file=sys.stderr)
        return 1

    dst = to_bw(Path(src), brightness=args.brightness, grid_smooth=args.grid_smooth)
    if not args.no_apply:
        apply(dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
