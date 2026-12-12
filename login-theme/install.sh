#!/usr/bin/env bash
# Tone Anime login/boot theme installer.
# ONE sudo run does everything (password asked once, cached ~15 min):
#   sudo bash ~/login-theme/install.sh            # install
#   sudo bash ~/login-theme/install.sh --dry-run  # preview only, no changes
# Sets: GDM login wallpaper (via ~/set-gdm-wallpaper.sh), Plymouth boot
# splash (spinner-based, B&W watermark), GRUB background/menu theme.
set -euo pipefail

DRY_RUN=0
[[ "${1:-}" == "--dry-run" ]] && DRY_RUN=1
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# Works under both `sudo bash` (SUDO_USER) and `pkexec bash` (PKEXEC_UID).
if [[ -n "${SUDO_USER:-}" ]]; then
    ORIG_USER="$SUDO_USER"
elif [[ -n "${PKEXEC_UID:-}" && "$PKEXEC_UID" != "0" ]]; then
    ORIG_USER="$(getent passwd "$PKEXEC_UID" | cut -d: -f1)"
else
    ORIG_USER="$(id -un)"
fi
USER_HOME="$(getent passwd "$ORIG_USER" | cut -d: -f6)"
[[ -z "$USER_HOME" || "$USER_HOME" == "/" ]] && USER_HOME="/home/$ORIG_USER"
GDM_IMAGE="$USER_HOME/Wallpapers/static/bw-deathnote-1920x1080.jpg"

run() {
    if [[ "$DRY_RUN" == "1" ]]; then
        echo "[dry-run] $*"
    else
        echo "+ $*"
        "$@"
    fi
}

if [[ "$DRY_RUN" != "1" && "${EUID}" -ne 0 ]]; then
    echo "Run with sudo (password asked once):"
    echo "  sudo bash $SCRIPT_DIR/install.sh"
    exit 1
fi

echo "== GDM login wallpaper: $GDM_IMAGE =="
if [[ -f "$USER_HOME/set-gdm-wallpaper.sh" ]]; then
    if [[ "$DRY_RUN" == "1" ]]; then
        bash "$USER_HOME/set-gdm-wallpaper.sh" "$GDM_IMAGE" --dry-run
    else
        bash "$USER_HOME/set-gdm-wallpaper.sh" "$GDM_IMAGE"
    fi
else
    echo "SKIP: $USER_HOME/set-gdm-wallpaper.sh not found"
fi

echo "== Plymouth boot splash: tone-anime =="
run install -d /usr/share/plymouth/themes/tone-anime
if [[ "$DRY_RUN" == "1" ]]; then
    echo "[dry-run] cp -r $SCRIPT_DIR/plymouth/tone-anime/. /usr/share/plymouth/themes/tone-anime/"
else
    cp -r "$SCRIPT_DIR/plymouth/tone-anime/." /usr/share/plymouth/themes/tone-anime/
    echo "+ cp -r $SCRIPT_DIR/plymouth/tone-anime/. /usr/share/plymouth/themes/tone-anime/"
fi
run update-alternatives --install /usr/share/plymouth/themes/default.plymouth \
    default.plymouth /usr/share/plymouth/themes/tone-anime/tone-anime.plymouth 100
run update-alternatives --set default.plymouth \
    /usr/share/plymouth/themes/tone-anime/tone-anime.plymouth
run update-initramfs -u

echo "== GRUB theme: tone-anime =="
run install -d /boot/grub/themes/tone-anime
if [[ "$DRY_RUN" == "1" ]]; then
    echo "[dry-run] cp $SCRIPT_DIR/grub/tone-anime/theme.txt $SCRIPT_DIR/grub/tone-anime/background.jpg /boot/grub/themes/tone-anime/"
    echo "[dry-run] cp -n /etc/default/grub /etc/default/grub.tone-bak, then set GRUB_THEME/GRUB_GFXMODE/GRUB_GFXPAYLOAD"
else
    cp "$SCRIPT_DIR/grub/tone-anime/theme.txt" \
       "$SCRIPT_DIR/grub/tone-anime/background.jpg" /boot/grub/themes/tone-anime/
    echo "+ cp grub theme files to /boot/grub/themes/tone-anime/"
    cp -n /etc/default/grub /etc/default/grub.tone-bak || true
    sed -i '/^GRUB_THEME=/d; /^GRUB_GFXMODE=/d; /^GRUB_GFXPAYLOAD=/d' /etc/default/grub
    {
        echo 'GRUB_THEME="/boot/grub/themes/tone-anime/theme.txt"'
        echo 'GRUB_GFXMODE=1920x1080'
        echo 'GRUB_GFXPAYLOAD=keep'
    } >> /etc/default/grub
    echo "+ /etc/default/grub updated (backup: grub.tone-bak)"
fi
run grub-mkconfig -o /boot/grub/grub.cfg

echo
if [[ "$DRY_RUN" == "1" ]]; then
    echo "Dry-run OK (nothing written). Install for real with:"
    echo "  sudo bash $SCRIPT_DIR/install.sh"
else
    echo "Done. Reboot (or log out for GDM) to see the new login/boot screens."
    echo "Undo anytime:  sudo bash $SCRIPT_DIR/revert.sh"
fi
