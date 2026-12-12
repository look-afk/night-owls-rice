#!/usr/bin/env bash
# Полная установка монохромного райсинга Night Owls.
#   ./install.sh              пакеты (sudo) + конфиги + GNOME + расширения + обои
#   ./install.sh --skip-apt   без sudo: только конфиги/GNOME/обои, без EGO-расширений
#   ./install.sh --no-gnome   не трогать gsettings
#   ./install.sh --no-wallpaper не конвертировать обои
# Перед заменой каждый конфиг копируется в ~/ricing/backup/<дата-время>/.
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
    *) echo "Неизвестный флаг: $a" >&2; exit 2 ;;
  esac
done

mkdir -p "$BACKUP"

backup_and_link() { # src dst
  local src="$1" dst="$2"
  mkdir -p "$(dirname "$dst")"
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    if [ -L "$dst" ] && [ "$(readlink -f "$dst")" = "$(readlink -f "$src")" ]; then
      echo "  уже стоит: $dst"
      return
    fi
    cp -a "$dst" "$BACKUP/$(echo "${dst#$HOME/}" | tr '/' '__')" 2>/dev/null || true
    rm -rf "$dst"
  fi
  ln -s "$src" "$dst"
  echo "  -> $dst"
}

echo "== Пакеты =="
if [ "$SKIP_APT" -eq 0 ]; then
  sudo apt-get update -qq || true
  # По одному, чтобы отсутствующий в репах пакет не валил всю установку.
  # swaync/swww в Ubuntu 26.04 нет — вместо них mako + hyprpaper.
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
  [ -n "$FAILED" ] && echo "  Не встали (продолжаем):$FAILED" || echo "  Все пакеты из списка установлены."
else
  echo "  Пропущено (--skip-apt). Hyprland появится после полной установки."
fi

echo "== Конфиги (симлинки в ~/ricing, бэкап в $BACKUP) =="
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

# Скрипты рисования — в PATH под короткими именами для биндов/сервисов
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

# btop: выбрать монохромную тему в существующем конфиге
if [ -f "$CFG/btop/btop.conf" ] && ! grep -q '^color_theme = "monochrome"' "$CFG/btop/btop.conf"; then
  cp -a "$CFG/btop/btop.conf" "$BACKUP/btop.conf"
  sed -i 's/^color_theme = .*/color_theme = "monochrome"/' "$CFG/btop/btop.conf"
  echo "  btop: color_theme=monochrome"
fi

# bash: добавить монохромный prompt/алиасы один раз (fastfetch-блок в .bashrc не трогаем)
if ! grep -q '>>> rice monochrome >>>' "$HOME/.bashrc"; then
  echo "" >> "$HOME/.bashrc"
  cat "$RICE_DIR/bash/rice.bash" >> "$HOME/.bashrc"
  echo "  ~/.bashrc: добавлен блок rice monochrome"
fi

echo "== Медиа-папки (wallpapers/music/snap — всё внутри репозитория) =="
mkdir -p "$RICE_DIR/wallpapers/1-slideshow" "$RICE_DIR/wallpapers/2-video" \
         "$RICE_DIR/wallpapers/3-static" "$RICE_DIR/wallpapers/bw" "$RICE_DIR/music"
ensure_media_link() { # target link
  local target="$1" link="$2"
  if [ -L "$link" ]; then
    if [ "$(readlink -f "$link")" = "$(readlink -f "$target")" ]; then
      echo "  уже стоит: $link"
    else
      echo "  ВНИМАНИЕ: $link указывает в другое место — не трогаю."
    fi
  elif [ ! -e "$link" ]; then
    ln -s "$target" "$link"; echo "  -> $link"
  else
    echo "  ВНИМАНИЕ: $link — обычная папка; перенеси содержимое в $target и запусти снова."
  fi
}
ensure_media_link "$RICE_DIR/wallpapers"       "$HOME/Wallpapers"
ensure_media_link "$RICE_DIR/music"            "$HOME/Music"
ensure_media_link "$RICE_DIR/wallpaper-change" "$HOME/wallpaper-change"

echo "== systemd-юниты (снап + таймер слайдшоу) =="
# Очередь обоев крутит snap-wallpaper-bw.py (монохром, без tone_sync — акцент остаётся белым).
USER_UNITS="$HOME/.config/systemd/user"
mkdir -p "$USER_UNITS"
backup_and_link "$RICE_DIR/systemd/smooth-wallpaper-slideshow.service" "$USER_UNITS/smooth-wallpaper-slideshow.service"
backup_and_link "$RICE_DIR/systemd/smooth-wallpaper-slideshow.timer"    "$USER_UNITS/smooth-wallpaper-slideshow.timer"
backup_and_link "$RICE_DIR/systemd/snap-wallpaper.service"              "$USER_UNITS/snap-wallpaper.service"
if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload 2>/dev/null || true
  systemctl --user enable snap-wallpaper.service 2>/dev/null || true
  echo "  snap-wallpaper включён; таймер слайдшоу НЕ включён (безопасный старт: статика)."
  echo "  Включить слайдшоу 15 сек: systemctl --user enable --now smooth-wallpaper-slideshow.timer"
fi

echo "== Локальные GNOME-расширения (extensions/) =="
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
# snap-corner и rice-wallpaper-engine не включаем: второй дублирует Super+Z GUI снапа.
set_lists('snap-corner@local', False)
set_lists('rice-wallpaper-engine@local', False)
PY
echo "  static-workspaces включён; новые расширения подхватит следующий вход в сессию."

echo "== EGO-расширения (best effort; без сети просто предупредит) =="
for uuid in clipboard-history@alexsaveau.dev caffeine@patapon.info blur-my-shell@aunetx Vitals@CoreCoding.com hanabi-extension@jeffshee.github.io; do
  if [ -d "$HOME/.local/share/gnome-shell/extensions/$uuid" ]; then
    echo "  уже стоит: $uuid"
  elif gnome-extensions install "$uuid" >/dev/null 2>&1; then
    echo "  поставлено: $uuid"
  else
    echo "  НЕ встал: $uuid — поставь вручную с extensions.gnome.org"
  fi
done

echo "== Стекло Clippy + состояние движка обоев =="
if [ -d "$HOME/.local/share/gnome-shell/extensions/clipboard-history@alexsaveau.dev" ]; then
  bash "$RICE_DIR/scripts/apply-clippy-glass.sh" || echo "  apply-clippy-glass не прошёл — запусти позже вручную."
fi
CFG_STATE="$CFG/rice-wallpaper"
mkdir -p "$CFG_STATE"
[ -f "$CFG_STATE/state.json" ] || cp "$RICE_DIR/config/rice-wallpaper/state.json" "$CFG_STATE/state.json"
echo "  состояние: $CFG_STATE/state.json (по умолчанию — статика, видео без звука)"

echo "== GNOME (gsettings) =="
[ "$APPLY_GNOME" -eq 1 ] && bash "$RICE_DIR/apply-gnome.sh" || echo "  Пропущено (--no-gnome)."

echo "== Ч/б обои =="
if [ "$DO_WALLPAPER" -eq 1 ]; then
  python3 "$RICE_DIR/scripts/wallpaper-bw.py" || echo "  Не сконвертировал обои — запусти вручную позже."
else
  echo "  Пропущено (--no-wallpaper)."
fi

cat <<EOF

Готово. Бэкап прежних конфигов: $BACKUP
Откат:  ~/ricing/uninstall.sh

Дальше:
  1. Заверши сессию и зайди снова (новые расширения без этого не загрузятся).
     На экране логина GDM при желании можно выбрать «Hyprland» (шестерёнка справа внизу).
  2. Режимы обоев: Super+Z -> «Щелчок» -> ⚙ -> «Обои (Ricing)»
     (или CLI: rice-wallpaper-engine set-mode static|video|slideshow).
  3. Слайдшоу по таймеру (15 сек) — по желанию:
     systemctl --user enable --now smooth-wallpaper-slideshow.timer
  4. Свои картинки — в ~/ricing/wallpapers/, свою музыку — в ~/ricing/music/.
EOF
