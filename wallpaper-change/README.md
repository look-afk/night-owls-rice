# Wallpaper change

Independent project. It is **not called or configured by Snap Telegram**.

Advance a smooth GNOME wallpaper slideshow through `~/.projects/Wallpapers`.

Requirements:

- GNOME (`gsettings`, schema `org.gnome.desktop.background`);
- Python 3.11+;
- system `PyGObject` / `GdkPixbuf` (`gi.repository.GdkPixbuf`);
- readable image files in `~/.projects/Wallpapers`.

Run without installing:

```bash
cd ~/.projects/wallpaper-change
python3 wallpaper_change.py
```

If you install this project in an environment that includes system GI bindings,
you can run:

```bash
wallpaper-change
```

One invocation advances both `picture-uri` and `picture-uri-dark` to the next
supported image, sorted by filename. If no wallpapers are found, it does nothing.
Supported images are determined by GdkPixbuf.

Snap Telegram can independently trigger **Telegram + snap**; it does not read or
require any `SNAP_CHANGE_WALLPAPER` / `SNAP_WALLPAPER_COMMAND` settings.
To connect this project later, call `wallpaper-change` separately; no integration
is required or enabled in Snap Telegram.

## Independent finger-snap trigger

`snap_wallpaper.py` listens to the microphone and runs
`SNAP_WALLPAPER_COMMAND`, defaulting to `~/.local/bin/smooth-wallpaper-slideshow`,
after each detected short percussive transient. It sends nothing to Telegram.

```bash
python3 snap_wallpaper.py
```

Optional settings:

```env
SNAP_THRESHOLD=0.18
SNAP_COOLDOWN=2.0
SNAP_DEBUG=0
AUDIO_DEVICE=
SNAP_WALLPAPER_COMMAND=~/.local/bin/smooth-wallpaper-slideshow
```

A user `systemd` service can be enabled with `snap-wallpaper.service`. The
trigger uses PipeWire `pw-record`; claps, clicks, knocks, and keyboard sounds can
cause false triggers because this is not a trained `Finger snapping` classifier.

## Snap action GUI (Super+Z)

`python3 snap_action_gui.py` (or `~/.local/bin/snap-action-config`) opens a
minimal dark translucent picker bound to `<Super>z`, anchored to the
**bottom-right** corner via wlr-layer-shell when available (`libgtk4-layer-shell0`
+ `gir1.2-gtk4layershell-1.0`); without it GNOME centers the window as usual.
Pressing Super+Z again while it is open closes it; Esc also closes.

GNOME/Mutter does not advertise `wlr-layer-shell` (`is_supported()` is False
on GNOME 50), so on GNOME the launcher (`~/.local/bin/snap-action-config`)
forces `GDK_BACKEND=x11` and the picker moves itself bottom-right via
`XMoveWindow` (libX11) — verified with `xwininfo` (window ends at
`monitor_workarea_right-14px`). As a second path for native-Wayland launches,
the tiny `snap-corner@local` shell extension (`gnome-extension/snap-corner@local/`,
installed to `~/.local/share/gnome-shell/extensions/`, seeded in
`org.gnome.shell enabled-extensions`) moves the picker (title "Snap" /
app id `local.look.SnapAction`) itself; the same logic is duplicated in the
already-enabled `static-workspaces@local` extension. New extension code only
loads at the next login (the shell caches modules/`ExtensionInfo` per
session), which is why the XWayland path is the default on GNOME;
layer-shell still wins on wlroots compositors that support it.

Choose what a snap runs:

1. **Do nothing** — snap is ignored;
2. **Change wallpaper** — `~/.local/bin/smooth-wallpaper-slideshow` (default);
3. **Shut down all PCs** — sends `/broadcast shutdown 0` to `@pcrc1224_bot`
   via `snap_broadcast.py`, reusing the `~/snap-telegram` Telethon session
   and `.env` (`TELEGRAM_RECIPIENT`/`TELEGRAM_MESSAGE`). Check it safely with
   `~/snap-telegram/.venv/bin/python snap_broadcast.py --dry-run` (connects
   and resolves the bot, sends nothing);
4. **Shut down this PC** — GNOME SessionManager `Shutdown` (cancelable
   dialog), falling back to `systemctl poweroff`;
5. **Setup** — `snap_setup.py` opens VS Code, Firefox tabs
   (`https://lms.yandex.ru/courses/1569/groups/57753` and
   `https://excalidraw.com`) and Feishin (`flatpak run org.jeffvli.feishin`),
   all detached. It is idempotent: a running VS Code/Feishin is not relaunched,
   and if Firefox is already open only the tabs missing from its
   sessionstore are opened (existing window, no duplicates); if Firefox is
   closed it gets a new window with both tabs. `snap_setup.py --dry-run`
   prints the plan against the current state without launching anything;
