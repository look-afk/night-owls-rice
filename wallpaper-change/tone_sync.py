#!/usr/bin/env python3
"""Sync system accent, Firefox and VS Code colours to the current wallpaper.

Toggles live in ~/.config/wallpaper-change/tone-sync.json:
    {"dynamic_color": true, "browser": true, "vscode": true, "lockscreen": true}
Controlled from the Super+Z GUI gear (top-right) and applied here:
- dynamic_color: GNOME accent-color = nearest of the standard accents
  to the wallpaper's dominant colour (off -> back to 'blue');
- browser: a marked block in Firefox's userChrome.css (+ user.js pref);
- vscode: managed keys in workbench.colorCustomizations;
- lockscreen: lock-screen picture follows the wallpaper (the previous
  picture is remembered in lockscreen-prev.txt and restored when off).
wallpaper_change.py runs `tone_sync.py apply` after every advance.
"""
from __future__ import annotations

import ast
import colorsys
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from PIL import Image

STATE_DIR = Path.home() / ".config" / "wallpaper-change"
TOGGLES_PATH = STATE_DIR / "tone-sync.json"
INTERFACE_SCHEMA = "org.gnome.desktop.interface"
BACKGROUND_SCHEMA = "org.gnome.desktop.background"
KEYS = ("dynamic_color", "browser", "vscode", "lockscreen")
LOCKSCREEN_PREV_PATH = STATE_DIR / "lockscreen-prev.txt"
SCREENSAVER_SCHEMA = "org.gnome.desktop.screensaver"
DEFAULTS = {key: True for key in KEYS}
CSS_START, CSS_END = "/* tone-sync:start */", "/* tone-sync:end */"
VSCODE_MANAGED_KEYS = (
    "titleBar.activeBackground", "titleBar.activeForeground",
    "activityBar.background", "activityBar.activeBorder",
    "statusBar.background", "statusBar.foreground",
    "sideBar.background", "tab.activeBackground", "tab.hoverBackground",
    "editorLineHighlightBackground",
)


def load_toggles(path: Path = TOGGLES_PATH) -> dict[str, bool]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(DEFAULTS)
    if not isinstance(data, dict):
        return dict(DEFAULTS)
    return {key: bool(data.get(key, DEFAULTS[key])) for key in KEYS}


