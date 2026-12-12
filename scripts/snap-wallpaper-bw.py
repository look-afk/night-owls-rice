#!/usr/bin/env python3
"""Снап-обои в монохроме: та же очередь ~/Wallpapers, но результат ч/б.

Заменяет SNAP_WALLPAPER_COMMAND в snap-wallpaper.service.
Логика: как smooth-wallpaper-slideshow (следующая картинка по имени,
учёт паузы wallpaper-paused.json), только ставит bw-версию, а не цветную,
и не вызывает tone_sync.py — акцент остаётся белым.

  snap-wallpaper-bw.py            # следующая картинка -> ч/б и в GNOME, и в hyprpaper
  snap-wallpaper-bw.py --dry-run  # только показать, что будет следующей
  snap-wallpaper-bw.py --force    # ручная смена (снап): менять даже при паузе

Пауза (wallpaper-paused.json) блокирует только автоматику (таймер).
Ручной вызов со снапа помечается демоном env RICE_WALLPAPER_FORCE=1
(или флагом --force) и меняет обои один раз, не снимая паузу.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

WALL_DIR = Path.home() / "Wallpapers"
SLIDESHOW_DIR = WALL_DIR / "1-slideshow"  # папка режима «слайдшоу + снап» (интервал — в *.timer)
BW_DIR = WALL_DIR / "bw"
PAUSED = Path.home() / ".config/wallpaper-change/wallpaper-paused.json"
EXTS = {".jpg", ".jpeg", ".png", ".webp"}
SCHEMA = "org.gnome.desktop.background"
RICE_STATE = Path.home() / ".config/rice-wallpaper/state.json"


def state_brightness() -> int:
    """Калибровка яркости из Super+Z: -60..150 (0 — как есть)."""
    try:
        return int(json.loads(RICE_STATE.read_text()).get("wallpaper_brightness", 0))
    except Exception:
        return 0


def state_grid_smooth() -> int:
    """Сглаживание сетки тона из Super+Z: 0..100 (0 — как в оригинале)."""
    try:
        return int(json.loads(RICE_STATE.read_text()).get("wallpaper_grid_smooth", 0))
    except Exception:
        return 0


def state_dim() -> int:
    """Прозрачность затемнения из Super+Z: 0..100."""
    try:
        return int(json.loads(RICE_STATE.read_text()).get("wallpaper_dim", 0))
    except Exception:
        return 0


def is_paused() -> bool:
    try:
        return bool(json.loads(PAUSED.read_text()).get("paused", False))
    except Exception:
        return False


def list_wallpapers() -> list[Path]:
    # Источник режима слайдшоу — 1-slideshow/; если пусто — фолбэк в корень Wallpapers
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
    """bw/ushio-bw.jpg -> 'ushio' (чтобы найти позицию в цветной очереди)."""
    stem = path.stem
    return re.sub(r"-bw(?:g\d+)?(?:d\d+)?[+-]?\d*$", "", stem)


def find_current_index(wallpapers: list[Path]) -> int:
    cur = uri_to_path(get_uri("picture-uri")) or uri_to_path(get_uri("picture-uri-dark"))
    if cur is None:
        return -1
    for i, p in enumerate(wallpapers):
        if p.resolve() == cur.resolve():
            return i
    # Текущая картинка — ч/б копия: ищем оригинал по стему
    stem = original_stem(cur)
    for i, p in enumerate(wallpapers):
        if p.stem == stem:
            return i
    return -1


def to_bw(src: Path) -> Path:
    BW_DIR.mkdir(parents=True, exist_ok=True)
    dim = state_dim()
    bright = max(-60, min(150, state_brightness() + round(dim * 0.9)))
    smooth = max(0, min(100, state_grid_smooth()))
    suffix = "-bw" + (f"{bright:+d}" if bright else "") + (f"g{smooth}" if smooth else "") + (f"d{dim}" if dim else "")
    dst = BW_DIR / f"{src.stem}{suffix}.jpg"
    # Кэш: таймер крутит часто, конвертировать по кругу незачем.
    if not (dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime):
        from PIL import Image, ImageEnhance, ImageOps

        with Image.open(src) as im:
            im = ImageOps.autocontrast(ImageOps.grayscale(im.convert("RGB")))
            if bright:
                factor = max(0.2, min(2.5, 1.0 + bright / 100.0))
                im = ImageEnhance.Brightness(im).enhance(factor)
            if smooth:
                from PIL import ImageFilter

                smoothed = im.filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.GaussianBlur(1.5))
                im = Image.blend(im, smoothed, smooth / 100.0)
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
        print("snap-wallpaper-bw: нет картинок в ~/Wallpapers", file=sys.stderr)
        return 1
    idx = find_current_index(wallpapers)
    nxt = wallpapers[0] if idx == -1 else wallpapers[(idx + 1) % len(wallpapers)]
    print(f"следующая: {nxt.name} -> {BW_DIR / (nxt.stem + '-bw.jpg')}")
    if dry:
        return 0
    apply(to_bw(nxt))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