Freezing is **not** a snap mode anymore (the old #6 was removed). Use the
standalone freeze button under the options: it freezes/unfreezes
immediately, without a snap. Pausing stops `smooth-wallpaper-slideshow.timer`
for the session and sets `~/.config/wallpaper-change/wallpaper-paused.json`
(`{"paused": true}`), which the wallpaper scripts check — the *automatic*
advance is a no-op while paused, and the flag persists across reboots until
toggled off (`python3 wallpaper_pause.py status` prints `paused`/`running`).
One exception, by design: a **manual snap in mode 2 still changes the
wallpaper once while frozen** — the snap daemon marks the run forced
(`RICE_WALLPAPER_FORCE=1`; the bw script also accepts `--force`), the timer
stays stopped, and nothing changes automatically afterwards until unfreezed.

At the bottom the picker shows the live microphone peak level against the
snap trigger threshold (`SNAP_THRESHOLD` of `snap-wallpaper.service`,
default 0.18): the GUI taps the same `pw-record` stream as the daemon and
turns red above "peak >= threshold".

Note the snap detector is a percussive-transient heuristic: claps/keyboard
hits can also trigger it, so a shutdown preset fires on those too.

The choice is stored in `~/.config/wallpaper-change/snap-action.json` via the
shared `snap_action_config.py`. `snap_wallpaper.py` re-reads it on every snap,
so changes apply live without restarting the service. Precedence:
config file > `SNAP_WALLPAPER_COMMAND` env > default wallpaper command.

## Settings page (Super+Z ⚙) and tone synced to the wallpaper

The ⚙ button (top-right of the picker, next to ×) switches to a separate
settings page — snap options 1–5 and the level meter are not shown there;
**← Back** (or ⚙ again) returns. The page holds:

- **Wallpapers (Ricing)** — the rice-wallpaper modes (Static / Video (Hanabi) /
  Slideshow+snap), the video-sound toggle and "next wallpaper" buttons, all
  via the `rice-wallpaper-engine` CLI (`~/.projects/ricing/scripts/wallpaper-engine.py`).
  The former standalone `rice-wallpaper-engine@local` GNOME extension was
  removed as a duplicate claimant of the same Super+Z key; its CLI is what
  the buttons call. Choosing Slideshow here also clears the freeze flag so
  the timer it starts actually advances wallpapers;
- **Slideshow interval** — custom seconds, rewritten into
  `smooth-wallpaper-slideshow.timer` (On*Sec), then `daemon-reload` and a
  timer restart when active (default 15);
- **Snap threshold** — custom `SNAP_THRESHOLD`, rewritten into
  `snap-wallpaper.service` (`Environment=`), then `daemon-reload` and a
  service restart when active (default 0.18);
- **Tone matched to wallpaper** — four independent toggles, stored in
  `~/.config/wallpaper-change/tone-sync.json` and applied immediately by
  `tone_sync.py`:

- **System color** — GNOME `accent-color` becomes the nearest standard
  accent to the current wallpaper's dominant colour (off → back to `blue`);
- **Browser** — a marked block in Firefox's `userChrome.css` (snap profile
  under `~/snap/firefox/...`) plus the `user.js` stylesheet pref; needs a
  Firefox restart to take effect;
- **VS Code** — managed keys in `workbench.colorCustomizations` of
  `~/.config/Code/User/settings.json` (backup at `*.tone-sync.bak`, other
  settings preserved; applies live);
- **Lock screen** — lock-screen picture
  (`org.gnome.desktop.screensaver picture-uri`) follows the wallpaper; the
  previous picture is remembered in `lockscreen-prev.txt` and restored
  when the toggle is switched off.

All four default to on. `wallpaper_change.py` runs `tone_sync.py apply`
after each advance, so colours follow the slideshow (and stay put while
the wallpaper is frozen). `python3 tone_sync.py status` shows the current
wallpaper, dominant colour and toggles.

## Login/boot theme kit (`~/.projects/login-theme/`)

Prepared (not installed — needs one interactive `sudo` run by the user):
`sudo bash ~/.projects/login-theme/install.sh` sets the GDM login wallpaper (via
`~/set-gdm-wallpaper.sh`, B&W Death Note), a Plymouth boot splash
(spinner-based `tone-anime` with a B&W Chainsaw Man watermark on black)
and a minimal GRUB theme (Death Note background, plain boot menu).
`--dry-run` previews every step. `sudo bash ~/.projects/login-theme/revert.sh`
restores the previous Plymouth default (recorded in
`plymouth-default.txt`, currently `bgrt`), `/etc/default/grub` (backup
`grub.tone-bak`) and the stock GDM wallpaper. Sudo is only needed for
these one-time installs (and again only if a major Ubuntu update
overwrites the theme files or the pictures are changed).

## Fonts and panel widgets

- Fonts: **Inter** (UI/document) + **JetBrains Mono** (monospace), installed
  user-locally under `~/.local/share/fonts/` and set via `gsettings`
  (`org.gnome.desktop.interface font-name/document-font-name/
  monospace-font-name`).
- Panel widgets: **Vitals** (`Vitals@CoreCoding.com`) and **Media Controls**
  (`media-controller@naimur`) installed user-locally from
  extensions.gnome.org (GNOME 50 builds) and added to `enabled-extensions`.
  New extensions only load at the next login (the shell caches its
  extension list per session). They are the panel-native "widgets"
  (top bar); a floating desktop window widget was tried and removed.
