<div align="center">

# Night Owls Rice

**Monochrome GNOME environment on Ubuntu 26.04** — glass, wallpapers in their original colors, Hanabi video wallpaper, wallpaper change on finger snap, music from "Yofukashi no Uta".

[![GNOME](https://img.shields.io/badge/GNOME-50-111111?style=flat-square&logo=gnome)](https://www.gnome.org/)
[![Wayland](https://img.shields.io/badge/Wayland-native-111111?style=flat-square)](https://wayland.freedesktop.org/)
[![License](https://img.shields.io/badge/License-MIT-111111?style=flat-square)](LICENSE)
[![Shell](https://img.shields.io/badge/Shell-Bash%20%7C%20Python-111111?style=flat-square)](#)

<!-- TODO: screenshot — put a desktop screenshot in docs/screenshot.png and uncomment the line below -->
<!-- ![Night Owls](docs/screenshot.png) -->

</div>

> Only black, white, and gray. No colored accents: selection is white on black, windows and menus are dark glass, and the slideshow preserves the original colors.

---

## What's inside

| Component | What it does |
|---|---|
| **Glass interface** | Semi-transparent GTK windows and dialogs (`gtk/gtk.css`), the desktop menu, GNOME Shell popovers, and modal dialogs (`gnome-shell/clippy-glass.css`). Blur my Shell blurs **inactive** windows and menus (the active window stays solid — otherwise text blends into the wallpaper). |
| **Compact top panel** | Yaru's "giga-gaps" removed: indicators have tighter spacing, Vitals keeps its stock geometry (11 px between sensors, GNOME-style icons — `icon-style=1`). |
| **Wallpapers: 3 modes** | Static / video (Hanabi) / color slideshow every 15 sec + change on finger snap. Switch via `Super+Z` (snap GUI) or the `rice-wallpaper-engine` CLI. Also there — a transparency slider for the wallpaper's tone grid (0 — no grid, 100 — as in the original); median smoothing applies to the background only, outlines stay sharp (no wallpaper blur). |
| **Snap on finger snap** | The `wallpaper-change/` daemon listens for claps/snaps and changes the wallpaper; settings — the "Snap" window on `Super+Z`, "Wallpapers (Ricing)" section. |
| **Clipboard** | Clippy instead of CopyQ: history, search, `Super+V`, private mode `Super+Shift+P`. |
| **Music** | Navidrome + Feishin, **Night Owls** playlist: "Yofukashi no Uta" OST (Yoshiaki Dewa, 49 tracks) + Creepy Nuts. |
| **Screen stays on** | Caffeine in the top bar. |
| **Hyprland (optional)** | Full configs for a monochrome Hyprland are included alongside; the main session is GNOME. |

---

## Quick start

> The repository is designed to be cloned to `~/.projects/ricing` — symlinks and scripts reference this folder.

```bash
git clone https://github.com/look-afk/night-owls-rice.git ~/.projects/ricing
cd ~/.projects/ricing
./install.sh            # packages (sudo) + configs + GNOME + extensions + wallpapers
./install.sh --skip-apt # without sudo: configs and GNOME only (skip packages and EGO extensions)
```

`install.sh` never silently overwrites anything: replaced configs are first copied
to `backup/<date-time>/`; roll back with `./uninstall.sh`.

After installing, **log out and log back in**: GNOME picks up new local extensions
on Wayland only at login. Then:

1. `Super+Z` → ⚙ → "Wallpapers (Ricing)" — choose a wallpaper mode (static by default, video muted).
2. Put your own images in `wallpapers/1-slideshow/`, videos in `wallpapers/2-video/`, and music in `music/` (files are not in git, see below).
3. The timed slideshow is enabled separately: `systemctl --user enable --now smooth-wallpaper-slideshow.timer` (disabled by default — safe start).

### ⚠️ About Hanabi sound

The video wallpaper is **muted** by default (`video_muted: true`). Enabling Hanabi sound once crashed the session and logged me out — save your work before flipping the sound toggle in `Super+Z`.

---

## Structure

```
ricing/
├── install.sh / uninstall.sh / apply-gnome.sh
├── gtk/gtk.css                  # white accent + glass windows/dialogs/menus for GTK3/4
├── gnome-shell/clippy-glass.css # glass for Shell popovers and modal dialogs + top panel (applied in Clippy)
├── hypr/ waybar/ wofi/ mako/    # Hyprland environment (optional)
├── kitty/ alacritty/ fastfetch/ btop/ starship/ bash/
├── scripts/
│   ├── wallpaper-engine.py      # 3 wallpaper modes (CLI: rice-wallpaper-engine)
│   ├── wallpaper-bw.py          # process an image while preserving color
│   ├── snap-wallpaper-bw.py     # next queued image (timer/snap)
│   ├── smooth-wallpaper-slideshow
│   ├── make-video-wallpaper.py  # video loop from an image (zoom, --bw)
│   ├── screenshot.sh            # grim+slurp → ~/Pictures/Screenshots
│   ├── apply-clippy-glass.sh    # restore glass + Clippy patch after an update
│   └── set-gdm-wallpaper.sh     # GDM login-screen wallpaper
├── systemd/                     # smooth-wallpaper-slideshow.{service,timer}, snap-wallpaper.service
├── wallpaper-change/            # snap daemon: snap_wallpaper.py, "Snap" GUI (Super+Z), tone_sync, pause
├── extensions/                  # local GNOME extensions (sources)
│   ├── static-workspaces@local/ #   installed and enabled by install.sh
│   ├── snap-corner@local/       #   snap picker in the bottom-right corner (optional)
│   └── rice-wallpaper-engine@local/ # alternative Super+Z menu (NOT enabled by default — duplicates the snap GUI)
├── wallpapers/                  # wallpaper collection in git (1-slideshow/ 2-video/ 3-static/; bw/ — cache, not in git)
├── music/                       # media locally (not in git): library + Night Owls.m3u
├── login-theme/                 # Plymouth + GRUB "tone-anime"
└── config/rice-wallpaper/state.json  # wallpaper engine state template
```

`~/.projects/Wallpapers`, `~/.projects/wallpaper-change`, and `~/.projects/login-theme` are symlinks to the folders above: the live paths used by scripts and services do not change. `~/Music` is a regular folder with a copy of the media library (Navidrome reads it directly).

---

## Media not in git

The wallpaper collection lives in the repository (`wallpapers/`, ~43 MB; the `bw/` folder is a generated cache and is not in git). Music is **your local files** and is not committed (`.gitignore`): a 411 MB OST would not survive a single GitHub archive, not to mention copyright. Only the `music/Night Owls.m3u` playlist (relative paths) and instructions in `wallpapers/README.md` / `music/README.md` are included.

- **Wallpapers:** your images go in `wallpapers/1-slideshow/` (rotation) and `3-static/` (static), videos in `2-video/`. B&W copies are generated in `bw/` automatically.
- **Music:** the library goes in `~/Music` (a regular folder, a copy of `music/`), Navidrome reads `~/Music`, and you listen via Feishin (http://127.0.0.1:4533). After adding files: `systemctl --user restart navidrome`.

## GNOME extensions

Installed by `install.sh` via EGO (best effort; without network — with a warning), or manually from [extensions.gnome.org](https://extensions.gnome.org):

| Extension | UUID | Purpose |
|---|---|---|
| Blur my Shell | `blur-my-shell@aunetx` | blur of popovers and inactive windows |
| Vitals | `Vitals@CoreCoding.com` | sensors in the panel (icons: GNOME style) |
| Clippy | `clipboard-history@alexsaveau.dev` | clipboard history; `clippy-glass.css` is injected here too |
| Caffeine | `caffeine@patapon.info` | keeps the screen from turning off |
| Hanabi | `hanabi-extension@jeffshee.github.io` | video wallpaper (sound off by default) |
| DING / Tiling Assistant / Ubuntu Dock | system (Ubuntu) | desktop icons, tiling, dock |

Local ones (`extensions/`) are installed by `install.sh` itself:
**static-workspaces** is enabled; **snap-corner** and **rice-wallpaper-engine** remain disabled (the latter conflicts with the snap GUI over `Super+Z` — a deliberate duplicate left as a choice).

After a Clippy update, restore the glass and the idempotency patch:

```bash
~/.projects/ricing/scripts/apply-clippy-glass.sh
```

## Keyboard shortcuts

**GNOME**

| Keys | Action |
|---|---|
| `Super+Z` | "Snap": snap settings + wallpaper modes (Static/Video/Slideshow+snap, video sound, "next wallpaper") |
| `Super+V` | Clipboard history (Clippy) |
| `Super+Shift+P` | Clippy private mode |

**Hyprland** (if you use the second session): `Super+Q` Kitty · `Super+D` wofi · `Super+L` lock · `Super+1..0` workspaces · `Super+Shift+S` screenshot · `Super+Shift+W` random B&W wallpaper · `Super+Shift+M/Q` exit. Full list in `hypr/hyprland.conf`.

The wallpaper CLI works regardless:

```bash
rice-wallpaper-engine status
rice-wallpaper-engine set-mode static|video|slideshow
rice-wallpaper-engine set-grid 0..100   # tone-grid smoothing: 100 — no grid (the slider in Super+Z shows transparency: 0 — none, 100 — original)
rice-wallpaper-engine sound on|off|toggle   # careful with Hanabi sound
rice-wallpaper-engine next
```

## Troubleshooting

- **Clippy (or another extension) in ERROR after reloading extensions** — log back in. Don't "fix" it by toggling `disable-extension-version-validation`: reloading all extensions live races disable/enable and can temporarily take down neighbors (tested in practice). The patch in `apply-clippy-glass.sh` makes Clippy's `enable()` idempotent, but it only takes effect at login.
- **ALL extensions gone after a shell crash** —
  `gsettings set org.gnome.shell disable-user-extensions false` (the `/run/user/1000/gnome-shell-disable-extensions` marker is left after a crash).
- **New extension not visible without logging out** — normal on Wayland for locally unpacked extensions; with EGO, install via D-Bus `InstallRemoteExtension <uuid>` — it applies immediately.
- **Glass gone after a Clippy update** — `./scripts/apply-clippy-glass.sh`.
- **Video wallpaper with sound** — see the warning above; save your work before enabling it.

## Rollback

```bash
./uninstall.sh   # latest backup from backup/<date-time>/ + stock Yaru in GNOME
```

Packages are not removed (safe) — if you want: `sudo apt remove hyprland`.

## License

MIT — see [LICENSE](LICENSE). Your own media (music/wallpapers) is not included in the repository.
