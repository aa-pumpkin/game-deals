#!/usr/bin/env bash
# Installs Game Deals for the current user: launcher, menu entry and background check timer.
# The program runs from this folder, so after `git pull` nothing has to be reinstalled.
# Usage: ./install.sh [--no-timer] | ./install.sh --uninstall
set -euo pipefail

src="$(cd "$(dirname "$0")" && pwd)"
bin="$HOME/.local/bin/game-deals"
desktop="${XDG_DATA_HOME:-$HOME/.local/share}/applications/dev.pumpkin.GameDeals.desktop"
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
timer=yes

case "${1:-}" in
    --uninstall)
        systemctl --user disable --now game-deals-check.timer 2>/dev/null || true
        rm -f "$units/game-deals-check.service" "$units/game-deals-check.timer" "$bin" "$desktop"
        systemctl --user daemon-reload 2>/dev/null || true
        echo "Removed. Settings and cache stay in ~/.config/game-deals and ~/.cache/game-deals."
        exit 0 ;;
    --no-timer) timer=no ;;
    "") ;;
    *) echo "Usage: $0 [--no-timer | --uninstall]" >&2; exit 1 ;;
esac

python3 - <<'PY' || { echo "Missing dependencies, see README" >&2; exit 1; }
import gi, requests
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw
assert (Adw.MAJOR_VERSION, Adw.MINOR_VERSION) >= (1, 7), "libadwaita 1.7+ is required"
PY
command -v notify-send >/dev/null || echo "Note: notify-send (libnotify) not found, notifications will not work"

mkdir -p "$(dirname "$bin")" "$(dirname "$desktop")"
cat > "$bin" <<SH
#!/bin/sh
cd "$src" && exec python3 -m game_deals "\$@"
SH
chmod +x "$bin"
# Full path: menus often run without ~/.local/bin in PATH.
sed "s|^Exec=.*|Exec=$bin|" "$src/data/dev.pumpkin.GameDeals.desktop" > "$desktop"
update-desktop-database -q "$(dirname "$desktop")" 2>/dev/null || true

if [ "$timer" = yes ]; then
    mkdir -p "$units"
    ln -sf "$src/systemd/game-deals-check.service" "$src/systemd/game-deals-check.timer" "$units/"
    systemctl --user daemon-reload
    systemctl --user enable --now game-deals-check.timer
fi

echo "Installed. Start it from the app menu (Game Deals) or run: game-deals"
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) echo "Add ~/.local/bin to PATH to run game-deals from a terminal";; esac
