#!/usr/bin/env python3
"""Shared config for what a finger snap should do.

Written by the Super+Z GUI (snap_action_gui.py), read by snap_wallpaper.py
on every detected snap, so changes apply without restarting the service.

File: ~/.config/wallpaper-change/snap-action.json
    {"mode": "none"}                            # 1: do nothing
    {"mode": "wallpaper"}                       # 2: next wallpaper (default)
    {"mode": "broadcast_shutdown"}              # 3: /broadcast shutdown 0
                                                #    to @pcrc1224_bot
    {"mode": "shutdown_self"}                   # 4: power off this PC
    {"mode": "setup"}                           # 5: VS Code + Firefox
                                                #    (LMS, Excalidraw) + Feishin

Freezing is NOT a snap mode (the old mode 6 was removed): the GUI's
standalone freeze button toggles the pause below. A manual snap in
"wallpaper" mode still advances the wallpaper once while frozen (the
snap daemon marks the run as forced); the timer stays stopped, so
nothing changes automatically until the user unfreezes.

Precedence in snap_wallpaper.py: this file > SNAP_WALLPAPER_COMMAND env
> ~/.local/bin/smooth-wallpaper-slideshow.

Wallpaper pause state (independent of the snap mode above):
~/.config/wallpaper-change/wallpaper-paused.json  {"paused": true}
While paused the slideshow timer is stopped and the automatic advance
is a no-op, so the wallpaper on the (dynamic) first workspace stays
as-is until the pause is toggled off. A manual snap advance is forced
(see module docstring) and does not clear the pause.
"""
from __future__ import annotations

import json
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

CONFIG_PATH = Path.home() / ".config" / "wallpaper-change" / "snap-action.json"
PAUSED_PATH = Path.home() / ".config" / "wallpaper-change" / "wallpaper-paused.json"
TIMER_UNIT = "smooth-wallpaper-slideshow.timer"
DEFAULT_COMMAND = "~/.local/bin/smooth-wallpaper-slideshow"
MODES = ("none", "wallpaper", "broadcast_shutdown", "shutdown_self", "setup")

# GNOME SessionManager first (shows the cancelable shutdown dialog for the
# logged-in user); fall back to systemctl for non-GNOME/error cases. For an
# active local session polkit allows power-off without a password prompt.
SHUTDOWN_SELF_COMMAND = (
    "busctl --user call org.gnome.SessionManager /org/gnome/SessionManager "
    "org.gnome.SessionManager Shutdown || systemctl poweroff"
)


def broadcast_command() -> str:
    """Shell line sending '/broadcast shutdown 0' to @pcrc1224_bot.

    Uses snap_broadcast.py with snap-telegram's venv python (telethon +
    its authorized session), falling back to python3 if the venv is gone.
    """
    venv_python = Path.home() / "snap-telegram" / ".venv" / "bin" / "python"
    exe = str(venv_python) if venv_python.exists() else "python3"
    script = Path(__file__).resolve().parent / "snap_broadcast.py"
    return shlex.join([exe, str(script)])


def setup_command() -> str:
    """Shell line opening VS Code, Firefox tabs and Feishin (snap_setup.py).

    The helper is idempotent: apps/tabs that are already open are skipped.
    """
    script = Path(__file__).resolve().parent / "snap_setup.py"
    return shlex.join(["python3", str(script)])


def is_wallpaper_paused(path: Path = PAUSED_PATH) -> bool:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return bool(data.get("paused", False)) if isinstance(data, dict) else False


def set_wallpaper_paused(paused: bool, path: Path = PAUSED_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(
        {"paused": bool(paused)}, ensure_ascii=False, indent=2
    ) + "\n", encoding="utf-8")
    tmp.replace(path)


def apply_wallpaper_pause(paused: bool) -> None:
    """Stop/start the 15s timer to match the pause state (best effort).

    Session-only: stop does not disable the unit, so it comes back at the
    next login — where the paused flag still makes the slideshow a no-op.
    """
    verb = "stop" if paused else "start"
    try:
        subprocess.run(
            ["systemctl", "--user", verb, TIMER_UNIT],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        pass


def toggle_wallpaper_pause() -> bool:
    """Flip the pause state, start/stop the timer, return the new state."""
    paused = not is_wallpaper_paused()
    set_wallpaper_paused(paused)
    apply_wallpaper_pause(paused)
    return paused


@dataclass
class SnapAction:
    mode: str = "wallpaper"

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            self.mode = "wallpaper"


def load(path: Path = CONFIG_PATH) -> SnapAction:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return SnapAction()
    if not isinstance(data, dict):
        return SnapAction()
    return SnapAction(mode=str(data.get("mode", "wallpaper")))


def save(action: SnapAction, path: Path = CONFIG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(
        {"mode": action.mode}, ensure_ascii=False, indent=2
    ) + "\n", encoding="utf-8")
    tmp.replace(path)


def resolve(action: SnapAction, env_command: str = "") -> str:
    """Command line to run on snap, or '' for 'do nothing'."""
    if action.mode == "none":
        return ""
    if action.mode == "broadcast_shutdown":
        return broadcast_command()
    if action.mode == "shutdown_self":
        return SHUTDOWN_SELF_COMMAND
    if action.mode == "setup":
        return setup_command()
    return (env_command or "").strip() or DEFAULT_COMMAND


def describe(action: SnapAction) -> str:
    if action.mode == "none":
        return "ничего не делать"
    if action.mode == "broadcast_shutdown":
        return "выключить все компьютеры (/broadcast shutdown 0 → @pcrc1224_bot)"
    if action.mode == "shutdown_self":
        return "выключить этот компьютер"
    if action.mode == "setup":
        return "сетап: VS Code + Firefox (LMS, Excalidraw) + Feishin"
    return "менять обои"
