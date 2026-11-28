# Game Deals

A desktop app that keeps track of free game giveaways on Steam, Epic Games Store and GOG, compares Steam prices across regions and notifies you when something new shows up. Runs on Windows, macOS and Linux; the interface is in English and Russian.

[Русская версия](README.ru.md)

| Free games | Steam prices |
|---|---|
| ![Free games](screenshots/free-en.png) | ![Steam wishlist with prices by region](screenshots/steam-en.png) |

## Features

**Free games**
- Current giveaways on Steam, Epic Games Store and GOG (via GamerPower), optionally itch.io, IndieGala and others
- Upcoming free games on the Epic Games Store
- Click a giveaway to see screenshots, description and Steam reviews
- Mark a game as claimed to hide it from the list

**Steam prices**
- Search Steam and compare prices in Germany (€), Kazakhstan (₸) and Russia (₽), converted at the Bank of Russia rate
- The cheapest region is highlighted
- Combined wishlist of several Steam accounts, with sorting and an "on sale" filter

**Notifications**
- A new giveaway in the stores you picked
- A game from your wishlist goes on sale, or its discount gets bigger
- With the window closed, a background check runs hourly and at login (can be turned off in Settings)

## Download

| System | File |
|---|---|
| Windows 10/11 | [GameDeals-windows-x64-setup.exe](https://github.com/aa-pumpkin/game-deals/releases/latest/download/GameDeals-windows-x64-setup.exe) · [portable zip](https://github.com/aa-pumpkin/game-deals/releases/latest/download/GameDeals-windows-x64-portable.zip) |
| macOS 12+, Apple Silicon | [GameDeals-macos-arm64.dmg](https://github.com/aa-pumpkin/game-deals/releases/latest/download/GameDeals-macos-arm64.dmg) |
| macOS 12+, Intel | [GameDeals-macos-x86_64.dmg](https://github.com/aa-pumpkin/game-deals/releases/latest/download/GameDeals-macos-x86_64.dmg) |
| Linux | from source, see below |

All versions: [Releases](https://github.com/aa-pumpkin/game-deals/releases).

### Windows

Run the installer. It doesn't need administrator rights and installs for the current user only.

The app isn't signed, so Windows SmartScreen may show "Windows protected your PC". Click **More info → Run anyway**.

The portable zip works without installing: unpack it and run `GameDeals.exe`. Notifications then come from "Windows PowerShell" rather than "Game Deals".

### macOS

Open the `.dmg` and drag **Game Deals** to **Applications**.

The app isn't signed with an Apple developer certificate, so on first launch macOS says it can't verify the developer. Open **System Settings → Privacy & Security**, scroll down and click **Open Anyway**. Or run this once in Terminal:

```sh
xattr -dr com.apple.quarantine "/Applications/Game Deals.app"
```

To turn on the background check, open Settings → General → Check in the background. For notifications you can click to open the game page, install [terminal-notifier](https://github.com/julienXX/terminal-notifier) (`brew install terminal-notifier`); without it, notifications still show up but clicking them does nothing.

### Linux

Needs Python 3.10+, GTK 4.12+, libadwaita 1.7+, PyGObject, requests and libnotify:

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
./install.sh                  # launcher, menu entry, icon and the background check (systemd user timer)
./install.sh --no-background  # the same without the background check
./install.sh --uninstall
```

The app runs from the cloned folder, so `git pull` is enough to update. To run it without installing: `python3 -m game_deals`.

## Usage

- To use the wishlist, add your Steam profile link in Settings → Steam. The profile and the wishlist must be public.
- Shortcuts: Ctrl+R refresh, Ctrl+F search, Ctrl+, settings, Ctrl+W close.
- Command line: `game-deals --check` runs one check and notifies; `game-deals --background on|off|status` controls the background check; `game-deals --version`.

Settings and cache are stored in:

| System | Settings | Cache |
|---|---|---|
| Windows | `%APPDATA%\GameDeals` | `%LOCALAPPDATA%\GameDeals\Cache` |
| macOS | `~/Library/Application Support/GameDeals` | `~/Library/Caches/GameDeals` |
| Linux | `~/.config/game-deals` | `~/.cache/game-deals` |

## Building

The Windows and macOS builds are made by [GitHub Actions](.github/workflows/build.yml) with PyInstaller (`packaging/game-deals.spec`): on Windows under MSYS2 with an Inno Setup installer, on macOS with Homebrew GTK. Pushing a `v*` tag publishes a release.

Code layout:

- `game_deals/api.py`: network (Steam store and wishlists, Bank of Russia rates, GamerPower and Epic giveaways)
- `game_deals/notify.py`: notifications and the background check
- `game_deals/background.py`: scheduling the check (systemd, Task Scheduler, launchd)
- `game_deals/app.py`: the window
- `game_deals/i18n.py`: English translation

## Data sources

[GamerPower](https://www.gamerpower.com/) API, Epic Games Store, Steam Store API, [Bank of Russia](https://www.cbr.ru/) exchange rates. This is an unofficial project, not affiliated with Valve, Epic Games, GOG or GamerPower.

## License

[MIT](LICENSE)
