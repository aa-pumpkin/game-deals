# Раздачи и цены

Приложение для компьютера: следит за бесплатными раздачами игр в Steam, Epic Games Store и GOG, сравнивает цены Steam в разных регионах и присылает уведомление, когда появляется что-то новое. Работает на Windows, macOS и Linux, интерфейс на русском и английском.

[English version](README.md)

| Бесплатно | Steam цены |
|---|---|
| ![Раздачи](screenshots/free-ru.png) | ![Вишлист Steam с ценами по регионам](screenshots/steam-ru.png) |

## Возможности

**Бесплатно**
- Текущие раздачи Steam, Epic Games Store и GOG (через GamerPower), по желанию itch.io, IndieGala и другие
- «Скоро в Epic Games»: будущие бесплатные игры Epic
- Клик по раздаче показывает скриншоты, описание и отзывы Steam
- ✓ убирает уже забранное из списка

**Steam цены**
- Поиск по Steam и цены в 🇩🇪 Германии, 🇰🇿 Казахстане и 🇷🇺 России с пересчётом по курсу ЦБ
- Самый дешёвый регион подсвечивается
- Объединённый вишлист нескольких аккаунтов, сортировка и фильтр «Со скидкой»

**Уведомления**
- Новая раздача в выбранных магазинах
- Скидка на игру из вишлиста появилась или выросла
- Когда окно закрыто, проверка идёт в фоне раз в час и при входе в систему (отключается в настройках)

## Скачать

| Система | Файл |
|---|---|
| Windows 10/11 | [GameDeals-windows-x64-setup.exe](https://github.com/aa-pumpkin/game-deals/releases/latest/download/GameDeals-windows-x64-setup.exe) · [портативная версия](https://github.com/aa-pumpkin/game-deals/releases/latest/download/GameDeals-windows-x64-portable.zip) |
| macOS 12+, Apple Silicon | [GameDeals-macos-arm64.dmg](https://github.com/aa-pumpkin/game-deals/releases/latest/download/GameDeals-macos-arm64.dmg) |
| macOS 12+, Intel | [GameDeals-macos-x86_64.dmg](https://github.com/aa-pumpkin/game-deals/releases/latest/download/GameDeals-macos-x86_64.dmg) |
| Linux | из исходников, см. ниже |

Все версии: [Releases](https://github.com/aa-pumpkin/game-deals/releases).

### Windows

Запустите установщик. Права администратора не нужны, программа ставится только для текущего пользователя.

Программа не подписана, поэтому SmartScreen может показать «Система Windows защитила ваш компьютер». Нажмите **Подробнее → Выполнить в любом случае**.

Портативная версия работает без установки: распакуйте zip и запустите `GameDeals.exe`. Уведомления тогда приходят от имени «Windows PowerShell», а не программы.

### macOS

Откройте `.dmg` и перетащите **Game Deals** в **Программы**.

Программа не подписана сертификатом разработчика Apple, поэтому при первом запуске macOS сообщит, что не может проверить разработчика. Откройте **Системные настройки → Конфиденциальность и безопасность**, пролистайте вниз и нажмите **Всё равно открыть**. Или один раз выполните в Терминале:

```sh
xattr -dr com.apple.quarantine "/Applications/Game Deals.app"
```

Фоновая проверка включается в Настройках → Общие → «Проверять в фоне». Чтобы по клику на уведомление открывалась страница игры, поставьте [terminal-notifier](https://github.com/julienXX/terminal-notifier) (`brew install terminal-notifier`). Без него уведомления приходят, но клик по ним ничего не делает.

### Linux

Нужны Python 3.10+, GTK 4.12+, libadwaita 1.7+, PyGObject, requests и libnotify:

```sh
# Arch Linux
sudo pacman -S python-gobject gtk4 libadwaita python-requests libnotify
# Fedora 42+
sudo dnf install python3-gobject gtk4 libadwaita python3-requests libnotify
# Debian 13 / Ubuntu 25.04+
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 python3-requests libnotify-bin
```

```sh
git clone https://github.com/aa-pumpkin/game-deals.git
cd game-deals
./install.sh                  # команда game-deals, ярлык в меню, иконка и фоновая проверка (systemd-таймер)
./install.sh --no-background  # то же без фоновой проверки
./install.sh --uninstall
```

Программа запускается из скачанной папки, для обновления достаточно `git pull`. Без установки: `python3 -m game_deals`.

## Использование

- Для вишлиста добавьте ссылку на профиль Steam в Настройках → Steam. Профиль и вишлист должны быть открытыми.
- Горячие клавиши: Ctrl+R обновить, Ctrl+F поиск, Ctrl+, настройки, Ctrl+W закрыть.
- Командная строка: `game-deals --check` делает одну проверку и присылает уведомления, `game-deals --background on|off|status` управляет фоновой проверкой, `game-deals --version` показывает версию.

Где лежат настройки и кэш:

| Система | Настройки | Кэш |
|---|---|---|
| Windows | `%APPDATA%\GameDeals` | `%LOCALAPPDATA%\GameDeals\Cache` |
| macOS | `~/Library/Application Support/GameDeals` | `~/Library/Caches/GameDeals` |
| Linux | `~/.config/game-deals` | `~/.cache/game-deals` |

## Сборка

Версии для Windows и macOS собирает [GitHub Actions](.github/workflows/build.yml) с помощью PyInstaller (`packaging/game-deals.spec`): на Windows через MSYS2 с установщиком Inno Setup, на macOS с GTK из Homebrew. Тег `v*` выкладывает релиз.

Код:

- `game_deals/api.py`: сеть (магазин и вишлисты Steam, курсы ЦБ, раздачи GamerPower и Epic)
- `game_deals/notify.py`: уведомления и фоновая проверка
- `game_deals/background.py`: расписание проверки (systemd, Планировщик заданий, launchd)
- `game_deals/app.py`: окно
- `game_deals/i18n.py`: английский перевод

## Источники данных

API [GamerPower](https://www.gamerpower.com/), Epic Games Store, Steam Store API, курсы [ЦБ РФ](https://www.cbr.ru/). Проект неофициальный и не связан с Valve, Epic Games, GOG и GamerPower.

## Лицензия

[MIT](LICENSE)
