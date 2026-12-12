#!/usr/bin/env python3
"""'Сетап' snap action: open VS Code, Firefox tabs and Feishin — once.

Idempotent: whatever is already open is left alone.
- VS Code / Feishin: launched only if no such process is running.
- Firefox: not running -> new window with both tabs. Running -> only the
  tabs that are not open yet get opened (in the existing window); tab URLs
  are read from the profile's sessionstore (.jsonlz4 via system liblz4).

    snap_setup.py            # do it
    snap_setup.py --dry-run  # print the plan, launch nothing
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

LMS_URL = "https://lms.yandex.ru/courses/1569/groups/57753"
EXCALIDRAW_URL = "https://excalidraw.com"
FEISHIN_APP = "org.jeffvli.feishin"


# -- running-process detection -------------------------------------------------
def process_comms() -> set[str]:
    comms: set[str] = set()
    for comm_file in Path("/proc").glob("[0-9]*/comm"):
        try:
            comms.add(comm_file.read_text(encoding="utf-8").strip())
        except OSError:
            continue
    return comms


def _cmdline_has(executable: str) -> bool:
    """True if some process runs an argv[0] that is/ends-with `executable`."""
    for cmdline_file in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            args = cmdline_file.read_bytes().split(b"\0")
        except OSError:
            continue
        if not args or not args[0]:
            continue
        argv0 = args[0].decode("utf-8", "replace")
        if argv0 == executable or argv0.endswith("/" + executable):
            return True
    return False


def flatpak_running_apps() -> set[str]:
    if shutil.which("flatpak") is None:
        return set()
    try:
        result = subprocess.run(
            ["flatpak", "ps", "--columns=application"],
            capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return set()
    if result.returncode != 0:
        return set()
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def running_apps() -> set[str]:
    comms = process_comms()
    running: set[str] = set()
    if "code" in comms or _cmdline_has("code"):
        running.add("code")
    if "feishin" in comms or FEISHIN_APP in flatpak_running_apps():
        running.add("feishin")
    if "firefox" in comms or _cmdline_has("firefox"):
        running.add("firefox")
    return running


# -- open Firefox tabs from sessionstore ---------------------------------------
_LZ4_LIB = None


def _decompress_mozlz4(data: bytes) -> bytes:
    """Decode a Mozilla .jsonlz4 blob using the system liblz4."""
    global _LZ4_LIB
    if data[:8] != b"mozLz40\x00":
        raise ValueError("not a mozLz40 file")
    size = struct.unpack("<I", data[8:12])[0]
    if _LZ4_LIB is None:
        lib_path = ctypes.util.find_library("lz4") or "liblz4.so.1"
        _LZ4_LIB = ctypes.CDLL(lib_path)
        _LZ4_LIB.LZ4_decompress_safe.argtypes = [
            ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
        _LZ4_LIB.LZ4_decompress_safe.restype = ctypes.c_int
    dst = ctypes.create_string_buffer(size)
    decoded = _LZ4_LIB.LZ4_decompress_safe(data[12:], dst, len(data) - 12, size)
    if decoded < 0:
        raise ValueError("LZ4_decompress_safe failed")
    return dst.raw[:decoded]


def _sessionstore_files() -> list[Path]:
    bases = [
        Path.home() / "snap/firefox/common/.mozilla/firefox",
        Path.home() / ".mozilla/firefox",
    ]
    files: list[Path] = []
    for base in bases:
        if not base.is_dir():
            continue
        patterns = ("*/sessionstore.jsonlz4",
                    "*/sessionstore-backups/recovery.jsonlz4")
        for pattern in patterns:
            files.extend(base.glob(pattern))
    def mtime(p: Path) -> float:
        try:
            return p.stat().st_mtime
        except OSError:
            return 0.0
    return sorted(files, key=mtime, reverse=True)


def open_tab_urls() -> list[str] | None:
    """Current URL of every open Firefox tab, or None if not readable."""
    for path in _sessionstore_files():
        try:
            doc = json.loads(_decompress_mozlz4(path.read_bytes()).decode("utf-8"))
        except Exception:
            continue
        urls: list[str] = []
        for window in doc.get("windows", []):
            for tab in window.get("tabs", []):
                entries = tab.get("entries", [])
                index = tab.get("index", 1) - 1
                if 0 <= index < len(entries):
                    url = entries[index].get("url", "")
                    if url:
                        urls.append(url)
        return urls
    return None


def _host_path(url: str) -> str:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return f"{host}{parsed.path.rstrip('/')}"


def is_lms(url: str) -> bool:
    return _host_path(url) == _host_path(LMS_URL)


def is_excalidraw(url: str) -> bool:
    return _host_path(url).startswith("excalidraw.com")


# -- the plan -------------------------------------------------------------------
def plan(running: set[str], tab_urls: list[str] | None) -> list[list[str]]:
    """Commands to launch so every app/tab ends up open exactly once."""
    commands: list[list[str]] = []

    if "code" not in running:
        commands.append(["code"])
    if "feishin" not in running:
        commands.append(["flatpak", "run", FEISHIN_APP])

    if "firefox" not in running:
        commands.append(["firefox", "--new-window", LMS_URL, EXCALIDRAW_URL])
    else:
        urls = tab_urls or []
        missing = []
        if not any(is_lms(u) for u in urls):
            missing.append(LMS_URL)
        if not any(is_excalidraw(u) for u in urls):
            missing.append(EXCALIDRAW_URL)
        if missing:
            commands.append(["firefox", *missing])

    return commands


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true",
                        help="print running state and plan, launch nothing")
    args = parser.parse_args()

    running = running_apps()
    tab_urls = open_tab_urls() if "firefox" in running else None
    commands = plan(running, tab_urls)

    already = ", ".join(sorted(running)) or "nothing"
    print(f"setup: already open: {already}", flush=True)
    if "firefox" in running:
        print(f"setup: firefox tab urls readable: {tab_urls is not None} "
              f"({len(tab_urls or [])} tabs)", flush=True)

    if args.dry_run:
        for command in commands or [["(nothing to launch)"]]:
            print("setup: would run:", " ".join(command), flush=True)
        return 0

    for command in commands:
        if shutil.which(command[0]) is None:
            print(f"setup: skip {command[0]} (not found in PATH)", flush=True)
            continue
        print("setup: launching:", " ".join(command), flush=True)
        try:
            subprocess.Popen(command, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        except OSError as exc:
            print(f"setup: failed to launch {command[0]}: {exc}",
                  file=sys.stderr, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
