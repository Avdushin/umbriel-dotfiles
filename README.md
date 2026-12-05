# Umbriel + Noctalia

![Рабочий стол Umbriel + Noctalia](imgs/demo.jpg)

Конфигурация рабочего стола для Arch Linux: scrolling tiling, панели Noctalia, Ghostty и Luciole.

## Установка

На установленном Arch Linux с рабочей сетью, от обычного пользователя:

```bash
sudo pacman -Syu --needed git base-devel
git clone https://github.com/Avdushin/umbriel-dotfiles.git && cd umbriel-dotfiles
bash install.sh
```

Запуск из TTY: `start-umbriel`.

- `bash install.sh --apps` добавит Discord, Telegram, Spotify, Calcurse, Neovim, Fastfetch и Cava.
- `bash install.sh --three-monitors` применит исходную раскладку DP-1 / DP-2 / HDMI-A-1. Для остальных мониторов достаточно обычной установки.
- `bash install.sh --plan` покажет список пакетов без изменений.

**Super+Enter** — терминал, **Super+D** — лаунчер, **Super+E** — файлы, **Super+S** — скриншот, **Super+H/J/K/L** — фокус, **Super+P** — панель, **Super+V** — следующий вертикальный сплит.

Корзина: двойной левый клик очищает её, правый открывает. Календарь и Bluetooth подключаются в настройках. Существующие конфиги установщик не перезаписывает. Перед сборкой AUR-пакетов проверь PKGBUILD. Сетевой виджет использует NetworkManager.
