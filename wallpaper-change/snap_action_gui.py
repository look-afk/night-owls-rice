#!/usr/bin/env python3
"""Minimal dark translucent picker: what should a finger snap do?

Bottom-right corner: wlr-layer-shell when available; on GNOME the wrapper
(~/.local/bin/snap-action-config) forces XWayland and the window moves
itself there via XMoveWindow (the snap-corner shell extension does the same
for native Wayland windows after a re-login). Toggle with Super+Z;
Esc / Super+Z again closes.
At the bottom: live microphone peak level vs the snap trigger threshold
(the GUI taps the same pw-record stream the snap daemon listens to).
"""
from __future__ import annotations

import array
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

try:
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gtk4LayerShell  # noqa: E402
except (ValueError, ImportError):
    Gtk4LayerShell = None  # type: ignore[assignment]

try:
    gi.require_version("GdkX11", "4.0")
    from gi.repository import GdkX11  # noqa: E402
except (ValueError, ImportError):
    GdkX11 = None  # type: ignore[assignment]

try:
    gi.require_version("GdkWayland", "4.0")
    from gi.repository import GdkWayland  # noqa: E402
except (ValueError, ImportError):
    GdkWayland = None  # type: ignore[assignment]

_X11_LIB = None

from snap_action_config import (  # noqa: E402
    DEFAULT_COMMAND,
    SnapAction,
    is_wallpaper_paused,
    load,
    save,
    set_wallpaper_paused,
    toggle_wallpaper_pause,
)
from tone_sync import load_toggles as load_tone_toggles  # noqa: E402
from tone_sync import set_toggle as set_tone_toggle  # noqa: E402

APP_ID = "local.look.SnapAction"

SAMPLE_RATE = 16_000
BLOCK_SIZE = 512  # samples per block, as in snap_wallpaper.py
BLOCK_BYTE_COUNT = BLOCK_SIZE * 2
DEFAULT_THRESHOLD = 0.18
DEFAULT_INTERVAL = 15

# Ricing wallpaper engine (merged into the settings page; its CLI keeps
# the mode logic, the standalone GNOME extension was removed as a dup).
RICE_CLI = Path.home() / ".local/bin/rice-wallpaper-engine"
RICE_STATE = Path.home() / ".config/rice-wallpaper/state.json"
TIMER_PATH = Path.home() / ".config/systemd/user/smooth-wallpaper-slideshow.timer"
SNAP_SERVICE_PATH = Path.home() / ".config/systemd/user/snap-wallpaper.service"
TIMER_UNIT = "smooth-wallpaper-slideshow.timer"
SNAP_UNIT = "snap-wallpaper.service"

OPTIONS = [
    ("none", "1. Ничего не делать", "щелчок игнорируется"),
    ("wallpaper", "2. Менять обои", DEFAULT_COMMAND),
    ("broadcast_shutdown", "3. Выключить все компы",
     "/broadcast shutdown 0 → @pcrc1224_bot"),
    ("shutdown_self", "4. Выключить этот комп",
     "выключит именно этот компьютер"),
    ("setup", "5. Сетап", "VS Code · Firefox: LMS, Excalidraw · Feishin"),
]

RICE_MODE_LABELS = {
    "static": "Статик (одна картинка)",
    "video": "Видео (Hanabi)",
    "slideshow": "Слайдшоу + снап",
}

CSS = """
window { background: transparent; }
.card {
  background: rgba(14, 14, 18, 0.86);
  border: 1px solid rgba(255,255,255,0.10);
  border-radius: 18px;
  box-shadow: 0 18px 50px rgba(0,0,0,0.55);
}
.title { color: #ffffff; font-size: 17px; font-weight: 700; }
.mono  { color: rgba(255,255,255,0.55); font-size: 12px; font-family: monospace; }
.opt {
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.07);
  border-radius: 12px;
  padding: 10px 12px;
  color: #ffffff;
}
.opt:hover { background: rgba(255,255,255,0.08); }
.opt-active {
  background: rgba(124, 142, 255, 0.16);
  border-color: rgba(140, 160, 255, 0.45);
}
.opt .opt-title { font-size: 14px; font-weight: 600; }
.opt .opt-sub { color: rgba(255,255,255,0.48); font-size: 11.5px; font-family: monospace; }
.section { color: #ffffff; font-size: 13px; font-weight: 700; }
spinbutton { background: rgba(255,255,255,0.06); color: #ffffff; border-radius: 8px; }
spinbutton entry { color: #ffffff; }
.opt .dot { color: rgba(255,255,255,0.45); font-size: 15px; }
.opt-active .dot { color: #9db0ff; }
levelbar trough {
  background: rgba(255,255,255,0.08);
  border: none;
  border-radius: 999px;
  min-height: 6px;
}
levelbar block { background: #9db0ff; border-radius: 999px; }
levelbar.hot block { background: #ff7a7a; }
.closebtn {
  background: rgba(255,255,255,0.06);
  border: 1px solid rgba(255,255,255,0.10);
  border-radius: 999px;
  color: rgba(255,255,255,0.7);
  padding: 4px 9px;
}
.closebtn:hover { background: rgba(255,255,255,0.14); color: #ffffff; }
"""


