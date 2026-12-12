# Music (локально, не в git)

Сюда кладётся **твоя** локальная библиотека (`~/Music` — симлинк на эту папку).
Аудиофайлы в git не попадают (см. `.gitignore`) — плейлист ниже их только ссылается.

- `Night Owls.m3u` — плейлист из OST «Yofukashi no Uta» (Yoshiaki Dewa)
  и треков Creepy Nuts; пути в нём относительные, работает из любой папки.
- Navidrome слушает эту папку (`~/.config/navidrome/navidrome.toml`),
  слушать — через Feishin (http://127.0.0.1:4533):
  после добавления файлов перезапусти сканер: `systemctl --user restart navidrome`.
