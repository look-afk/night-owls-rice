#!/usr/bin/env python3
"""Makes a looping video wallpaper from an image (Ken Burns effect back and forth).

  make-video-wallpaper.py [image] [-o output.mp4] [--seconds 12] [--bw]

By default: image ~/.projects/Wallpapers/bw/current.jpg (current B/W wallpaper),
output ~/Videos/<image_name>-motion.mp4. Set it in Hanabi:
  gsettings set org.gnome.shell.extensions.hanabi video-path /home/look/Videos/xxx.mp4
Requires ffmpeg (sudo apt install ffmpeg) and Pillow.
"""
from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
from pathlib import Path

W = 1920
H = 1080
FPS = 30


def frame_at(img, t: float, duration: float):
    from PIL import Image

    """Triangular zoom wave 1.0 -> 1.18 -> 1.0: the end-to-start join is seamless."""
    phase = (t % duration) / duration  # 0..1
    tri = 1.0 - abs(1.0 - 2.0 * phase)  # 0 -> 1 -> 0
    zoom = 1.0 + 0.18 * tri
    # Gentle center drift back and forth, also seamless
    cx = 0.5 + 0.06 * math.sin(2 * math.pi * phase)
    cy = 0.5 + 0.04 * math.cos(2 * math.pi * phase)
    cw, ch = img.width / zoom, img.height / zoom
    x0 = min(max((cx * img.width) - cw / 2, 0), img.width - cw)
    y0 = min(max((cy * img.height) - ch / 2, 0), img.height - ch)
    crop = img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch)))
    return crop.resize((W, H), resample=Image.LANCZOS)


def main() -> int:
    ap = argparse.ArgumentParser(description="Image -> looping 1080p video wallpaper")
    ap.add_argument("image", nargs="?", default=str(Path.home() / ".projects/Wallpapers/bw/current.jpg"))
    ap.add_argument("-o", "--output", default=None)
    ap.add_argument("--seconds", type=float, default=12.0)
    ap.add_argument("--bw", action="store_true", help="desaturate first (if the input is color)")
    args = ap.parse_args()

    if not shutil.which("ffmpeg"):
        print("No ffmpeg: sudo apt install ffmpeg", file=sys.stderr)
        return 1
    try:
        from PIL import Image, ImageOps
    except ImportError:
        print("No Pillow: pip install --user Pillow", file=sys.stderr)
        return 1

    src = Path(args.image).expanduser()
    if not src.is_file():
        print(f"Image not found: {src}", file=sys.stderr)
        return 1
    out = Path(args.output).expanduser() if args.output else (
        Path.home() / "Videos" / f"{src.stem}-motion.mp4"
    )
    out.parent.mkdir(parents=True, exist_ok=True)

    frames_dir = Path("/tmp/opencode/hanabi-frames")
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)

    with Image.open(src) as im:
        im = im.convert("RGB")
        if args.bw:
            im = ImageOps.autocontrast(ImageOps.grayscale(im))
        n = int(args.seconds * FPS)
        for i in range(n):
            frame_at(im, i / FPS, args.seconds).save(frames_dir / f"f{i:05d}.jpg", quality=88)
            if i % 90 == 0:
                print(f"frame {i}/{n}", flush=True)

    subprocess.run([
        "ffmpeg", "-y", "-framerate", str(FPS), "-i", str(frames_dir / "f%05d.jpg"),
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out),
    ], check=True)
    shutil.rmtree(frames_dir, ignore_errors=True)
    print(f"Done: {out} ({out.stat().st_size // 1024} KB)")
    print("Set it in Hanabi:")
    print(f"  gsettings set org.gnome.shell.extensions.hanabi video-path '{out}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
