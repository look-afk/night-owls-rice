#!/usr/bin/env bash
# GNOME-часть райсинга — только gsettings, sudo не нужен, обратимо одной командой uninstall.sh.
# Применяется и в чистой GNOME-сессии, и как «запасной вид», если ты в Hyprland.
set -uo pipefail

gset() { gsettings set "$@" 2>/dev/null || true; }

# Тема/курсор/иконки: нейтральный серый вместо синего Yaru
gset org.gnome.desktop.interface gtk-theme 'Adwaita-dark'
gset org.gnome.desktop.interface color-scheme 'prefer-dark'
gset org.gnome.desktop.interface icon-theme 'Adwaita'
gset org.gnome.desktop.interface cursor-theme 'DMZ-Black'
gset org.gnome.desktop.interface cursor-size 24
gset org.gnome.desktop.interface font-name 'Inter 11'
gset org.gnome.desktop.interface document-font-name 'Inter 11'
gset org.gnome.desktop.interface monospace-font-name 'JetBrains Mono 11'
gset org.gnome.desktop.interface enable-hot-corners false

# Обои: чёрный фолбэк под картинку (если bw-файл ещё не создан скриптом)
gset org.gnome.desktop.background picture-options 'zoom'
gset org.gnome.desktop.background primary-color '#000000'
gset org.gnome.desktop.background secondary-color '#000000'
gset org.gnome.desktop.background color-shading-type 'solid'
gset org.gnome.desktop.screensaver primary-color '#000000'
gset org.gnome.desktop.screensaver secondary-color '#000000'
gset org.gnome.desktop.screensaver color-shading-type 'solid'

# Ubuntu Dock (dash-to-dock): прячется, когда не нужен курсор у левого края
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

# Ночные уведомления не отвлекают на минималистичном столе
gset org.gnome.desktop.notifications show-banners true

echo "GNOME: Adwaita-dark + Adwaita + DMZ-Black + Inter/JetBrains Mono применено."
echo "Обои в ч/б: ~/ricing/scripts/wallpaper-bw.py  (или rice-wallpaper-bw)"
