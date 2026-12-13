# >>> rice monochrome >>>
# This block is added by install.sh at the end of ~/.bashrc. The existing fastfetch
# block with the Kitty picture (above) is left untouched: it prints before the prompt.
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
# Monochrome LESS and dircolors-compatible hints
export LESS='-R'
export GREP_COLORS='ms=01;37:mc=01;37:sl=:cx=:fn=37:ln=32:bn=32:se=36'
# logout = quit GNOME immediately without prompts (replaces the built-in bash logout;
# closing just the terminal is still exit). Unsaved work will not be asked about!
logout() { gnome-session-quit --logout --no-prompt --force; }
# <<< rice monochrome <<<
