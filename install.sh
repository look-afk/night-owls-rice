#!/usr/bin/env bash
# Full installation of the monochrome Night Owls rice.
#   ./install.sh              packages (sudo) + configs + GNOME + extensions + wallpapers
#   ./install.sh --skip-apt   no sudo: configs/GNOME/wallpapers only, no EGO extensions
#   ./install.sh --no-gnome   do not touch gsettings
#   ./install.sh --no-wallpaper do not convert wallpapers
# Before replacement, each config is copied to ~/.projects/ricing/backup/<date-time>/.
set -euo pipefail

RICE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CFG="$HOME/.config"
STAMP="$(date +%F-%H%M%S)"
BACKUP="$RICE_DIR/backup/$STAMP"
SKIP_APT=0; APPLY_GNOME=1; DO_WALLPAPER=1
for a in "$@"; do
  case "$a" in
    --skip-apt) SKIP_APT=1 ;;
    --no-gnome) APPLY_GNOME=0 ;;
    --no-wallpaper) DO_WALLPAPER=0 ;;
    *) echo "Unknown flag: $a" >&2; exit 2 ;;
  esac
done

mkdir -p "$BACKUP"

backup_and_link() { # src dst
  local src="$1" dst="$2"
  mkdir -p "$(dirname "$dst")"
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    if [ -L "$dst" ] && [ "$(readlink -f "$dst")" = "$(readlink -f "$src")" ]; then
      echo "  already installed: $dst"
      return
    fi
    cp -a "$dst" "$BACKUP/$(echo "${dst#$HOME/}" | tr '/' '__')" 2>/dev/null || true
    rm -rf "$dst"
  fi
  ln -s "$src" "$dst"
  echo "  -> $dst"
}

echo "== Packages =="
if [ "$SKIP_APT" -eq 0 ]; then
  sudo apt-get update -qq || true
  # One by one, so a package missing from the repos does not break the whole install.
  # swaync/swww do not exist in Ubuntu 26.04 — mako + hyprpaper instead.
  PACKAGES="hyprland hyprpaper hyprlock hypridle waybar wofi mako-notifier grim slurp wl-clipboard \
xdg-desktop-portal-hyprland qt6-wayland network-manager-gnome blueman pavucontrol \
starship eza bat fzf brightnessctl wireplumber imagemagick gnome-tweaks nwg-look gstreamer1.0-gtk4 gir1.2-gst-plugins-base-1.0 gir1.2-gst-plugins-extra-1.0 gstreamer1.0-libav ffmpeg"
  FAILED=""
  for pkg in $PACKAGES; do
    if apt-cache show "$pkg" >/dev/null 2>&1; then
      sudo apt-get install -y -qq "$pkg" >/dev/null 2>&1 || FAILED="$FAILED $pkg"
    else
      FAILED="$FAILED $pkg(not-in-repo)"
    fi
  done
  [ -n "$FAILED" ] && echo "  Failed to install (continuing):$FAILED" || echo "  All packages from the list are installed."
else
  echo "  Skipped (--skip-apt). Hyprland will appear after a full installation."
fi

echo "== Configs (symlinks into ~/.projects/ricing, backup in $BACKUP) =="
backup_and_link "$RICE_DIR/hypr/hyprland.conf"  "$CFG/hypr/hyprland.conf"
backup_and_link "$RICE_DIR/hypr/hyprpaper.conf" "$CFG/hypr/hyprpaper.conf"
backup_and_link "$RICE_DIR/hypr/hyprlock.conf"  "$CFG/hypr/hyprlock.conf"
backup_and_link "$RICE_DIR/hypr/hypridle.conf"  "$CFG/hypr/hypridle.conf"
backup_and_link "$RICE_DIR/waybar/config.jsonc" "$CFG/waybar/config.jsonc"
backup_and_link "$RICE_DIR/waybar/style.css"    "$CFG/waybar/style.css"
backup_and_link "$RICE_DIR/wofi/config"         "$CFG/wofi/config"
backup_and_link "$RICE_DIR/wofi/style.css"      "$CFG/wofi/style.css"
backup_and_link "$RICE_DIR/mako/config"         "$CFG/mako/config"
backup_and_link "$RICE_DIR/kitty/kitty.conf"    "$CFG/kitty/kitty.conf"
backup_and_link "$RICE_DIR/alacritty/alacritty.toml" "$CFG/alacritty/alacritty.toml"
backup_and_link "$RICE_DIR/gtk/gtk.css"         "$CFG/gtk-3.0/gtk.css"
backup_and_link "$RICE_DIR/gtk/gtk.css"         "$CFG/gtk-4.0/gtk.css"
backup_and_link "$RICE_DIR/btop/themes/monochrome.theme" "$CFG/btop/themes/monochrome.theme"
backup_and_link "$RICE_DIR/fastfetch/config.jsonc" "$CFG/fastfetch/config.jsonc"
backup_and_link "$RICE_DIR/starship/starship.toml" "$CFG/starship.toml"

# Wallpaper scripts — in PATH under short names for binds/services
mkdir -p "$HOME/.local/bin"
ln -sf "$RICE_DIR/scripts/wallpaper-bw.py" "$HOME/.local/bin/rice-wallpaper-bw"
ln -sf "$RICE_DIR/scripts/screenshot.sh"   "$HOME/.local/bin/rice-screenshot"
ln -sf "$RICE_DIR/scripts/snap-wallpaper-bw.py" "$HOME/.local/bin/rice-snap-wallpaper"
ln -sf "$RICE_DIR/scripts/wallpaper-engine.py" "$HOME/.local/bin/rice-wallpaper-engine"
ln -sf "$RICE_DIR/scripts/smooth-wallpaper-slideshow" "$HOME/.local/bin/smooth-wallpaper-slideshow"
chmod +x "$RICE_DIR/scripts/wallpaper-bw.py" "$RICE_DIR/scripts/screenshot.sh" \
         "$RICE_DIR/scripts/snap-wallpaper-bw.py" "$RICE_DIR/scripts/wallpaper-engine.py" \
         "$RICE_DIR/scripts/smooth-wallpaper-slideshow" "$RICE_DIR/scripts/make-video-wallpaper.py" \
         "$RICE_DIR/scripts/apply-clippy-glass.sh" "$RICE_DIR/scripts/set-gdm-wallpaper.sh" \
         "$RICE_DIR/install.sh" "$RICE_DIR/uninstall.sh" "$RICE_DIR/apply-gnome.sh"

# btop: select the monochrome theme in the existing config
if [ -f "$CFG/btop/btop.conf" ] && ! grep -q '^color_theme = "monochrome"' "$CFG/btop/btop.conf"; then
  cp -a "$CFG/btop/btop.conf" "$BACKUP/btop.conf"
  sed -i 's/^color_theme = .*/color_theme = "monochrome"/' "$CFG/btop/btop.conf"
  echo "  btop: color_theme=monochrome"
fi

# bash: add the monochrome prompt/aliases once (the fastfetch block in .bashrc is left untouched)
if ! grep -q '>>> rice monochrome >>>' "$HOME/.bashrc"; then
  echo "" >> "$HOME/.bashrc"
  cat "$RICE_DIR/bash/rice.bash" >> "$HOME/.bashrc"
  echo "  ~/.bashrc: rice monochrome block added"
fi

echo "== Media folders (wallpapers/music/snap — everything inside the repo) =="
mkdir -p "$RICE_DIR/wallpapers/1-slideshow" "$RICE_DIR/wallpapers/2-video" \
         "$RICE_DIR/wallpapers/3-static" "$RICE_DIR/wallpapers/bw" "$RICE_DIR/music"
ensure_media_link() { # target link
  local target="$1" link="$2"
  if [ -L "$link" ]; then
    if [ "$(readlink -f "$link")" = "$(readlink -f "$target")" ]; then
      echo "  already installed: $link"
    else
      echo "  WARNING: $link points elsewhere — leaving it untouched."
    fi
  elif [ ! -e "$link" ]; then
    ln -s "$target" "$link"; echo "  -> $link"
  else
    echo "  WARNING: $link is a regular folder; move its contents to $target and run again."
  fi
}
ensure_media_link "$RICE_DIR/wallpapers"       "$HOME/.projects/Wallpapers"
# Music lives in a separate regular folder ~/Music (Navidrome .library), not a symlink.
echo "  Music: separate ~/Music folder already in place"
ensure_media_link "$RICE_DIR/wallpaper-change" "$HOME/.projects/wallpaper-change"

echo "== systemd units (snap + slideshow timer) =="
# The wallpaper queue is driven by snap-wallpaper-bw.py (monochrome, no tone_sync — the accent stays white).
USER_UNITS="$HOME/.config/systemd/user"
mkdir -p "$USER_UNITS"
backup_and_link "$RICE_DIR/systemd/smooth-wallpaper-slideshow.service" "$USER_UNITS/smooth-wallpaper-slideshow.service"
backup_and_link "$RICE_DIR/systemd/smooth-wallpaper-slideshow.timer"    "$USER_UNITS/smooth-wallpaper-slideshow.timer"
backup_and_link "$RICE_DIR/systemd/snap-wallpaper.service"              "$USER_UNITS/snap-wallpaper.service"
if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload 2>/dev/null || true
  systemctl --user enable snap-wallpaper.service 2>/dev/null || true
  echo "  snap-wallpaper enabled; slideshow timer NOT enabled (safe start: static)."
  echo "  Enable the 15-sec slideshow: systemctl --user enable --now smooth-wallpaper-slideshow.timer"
fi

echo "== Local GNOME extensions (extensions/) =="
install_local_extension() { # src-dir name
  local src="$1" name="$2" dst="$HOME/.local/share/gnome-shell/extensions/$2"
  mkdir -p "$(dirname "$dst")"
  if [ -e "$dst" ]; then cp -a "$dst" "$BACKUP/ext-$name" 2>/dev/null || true; rm -rf "$dst"; fi
  cp -a "$src" "$dst"
  [ -d "$dst/schemas" ] && glib-compile-schemas "$dst/schemas" 2>/dev/null || true
  echo "  -> $dst"
}
install_local_extension "$RICE_DIR/extensions/static-workspaces@local" "static-workspaces@local"
install_local_extension "$RICE_DIR/extensions/snap-corner@local" "snap-corner@local"
install_local_extension "$RICE_DIR/extensions/rice-wallpaper-engine@local" "rice-wallpaper-engine@local"
python3 - <<'PY'
import gi
gi.require_version('Gio', '2.0')
from gi.repository import Gio
s = Gio.Settings.new('org.gnome.shell')
def set_lists(uuid, enabled):
    en = [x for x in s.get_strv('enabled-extensions') if x != uuid]
    dis = [x for x in s.get_strv('disabled-extensions') if x != uuid]
    (en if enabled else dis).append(uuid)
    s.set_strv('enabled-extensions', en)
    s.set_strv('disabled-extensions', dis)
set_lists('static-workspaces@local', True)
# snap-corner and rice-wallpaper-engine are not enabled: the latter duplicates the snap Super+Z GUI.
set_lists('snap-corner@local', False)
set_lists('rice-wallpaper-engine@local', False)
PY
echo "  static-workspaces enabled; new extensions will load on the next login."

echo "== EGO extensions (best effort; warns if there is no network) =="
for uuid in clipboard-history@alexsaveau.dev caffeine@patapon.info blur-my-shell@aunetx Vitals@CoreCoding.com hanabi-extension@jeffshee.github.io; do
  if [ -d "$HOME/.local/share/gnome-shell/extensions/$uuid" ]; then
    echo "  already installed: $uuid"
  elif gnome-extensions install "$uuid" >/dev/null 2>&1; then
    echo "  installed: $uuid"
  else
    echo "  FAILED: $uuid — install manually from extensions.gnome.org"
  fi
done

echo "== Clippy glass + wallpaper engine state =="
if [ -d "$HOME/.local/share/gnome-shell/extensions/clipboard-history@alexsaveau.dev" ]; then
  bash "$RICE_DIR/scripts/apply-clippy-glass.sh" || echo "  apply-clippy-glass failed — run it manually later."
fi
CFG_STATE="$CFG/rice-wallpaper"
mkdir -p "$CFG_STATE"
[ -f "$CFG_STATE/state.json" ] || cp "$RICE_DIR/config/rice-wallpaper/state.json" "$CFG_STATE/state.json"
echo "  state: $CFG_STATE/state.json (default — static, video without sound)"

echo "== GNOME (gsettings) =="
[ "$APPLY_GNOME" -eq 1 ] && bash "$RICE_DIR/apply-gnome.sh" || echo "  Skipped (--no-gnome)."

echo "== B/W wallpapers =="
if [ "$DO_WALLPAPER" -eq 1 ]; then
  python3 "$RICE_DIR/scripts/wallpaper-bw.py" || echo "  Wallpapers not converted — run manually later."
else
  echo "  Skipped (--no-wallpaper)."
fi

cat <<EOF

Done. Backup of previous configs: $BACKUP
Rollback: ~/.projects/ricing/uninstall.sh

Next:
  1. Log out and log back in (new extensions will not load otherwise).
     On the GDM login screen you can optionally pick "Hyprland" (gear icon bottom-right).
  2. Wallpaper modes: Super+Z -> "Snap" -> gear -> "Wallpapers (Ricing)"
     (or CLI: rice-wallpaper-engine set-mode static|video|slideshow).
  3. Timer slideshow (15 sec) — optional:
     systemctl --user enable --now smooth-wallpaper-slideshow.timer
  4. Your pictures go to ~/.projects/ricing/wallpapers/, your music to ~/.projects/ricing/music/.
EOF
