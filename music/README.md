# Music (local, not in git)

Your **local** library goes here (`~/Music` is a symlink to this folder).
Audio files are not committed (see `.gitignore`) — the playlist below only references them.

- `Night Owls.m3u` — a playlist of "Yofukashi no Uta" OST (Yoshiaki Dewa)
  and Creepy Nuts tracks; paths in it are relative, so it works from any folder.
- Navidrome reads this folder (`~/.config/navidrome/navidrome.toml`),
  and you listen via Feishin (http://127.0.0.1:4533):
  after adding files, restart the scanner: `systemctl --user restart navidrome`.
