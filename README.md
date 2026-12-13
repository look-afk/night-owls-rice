<div align="center">

# Night Owls Rice

**A monochrome GNOME rice — black, white, and gray. Nothing else.**

Glass windows · color-true wallpapers · change wallpaper with a finger snap

[![GNOME](https://img.shields.io/badge/GNOME-50-111111?style=flat-square&logo=gnome)](https://www.gnome.org/)
[![Wayland](https://img.shields.io/badge/Wayland-native-111111?style=flat-square)](https://wayland.freedesktop.org/)
[![Ubuntu](https://img.shields.io/badge/Ubuntu-26.04-E95420?style=flat-square&logo=ubuntu)](https://ubuntu.com/)
[![License](https://img.shields.io/badge/License-MIT-111111?style=flat-square)](LICENSE)
[![Shell](https://img.shields.io/badge/Shell-Bash%20%7C%20Python-111111?style=flat-square)](#)

<!-- TODO(maintainer): optionally add docs/snap.gif showing a finger-snap wallpaper change. -->

<img src="docs/screenshot.jpg" alt="Night Owls desktop — fastfetch in Kitty over a monochrome wallpaper" width="100%">

</div>

> Only black, white, and gray. No colored accents anywhere: selection is white on black,
> windows and menus are dark glass, and the wallpaper slideshow keeps the original colors
> of your artwork untouched.

### Palette

| ⬛ Background `#000000` | ⬜ Text / accent `#ffffff` | 🩶 Muted `#a6a6a6` | ▓ Panel `rgba(0,0,0,.55)` | ▒ Border `#404040` |
|---|---|---|---|---|

**Fonts:** Inter 11 (UI) · JetBrains Mono 11/12 (mono) — **Icons:** Adwaita — **Cursor:** DMZ-Black — **GTK:** Adwaita-dark, **no blue Yaru accent anywhere.** The full palette is the single source of truth in [palette.md](palette.md).

---

## What makes it different

- **Change wallpaper with a finger snap.** A small daemon listens for claps/snaps and advances the wallpaper — no clicking, no hotkeys. Threshold and behavior are configurable in the `Super+Z` "Snap" window.
- **Three wallpaper modes, one switch.** Static picture, Hanabi video wallpaper, or a color slideshow (every 15 sec). Switch from the `Super+Z` menu or the `rice-wallpaper-engine` CLI. A tone-grid transparency slider (0 = no grid, 100 = original) smooths only flat areas with a median filter — outlines stay sharp, the art never looks blurred.
- **Glass, but readable.** Semi-transparent GTK windows/dialogs and Shell popovers; Blur my Shell blurs *inactive* windows only, so the active window's text never blends into the wallpaper.
- **Compact top panel.** Yaru's oversized gaps removed, Vitals keeps its stock GNOME-style geometry.
- **Monochrome everywhere.** Terminals (Kitty/Alacritty ANSI gradient), fastfetch, btop, prompts and notifications share the same black→white ramp — `ls` output and errors included.
- **Clippy clipboard** with history, search (`Super+V`) and a private mode (`Super+Shift+P`).
- **Music:** Navidrome + Feishin with a **Night Owls** playlist ("Yofukashi no Uta" OST + Creepy Nuts). Media itself is not in git (see below).
- **Hyprland included.** Full monochrome Hyprland configs (waybar, wofi, mako, hyprlock…) live alongside; the primary session is GNOME.

## Gallery

| Clean desktop — vending-machine wallpaper from the slideshow | Dotted solar-system wallpaper, pure black and white |
|---|---|
| <img src="docs/desktop-vending.jpg" alt="Clean monochrome desktop with vending-machine anime wallpaper" width="100%"> | <img src="docs/desktop-solar.jpg" alt="Solar system dotted monochrome wallpaper" width="100%"> |

The slideshow **preserves your artwork's original colors** (shown here in the Hyprland session's workspace overview) — monochrome is the rice, not a filter forced on your pictures:

<img src="docs/slideshow-color.jpg" alt="Color slideshow wallpaper preserved in original colors (Hyprland overview)" width="100%">

---

## Quick start

> Designed to be cloned to `~/.projects/ricing` — symlinks and scripts reference this folder.

```bash
git clone https://github.com/look-afk/night-owls-rice.git ~/.projects/ricing
cd ~/.projects/ricing
./install.sh            # packages (sudo) + configs + GNOME + extensions + wallpapers
./install.sh --skip-apt # no sudo: configs and GNOME only (skip packages and EGO extensions)
```

`install.sh` never silently overwrites anything: replaced configs are first copied to `backup/<date-time>/`; roll back anytime with `./uninstall.sh`.

**Requires:** Ubuntu 26.04 with GNOME 50 on Wayland (Hyprland optional). After installing, **log out and log back in** — GNOME picks up new local extensions on Wayland only at login. Then:

1. `Super+Z` → ⚙ → "Wallpapers (Ricing)" — choose a wallpaper mode (static by default, video muted).
2. Put your images in `wallpapers/1-slideshow/`, videos in `wallpapers/2-video/`, music in `music/` (files are not in git, see below).
3. The timed slideshow is enabled separately: `systemctl --user enable --now smooth-wallpaper-slideshow.timer` (disabled by default — safe start).

> ### ⚠️ About Hanabi sound
> The video wallpaper is **muted** by default (`video_muted: true`). Enabling Hanabi sound once crashed the session and logged me out — save your work before flipping the sound toggle in `Super+Z`.

### Wallpaper CLI

```bash
rice-wallpaper-engine status
rice-wallpaper-engine set-mode static|video|slideshow
rice-wallpaper-engine set-grid 0..100   # tone-grid smoothing: 100 — no grid (the Super+Z slider shows transparency: 0 — none, 100 — original)
rice-wallpaper-engine sound on|off|toggle   # careful with Hanabi sound
rice-wallpaper-engine next
```

---

## Customization

- **Colors:** edit the palette in [palette.md](palette.md) — then mirror the values in `gtk/gtk.css` (`@define-color` accent block) and the terminal themes. One black→white ramp drives everything.
- **Wallpapers:** drop images into `wallpapers/1-slideshow/` (rotation) or `3-static/` (static), videos into `wallpapers/2-video/`. Processed color copies are generated automatically in `bw/` (cache, not committed).
- **Glass:** tune `gtk/gtk.css` (GTK3/4 windows, dialogs, menus) and `gnome-shell/clippy-glass.css` (Shell popovers, modals, panel). After a Clippy update, re-apply with `./scripts/apply-clippy-glass.sh`.
- **Snap:** threshold, interval and freeze are all in the `Super+Z` "Snap" window — or in `wallpaper-change/snap_action_config.py`.

<details>
<summary><b>Repository structure</b></summary>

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

</details>

<details>
<summary><b>Media, extensions & shortcuts</b></summary>

**Media not in git.** The wallpaper collection lives in the repository (`wallpapers/`, ~43 MB tracked; `bw/` is a generated cache). Music is **your local files** (`.gitignore`): a 411 MB OST would not survive a single GitHub archive, not to mention copyright. Only `music/Night Owls.m3u` (relative paths) and the guides in `wallpapers/README.md` / `music/README.md` are included.

- **Music:** library in `~/Music` (a regular folder, a copy of `music/`); Navidrome reads `~/Music`, you listen via Feishin (http://127.0.0.1:4533). After adding files: `systemctl --user restart navidrome`.

**GNOME extensions** — installed by `install.sh` via EGO (best effort; warns without network), or manually from [extensions.gnome.org](https://extensions.gnome.org):

| Extension | UUID | Purpose |
|---|---|---|
| Blur my Shell | `blur-my-shell@aunetx` | blur of popovers and inactive windows |
| Vitals | `Vitals@CoreCoding.com` | sensors in the panel (icons: GNOME style) |
| Clippy | `clipboard-history@alexsaveau.dev` | clipboard history; `clippy-glass.css` is injected here too |
| Caffeine | `caffeine@patapon.info` | keeps the screen from turning off |
| Hanabi | `hanabi-extension@jeffshee.github.io` | video wallpaper (sound off by default) |
| DING / Tiling Assistant / Ubuntu Dock | system (Ubuntu) | desktop icons, tiling, dock |

Local ones (`extensions/`): **static-workspaces** is enabled; **snap-corner** and **rice-wallpaper-engine** remain disabled (the latter conflicts with the snap GUI over `Super+Z` — a deliberate duplicate left as a choice).

**Keyboard shortcuts**

GNOME: `Super+Z` "Snap" settings + wallpaper modes · `Super+V` Clippy history · `Super+Shift+P` Clippy private mode.

Hyprland (second session): `Super+Q` Kitty · `Super+D` wofi · `Super+L` lock · `Super+1..0` workspaces · `Super+Shift+S` screenshot · `Super+Shift+W` random B&W wallpaper · `Super+Shift+M/Q` exit. Full list in `hypr/hyprland.conf`.

</details>

<details>
<summary><b>Troubleshooting & rollback</b></summary>

- **Clippy (or another extension) in ERROR after reloading extensions** — log back in. Don't "fix" it by toggling `disable-extension-version-validation`: reloading all extensions live races disable/enable and can temporarily take down neighbors (tested in practice). The patch in `apply-clippy-glass.sh` makes Clippy's `enable()` idempotent, but it only takes effect at login.
- **ALL extensions gone after a shell crash** — `gsettings set org.gnome.shell disable-user-extensions false` (the `/run/user/1000/gnome-shell-disable-extensions` marker is left after a crash).
- **New extension not visible without logging out** — normal on Wayland for locally unpacked extensions; with EGO, install via D-Bus `InstallRemoteExtension <uuid>` — it applies immediately.
- **Glass gone after a Clippy update** — `./scripts/apply-clippy-glass.sh`.
- **Video wallpaper with sound** — save your work first (see the Hanabi warning above).

**Rollback:**

```bash
./uninstall.sh   # latest backup from backup/<date-time>/ + stock Yaru in GNOME
```

Packages are not removed (safe) — if you want: `sudo apt remove hyprland`.

</details>

---

## Credits & license

MIT — see [LICENSE](LICENSE). Wallpapers in `wallpapers/` are a personal demo collection (anime artwork — replace with your own); music is never included in the repository. Built on GNOME, Blur my Shell, Clippy, Hanabi, Vitals and Caffeine — thanks to their authors.