def save_toggles(toggles: dict[str, bool], path: Path = TOGGLES_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(
        {key: bool(toggles.get(key, DEFAULTS[key])) for key in KEYS},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def gsettings_get(schema: str, key: str) -> str:
    try:
        result = subprocess.run(["gsettings", "get", schema, key],
                                capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    value = result.stdout.strip()
    if not value:
        return ""
    try:
        parsed = ast.literal_eval(value)
    except (SyntaxError, ValueError):
        return value
    return parsed if isinstance(parsed, str) else ""


def current_wallpaper_path() -> Path | None:
    uri = gsettings_get(BACKGROUND_SCHEMA, "picture-uri") or \
        gsettings_get(BACKGROUND_SCHEMA, "picture-uri-dark")
    if not uri.startswith("file://"):
        return None
    path = Path(unquote(urlparse(uri).path))
    return path if path.is_file() else None


def dominant_colour(path: Path) -> tuple[int, int, int] | None:
    """Most frequent saturated colour of a downscaled copy (median-cut)."""
    try:
        image = Image.open(path).convert("RGB")
        image.thumbnail((128, 128))
        quantized = image.quantize(colors=8, method=Image.MEDIANCUT)
        palette = quantized.getpalette() or []
        entries = sorted(quantized.getcolors(maxcolors=1_000_000) or [],
                         key=lambda item: -item[0])
        colours = []
        for _count, idx in entries:
            rgb = tuple(palette[idx * 3: idx * 3 + 3])
            if len(rgb) == 3:
                colours.append(rgb)
        for rgb in colours:
            if colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[1] >= 0.25:
                return rgb
        if colours:
            return colours[0]
        pixels = list(image.resize((32, 32)).get_flattened_data())
        return tuple(sum(c[i] for c in pixels) // len(pixels) for i in range(3))
    except (OSError, ValueError):
        return None


def nearest_accent(rgb: tuple[int, int, int]) -> str:
    hue, saturation, _value = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    if saturation < 0.15:
        return "slate"
    degrees = hue * 360
    for name, low, high in (("red", 345, 360), ("red", 0, 15), ("orange", 15, 40),
                            ("yellow", 40, 70), ("green", 70, 160),
                            ("teal", 160, 190), ("blue", 190, 255),
                            ("purple", 255, 310), ("pink", 310, 345)):
        if low <= degrees < high:
            return name
    return "blue"


def shade(rgb: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(c * factor))) for c in rgb)


def hexcol(rgb: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % rgb


def _gsettings_set(schema: str, key: str, value: str) -> bool:
    try:
        result = subprocess.run(["gsettings", "set", schema, key, value],
                                capture_output=True, text=True, timeout=10)
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def apply_dynamic_colour(enabled: bool, rgb=None) -> bool:
    if not enabled:
        return _gsettings_set(INTERFACE_SCHEMA, "accent-color", "'blue'")
    if rgb is None:
        return False
    return _gsettings_set(INTERFACE_SCHEMA, "accent-color",
                          f"'{nearest_accent(rgb)}'")


def firefox_profile() -> Path | None:
    roots = [Path.home() / ".mozilla/firefox",
             Path.home() / "snap/firefox/common/.mozilla/firefox"]
    for root in roots:
        ini = root / "profiles.ini"
        try:
            text = ini.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            text = ""
        sections = re.split(r"(?m)^\[", text)
        for section in sections:
            path_match = re.search(r"(?m)^Path=(.+)$", section)
            if path_match and "Default=1" in section:
                profile = Path(path_match.group(1).strip())
                if not profile.is_absolute():
                    profile = root / profile
                if profile.is_dir():
                    return profile
        candidates = [p for p in root.glob("*.default*") if p.is_dir()]
        if candidates:
            return max(candidates, key=lambda p: p.stat().st_mtime)
    return None


def _strip_marked_block(text: str, start: str, end: str) -> str:
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end) + r"\n?",
                         re.DOTALL)
    return pattern.sub("", text)


def _backup_once(path: Path) -> None:
    backup = path.with_suffix(path.suffix + ".tone-sync.bak")
    if path.is_file() and not backup.exists():
        shutil.copy2(path, backup)


def apply_browser(enabled: bool, rgb=None) -> bool:
    profile = firefox_profile()
    if profile is None:
        print("tone-sync: Firefox profile not found", file=sys.stderr)
        return False
    chrome = profile / "chrome"
    chrome.mkdir(parents=True, exist_ok=True)
    css_path = chrome / "userChrome.css"
    _backup_once(css_path)
    try:
        content = css_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        content = ""
    content = _strip_marked_block(content, CSS_START, CSS_END)
    if enabled and rgb is not None:
        dark, darker, light = shade(rgb, 0.32), shade(rgb, 0.18), shade(rgb, 1.35)
        block = (
            f"{CSS_START}\n"
            ":root {\n"
            f"  --tone-accent: {hexcol(rgb)} !important;\n"
            f"  --toolbar-bgcolor: {hexcol(dark)} !important;\n"
            f"  --toolbar-field-bgcolor: {hexcol(darker)} !important;\n"
            f"  --tab-selected-bgcolor: {hexcol(light)} !important;\n"
            f"  --link-color: {hexcol(light)} !important;\n"
            "}\n"
            f"#nav-bar, #TabsToolbar {{ background-color: {hexcol(dark)} !important; }}\n"
            f"#urlbar {{ background-color: {hexcol(darker)} !important; }}\n"
            f".tab-background[selected=\"true\"] {{ background-color: {hexcol(light)} !important; }}\n"
            f"{CSS_END}\n"
        )
        content = (content.rstrip() + "\n\n" + block) if content.strip() else block
    css_path.write_text(content, encoding="utf-8")

    user_js = profile / "user.js"
    _backup_once(user_js)
    try:
        lines = user_js.read_text(encoding="utf-8", errors="ignore").splitlines() \
            if user_js.is_file() else []
    except OSError:
        lines = []
    lines = [line for line in lines
             if "tone-sync" not in line
             and "toolkit.legacyUserProfileCustomizations.stylesheets" not in line]
    pref = "true" if enabled else "false"
    lines.append(f'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", {pref}); // tone-sync')
    user_js.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True


VSCODE_SETTINGS = Path.home() / ".config/Code/User/settings.json"


def apply_vscode(enabled: bool, rgb=None) -> bool:
    _backup_once(VSCODE_SETTINGS)
    try:
        data = json.loads(VSCODE_SETTINGS.read_text(encoding="utf-8")) \
            if VSCODE_SETTINGS.is_file() else {}
    except (OSError, ValueError):
        print("tone-sync: VS Code settings.json is not plain JSON, left untouched",
              file=sys.stderr)
        return False
    if not isinstance(data, dict):
        print("tone-sync: VS Code settings.json is not an object, left untouched",
              file=sys.stderr)
        return False
    custom = data.get("workbench.colorCustomizations")
    custom = dict(custom) if isinstance(custom, dict) else {}
    if enabled and rgb is not None:
        dark, darker, light = shade(rgb, 0.32), shade(rgb, 0.18), shade(rgb, 1.35)
        custom.update({
            "titleBar.activeBackground": hexcol(dark),
            "titleBar.activeForeground": "#ffffff",
            "activityBar.background": hexcol(darker),
            "activityBar.activeBorder": hexcol(rgb),
            "statusBar.background": hexcol(dark),
            "statusBar.foreground": "#ffffff",
            "sideBar.background": hexcol(shade(rgb, 0.12)),
            "tab.activeBackground": hexcol(dark),
            "tab.hoverBackground": hexcol(light),
            "editorLineHighlightBackground": hexcol(shade(rgb, 0.10)) + "66",
        })
    else:
        for key in VSCODE_MANAGED_KEYS:
            custom.pop(key, None)
    if custom:
        data["workbench.colorCustomizations"] = custom
    else:
        data.pop("workbench.colorCustomizations", None)
    VSCODE_SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    VSCODE_SETTINGS.write_text(json.dumps(data, ensure_ascii=False, indent=4) + "\n",
                               encoding="utf-8")
    return True


def apply_lockscreen(enabled: bool) -> bool:
    if enabled:
        path = current_wallpaper_path()
        if path is None:
            return False
        if not LOCKSCREEN_PREV_PATH.is_file():
            previous = gsettings_get(SCREENSAVER_SCHEMA, "picture-uri")
            if previous:
                LOCKSCREEN_PREV_PATH.parent.mkdir(parents=True, exist_ok=True)
                LOCKSCREEN_PREV_PATH.write_text(previous + "\n", encoding="utf-8")
        return _gsettings_set(SCREENSAVER_SCHEMA, "picture-uri",
                              f"'{path.as_uri()}'")
    try:
        previous = LOCKSCREEN_PREV_PATH.read_text(encoding="utf-8").strip()
    except OSError:
        return True  # nothing was captured, leave the picture as-is
    if previous.startswith("file://"):
        return _gsettings_set(SCREENSAVER_SCHEMA, "picture-uri", f"'{previous}'")
    return True


def _apply_feature(key: str, enabled: bool, rgb=None) -> bool:
    if key == "dynamic_color":
        return apply_dynamic_colour(enabled, rgb)
    if key == "browser":
        return apply_browser(enabled, rgb)
    if key == "lockscreen":
        return apply_lockscreen(enabled)
    return apply_vscode(enabled, rgb)


def _current_rgb() -> tuple[int, int, int] | None:
    path = current_wallpaper_path()
    return dominant_colour(path) if path is not None else None


def apply_all() -> dict[str, bool]:
    toggles = load_toggles()
    rgb = _current_rgb() if any(toggles.values()) else None
    return {key: _apply_feature(key, toggles[key], rgb) for key in KEYS}


def set_toggle(key: str, enabled: bool) -> dict[str, bool]:
    if key not in KEYS:
        raise ValueError(f"unknown tone key: {key}")
    toggles = load_toggles()
    toggles[key] = bool(enabled)
    save_toggles(toggles)
    rgb = _current_rgb() if toggles[key] else None
    _apply_feature(key, toggles[key], rgb)
    return toggles


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    command = args[0] if args else "apply"
    if command == "apply":
        results = apply_all()
        print("tone-sync apply:", json.dumps(
            {"toggles": load_toggles(), "ok": results}, ensure_ascii=False))
    elif command == "status":
        path = current_wallpaper_path()
        rgb = dominant_colour(path) if path else None
        print(json.dumps({
            "toggles": load_toggles(),
            "wallpaper": str(path) if path else None,
            "dominant": hexcol(rgb) if rgb else None,
            "accent": nearest_accent(rgb) if rgb else None,
            "accent_now": gsettings_get(INTERFACE_SCHEMA, "accent-color"),
        }, ensure_ascii=False, indent=2))
    elif command == "set" and len(args) == 3 and args[1] in KEYS \
            and args[2] in ("on", "off", "true", "false", "1", "0"):
        set_toggle(args[1], args[2] in ("on", "true", "1"))
        print(json.dumps(load_toggles(), ensure_ascii=False))
    else:
        print("usage: tone_sync.py apply|status|set <dynamic_color|browser|vscode|lockscreen> <on|off>",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
