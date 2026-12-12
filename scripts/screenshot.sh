#!/usr/bin/env bash
# Скриншоты под Hyprland/Wayland: grim + slurp -> ~/Pictures/Screenshots, копирование в буфер.
# Использование: rice-screenshot [area|full]
set -euo pipefail

mode="${1:-area}"
dir="$HOME/Pictures/Screenshots"
mkdir -p "$dir"
file="$dir/rice-$(date +%F-%H%M%S).png"

if ! command -v grim >/dev/null 2>&1; then
  notify-send "rice-screenshot" "Нет grim (поставь через install.sh)" 2>/dev/null || true
  exit 1
fi

case "$mode" in
  full)
    grim "$file"
    ;;
  area|select|*)
    if ! command -v slurp >/dev/null 2>&1; then
      grim "$file"
    else
      region="$(slurp)" || exit 0
      [ -n "$region" ] && grim -g "$region" "$file"
    fi
    ;;
esac

[ -f "$file" ] || exit 0
if command -v wl-copy >/dev/null 2>&1; then
  wl-copy < "$file"
fi
notify-send "Скриншот" "$file" 2>/dev/null || true
echo "$file"
