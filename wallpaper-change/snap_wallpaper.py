#!/usr/bin/env python3
"""Independent finger-snap trigger for advancing the GNOME wallpaper."""

from __future__ import annotations

import array
import asyncio
import math
import os
import shutil
import sys
import time
from dataclasses import dataclass

SAMPLE_RATE = 16_000
BLOCK_SIZE = 512  # 32 ms
BLOCK_BYTE_COUNT = BLOCK_SIZE * 2
DEFAULT_WALLPAPER_COMMAND = "~/.local/bin/smooth-wallpaper-slideshow"

try:
    from snap_action_config import describe as _describe_snap_action
    from snap_action_config import load as _load_snap_action
    from snap_action_config import resolve as _resolve_snap_action
except ImportError:  # script copied without its sibling module
    _describe_snap_action = None  # type: ignore[assignment]
    _load_snap_action = None  # type: ignore[assignment]
    _resolve_snap_action = None  # type: ignore[assignment]


def env_float(name: str, default: float, *, minimum: float = 0.0) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise SystemExit(f"{name} must be a number, got {raw!r}") from None
    return max(minimum, value)


def env_bool(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class SnapDetector:
    """Detect a short percussive transient; claps and clicks can also trigger."""

    threshold: float = 0.18
    cooldown: float = 2.0
    noise_floor: float = 0.01
    last_trigger: float = -1e9
    debug: bool = False

    def process(self, block: list[float], now: float | None = None) -> bool:
        if not block:
            return False

        peak = max(abs(sample) for sample in block)
        rms = math.sqrt(sum(sample * sample for sample in block) / len(block))
        current_time = time.monotonic() if now is None else now

        # Learn ordinary background noise only on quiet blocks.
        if peak < self.threshold * 0.35 and peak < self.noise_floor * 4.0:
            self.noise_floor = max(
                0.001, self.noise_floor * 0.99 + rms * 0.01
            )

        trigger_level = max(self.threshold, self.noise_floor * 5.0)
        crest_factor = peak / (rms + 1e-6)
        ready = current_time - self.last_trigger >= self.cooldown
        triggered = peak >= trigger_level and crest_factor >= 2.2 and ready

        if triggered:
            self.last_trigger = current_time

        if self.debug:
            print(
                "\r"
                f"peak={peak:.3f} rms={rms:.3f} "
                f"noise={self.noise_floor:.3f} trigger={trigger_level:.3f} "
                f"crest={crest_factor:.1f} ready={ready} snap={triggered}",
                end="",
                flush=True,
            )
            if triggered:
                print()

        return triggered


def pcm_s16le_to_float(raw: bytes) -> list[float]:
    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder == "big":
        samples.byteswap()
    return [sample / 32768.0 for sample in samples]


async def change_wallpaper() -> None:
    print("Finger snapping detected; running snap action...", flush=True)

    # The Super+Z GUI config wins; re-read on every snap so changes apply
    # live. Fall back to the env var (systemd unit) / default command.
    env_command = os.getenv("SNAP_WALLPAPER_COMMAND", "").strip()
    if _load_snap_action is not None and _resolve_snap_action is not None:
        action = _load_snap_action()
        if _describe_snap_action is not None:
            print(f"Snap action [{action.mode}]: {_describe_snap_action(action)}",
                  flush=True)
        command_line = _resolve_snap_action(action, env_command)
        if action.mode == "none":
            print("Snap action is 'none'; doing nothing.", flush=True)
            return
    else:
        command_line = env_command or DEFAULT_WALLPAPER_COMMAND

    if not command_line.strip():
        print("Snap action failed: empty command "
              "(set a custom command in Super+Z GUI)", file=sys.stderr, flush=True)
        return

    # Via shell so custom commands may use ~, pipes, &&, quotes, etc.
    # RICE_WALLPAPER_FORCE=1 marks this as a MANUAL advance: the wallpaper
    # scripts honour it over the freeze/pause flag for this one change,
    # so a snap still changes the wallpaper while frozen (the pause
    # itself and the stopped timer are left untouched).
    try:
        process = await asyncio.create_subprocess_shell(
            command_line, env={**os.environ, "RICE_WALLPAPER_FORCE": "1"})
        returncode = await process.wait()
    except OSError as exc:
        print(f"Snap action failed: {exc}", file=sys.stderr, flush=True)
        return

    if returncode == 0:
        print("Snap action command completed.", flush=True)
    else:
        print(
            f"Snap action failed: command exited with status {returncode}",
            file=sys.stderr,
            flush=True,
        )


async def listen_for_snaps() -> None:
    detector = SnapDetector(
        threshold=max(0.001, min(1.0, env_float("SNAP_THRESHOLD", 0.18))),
        cooldown=env_float("SNAP_COOLDOWN", 2.0),
        debug=env_bool("SNAP_DEBUG"),
    )

    if shutil.which("pw-record") is None:
        raise SystemExit("pw-record was not found; install PipeWire pw-record.")

    command = [
        "pw-record",
        "--raw",
        "--format", "s16",
        "--rate", str(SAMPLE_RATE),
        "--channels", "1",
        "--media-category", "Capture",
    ]

    audio_device = os.getenv("AUDIO_DEVICE", "").strip()
    if audio_device:
        command.extend(["--target", audio_device])
    command.append("-")

    print("Listening for a finger snap. Ctrl+C to stop.", flush=True)
    print("On snap: run the configured snap action (Super+Z GUI; "
          "default: next wallpaper).", flush=True)

    process = await asyncio.create_subprocess_exec(
        *command,
        stdout=asyncio.subprocess.PIPE,
    )

    if process.stdout is None:
        process.terminate()
        raise RuntimeError("Could not read audio from pw-record")

    try:
        while True:
            raw = await process.stdout.readexactly(BLOCK_BYTE_COUNT)
            if detector.process(pcm_s16le_to_float(raw)):
                await change_wallpaper()
    finally:
        if process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=2.0)
            except TimeoutError:
                process.kill()
                await process.wait()


def main() -> None:
    try:
        asyncio.run(listen_for_snaps())
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
