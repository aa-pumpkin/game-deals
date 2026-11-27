# Раздачи и цены

Небольшое приложение для Linux на GTK4 / libadwaita: следит за бесплатными раздачами игр и ценами Steam в нескольких регионах.

[English version](README.md)

| Бесплатно | Steam цены |
|---|---|
| ![Раздачи](screenshots/free.png) | ![Вишлист Steam с ценами по регионам](screenshots/steam.png) |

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
- Клик по уведомлению открывает страницу игры
- Пока окно закрыто, проверяет systemd-таймер: раз в час и сразу после входа в систему

Горячие клавиши: Ctrl+R обновить, Ctrl+F поиск, Ctrl+W закрыть.

## Зависимости

Python 3.10+, GTK 4.12+, libadwaita 1.7+, PyGObject, requests, libnotify (`notify-send`).

```sh
# Arch Linux
sudo pacman -S python-gobject gtk4 libadwaita python-requests libnotify
# Fedora
sudo dnf install python3-gobject gtk4 libadwaita python3-requests libnotify
# Debian 13 / Ubuntu 25.04+
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 python3-requests libnotify-bin
```

## Установка

```sh
git clone https://github.com/aa-pumpkin/game-deals.git
cd game-deals
./install.sh            # команда game-deals, ярлык в меню и таймер проверки
./install.sh --no-timer # то же без фоновых уведомлений
./install.sh --uninstall
```

Программа запускается из скачанной папки, для обновления достаточно `git pull`. Без установки: `python3 -m game_deals`.

Для вишлиста добавьте ссылку на профиль Steam в настройках. Профиль и вишлист должны быть открытыми.

## Файлы

- Настройки: `~/.config/game-deals/settings.json`
- Кэш, картинки, история уведомлений: `~/.cache/game-deals/`
- Фоновая проверка: `game-deals --check` (`systemd/game-deals-check.{service,timer}`)

Если есть цвета [DankMaterialShell](https://github.com/AvengeMedia/DankMaterialShell) (`~/.config/gtk-4.0/dank-colors.css`), окно берёт их.

## Код

- `game_deals/api.py` — сеть: магазин и вишлисты Steam, курсы ЦБ, раздачи GamerPower и Epic
- `game_deals/notify.py` — уведомления и фоновая проверка
- `game_deals/store.py` — настройки и кэш
- `game_deals/app.py` — окно

## Источники данных

API [GamerPower](https://www.gamerpower.com/), Epic Games Store, Steam Store API, курсы [ЦБ РФ](https://www.cbr.ru/). Проект неофициальный и не связан с Valve, Epic Games, GOG и GamerPower.

## Лицензия

[MIT](LICENSE)
