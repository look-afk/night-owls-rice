#!/usr/bin/env python3
"""Rice Wallpaper Engine — один переключатель трёх режимов обоев для GNOME.

Режимы (папки в ~/Wallpapers):
  static    — одна картинка из 3-static/ (обычные обои, без слайдшоу)
  video     — видео из 2-video/ через расширение Hanabi (звук вкл/выкл тут же)
  slideshow — чёрно-белое слайдшоу из 1-slideshow/ по таймеру (интервал в *.timer) + снап по хлопку

Управление: меню по Super+Z (расширение rice-wallpaper-engine@local)
или из терминала:
  wallpaper-engine.py status
  wallpaper-engine.py set-mode static|video|slideshow
  wallpaper-engine.py sound on|off|toggle
  wallpaper-engine.py next        # следующие обои в текущем режиме
Состояние: ~/.config/rice-wallpaper/state.json
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
WALL = HOME / "Wallpapers"
DIR_STATIC = WALL / "3-static"
DIR_SLIDESHOW = WALL / "1-slideshow"
DIR_VIDEO = WALL / "2-video"
BW_DIR = WALL / "bw"
STATE_PATH = HOME / ".config/rice-wallpaper/state.json"
SNAP_SCRIPT = HOME / "ricing/scripts/snap-wallpaper-bw.py"
BW_SCRIPT = HOME / "ricing/scripts/wallpaper-bw.py"
UUID_HANABI = "hanabi-extension@jeffshee.github.io"
HANABI_SCHEMA = "io.github.jeffshee.hanabi-extension"
TIMER = "smooth-wallpaper-slideshow.timer"
SNAP_SVC = "snap-wallpaper.service"

IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
VID_EXTS = {".mp4", ".webm", ".mkv", ".mov", ".gif"}
DEFAULT = {"mode": "slideshow", "video_muted": True, "static_file": None, "video_file": None,
           "wallpaper_brightness": 0, "wallpaper_grid_smooth": 0,
           "wallpaper_dim": 0}


# --- состояние ---
def load_state() -> dict:
    try:
        return {**DEFAULT, **json.loads(STATE_PATH.read_text())}
    except Exception:
        return dict(DEFAULT)


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2))


# --- внешние команды (ошибки глотаем: Hanabi может быть ещё не загружен шеллом) ---
def run(args: list[str]) -> None:
    subprocess.run(args, capture_output=True, text=True, timeout=30)


def gset(schema: str, key: str, value: str) -> None:
    run(["gsettings", "set", schema, key, value])


def systemctl(*args: str) -> str:
    r = subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True, timeout=30)
    return (r.stdout or r.stderr).strip()


def hanabi(enabled: bool) -> None:
    run(["gnome-extensions", "enable" if enabled else "disable", UUID_HANABI])


def stop_slideshow_units() -> None:
    # stop + disable: иначе юниты сами стартуют при каждом входе (WantedBy)
    # и слайдшоу воюет с режимами static/video после перезагрузки.
    systemctl("stop", TIMER)
    systemctl("stop", SNAP_SVC)
    systemctl("disable", TIMER)
    systemctl("disable", SNAP_SVC)


def start_slideshow_units() -> None:
    systemctl("enable", TIMER)
    systemctl("enable", SNAP_SVC)
    systemctl("start", TIMER)
    systemctl("start", SNAP_SVC)


# --- файлы ---
def list_media(folder: Path, exts: set[str]) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(
        (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in exts),
        key=lambda p: p.name,
    )


def pick_preferred(files: list[Path], saved_name: str | None) -> Path | None:
    if not files:
        return None
    for f in files:  # current.* — явный выбор пользователя «вот эта одна»
        if f.stem == "current":
            return f
    if saved_name:
        for f in files:
            if f.name == saved_name:
                return f
    return files[0]


def pick_next(files: list[Path], current_name: str | None) -> Path | None:
    if not files:
        return None
    names = [f.name for f in files]
    if current_name in names:
        return files[(names.index(current_name) + 1) % len(files)]
    return files[0]


def set_background(path: Path) -> None:
    uri = f"file://{path.resolve()}"
    for key in ("picture-uri", "picture-uri-dark"):
        gset("org.gnome.desktop.background", key, f"'{uri}'")
    gset("org.gnome.desktop.screensaver", "picture-uri", f"'{uri}'")


def run_slideshow_once() -> None:
    subprocess.run([sys.executable, str(SNAP_SCRIPT)], capture_output=True, timeout=120)


def apply_image_bright(chosen: Path, state: dict) -> None:
    if int(state.get("wallpaper_brightness", 0) or 0) != 0:
        subprocess.run([sys.executable, str(BW_SCRIPT), str(chosen)], capture_output=True, timeout=120)
    else:
        set_background(chosen)


def _current_source() -> Path | None:
    """Оригинал текущих обоев по gsettings (bw-копия -> исходник по стему)."""
    try:
        out = subprocess.check_output(
            ["gsettings", "get", "org.gnome.desktop.background", "picture-uri"],
            text=True, timeout=15,
        ).strip().strip("'\"")
    except Exception:
        return None
    if out.startswith("file://"):
        out = out[len("file://"):]
    cur = Path(out)
    if not cur.is_file():
        return None
    stem = re.sub(r"-bw(?:g\d+)?(?:d\d+)?[+-]?\d*$", "", cur.stem)
    for folder in (DIR_SLIDESHOW, DIR_STATIC, WALL):
        for f in list_media(folder, IMG_EXTS):
            if f.stem == stem:
                return f
    return cur if BW_DIR not in cur.resolve().parents else None


def set_brightness(value: int) -> int:
    """Калибровка яркости обоев (-60..150, 0 — как есть): state + перерендер текущих."""
    value = max(-60, min(150, value))
    state = load_state()
    state["wallpaper_brightness"] = value
    save_state(state)
    if state.get("mode") == "video":
        print(f"яркость сохранена: {value:+d}% (к видео-режиму не применяется)")
        return 0
    src = _current_source()
    if src is not None:
        subprocess.run([sys.executable, str(BW_SCRIPT), str(src)], capture_output=True, timeout=120)
    elif state.get("mode") == "static":
        chosen = pick_preferred(list_media(DIR_STATIC, IMG_EXTS), state.get("static_file"))
        if chosen is not None:
            subprocess.run([sys.executable, str(BW_SCRIPT), str(chosen)], capture_output=True, timeout=120)
    else:
        run_slideshow_once()
    print(f"яркость обоев: {value:+d}%")
    return 0


def set_dim(value: int) -> int:
    """Прозрачность затемнения обоев 0..100: 0 — системное затемнение,
    100 — картинка как есть (светлая). Перерендеривает текущие обои."""
    value = max(0, min(100, value))
    state = load_state()
    state["wallpaper_dim"] = value
    save_state(state)
    if state.get("mode") == "video":
        print(f"затемнение сохранено: {value}% (к видео не применяется)")
        return 0
    src = _current_source()
    if src is not None:
        subprocess.run([sys.executable, str(BW_SCRIPT), str(src)], capture_output=True, timeout=120)
    elif state.get("mode") == "static":
        chosen = pick_preferred(list_media(DIR_STATIC, IMG_EXTS), state.get("static_file"))
        if chosen is not None:
            subprocess.run([sys.executable, str(BW_SCRIPT), str(chosen)], capture_output=True, timeout=120)
    else:
        run_slideshow_once()
    print(f"прозрачность затемнения обоев: {value}%")
    return 0


def set_grid(value: int) -> int:
    """Сглаживание сетки тона на обоях (0..100): state + перерендер текущих."""
    value = max(0, min(100, value))
    state = load_state()
    state["wallpaper_grid_smooth"] = value
    save_state(state)
    if state.get("mode") == "video":
        print(f"сетка сохранена: {value}% (к видео-режиму не применяется)")
        return 0
    src = _current_source()
    if src is not None:
        subprocess.run([sys.executable, str(BW_SCRIPT), str(src)], capture_output=True, timeout=120)
    elif state.get("mode") == "static":
        chosen = pick_preferred(list_media(DIR_STATIC, IMG_EXTS), state.get("static_file"))
        if chosen is not None:
            subprocess.run([sys.executable, str(BW_SCRIPT), str(chosen)], capture_output=True, timeout=120)
    else:
        run_slideshow_once()
    print(f"сетка на обоях (сглаживание): {value}%")
    return 0


# --- режимы ---
def set_mode(mode: str) -> int:
    if mode not in ("static", "video", "slideshow"):
        print(f"неизвестный режим: {mode}", file=sys.stderr)
        return 2
    state = load_state()
    state["mode"] = mode

    if mode == "static":
        stop_slideshow_units()
        hanabi(False)
        chosen = pick_preferred(list_media(DIR_STATIC, IMG_EXTS), state.get("static_file"))
        if chosen is None:
            print(f"нет картинок в {DIR_STATIC}", file=sys.stderr)
            save_state(state)
            return 1
        state["static_file"] = chosen.name
        apply_image_bright(chosen, state)
        print(f"static: {chosen.name}")

    elif mode == "video":
        stop_slideshow_units()
        chosen = pick_preferred(list_media(DIR_VIDEO, VID_EXTS), state.get("video_file"))
        if chosen is None:
            print(f"нет видео в {DIR_VIDEO}", file=sys.stderr)
            save_state(state)
            return 1
        state["video_file"] = chosen.name
        gset(HANABI_SCHEMA, "video-path", f"'{chosen.resolve()}'")
        gset(HANABI_SCHEMA, "mute", "true" if state.get("video_muted", True) else "false")
        hanabi(True)
        print(f"video: {chosen.name} (звук {'выкл' if state.get('video_muted', True) else 'вкл'})")

    else:  # slideshow
        hanabi(False)
        start_slideshow_units()
        run_slideshow_once()
        print("slideshow: таймер + снап")

    save_state(state)
    return 0


def set_video(arg: str) -> int:
    """Выбрать конкретный файл в 2-video/ (или скопировать туда извне) и включить видео-режим."""
    import shutil as _shutil

    state = load_state()
    p = Path(arg).expanduser()
    if p.is_file():
        if p.resolve().parent != DIR_VIDEO.resolve():
            DIR_VIDEO.mkdir(parents=True, exist_ok=True)
            dest = DIR_VIDEO / p.name
            _shutil.copy2(p, dest)
            p = dest
    else:
        matches = [f for f in list_media(DIR_VIDEO, VID_EXTS) if f.name == p.name]
        if not matches:
            print(f"нет такого видео: {arg} (есть: {[f.name for f in list_media(DIR_VIDEO, VID_EXTS)]})", file=sys.stderr)
            return 1
        p = matches[0]
    state["video_file"] = p.name
    state["mode"] = "video"
    gset(HANABI_SCHEMA, "video-path", f"'{p.resolve()}'")
    gset(HANABI_SCHEMA, "mute", "true" if state.get("video_muted", True) else "false")
    hanabi(True)
    save_state(state)
    print(f"video: {p.name}")
    return 0


def set_sound(muted: bool) -> int:
    state = load_state()
    state["video_muted"] = muted
    gset(HANABI_SCHEMA, "mute", "true" if muted else "false")
    save_state(state)
    print("звук выкл" if muted else "звук вкл")
    return 0


def next_item() -> int:
    state = load_state()
    mode = state.get("mode", "slideshow")
    if mode == "static":
        chosen = pick_next(list_media(DIR_STATIC, IMG_EXTS), state.get("static_file"))
        if chosen is None:
            return 1
        state["static_file"] = chosen.name
        apply_image_bright(chosen, state)
        print(f"static next: {chosen.name}")
    elif mode == "video":
        chosen = pick_next(list_media(DIR_VIDEO, VID_EXTS), state.get("video_file"))
        if chosen is None:
            return 1
        state["video_file"] = chosen.name
        gset(HANABI_SCHEMA, "video-path", f"'{chosen.resolve()}'")
        print(f"video next: {chosen.name}")
    else:
        run_slideshow_once()
        print("slideshow next")
    save_state(state)
    return 0


def status() -> int:
    state = load_state()
    hanabi_on = UUID_HANABI in subprocess.run(
        ["gnome-extensions", "list", "--enabled"], capture_output=True, text=True
    ).stdout
    print(f"mode={state.get('mode')} static={state.get('static_file')} "
          f"video={state.get('video_file')} muted={state.get('video_muted')} "
          f"brightness={int(state.get('wallpaper_brightness', 0) or 0):+d}% "
          f"grid_smooth={int(state.get('wallpaper_grid_smooth', 0) or 0)}% "
          f"dim={int(state.get('wallpaper_dim', 0) or 0)}%")
    print(f"timer={systemctl('is-active', TIMER)} snap={systemctl('is-active', SNAP_SVC)} "
          f"hanabi_enabled={hanabi_on} hanabi_path={subprocess.run(['gsettings','get',HANABI_SCHEMA,'video-path'],capture_output=True,text=True).stdout.strip()}")
    return 0


def main() -> int:
    args = sys.argv[1:]
    if not args or args[0] == "status":
        return status()
    cmd = args[0]
    if cmd == "set-mode" and len(args) == 2:
        return set_mode(args[1])
    if cmd == "set-video" and len(args) == 2:
        return set_video(args[1])
    if cmd == "sound" and len(args) == 2:
        if args[1] == "on":
            return set_sound(False)
        if args[1] == "off":
            return set_sound(True)
        if args[1] == "toggle":
            return set_sound(not load_state().get("video_muted", True))
    if cmd in ("dim", "set-dim") and len(args) == 2:
        try:
            return set_dim(int(args[1]))
        except ValueError:
            print("затемнение — целое число 0..100", file=sys.stderr)
            return 2
    if cmd in ("grid", "set-grid") and len(args) == 2:
        try:
            return set_grid(int(args[1]))
        except ValueError:
            print("сетка — целое число 0..100", file=sys.stderr)
            return 2
    if cmd in ("brightness", "set-brightness") and len(args) == 2:
        try:
            return set_brightness(int(args[1]))
        except ValueError:
            print("яркость — целое число -60..150", file=sys.stderr)
            return 2
    if cmd == "next":
        return next_item()
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
