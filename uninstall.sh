#!/usr/bin/env bash
# Откат райсинга: восстанавливает последний бэкап из ~/ricing/backup/<дата-время>/
# Использование: ./uninstall.sh [путь_к_бэкапу]
set -euo pipefail

RICE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Каждый файл ищем во ВСЕХ бэкапах (сначала заданный/новейший): повторные
# запуски install.sh дописывают юниты в новый каталог, конфиги лежат в старом.
if [ -n "${1:-}" ]; then BACKUPS=("${1%/}"); else mapfile -t BACKUPS < <(ls -1dt "$RICE_DIR"/backup/*/ 2>/dev/null); fi
[ "${#BACKUPS[@]}" -gt 0 ] && [ -d "${BACKUPS[0]}" ] || { echo "Бэкапов нет в $RICE_DIR/backup/ — откатывать нечего."; exit 1; }
echo "Восстанавливаю, бэкапы (новые -> старые): ${BACKUPS[*]}"

restore() { # flattened-name dst
  local flat="$1" dst="$2" b src=""
  for b in "${BACKUPS[@]}"; do
    if [ -e "$b/$flat" ]; then src="$b/$flat"; break; fi
  done
  if [ -n "$src" ]; then
    rm -rf "$dst"
    mkdir -p "$(dirname "$dst")"
    cp -a "$src" "$dst"
    echo "  вернул: $dst  (из $src)"
  elif [ -L "$dst" ] && case "$(readlink -f "$dst")" in "$RICE_DIR"/*) true;; *) false;; esac; then
    echo "  бэкапа не было, убираю симлинк: $dst (был дефолт)"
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
for b in "${BACKUPS[@]}"; do [ -e "$b/btop.conf" ] && cp -a "$b/btop.conf" "$CFG/btop/btop.conf" && echo "  вернул: btop.conf (из $b)" && break; done; true

# Блок из .bashrc вырезать ничего не надо: он монохромный и безвредный,
# но уберём его для чистоты отката.
if grep -q '>>> rice monochrome >>>' "$HOME/.bashrc"; then
  python3 - "$HOME/.bashrc" <<'PY'
import re, sys
p = sys.argv[1]
text = open(p).read()
text = re.sub(r"\n# >>> rice monochrome >>>.*?(?=# <<< rice monochrome <<<|\Z)", "\n", text, flags=re.S)
open(p, "w").write(text)
PY
  echo "  ~/.bashrc: блок rice monochrome убран"
fi

rm -f "$HOME/.local/bin/rice-wallpaper-bw" "$HOME/.local/bin/rice-screenshot" \
      "$HOME/.local/bin/rice-snap-wallpaper" "$HOME/.local/bin/rice-wallpaper-engine" \
      "$HOME/.local/bin/smooth-wallpaper-slideshow"

# Юниты вернуть как были (таймер 15 сек + снап снова цветные исходные)
restore .config_systemd_user_smooth-wallpaper-slideshow.service "$HOME/.config/systemd/user/smooth-wallpaper-slideshow.service"
restore .config_systemd_user_smooth-wallpaper-slideshow.timer    "$HOME/.config/systemd/user/smooth-wallpaper-slideshow.timer"
restore .config_systemd_user_snap-wallpaper.service             "$HOME/.config/systemd/user/snap-wallpaper.service"
if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload 2>/dev/null || true
  systemctl --user restart snap-wallpaper.service 2>/dev/null || true
  systemctl --user restart smooth-wallpaper-slideshow.timer 2>/dev/null || true
fi

# GNOME обратно к стоковому Ubuntu-виду
gsettings set org.gnome.desktop.interface gtk-theme 'Yaru-blue-dark' 2>/dev/null || true
gsettings set org.gnome.desktop.interface icon-theme 'Yaru-blue-dark' 2>/dev/null || true
gsettings set org.gnome.desktop.interface cursor-theme 'Yaru' 2>/dev/null || true
gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark' 2>/dev/null || true

echo "Откат завершён. Пакеты (hyprland и др.) не удалены — это безопасно, при желании: sudo apt remove hyprland"
