#!/usr/bin/env bash
# Set the GDM login-screen (after Log Out) wallpaper on Ubuntu 26.04 / GNOME 50.
# Usage:
#   sudo /home/look/set-gdm-wallpaper.sh /home/look/Wallpapers/swordgirl.png
#   /home/look/set-gdm-wallpaper.sh /home/look/Wallpapers/swordgirl.png --dry-run
set -euo pipefail

SRC="${1:-}"
DRY_RUN=0
[[ "${2:-}" == "--dry-run" ]] && DRY_RUN=1

if [[ -z "$SRC" ]]; then
    orig_user="${SUDO_USER:-look}"
    orig_home="$(getent passwd "$orig_user" | cut -d: -f6)"
    SRC="$orig_home/ricing/wallpapers/swordgirl.png"
fi

if [[ ! -f "$SRC" ]]; then
    echo "ERROR: source file not found: $SRC" >&2
    exit 1
fi

# Determine a correct extension from content (swordgirl.png is actually JPEG).
MIME="$(file --mime-type -b "$SRC")"
case "$MIME" in
    image/jpeg) EXT="jpg" ;;
    image/png)  EXT="png" ;;
    image/webp) EXT="webp" ;;
    *) echo "ERROR: unsupported image type '$MIME' ($SRC)" >&2; exit 1 ;;
esac

DEST="/usr/share/backgrounds/custom-login-wallpaper.${EXT}"
URI="file://${DEST}"
GDM_DCONF="/usr/share/gdm/dconf/99-custom-wallpaper"
SCHEMA_OVERRIDE="/usr/share/glib-2.0/schemas/99-gdm-wallpaper.gschema.override"

gdm_dconf_content="[org/gnome/desktop/background]
picture-uri='${URI}'
picture-uri-dark='${URI}'
picture-options='zoom'

[com/ubuntu/login-screen]
background-picture-uri='${URI}'
background-size='cover'
"

schema_content="[org.gnome.desktop.background:GNOME-Greeter]
picture-uri = '${URI}'
picture-uri-dark = '${URI}'
"

if [[ "$DRY_RUN" == "1" ]]; then
    echo "Source:  $SRC ($MIME)"
    echo "Dest:    $DEST"
    echo "--- $GDM_DCONF ---"
    printf '%s\n' "$gdm_dconf_content"
    echo "--- $SCHEMA_OVERRIDE ---"
    printf '%s\n' "$schema_content"
    echo "Dry-run OK (nothing written)."
    exit 0
fi

if [[ "${EUID}" -ne 0 ]]; then
    echo "Run with sudo:"
    echo "  sudo $0 $SRC"
    exit 1
fi

# 1) Copy image where the gdm/greeter user can read it.
#    (It cannot read ~/Wallpapers: /home/look is 750.)
install -m 0644 -o root -g root "$SRC" "$DEST"
echo "Installed: $DEST"

# 2) Greeter dconf (compiled by /usr/share/gdm/generate-config on GDM start).
# NOTE: printf+redirect instead of `install /dev/stdin` — the latter fails
# under pkexec / non-tty stdin with "No such file or directory".
install -d "$(dirname "$GDM_DCONF")"
printf '%s' "$gdm_dconf_content" > "$GDM_DCONF"
chmod 0644 "$GDM_DCONF"
echo "Wrote: $GDM_DCONF"

# 3) Ubuntu GSettings override for the GNOME-Greeter path (fallback/default).
printf '%s' "$schema_content" > "$SCHEMA_OVERRIDE"
chmod 0644 "$SCHEMA_OVERRIDE"
glib-compile-schemas /usr/share/glib-2.0/schemas
echo "Wrote: $SCHEMA_OVERRIDE (schemas recompiled)"

# 4) Regenerate /var/lib/gdm3/greeter-dconf-defaults from /usr/share/gdm/dconf/.
/usr/share/gdm/generate-config
echo "Regenerated greeter dconf."

echo
echo "Done. Log out (or reboot) — the new wallpaper will appear on the login screen."
echo "Note: GNOME applies its standard blur/darkening to the login background."
