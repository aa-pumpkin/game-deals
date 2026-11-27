# Game Deals

A small GTK4 / libadwaita desktop app for Linux that keeps track of free game giveaways and Steam prices in several regions. The interface is in Russian.

[Русская версия](README.ru.md)

| Free games | Steam prices |
|---|---|
| ![Free games](screenshots/free.png) | ![Steam wishlist with prices by region](screenshots/steam.png) |

## Features

**Free games**
- Current giveaways on Steam, Epic Games Store and GOG (via GamerPower), optionally itch.io, IndieGala and others
- Upcoming free games on the Epic Games Store
- Click a giveaway to see screenshots, description and Steam reviews
- Mark a game as claimed to hide it from the list

**Steam prices**
- Search Steam and compare prices in Germany (€), Kazakhstan (₸) and Russia (₽), converted at the Central Bank of Russia rate
- The cheapest region is highlighted
- Combined wishlist of several Steam accounts, with sorting and a "discounted only" filter

**Notifications**
- A new giveaway in the selected stores
- A game from the wishlist goes on sale, or its discount gets bigger
- Clicking a notification opens the game page
- While the window is closed, a systemd user timer checks once an hour and right after login

Shortcuts: Ctrl+R refresh, Ctrl+F search, Ctrl+W close.

## Requirements

Python 3.10+, GTK 4.12+, libadwaita 1.7+, PyGObject, requests, libnotify (`notify-send`).

```sh
# Arch Linux
sudo pacman -S python-gobject gtk4 libadwaita python-requests libnotify
# Fedora
sudo dnf install python3-gobject gtk4 libadwaita python3-requests libnotify
# Debian 13 / Ubuntu 25.04+
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 python3-requests libnotify-bin
```

## Install

```sh
git clone https://github.com/aa-pumpkin/game-deals.git
cd game-deals
./install.sh            # launcher, menu entry and hourly check timer
./install.sh --no-timer # the same without background notifications
./install.sh --uninstall
```

The app runs from the cloned folder, so `git pull` is enough to update. Without installing: `python3 -m game_deals`.

To use the wishlist, add your Steam profile link in Settings; the profile and wishlist must be public.

## Files

- Settings: `~/.config/game-deals/settings.json`
- Cache, images, notification history: `~/.cache/game-deals/`
- Background check: `game-deals --check` (`systemd/game-deals-check.{service,timer}`)

If [DankMaterialShell](https://github.com/AvengeMedia/DankMaterialShell) colors are present (`~/.config/gtk-4.0/dank-colors.css`), the window uses them.

## Code

- `game_deals/api.py` — network: Steam store and wishlists, CBR exchange rates, GamerPower and Epic giveaways
- `game_deals/notify.py` — notifications and the background check
- `game_deals/store.py` — settings and cache
- `game_deals/app.py` — the window

## Data sources

[GamerPower](https://www.gamerpower.com/) API, Epic Games Store, Steam Store API, [Central Bank of Russia](https://www.cbr.ru/) exchange rates. This is an unofficial project, not affiliated with Valve, Epic Games, GOG or GamerPower.

## License

[MIT](LICENSE)
