<div align="center">

# Night Owls Rice

**Строгий чёрно-белый GNOME на Ubuntu 26.04** — стекло, монохромные обои, видео-фон Hanabi, смена обоев по хлопку, музыка из «Yofukashi no Uta».

[![GNOME](https://img.shields.io/badge/GNOME-50-111111?style=flat-square&logo=gnome)](https://www.gnome.org/)
[![Wayland](https://img.shields.io/badge/Wayland-native-111111?style=flat-square)](https://wayland.freedesktop.org/)
[![License](https://img.shields.io/badge/License-MIT-111111?style=flat-square)](LICENSE)
[![Shell](https://img.shields.io/badge/Shell-Bash%20%7C%20Python-111111?style=flat-square)](#)

<!-- TODO: screenshot — положите снимок рабочего стола в docs/screenshot.png и раскомментируйте строку ниже -->
<!-- ![Night Owls](docs/screenshot.png) -->

</div>

> Только чёрный, белый и серый. Никаких цветных акцентов: выбранное — белым по чёрному, окна и меню — тёмное стекло, обои — монохром.

---

## Что внутри

| Блок | Что делает |
|---|---|
| **Стеклянный интерфейс** | Полупрозрачные GTK-окна и диалоги (`gtk/gtk.css`), меню рабочего стола, поповеры GNOME Shell и модальные диалоги (`gnome-shell/clippy-glass.css`). Blur my Shell размывает **неактивные** окна и меню (активное окно остаётся плотным — иначе текст сливается с обоями). |
| **Плотная верхняя панель** | Убраны «гига-пробелы» Yaru: у индикаторов компактные отступы, Vitals держит свою стоковую геометрию (11 px между датчиками, иконки в GNOME-стиле — `icon-style=1`). |
| **Обои: 3 режима** | Статика / видео (Hanabi) / ч/б слайдшоу каждые 15 сек + смена по хлопку. Переключение — `Super+Z` (snap GUI) или CLI `rice-wallpaper-engine`. Там же — слайдер прозрачности сетки тона на обоях (0 — сетки нет, 100 — как в оригинале) и слайдер прозрачности затемнения (0 — как сейчас, 100 — светлая картинка). |
| **Snap по хлопку** | Демон `wallpaper-change/` слушает хлопок/снап и меняет обои; настройки — окно «Щелчок» по `Super+Z`, раздел «Обои (Ricing)`. |
| **Буфер обмена** | Clippy вместо CopyQ: история, поиск, `Super+V`, приватный режим `Super+Shift+P`. |
| **Музыка** | Navidrome + Feishin, плейлист **Night Owls**: OST «Yofukashi no Uta» (Yoshiaki Dewa, 49 треков) + Creepy Nuts. |
| **Экран не гаснет** | Caffeine в топбаре. |
| **Hyprland (опционально)** | Полные конфиги монохромного Hyprland лежат рядом; основная сессия — GNOME. |

---

## Быстрый старт

> Репозиторий рассчитан на клон в `~/ricing` — симлинки и скрипты ссылаются на эту папку.

```bash
git clone https://github.com/look-afk/night-owls-rice.git ~/ricing
cd ~/ricing
./install.sh            # пакеты (sudo) + конфиги + GNOME + расширения + обои
./install.sh --skip-apt # без sudo: только конфиги и GNOME (пакеты и EGO-расширения пропустить)
```

`install.sh` ничего не затирает молча: заменяемые конфиги сначала копируются
в `backup/<дата-время>/`, откат — `./uninstall.sh`.

После установки **выйди из аккаунта и зайди снова**: новые локальные расширения
GNOME на Wayland подхватывает только при входе. Дальше:

1. `Super+Z` → ⚙ → «Обои (Ricing)» — выбрать режим обоев (по умолчанию статика, видео без звука).
2. Положи свои картинки в `wallpapers/1-slideshow/`, видео — в `wallpapers/2-video/`, музыку — в `music/` (файлы не в git, см. ниже).
3. Слайдшоу по таймеру включается отдельно: `systemctl --user enable --now smooth-wallpaper-slideshow.timer` (по умолчанию выключено — безопасный старт).

### ⚠️ Про звук Hanabi

Видео-фон по умолчанию **без звука** (`video_muted: true`). Однажды включение звука Hanabi уронило сессию с выходом из аккаунта — перед тумблером звука в `Super+Z` сохрани работу.

---

## Структура

```
ricing/
├── install.sh / uninstall.sh / apply-gnome.sh
├── gtk/gtk.css                  # белый акцент + стеклянные окна/диалоги/меню GTK3/4
├── gnome-shell/clippy-glass.css # стекло Shell-поповеров и модальных диалогов + панель (применяется в Clippy)
├── hypr/ waybar/ wofi/ mako/    # Hyprland-окружение (опционально)
├── kitty/ alacritty/ fastfetch/ btop/ starship/ bash/
├── scripts/
│   ├── wallpaper-engine.py      # 3 режима обоев (CLI: rice-wallpaper-engine)
│   ├── wallpaper-bw.py          # картинка → ч/б копия в bw/
│   ├── snap-wallpaper-bw.py     # следующая картинка очереди (таймер/снап)
│   ├── smooth-wallpaper-slideshow
│   ├── make-video-wallpaper.py  # видео-луп из картинки (зум, --bw)
│   ├── screenshot.sh            # grim+slurp → ~/Pictures/Screenshots
│   ├── apply-clippy-glass.sh    # вернуть стекло + патч Clippy после его обновления
│   └── set-gdm-wallpaper.sh     # обои экрана входа GDM
├── systemd/                     # smooth-wallpaper-slideshow.{service,timer}, snap-wallpaper.service
├── wallpaper-change/            # демон снапа: snap_wallpaper.py, GUI «Щелчок» (Super+Z), tone_sync, пауза
├── extensions/                  # локальные GNOME-расширения (исходники)
│   ├── static-workspaces@local/ #   ставится и включается install.sh
│   ├── snap-corner@local/       #   пикер снапа в правый нижний угол (опционально)
│   └── rice-wallpaper-engine@local/ # альтернативное меню Super+Z (НЕ включается по умолчанию — дубль GUI снапа)
├── wallpapers/                  # коллекция обоев в git (1-slideshow/ 2-video/ 3-static/; bw/ — кэш, не в git)
├── music/                       # медиа локально (не в git): библиотека + Night Owls.m3u
├── login-theme/                 # Plymouth + GRUB «tone-anime»
└── config/rice-wallpaper/state.json  # шаблон состояния движка обоев
```

`~/Wallpapers`, `~/Music`, `~/wallpaper-change` и `~/login-theme` — симлинки на папки выше: живые пути скриптов и сервисов не меняются.

---

## Медиа не в git

Обои коллекцией лежат в репозитории (`wallpapers/`, ~43 МБ; папка `bw/` — генерируемый кэш, в git не входит). Музыка — **твои локальные файлы** и в репозиторий не попадает (`.gitignore`): 411 МБ OST одним архивом GitHub не переживёт, да и копирайт. На месте только плейлист `music/Night Owls.m3u` (относительные пути) и инструкции в `wallpapers/README.md` / `music/README.md`.

- **Обои:** свои картинки — в `wallpapers/1-slideshow/` (ротация), `3-static/` (статика), видео — в `2-video/`. Ч/б копии генерируются в `bw/` автоматически.
- **Музыка:** библиотека — в `music/`, Navidrome слушает `~/Music` (тот же симлинк), слушать — Feishin (http://127.0.0.1:4533). После добавления файлов: `systemctl --user restart navidrome`.

## Расширения GNOME

Ставятся `install.sh` с EGO (best effort, без сети — с предупреждением) либо вручную с [extensions.gnome.org](https://extensions.gnome.org):

| Что | UUID | Зачем |
|---|---|---|
| Blur my Shell | `blur-my-shell@aunetx` | блюр поповеров и неактивных окон |
| Vitals | `Vitals@CoreCoding.com` | датчики в панели (иконки: GNOME-стиль) |
| Clippy | `clipboard-history@alexsaveau.dev` | история буфера; сюда же инжектится `clippy-glass.css` |
| Caffeine | `caffeine@patapon.info` | не даёт экрану гаснуть |
| Hanabi | `hanabi-extension@jeffshee.github.io` | видео-обои (звук по умолчанию выключен) |
| DING / Tiling Assistant / Ubuntu Dock | системные (Ubuntu) | иконки рабочего стола, тайлинг, док |

Локальные (`extensions/`) кладёт `install.sh` сам:
**static-workspaces** включается, **snap-corner** и **rice-wallpaper-engine** остаются выключенными (второй конфликтует клавишей `Super+Z` с GUI снапа — это осознанный дубль на выбор).

После обновления Clippy вернуть стекло и патч идемпотентности:

```bash
~/ricing/scripts/apply-clippy-glass.sh
```

## Горячие клавиши

**GNOME**

| Клавиши | Что |
|---|---|
| `Super+Z` | «Щелчок»: настройки снапа + режимы обоев (Статик/Видео/Слайдшоу+снап, звук видео, «следующие обои») |
| `Super+V` | История буфера (Clippy) |
| `Super+Shift+P` | Приватный режим Clippy |

**Hyprland** (если используешь вторую сессию): `Super+Q` Kitty · `Super+D` wofi · `Super+L` лок · `Super+1..0` воркспейсы · `Super+Shift+S` скриншот · `Super+Shift+W` случайные ч/б обои · `Super+Shift+M/Q` выход. Полный список — в `hypr/hyprland.conf`.

CLI обоев в любом случае:

```bash
rice-wallpaper-engine status
rice-wallpaper-engine set-mode static|video|slideshow
rice-wallpaper-engine set-dim 0..100      # убрать затемнение обоев (тот же слайдер — в Super+Z)
rice-wallpaper-engine set-grid 0..100   # сглаживание сетки тона: 100 — сетки нет (слайдер в Super+Z показывает прозрачность: 0 — нет, 100 — оригинал)
rice-wallpaper-engine sound on|off|toggle   # осторожно со звуком Hanabi
rice-wallpaper-engine next
```

## Если что-то пошло не так

- **Clippy (или другое расширение) в ERROR после перезагрузки расширений** — перезайди в аккаунт. Не «чинить» дёрганьем `disable-extension-version-validation`: перезагрузка всех расширений живьём гоняет гонки disable/enable и может временно уронить соседей (проверено на практике). Патч в `apply-clippy-glass.sh` делает `enable()` Clippy идемпотентным, но подхватывается он только при входе.
- **После падения шелла пропали ВСЕ расширения** —
  `gsettings set org.gnome.shell disable-user-extensions false` (маркер `/run/user/1000/gnome-shell-disable-extensions` после краша).
- **Новое расширение не видно без перезахода** — норма для Wayland у локально распакованных; с EGO ставь через D-Bus `InstallRemoteExtension <uuid>` — применится сразу.
- **Стекло пропало после обновления Clippy** — `./scripts/apply-clippy-glass.sh`.
- **Видеообои со звуком** — см. предупреждение выше; перед включением сохрани работу.

## Откат

```bash
./uninstall.sh   # последний бэкап из backup/<дата-время>/ + стоковый Yaru в GNOME
```

Пакеты не удаляются (безопасно) — при желании: `sudo apt remove hyprland`.

## Лицензия

MIT — см. [LICENSE](LICENSE). Свои медиа (музыка/обои) в репозиторий не входят.