def parse_threshold(environment: str) -> float:
    """SNAP_THRESHOLD from a systemd Environment= string (or ''), clamped."""
    match = re.search(r"(?:^|\s)SNAP_THRESHOLD=([0-9]*\.?[0-9]+)", environment or "")
    raw = match.group(1) if match else os.getenv("SNAP_THRESHOLD", "").strip()
    try:
        value = float(raw) if raw else DEFAULT_THRESHOLD
    except ValueError:
        value = DEFAULT_THRESHOLD
    return max(0.001, min(1.0, value))


def snap_threshold() -> float:
    """Trigger threshold configured for snap-wallpaper.service."""
    try:
        r = subprocess.run(
            ["systemctl", "--user", "show", "snap-wallpaper.service",
             "--property=Environment", "--value"],
            capture_output=True, text=True, timeout=3,
        )
        if r.returncode == 0 and r.stdout.strip():
            return parse_threshold(r.stdout)
    except Exception:
        pass
    return parse_threshold("")


def current_interval(path: Path = TIMER_PATH) -> int:
    """Slideshow interval in seconds from the timer unit (default 15)."""
    try:
        match = re.search(r"OnUnitActiveSec=(\d+)s", path.read_text())
    except OSError:
        return DEFAULT_INTERVAL
    return int(match.group(1)) if match else DEFAULT_INTERVAL


def set_timer_interval(seconds: int, path: Path = TIMER_PATH) -> None:
    """Rewrite the three timer directives to the custom interval."""
    seconds = max(1, int(seconds))
    text = path.read_text()
    for key in ("OnActiveSec", "OnUnitActiveSec", "OnStartupSec"):
        text = re.sub(rf"^{key}=.*$", f"{key}={seconds}s", text, flags=re.M)
    path.write_text(text)


def set_service_threshold(value: float, path: Path = SNAP_SERVICE_PATH) -> None:
    """Persist SNAP_THRESHOLD in the snap service Environment= line."""
    value = max(0.001, min(1.0, float(value)))
    rendered = f"{value:.3f}".rstrip("0").rstrip(".")
    text = path.read_text()
    if re.search(r"SNAP_THRESHOLD=[0-9.]+", text):
        text = re.sub(r"SNAP_THRESHOLD=[0-9.]+", f"SNAP_THRESHOLD={rendered}", text)
    else:
        text = re.sub(r"^(Environment=.*)$", rf"\1 SNAP_THRESHOLD={rendered}",
                      text, count=1, flags=re.M)
    path.write_text(text)


def _systemctl_user(*args: str) -> None:
    try:
        subprocess.run(["systemctl", "--user", *args],
                       capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"snap-action: systemctl {' '.join(args)} failed ({exc})",
              file=sys.stderr)


