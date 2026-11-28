#!/usr/bin/env bash
# Installs Game Deals for the current user on Linux: launcher, menu entry, icon and the background check.
# The program runs from this folder, so after `git pull` nothing has to be reinstalled.
# Usage: ./install.sh [--no-background] | ./install.sh --uninstall
set -euo pipefail

src="$(cd "$(dirname "$0")" && pwd)"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
bin="$HOME/.local/bin/game-deals"
desktop="$data/applications/dev.pumpkin.GameDeals.desktop"
icon="$data/icons/hicolor/scalable/apps/dev.pumpkin.GameDeals.svg"
background=yes

case "${1:-}" in
    --uninstall)
        [ -x "$bin" ] && "$bin" --background off || true
        rm -f "$bin" "$desktop" "$icon"
        update-desktop-database -q "$data/applications" 2>/dev/null || true
        echo "Removed. Settings and cache stay in ~/.config/game-deals and ~/.cache/game-deals."
        exit 0 ;;
    --no-background|--no-timer) background=no ;;
    "") ;;
    *) echo "Usage: $0 [--no-background | --uninstall]" >&2; exit 1 ;;
esac

python3 - <<'PY' || { echo "Missing dependencies, see README" >&2; exit 1; }
import gi, requests
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw
assert (Adw.MAJOR_VERSION, Adw.MINOR_VERSION) >= (1, 7), "libadwaita 1.7+ is required"
PY
command -v notify-send >/dev/null || echo "Note: notify-send (libnotify) not found, notifications will not work"

mkdir -p "$(dirname "$bin")" "$(dirname "$desktop")" "$(dirname "$icon")"
cat > "$bin" <<SH
#!/bin/sh
cd "$src" && exec python3 -m game_deals "\$@"
SH
chmod +x "$bin"
# Full path: menus often run without ~/.local/bin in PATH.
sed "s|^Exec=.*|Exec=$bin|" "$src/data/dev.pumpkin.GameDeals.desktop" > "$desktop"
cp "$src/game_deals/data/icons/hicolor/scalable/apps/dev.pumpkin.GameDeals.svg" "$icon"
update-desktop-database -q "$data/applications" 2>/dev/null || true
gtk-update-icon-cache -q "$data/icons/hicolor" 2>/dev/null || true

if [ "$background" = yes ]; then
    "$bin" --background on && echo "Background check: on (hourly and at login)"
fi

echo "Installed. Start it from the app menu (Game Deals) or run: game-deals"
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) echo "Add ~/.local/bin to PATH to run game-deals from a terminal";; esac
