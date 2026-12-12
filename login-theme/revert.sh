#!/usr/bin/env bash
# Undo install.sh: sudo bash ~/login-theme/revert.sh [--dry-run]
set -euo pipefail

DRY_RUN=0
[[ "${1:-}" == "--dry-run" ]] && DRY_RUN=1
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PREV_PLYMOUTH="$(cat "$SCRIPT_DIR/plymouth-default.txt" 2>/dev/null || echo "")"

run() {
    if [[ "$DRY_RUN" == "1" ]]; then
        echo "[dry-run] $*"
    else
        echo "+ $*"
        "$@"
    fi
}

if [[ "$DRY_RUN" != "1" && "${EUID}" -ne 0 ]]; then
    echo "Run with sudo:  sudo bash $SCRIPT_DIR/revert.sh"
    exit 1
fi

echo "== GDM: remove custom wallpaper overrides =="
run rm -f /usr/share/gdm/dconf/99-custom-wallpaper
run rm -f /usr/share/glib-2.0/schemas/99-gdm-wallpaper.gschema.override
run glib-compile-schemas /usr/share/glib-2.0/schemas
run /usr/share/gdm/generate-config

echo "== Plymouth: restore previous default =="
if [[ -n "$PREV_PLYMOUTH" && -f "$PREV_PLYMOUTH" ]]; then
    run update-alternatives --set default.plymouth "$PREV_PLYMOUTH"
    run update-initramfs -u
else
    echo "SKIP: previous plymouth default not recorded/found"
fi

echo "== GRUB: restore /etc/default/grub =="
if [[ "$DRY_RUN" == "1" ]]; then
    echo "[dry-run] restore /etc/default/grub.tone-bak (or strip GRUB_THEME/GRUB_GFX* lines), then grub-mkconfig"
elif [[ -f /etc/default/grub.tone-bak ]]; then
    cp /etc/default/grub.tone-bak /etc/default/grub
    echo "+ restored /etc/default/grub from grub.tone-bak"
else
    sed -i '/^GRUB_THEME=/d; /^GRUB_GFXMODE=/d; /^GRUB_GFXPAYLOAD=/d' /etc/default/grub
    echo "+ stripped GRUB_THEME/GRUB_GFX* lines"
fi
run grub-mkconfig -o /boot/grub/grub.cfg

echo
[[ "$DRY_RUN" == "1" ]] && echo "Dry-run OK (nothing written)." || echo "Done. Reboot to see the stock screens again."