def _unit_is_active(unit: str) -> bool:
    try:
        r = subprocess.run(["systemctl", "--user", "is-active", unit],
                           capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.stdout.strip() == "active"


def block_peak(raw: bytes) -> float:
    """Peak absolute amplitude (0..1) of one s16le PCM block."""
    if len(raw) < 2:
        return 0.0
    samples = array.array("h")
    samples.frombytes(raw[: len(raw) - len(raw) % 2])
    if sys.byteorder == "big":
        samples.byteswap()
    return max((abs(s) / 32768.0 for s in samples), default=0.0)


class SnapActionApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self._window: Gtk.Window | None = None
        self._action = load()
        self._rows: dict[str, Gtk.Button] = {}
        self._dots: dict[str, Gtk.Label] = {}
        self._level_bar: Gtk.LevelBar | None = None
        self._level_label: Gtk.Label | None = None
        self._pause_btn: Gtk.Button | None = None
        self._pause_label: Gtk.Label | None = None
        self._gear_btn: Gtk.Button | None = None
        self._main_page: Gtk.Box | None = None
        self._settings_page: Gtk.Box | None = None
        self._tone_switches: dict[str, Gtk.Switch] = {}
        self._rice_rows: dict[str, Gtk.Button] = {}
        self._rice_dots: dict[str, Gtk.Label] = {}
        self._rice_status: Gtk.Label | None = None
        self._rice_sound_label: Gtk.Label | None = None
        self._interval_spin: Gtk.SpinButton | None = None
        self._interval_hint: Gtk.Label | None = None
        self._threshold_spin: Gtk.SpinButton | None = None
        self._threshold_hint: Gtk.Label | None = None
        self._threshold = DEFAULT_THRESHOLD
        self._level_proc: subprocess.Popen | None = None

    # -- lifecycle: re-launch while open toggles it closed -------------------
    def do_activate(self) -> None:
        if self._window is not None:
            win, self._window = self._window, None
            win.destroy()
            self.quit()
            return
        self._action = load()
        self._window = self._build()
        self._window.present()

    @staticmethod
    def _place_bottom_right(win: Gtk.Window) -> bool:
        """Anchor to bottom-right via wlr-layer-shell (unsupported on GNOME,
        where the snap-corner shell extension moves the window instead).
        Must run before the window is presented."""
        if Gtk4LayerShell is None:
            return False
        if GdkX11 is not None and isinstance(win.get_display(), GdkX11.X11Display):
            return False  # layer-shell is Wayland-only (asserts on X11)
        try:
            if not Gtk4LayerShell.is_supported():
                return False
            Gtk4LayerShell.init_for_window(win)
            Gtk4LayerShell.set_layer(win, Gtk4LayerShell.Layer.OVERLAY)
            Gtk4LayerShell.set_anchor(win, Gtk4LayerShell.Edge.BOTTOM, True)
            Gtk4LayerShell.set_anchor(win, Gtk4LayerShell.Edge.RIGHT, True)
            Gtk4LayerShell.set_margin(win, Gtk4LayerShell.Edge.BOTTOM, 14)
            Gtk4LayerShell.set_margin(win, Gtk4LayerShell.Edge.RIGHT, 14)
            Gtk4LayerShell.set_keyboard_mode(
                win, Gtk4LayerShell.KeyboardMode.ON_DEMAND)
            Gtk4LayerShell.set_exclusive_zone(win, 0)
            Gtk4LayerShell.set_namespace(win, "snap-action")
            return True
        except Exception:
            return False

    @staticmethod
    def _backend_kind(win: Gtk.Window) -> str:
        display = win.get_display()
        if GdkX11 is not None and isinstance(display, GdkX11.X11Display):
            return "x11"
        if GdkWayland is not None and isinstance(display, GdkWayland.WaylandDisplay):
            return "wayland"
        return "other"

    @classmethod
    def _is_x11(cls, win: Gtk.Window) -> bool:
        return cls._backend_kind(win) == "x11"

    def _schedule_x11_place(self, win: Gtk.Window) -> None:
        """Move an X11 window bottom-right via XMoveWindow (libX11).

        GNOME/Wayland clients cannot position themselves and Mutter has no
        wlr-layer-shell, so the wrapper runs this GUI on XWayland there,
        where XMoveWindow is honored by Mutter (verified with xwininfo).
        """
        for delay in (50, 200, 500):
            GLib.timeout_add(delay, self._x11_place_once, win)

    def _x11_place_once(self, win: Gtk.Window) -> bool:
        global _X11_LIB
        try:
            surface = win.get_surface()
            if surface is None or not hasattr(surface, "get_xid"):
                return GLib.SOURCE_REMOVE
            display = win.get_display()
            try:
                monitor = display.get_monitor_at_surface(surface)
            except Exception:
                monitor = None
            if monitor is None:
                monitors = display.get_monitors()
                monitor = monitors[0] if monitors else None
            if monitor is None:
                return GLib.SOURCE_REMOVE
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", DeprecationWarning)
                    area = monitor.get_workarea()
            except Exception:
                area = monitor.get_geometry()
            width, height = win.get_width(), win.get_height()
            if width <= 0 or height <= 0:
                return GLib.SOURCE_REMOVE
            x = area.x + area.width - width - 14
            y = area.y + area.height - height - 14

            if _X11_LIB is None:
                _X11_LIB = ctypes.CDLL("libX11.so.6")
                _X11_LIB.XOpenDisplay.restype = ctypes.c_void_p
                _X11_LIB.XOpenDisplay.argtypes = [ctypes.c_char_p]
                _X11_LIB.XMoveWindow.argtypes = [
                    ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int]
                _X11_LIB.XFlush.argtypes = [ctypes.c_void_p]
                _X11_LIB.XCloseDisplay.argtypes = [ctypes.c_void_p]
            dpy = _X11_LIB.XOpenDisplay(None)
            if not dpy:
                return GLib.SOURCE_REMOVE
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", DeprecationWarning)
                    xid = surface.get_xid()
                _X11_LIB.XMoveWindow(dpy, xid, x, y)
                _X11_LIB.XFlush(dpy)
            finally:
                _X11_LIB.XCloseDisplay(dpy)
            print(f"snap-action: x11 moved to {x},{y}", file=sys.stderr)
        except Exception as exc:
            print(f"snap-action: x11 move failed ({exc})", file=sys.stderr)
        return GLib.SOURCE_REMOVE

    def _build(self) -> Gtk.Window:
        win = Gtk.Window(application=self)
        win.set_title("Щелчок")
        win.set_decorated(False)
        win.set_resizable(False)
        win.set_modal(False)
        if not self._place_bottom_right(win):
            try:
                win.set_keep_above(True)
            except Exception:
                pass
            if self._is_x11(win):
                self._schedule_x11_place(win)
        win.connect("close-request", lambda *_: setattr(self, "_window", None))
        win.connect("destroy", lambda *_: self._stop_audio_meter())

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        win.add_controller(keys)

        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(
            win.get_display(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.set_size_request(400, -1)
        card.add_css_class("card")
        card.set_margin_top(16); card.set_margin_bottom(16)
        card.set_margin_start(16); card.set_margin_end(16)
        win.set_child(card)

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        inner.set_margin_top(18); inner.set_margin_bottom(18)
        inner.set_margin_start(18); inner.set_margin_end(18)
        card.append(inner)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label="Щелчок", xalign=0)
        title.add_css_class("title")
        title.set_hexpand(True)
        header.append(title)
        self._gear_btn = Gtk.Button(label="⚙")
        self._gear_btn.add_css_class("closebtn")
        self._gear_btn.set_tooltip_text("Настройки")
        self._gear_btn.connect("clicked", lambda *_: self._toggle_page())
        header.append(self._gear_btn)
        close_btn = Gtk.Button(label="×")
        close_btn.add_css_class("closebtn")
        close_btn.set_tooltip_text("Закрыть (Esc)")
        close_btn.connect("clicked", lambda *_: win.close())
        header.append(close_btn)
        inner.append(header)

        # Two pages: main (snap actions 1-5 + freeze + meter) and
        # settings as a separate tab (ricing modes, tone toggles,
        # custom interval/threshold). The gear swaps pages; items 1-5
        # are not shown on the settings page.
        self._main_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self._settings_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self._settings_page.set_visible(False)
        inner.append(self._main_page)
        inner.append(self._settings_page)

        # Tone toggles (live in the settings page, filled in below):
        # dynamic colour / browser / VS Code / lockscreen, each applied
        # to the current wallpaper at once.
        tone_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        toggles = load_tone_toggles()
        for key, label in (("dynamic_color", "Цвет системы"),
                           ("browser", "Браузер"),
                           ("vscode", "VS Code"),
                           ("lockscreen", "Экран блокировки")):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            caption = Gtk.Label(label=label, xalign=0)
            caption.add_css_class("opt-title")
            caption.set_hexpand(True)
            switch = Gtk.Switch()
            switch.set_active(toggles[key])
            switch.connect("notify::active",
                           lambda s, _p, k=key: self._on_tone_toggle(
                               k, s.get_active()))
            self._tone_switches[key] = switch
            row.append(caption)
            row.append(switch)
            tone_box.append(row)

        for mode, label, hint in OPTIONS:
            btn = Gtk.Button()
            btn.add_css_class("opt")
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            dot = Gtk.Label(label="○")
            dot.add_css_class("dot")
            texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t = Gtk.Label(label=label, xalign=0)
            t.add_css_class("opt-title")
            s = Gtk.Label(label=hint, xalign=0)
            s.add_css_class("opt-sub")
            texts.append(t); texts.append(s)
            row.append(dot); row.append(texts)
            btn.set_child(row)
            btn.connect("clicked", lambda _b, m=mode: self._pick(m))
            self._rows[mode] = btn
            self._dots[mode] = dot
            self._main_page.append(btn)

        # Immediate freeze toggle (independent of the snap mode picked
        # above): stops/starts the 15s timer right now.
        self._pause_btn = Gtk.Button()
        self._pause_btn.add_css_class("opt")
        self._pause_btn.set_tooltip_text("Остановить/запустить авто-смену обоев")
        self._pause_label = Gtk.Label(xalign=0, wrap=True)
        self._pause_label.add_css_class("opt-title")
        self._pause_btn.set_child(self._pause_label)
        self._pause_btn.connect(
            "clicked", lambda *_: self._toggle_pause())
        self._main_page.append(self._pause_btn)

        self._main_page.append(Gtk.Separator())

        self._threshold = snap_threshold()
        self._level_bar = Gtk.LevelBar(min_value=0.0, max_value=1.0, value=0.0)
        self._level_bar.set_hexpand(True)
        self._main_page.append(self._level_bar)
        self._level_label = Gtk.Label(xalign=0)
        self._level_label.add_css_class("mono")
        self._level_label.set_text(f"пик 0.00 · порог {self._threshold:.2f}")
        self._main_page.append(self._level_label)

        # ---- settings page (separate tab; items 1-5 not shown there) ----
        sp = self._settings_page
        back_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        back_btn = Gtk.Button(label="← Назад")
        back_btn.add_css_class("closebtn")
        back_btn.connect("clicked", lambda *_: self._set_page(False))
        back_row.append(back_btn)
        sp.append(back_row)
        sp.append(Gtk.Separator())

        # Ricing wallpaper modes (logic stays in rice-wallpaper-engine CLI).
        rice_title = Gtk.Label(label="Обои (Ricing)", xalign=0)
        rice_title.add_css_class("section")
        sp.append(rice_title)
        self._rice_status = Gtk.Label(xalign=0, wrap=True)
        self._rice_status.add_css_class("mono")
        sp.append(self._rice_status)
        for mode, label in RICE_MODE_LABELS.items():
            btn = Gtk.Button()
            btn.add_css_class("opt")
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            dot = Gtk.Label(label="○")
            dot.add_css_class("dot")
            t = Gtk.Label(label=label, xalign=0)
            t.add_css_class("opt-title")
            t.set_hexpand(True)
            row.append(dot)
            row.append(t)
            btn.set_child(row)
            btn.connect("clicked", lambda _b, m=mode: self._pick_rice_mode(m))
            self._rice_rows[mode] = btn
            self._rice_dots[mode] = dot
            sp.append(btn)
        sound_btn = Gtk.Button()
        sound_btn.add_css_class("opt")
        self._rice_sound_label = Gtk.Label(xalign=0)
        self._rice_sound_label.add_css_class("opt-title")
        sound_btn.set_child(self._rice_sound_label)
        sound_btn.connect("clicked", lambda *_: self._toggle_rice_sound())
        sp.append(sound_btn)
        next_btn = Gtk.Button(label="Следующие обои (режим ricing)")
        next_btn.add_css_class("opt")
        next_btn.connect("clicked", lambda *_: self._rice_next())
        sp.append(next_btn)
        # Сетка тона на обоях (полутоновый растр в артах): слайдер ПРОЗРАЧНОСТИ
        # сетки 0..100 (0 — сетки нет, сглажена; 100 — как в оригинале).
        # Внутри движок хранит обратную величину wallpaper_grid_smooth.
        grid_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        grid_caption = Gtk.Label(label="Прозрачность сетки:", xalign=0)
        grid_caption.add_css_class("opt-title")
        grid_row.append(grid_caption)
        adj = Gtk.Adjustment(lower=0, upper=100, step_increment=5, page_increment=10)
        self._grid_scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adj)
        self._grid_scale.set_hexpand(True)
        self._grid_scale.set_value(float(100 - int(self._rice_state().get("wallpaper_grid_smooth", 0) or 0)))
        self._grid_value = Gtk.Label(label=f"{int(self._grid_scale.get_value())}%")
        self._grid_value.set_size_request(52, -1)
        self._grid_scale.connect(
            "value-changed",
            lambda s: self._grid_value.set_text(f"{int(s.get_value())}%"))
        adj.connect("value-changed", lambda *_: self._schedule_grid_apply())
        grid_row.append(self._grid_scale)
        grid_row.append(self._grid_value)
        sp.append(grid_row)
        grid_hint = Gtk.Label(
            label="0 — сетки нет; 100 — как в оригинале (к видео не применяется)",
            xalign=0, wrap=True)
        grid_hint.add_css_class("mono")
        sp.append(grid_hint)
        # Прозрачность затемнения: 0 — как есть (тёмное), 100 — светлая картинка.
        dim_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        dim_caption = Gtk.Label(label="Прозрачность затемнения:", xalign=0)
        dim_caption.add_css_class("opt-title")
        dim_row.append(dim_caption)
        adj_dim = Gtk.Adjustment(lower=0, upper=100, step_increment=5, page_increment=10)
        self._dim_scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adj_dim)
        self._dim_scale.set_hexpand(True)
        self._dim_scale.set_value(float(self._rice_state().get("wallpaper_dim", 0) or 0))
        self._dim_value = Gtk.Label(label=f"{int(self._dim_scale.get_value())}%")
        self._dim_value.set_size_request(52, -1)
        self._dim_scale.connect(
            "value-changed",
            lambda s: self._dim_value.set_text(f"{int(s.get_value())}%"))
        adj_dim.connect("value-changed", lambda *_: self._schedule_dim_apply())
        dim_row.append(self._dim_scale)
        dim_row.append(self._dim_value)
        sp.append(dim_row)
        dim_hint = Gtk.Label(
            label="0 — как сейчас; 100 — убрать затемнение обоев (стать светлее)",
            xalign=0, wrap=True)
        dim_hint.add_css_class("mono")
        sp.append(dim_hint)
        sp.append(Gtk.Separator())

        # Tone toggles moved here from the old gear expansion.
        tone_title = Gtk.Label(label="Тон под обои", xalign=0)
        tone_title.add_css_class("section")
        sp.append(tone_title)
        sp.append(tone_box)
        sp.append(Gtk.Separator())

        # Custom slideshow interval (rewrites the systemd timer unit).
        int_title = Gtk.Label(label="Интервал слайдшоу", xalign=0)
        int_title.add_css_class("section")
        sp.append(int_title)
        int_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        int_caption = Gtk.Label(label="Каждые, сек:", xalign=0)
        int_caption.add_css_class("opt-title")
        int_row.append(int_caption)
        self._interval_spin = Gtk.SpinButton.new_with_range(5, 3600, 5)
        self._interval_spin.set_value(current_interval())
        int_row.append(self._interval_spin)
        int_apply = Gtk.Button(label="Применить")
        int_apply.add_css_class("closebtn")
        int_apply.connect("clicked", lambda *_: self._apply_interval())
        int_row.append(int_apply)
        sp.append(int_row)
        self._interval_hint = Gtk.Label(xalign=0)
        self._interval_hint.add_css_class("mono")
        sp.append(self._interval_hint)
        sp.append(Gtk.Separator())

        # Custom snap threshold (rewrites the service Environment=).
        thr_title = Gtk.Label(label="Порог щелчка", xalign=0)
        thr_title.add_css_class("section")
        sp.append(thr_title)
        thr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        thr_caption = Gtk.Label(label="Порог (0.01–1.00):", xalign=0)
        thr_caption.add_css_class("opt-title")
        thr_row.append(thr_caption)
        self._threshold_spin = Gtk.SpinButton.new_with_range(0.01, 1.0, 0.01)
        self._threshold_spin.set_digits(3)
        self._threshold_spin.set_value(self._threshold)
        thr_row.append(self._threshold_spin)
        thr_apply = Gtk.Button(label="Применить")
        thr_apply.add_css_class("closebtn")
        thr_apply.connect("clicked", lambda *_: self._apply_threshold())
        thr_row.append(thr_apply)
        sp.append(thr_row)
        self._threshold_hint = Gtk.Label(xalign=0)
        self._threshold_hint.add_css_class("mono")
        sp.append(self._threshold_hint)

        self._refresh_rice()
        self._start_audio_meter()
        return win

    def _on_key(self, _ctrl, keyval, _code, _state) -> bool:
        if keyval == Gdk.KEY_Escape and self._window is not None:
            self._window.close()
            return True
        return False

    def _pick(self, mode: str) -> None:
        self._action = SnapAction(mode=mode)
        save(self._action)
        self._refresh()

    def _toggle_pause(self) -> None:
        toggle_wallpaper_pause()  # flips flag + stops/starts the slideshow timer
        self._refresh()

    # -- pages: main <-> settings (separate tab) ------------------------------
    def _set_page(self, show_settings: bool) -> None:
        if self._main_page is None or self._settings_page is None:
            return
        self._main_page.set_visible(not show_settings)
        self._settings_page.set_visible(show_settings)
        if self._gear_btn is not None:
            self._gear_btn.set_css_classes(
                ["closebtn", "opt-active"] if show_settings else ["closebtn"])
        if show_settings:
            self._refresh_rice()
        # The window may grow/shrink with the page; re-anchor bottom-right.
        if self._window is not None and self._is_x11(self._window):
            self._schedule_x11_place(self._window)

    def _toggle_page(self) -> None:
        if self._settings_page is None:
            return
        self._set_page(not self._settings_page.get_visible())

    # -- ricing wallpaper (via its CLI; state in ~/.config/rice-wallpaper) ----
    def _rice_state(self) -> dict:
        try:
            data = json.loads(RICE_STATE.read_text())
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _run_rice_cli(self, args: list[str]) -> None:
        try:
            subprocess.Popen([str(RICE_CLI), *args],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        except OSError as exc:
            print(f"snap-action: rice cli {args} failed ({exc})", file=sys.stderr)
        GLib.timeout_add(700, lambda: (self._refresh_rice(), GLib.SOURCE_REMOVE)[1])

    def _refresh_rice(self) -> bool:
        state = self._rice_state()
        mode = state.get("mode", "slideshow")
        current = (state.get("video_file") if mode == "video"
                   else state.get("static_file") if mode == "static" else None)
        if self._rice_status is not None:
            self._rice_status.set_text(
                f"режим ricing: {RICE_MODE_LABELS.get(mode, mode)}"
                + (f" — {current}" if current else ""))
        for m, btn in self._rice_rows.items():
            active = m == mode
            btn.set_css_classes(["opt", "opt-active"] if active else ["opt"])
            self._rice_dots[m].set_text("●" if active else "○")
        if self._rice_sound_label is not None:
            self._rice_sound_label.set_text(
                "Звук видео: ВКЛ (выключить)" if state.get("video_muted") is False
                else "Звук видео: ВЫКЛ (включить)")
        if getattr(self, "_grid_scale", None) is not None:
            self._grid_scale.set_value(float(100 - int(state.get("wallpaper_grid_smooth", 0) or 0)))
        if getattr(self, "_dim_scale", None) is not None:
            self._dim_scale.set_value(float(state.get("wallpaper_dim", 0) or 0))
        if self._interval_hint is not None:
            self._interval_hint.set_text(
                f"сейчас: каждые {current_interval()} сек (таймер)")
        if self._threshold_hint is not None:
            self._threshold_hint.set_text(
                f"сейчас: порог {snap_threshold():.2f} (служба щелчка)")
        return GLib.SOURCE_REMOVE

    def _pick_rice_mode(self, mode: str) -> None:
        # Explicitly choosing slideshow must actually run it: clear the
        # freeze flag so the timer the engine starts is not a no-op.
        if mode == "slideshow":
            set_wallpaper_paused(False)
            self._refresh()
        self._run_rice_cli(["set-mode", mode])

    def _toggle_rice_sound(self) -> None:
        self._run_rice_cli(["sound", "toggle"])

    def _rice_next(self) -> None:
        self._run_rice_cli(["next"])

    def _apply_grid(self) -> None:
        if getattr(self, "_grid_scale", None) is None:
            return
        visible = int(self._grid_scale.get_value())
        self._run_rice_cli(["set-grid", str(100 - visible)])

    def _apply_dim(self) -> None:
        if getattr(self, "_dim_scale", None) is None:
            return
        value = int(self._dim_scale.get_value())
        self._run_rice_cli(["set-dim", str(value)])

    def _schedule_dim_apply(self) -> None:
        tid = getattr(self, "_dim_timeout", None)
        if tid:
            GLib.source_remove(tid)
        self._dim_timeout = GLib.timeout_add(700, self._apply_dim_once)

    def _apply_dim_once(self) -> bool:
        self._apply_dim()
        self._dim_timeout = None
        return GLib.SOURCE_REMOVE

    def _schedule_grid_apply(self) -> None:
        tid = getattr(self, "_grid_timeout", None)
        if tid:
            GLib.source_remove(tid)
        self._grid_timeout = GLib.timeout_add(700, self._apply_grid_once)

    def _apply_grid_once(self) -> bool:
        self._apply_grid()
        self._grid_timeout = None
        return GLib.SOURCE_REMOVE

    # -- custom interval / threshold -----------------------------------------
    def _apply_interval(self) -> None:
        if self._interval_spin is None:
            return
        seconds = int(self._interval_spin.get_value())
        try:
            set_timer_interval(seconds)
        except OSError as exc:
            print(f"snap-action: set interval failed ({exc})", file=sys.stderr)
            return
        _systemctl_user("daemon-reload")
        if _unit_is_active(TIMER_UNIT):
            _systemctl_user("restart", TIMER_UNIT)
        self._refresh_rice()

    def _apply_threshold(self) -> None:
        if self._threshold_spin is None:
            return
        value = float(self._threshold_spin.get_value())
        try:
            set_service_threshold(value)
        except OSError as exc:
            print(f"snap-action: set threshold failed ({exc})", file=sys.stderr)
            return
        _systemctl_user("daemon-reload")
        if _unit_is_active(SNAP_UNIT):
            _systemctl_user("restart", SNAP_UNIT)
        self._threshold = snap_threshold()
        if self._level_label is not None:
            self._level_label.set_text(
                f"пик 0.00 · порог {self._threshold:.2f}")
        self._refresh_rice()

    def _on_tone_toggle(self, key: str, active: bool) -> None:
        try:
            set_tone_toggle(key, active)
        except Exception as exc:  # keep the picker usable on any tone failure
            print(f"snap-action: tone toggle {key} failed ({exc})",
                  file=sys.stderr)

    def _refresh(self) -> None:
        for mode, btn in self._rows.items():
            active = mode == self._action.mode
            btn.set_css_classes(["opt", "opt-active"] if active else ["opt"])
            self._dots[mode].set_text("●" if active else "○")
        if self._pause_btn is not None and self._pause_label is not None:
            paused = is_wallpaper_paused()
            self._pause_btn.set_css_classes(
                ["opt", "opt-active"] if paused else ["opt"])
            self._pause_label.set_text(
                "▶ Разморозить обои" if paused else "⏸ Заморозить обои")
        self._refresh_rice()

    # -- live sound level vs trigger threshold --------------------------------
    def _start_audio_meter(self) -> None:
        if shutil.which("pw-record") is None:
            if self._level_label is not None:
                self._level_label.set_text(
                    f"звук: нет pw-record · порог {self._threshold:.2f}")
            return
        command = [
            "pw-record", "--raw", "--format", "s16",
            "--rate", str(SAMPLE_RATE), "--channels", "1",
            "--media-category", "Capture", "-",
        ]
        try:
            self._level_proc = subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError:
            self._level_proc = None
            return
        thread = threading.Thread(target=self._audio_loop,
                                  args=(self._level_proc,), daemon=True)
        thread.start()

    def _stop_audio_meter(self) -> None:
        proc, self._level_proc = self._level_proc, None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass

    def _audio_loop(self, proc: subprocess.Popen) -> None:
        level = 0.0
        tick = 0
        try:
            while proc.poll() is None and proc.stdout is not None:
                raw = proc.stdout.read(BLOCK_BYTE_COUNT)
                if not raw:
                    break
                peak = block_peak(raw)
                level = max(peak, level * 0.92)
                tick += 1
                if tick % 3 == 0:  # ~10 updates/sec is enough for the eye
                    GLib.idle_add(self._update_level, peak, level)
        except (OSError, ValueError):
            pass

    def _update_level(self, peak: float, level: float) -> bool:
        if self._window is None or self._level_bar is None or self._level_label is None:
            return GLib.SOURCE_REMOVE
        self._level_bar.set_value(min(1.0, level))
        hot = peak >= self._threshold
        self._level_bar.set_css_classes(["hot"] if hot else [])
        suffix = " · выше порога — щелчок!" if hot else ""
        self._level_label.set_text(
            f"пик {peak:.2f} · порог {self._threshold:.2f}{suffix}")
        return GLib.SOURCE_REMOVE


def main() -> int:
    app = SnapActionApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
