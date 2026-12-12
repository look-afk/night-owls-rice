#!/usr/bin/env bash
# Переприменяет стеклянные стили к расширению Clippy (после обновления расширения).
# Плюс патчит enable()/disable() на идемпотентность (иначе rebase соседних
# расширений оставляет висячий индикатор и Clippy уходит в ERROR до логина).
set -euo pipefail

EXT="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/clipboard-history@alexsaveau.dev"
SRC="$(cd "$(dirname "$0")/.." && pwd)/gnome-shell/clippy-glass.css"
UUID="clipboard-history@alexsaveau.dev"

if [[ ! -d "$EXT" ]]; then
  echo "Clippy не установлен: $EXT" >&2
  exit 1
fi

# --- CSS: (пере)добавляем блок Night Owls в stylesheet.css расширения ---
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
print('stylesheet.css обновлён')
PY

# --- JS: патч идемпотентного enable()/null-safe disable() (если ещё не применён) ---
python3 - "$EXT/extension.js" <<'PY'
import sys

path = sys.argv[1]
js = open(path, encoding='utf-8').read()
marker = 'Night Owls (local): идемпотентный enable'
if marker in js:
    print('extension.js уже пропатчен')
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

    // Night Owls (local): идемпотентный enable. GNOME при «rebasing»
    // соседних расширений может вызвать enable() повторно без disable();
    // старый код падал на конфликте роли, оставлял висячий индикатор
    // в Main.panel.statusArea, и расширение уходило в ERROR до логина.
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
    // Night Owls (local): null-safe — индикатора может не быть,
    // если enable() упал раньше addToStatusArea().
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
    print('extension.js: исходный enable/disable не найден — патч пропущен', file=sys.stderr)
    sys.exit(0)

open(path, 'w', encoding='utf-8').write(js.replace(old, new))
print('extension.js пропатчен (идемпотентный enable)')
PY

# --- Перезагрузка расширения напрямую через org.gnome.Shell (без прокси-сервиса) ---
shell_call() {
    gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell \
        --method "org.gnome.Shell.Extensions.$1" "$UUID" >/dev/null 2>&1 || true
}
ext_state() {
    gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell \
        --method org.gnome.Shell.Extensions.GetExtensionInfo "$UUID" 2>/dev/null \
        | grep -o "'state': <[0-9.]*>" | grep -oE "[0-9.]+" | head -1
}
# Ждём перехода состояния (1=ACTIVE, 2=INACTIVE): обработчики extensionManager
# асинхронны, фиксированный sleep 1 даёт гонку disable/enable.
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
    echo "Готово: Clippy ACTIVE, стили применены."
else
    echo "ВНИМАНИЕ: Clippy в состоянии '${state:-неизвестно}' (1=ACTIVE, 3=ERROR)." >&2
    echo "Если ERROR — один раз выйдите из аккаунта и зайдите снова (GNOME кэширует JS-модули):" >&2
    echo "  патч подхватится при следующем логине, CSS на диске уже обновлён." >&2
fi
