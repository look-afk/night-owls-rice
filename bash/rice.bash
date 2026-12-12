# >>> rice monochrome >>>
# Блок добавляет install.sh в конец ~/.bashrc. Существующий fastfetch-блок
# с картинкой в Kitty (выше) не трогается: он печатается до prompt.
if command -v starship >/dev/null 2>&1; then
  eval "$(starship init bash)"
fi
if command -v eza >/dev/null 2>&1; then
  alias ls='eza --icons=never --color=always'
  alias ll='eza -la --icons=never --color=always'
  alias lt='eza --tree --level=2 --icons=never'
fi
if command -v batcat >/dev/null 2>&1; then
  alias cat='batcat --paging=never --style=plain --theme="ansi-dark"'
elif command -v bat >/dev/null 2>&1; then
  alias cat='bat --paging=never --style=plain --theme="ansi-dark"'
fi
# Монохромные LESS и dircolors-совместимые подсказки
export LESS='-R'
export GREP_COLORS='ms=01;37:mc=01;37:sl=:cx=:fn=37:ln=32:bn=32:se=36'
# logout = сразу выйти из GNOME без подтверждений (заменяет встроенный bash logout;
# закрыть просто терминал — по-прежнему exit). Несохранённое не спросит!
logout() { gnome-session-quit --logout --no-prompt --force; }
# <<< rice monochrome <<<
