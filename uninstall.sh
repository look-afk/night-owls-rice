#!/usr/bin/env bash
# Rice rollback: restores the latest backup from ~/.projects/ricing/backup/<date-time>/
# Usage: ./uninstall.sh [path_to_backup]
set -euo pipefail

RICE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Each file is searched in ALL backups (given/newest first): repeated
# install.sh runs append units to a new directory, configs live in the old one.
if [ -n "${1:-}" ]; then BACKUPS=("${1%/}"); else mapfile -t BACKUPS < <(ls -1dt "$RICE_DIR"/backup/*/ 2>/dev/null); fi
[ "${#BACKUPS[@]}" -gt 0 ] && [ -d "${BACKUPS[0]}" ] || { echo "No backups in $RICE_DIR/backup/ — nothing to roll back to."; exit 1; }
echo "Restoring, backups (new -> old): ${BACKUPS[*]}"

restore() { # flattened-name dst
  local flat="$1" dst="$2" b src=""
  for b in "${BACKUPS[@]}"; do
    if [ -e "$b/$flat" ]; then src="$b/$flat"; break; fi
  done
  if [ -n "$src" ]; then
    rm -rf "$dst"
    mkdir -p "$(dirname "$dst")"
    cp -a "$src" "$dst"
    echo "  restored: $dst  (from $src)"
  elif [ -L "$dst" ] && case "$(readlink -f "$dst")" in "$RICE_DIR"/*) true;; *) false;; esac; then
    echo "  no backup existed, removing symlink: $dst (was the default)"
    rm -rf "$dst"
  fi
}

CFG="$HOME/.config"
restore .config_hypr_hyprland.conf          "$CFG/hypr/hyprland.conf"
restore .config_hypr_hyprpaper.conf         "$CFG/hypr/hyprpaper.conf"
restore .config_hypr_hyprlock.conf          "$CFG/hypr/hyprlock.conf"
restore .config_hypr_hypridle.conf          "$CFG/hypr/hypridle.conf"
restore .config_waybar_config.jsonc         "$CFG/waybar/config.jsonc"
restore .config_waybar_style.css            "$CFG/waybar/style.css"
restore .config_wofi_config                 "$CFG/wofi/config"
restore .config_wofi_style.css              "$CFG/wofi/style.css"
restore .config_mako_config                 "$CFG/mako/config"
restore .config_kitty_kitty.conf            "$CFG/kitty/kitty.conf"
restore .config_alacritty_alacritty.toml    "$CFG/alacritty/alacritty.toml"
restore .config_gtk-3.0_gtk.css             "$CFG/gtk-3.0/gtk.css"
restore .config_gtk-4.0_gtk.css             "$CFG/gtk-4.0/gtk.css"
restore .config_btop_themes_monochrome.theme "$CFG/btop/themes/monochrome.theme"
restore .config_fastfetch_config.jsonc      "$CFG/fastfetch/config.jsonc"
restore .config_starship.toml               "$CFG/starship.toml"
for b in "${BACKUPS[@]}"; do [ -e "$b/btop.conf" ] && cp -a "$b/btop.conf" "$CFG/btop/btop.conf" && echo "  restored: btop.conf (from $b)" && break; done; true

# There is no need to cut the block out of .bashrc: it is monochrome and harmless,
# but remove it for a clean rollback.
if grep -q '>>> rice monochrome >>>' "$HOME/.bashrc"; then
  python3 - "$HOME/.bashrc" <<'PY'
import re, sys
p = sys.argv[1]
text = open(p).read()
text = re.sub(r"\n# >>> rice monochrome >>>.*?(?=# <<< rice monochrome <<<|\Z)", "\n", text, flags=re.S)
open(p, "w").write(text)
PY
  echo "  ~/.bashrc: rice monochrome block removed"
fi

rm -f "$HOME/.local/bin/rice-wallpaper-bw" "$HOME/.local/bin/rice-screenshot" \
      "$HOME/.local/bin/rice-snap-wallpaper" "$HOME/.local/bin/rice-wallpaper-engine" \
      "$HOME/.local/bin/smooth-wallpaper-slideshow"

# Restore units as they were (15-sec timer + snap back to color originals)
restore .config_systemd_user_smooth-wallpaper-slideshow.service "$HOME/.config/systemd/user/smooth-wallpaper-slideshow.service"
restore .config_systemd_user_smooth-wallpaper-slideshow.timer    "$HOME/.config/systemd/user/smooth-wallpaper-slideshow.timer"
restore .config_systemd_user_snap-wallpaper.service             "$HOME/.config/systemd/user/snap-wallpaper.service"
if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload 2>/dev/null || true
  systemctl --user restart snap-wallpaper.service 2>/dev/null || true
  systemctl --user restart smooth-wallpaper-slideshow.timer 2>/dev/null || true
fi

# GNOME back to the stock Ubuntu look
gsettings set org.gnome.desktop.interface gtk-theme 'Yaru-blue-dark' 2>/dev/null || true
gsettings set org.gnome.desktop.interface icon-theme 'Yaru-blue-dark' 2>/dev/null || true
gsettings set org.gnome.desktop.interface cursor-theme 'Yaru' 2>/dev/null || true
gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark' 2>/dev/null || true

echo "Rollback complete. Packages (hyprland etc.) were not removed — that is safe; if you want: sudo apt remove hyprland"
