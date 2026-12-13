#!/usr/bin/env bash
# GNOME part of the rice — gsettings only, no sudo needed, reversible with a single uninstall.sh command.
# Works both in a plain GNOME session and as a "fallback look" when you are in Hyprland.
set -uo pipefail

gset() { gsettings set "$@" 2>/dev/null || true; }

# Theme/cursor/icons: neutral gray instead of the blue Yaru
gset org.gnome.desktop.interface gtk-theme 'Adwaita-dark'
gset org.gnome.desktop.interface color-scheme 'prefer-dark'
gset org.gnome.desktop.interface icon-theme 'Adwaita'
gset org.gnome.desktop.interface cursor-theme 'DMZ-Black'
gset org.gnome.desktop.interface cursor-size 24
gset org.gnome.desktop.interface font-name 'Inter 11'
gset org.gnome.desktop.interface document-font-name 'Inter 11'
gset org.gnome.desktop.interface monospace-font-name 'JetBrains Mono 11'
gset org.gnome.desktop.interface enable-hot-corners false

# Wallpaper: black fallback under the picture (if the bw file has not been created by the script yet)
gset org.gnome.desktop.background picture-options 'zoom'
gset org.gnome.desktop.background primary-color '#000000'
gset org.gnome.desktop.background secondary-color '#000000'
gset org.gnome.desktop.background color-shading-type 'solid'
gset org.gnome.desktop.screensaver primary-color '#000000'
gset org.gnome.desktop.screensaver secondary-color '#000000'
gset org.gnome.desktop.screensaver color-shading-type 'solid'

# Ubuntu Dock (dash-to-dock): hides when the cursor is not needed at the left edge
if gsettings list-schemas 2>/dev/null | grep -qx 'org.gnome.shell.extensions.dash-to-dock'; then
  S=org.gnome.shell.extensions.dash-to-dock
  gset $S autohide true
  gset $S dock-fixed false
  gset $S extend-height false
  gset $S transparency-mode 'FIXED'
  gset $S background-opacity 0.55
  gset $S dash-max-icon-size 44
  gset $S show-trash false
  gset $S show-mounts false
fi

# Night notifications do not distract on a minimal desktop
gset org.gnome.desktop.notifications show-banners true

echo "GNOME: Adwaita-dark + Adwaita + DMZ-Black + Inter/JetBrains Mono applied."
echo "Black-and-white wallpaper: ~/.projects/ricing/scripts/wallpaper-bw.py  (or rice-wallpaper-bw)"
