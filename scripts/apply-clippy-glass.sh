#!/usr/bin/env bash
# Re-applies the glass styles to the Clippy extension (after an extension update).
# Plus patches enable()/disable() for idempotency (otherwise a rebase of neighboring
# extensions leaves a dangling indicator and Clippy goes into ERROR until login).
set -euo pipefail

EXT="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/clipboard-history@alexsaveau.dev"
SRC="$(cd "$(dirname "$0")/.." && pwd)/gnome-shell/clippy-glass.css"
UUID="clipboard-history@alexsaveau.dev"

if [[ ! -d "$EXT" ]]; then
  echo "Clippy is not installed: $EXT" >&2
  exit 1
fi

# --- CSS: (re)add the Night Owls block to the extension's stylesheet.css ---
python3 - "$EXT/stylesheet.css" "$SRC" <<'PY'
import sys

target, source = sys.argv[1], sys.argv[2]
css = open(target, encoding='utf-8').read()
marker = '/* === Night Owls glass overrides (local) ==='
idx = css.find(marker)
if idx != -1:
    css = css[:idx].rstrip() + '\n\n'
else:
    css = css.rstrip() + '\n\n'
css += open(source, encoding='utf-8').read()
open(target, 'w', encoding='utf-8').write(css)
print('stylesheet.css updated')
PY

# --- JS: patch for idempotent enable()/null-safe disable() (if not applied yet) ---
python3 - "$EXT/extension.js" <<'PY'
import sys

path = sys.argv[1]
js = open(path, encoding='utf-8').read()
marker = 'Night Owls (local): idempotent enable'
if marker in js:
    print('extension.js already patched')
    sys.exit(0)

old = """export default class ClipboardHistoryExtension extends Extension {
  enable() {
    this.indicatorName = `${this.metadata.name} Indicator`;

    Store.init(this.uuid);

    this.clipboardIndicator = new ClipboardIndicatorObj(this);
    Main.panel.addToStatusArea(this.indicatorName, this.clipboardIndicator, 1);
  }

  disable() {
    this.clipboardIndicator.destroy();
    this.clipboardIndicator = undefined;

    Store.destroy();
  }
}"""

new = """export default class ClipboardHistoryExtension extends Extension {
  enable() {
    this.indicatorName = `${this.metadata.name} Indicator`;

    // Night Owls (local): idempotent enable. GNOME may, when "rebasing"
    // neighboring extensions, call enable() again without disable();
    // the old code crashed on the role conflict, left a dangling indicator
    // in Main.panel.statusArea, and the extension went into ERROR until login.
    if (this.clipboardIndicator) {
      try { this.clipboardIndicator.destroy(); } catch (_e) {}
      this.clipboardIndicator = undefined;
    }
    const stale = Main.panel.statusArea[this.indicatorName];
    if (stale) {
      try { stale.destroy(); } catch (_e) {}
      delete Main.panel.statusArea[this.indicatorName];
    }

    Store.init(this.uuid);

    this.clipboardIndicator = new ClipboardIndicatorObj(this);
    try {
      Main.panel.addToStatusArea(this.indicatorName, this.clipboardIndicator, 1);
    } catch (e) {
      try { this.clipboardIndicator.destroy(); } catch (_e) {}
      this.clipboardIndicator = undefined;
      delete Main.panel.statusArea[this.indicatorName];
      throw e;
    }
  }

  disable() {
    // Night Owls (local): null-safe — the indicator may not exist
    // if enable() crashed before addToStatusArea().
    if (this.clipboardIndicator) {
      try { this.clipboardIndicator.destroy(); } catch (_e) {}
      this.clipboardIndicator = undefined;
    }
    if (this.indicatorName)
      delete Main.panel.statusArea[this.indicatorName];

    try { Store.destroy(); } catch (_e) {}
  }
}"""

if old not in js:
    print('extension.js: original enable/disable not found — patch skipped', file=sys.stderr)
    sys.exit(0)

open(path, 'w', encoding='utf-8').write(js.replace(old, new))
print('extension.js patched (idempotent enable)')
PY

# --- Reload the extension directly via org.gnome.Shell (no proxy service) ---
shell_call() {
    gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell \
        --method "org.gnome.Shell.Extensions.$1" "$UUID" >/dev/null 2>&1 || true
}
ext_state() {
    gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell \
        --method org.gnome.Shell.Extensions.GetExtensionInfo "$UUID" 2>/dev/null \
        | grep -o "'state': <[0-9.]*>" | grep -oE "[0-9.]+" | head -1
}
# Wait for the state transition (1=ACTIVE, 2=INACTIVE): extensionManager handlers
# are async, a fixed sleep 1 races disable/enable.
wait_state() {
    local want="$1" tries=0 state=""
    while (( tries < 20 )); do
        state="$(ext_state || true)"
        [[ "$state" == "$want" ]] && return 0
        sleep 0.5
        tries=$((tries + 1))
    done
    return 1
}

shell_call DisableExtension
wait_state 2.0 || true
shell_call EnableExtension
wait_state 1.0 || true

state="$(ext_state || true)"
if [[ "$state" == "1.0" || "$state" == "1" ]]; then
    echo "Done: Clippy ACTIVE, styles applied."
else
    echo "WARNING: Clippy is in state '${state:-unknown}' (1=ACTIVE, 3=ERROR)." >&2
    echo "If ERROR — log out and log back in once (GNOME caches JS modules):" >&2
    echo "  the patch will load on next login, CSS on disk is already updated." >&2
fi
