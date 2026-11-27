"""Настройки и кэш в JSON: ~/.config/game-deals/settings.json, ~/.cache/game-deals/cache.json.

При первом запуске забирает аккаунты и кэш из старых виджетов Plasma (архив на HDD).
"""

import json
import os
import re
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "game-deals"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "game-deals"
SETTINGS_FILE = CONFIG / "settings.json"
CACHE_FILE = CACHE / "cache.json"

OLD_PLASMA = [
    Path("/mnt/hdd/niri-setup/migrate-2026-11-06/kde-settings-archive/config/plasma-org.kde.plasma.desktop-appletsrc"),
    Path.home() / ".config/plasma-org.kde.plasma.desktop-appletsrc",
]

DEFAULTS = {
    "accounts": [],
    "base": "DE",
    "refreshHours": 3,
    "wishSort": "discount",
    "onlyDiscount": False,
    "wishAccount": "",
    "tab": "free",
    "steamView": "recent",
    "stores": ["Steam", "Epic Games", "GOG"],
    "showOther": False,     # мобильные и консольные раздачи
    "showExtras": False,    # DLC, бета-тесты, предметы
    "showUpcoming": True,
    "hidden": [],           # id раздач, которые уже забрал
    "width": 760,
    "height": 860,
}


def _read(path, fallback):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return fallback


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    tmp.replace(path)


def _old_plasma():
    """Секции старых виджетов: {(plugin), {key: value}} — accounts и cache Steam цен, hidden раздач."""
    for p in OLD_PLASMA:
        try:
            text = p.read_text(errors="replace")
        except OSError:
            continue
        applets, out, section = {}, {}, None
        for line in text.splitlines():
            m = re.match(r"^\[Containments\]\[\d+\]\[Applets\]\[(\d+)\](.*)$", line)
            if m:
                section = m.group(1)
                continue
            if line.startswith("["):
                section = None
                continue
            if section and "=" in line:
                k, v = line.split("=", 1)
                if k == "plugin":
                    applets[section] = v
                else:
                    out.setdefault(section, {})[k] = v
        res = {}
        for sec, plugin in applets.items():
            res[plugin] = out.get(sec, {})
        if res:
            return res
    return {}


class Store:
    def __init__(self):
        self.settings = dict(DEFAULTS)
        first = not SETTINGS_FILE.exists()
        self.settings.update(_read(SETTINGS_FILE, {}))
        self.cache = _read(CACHE_FILE, {})
        if first:
            self._migrate()
            self.save_settings()
            self.save_cache()

    def _migrate(self):
        old = _old_plasma()
        sp = old.get("dev.steamprice.plasma", {})
        fg = old.get("dev.freegames.plasma", {})
        for key, target, fallback in (("accounts", self.settings, []),):
            try:
                target[key] = json.loads(sp.get(key, "")) or fallback
            except ValueError:
                pass
        try:
            c = json.loads(sp.get("cache", ""))
            self.cache["steam"] = {
                "recent": c.get("recent", []), "wishlist": c.get("wishlist", []),
                "prices": c.get("prices", {}), "rates": c.get("rates"), "updatedAt": 0,
            }
        except ValueError:
            pass
        try:
            self.settings["hidden"] = json.loads(fg.get("hidden", "[]"))
        except ValueError:
            pass

    def get(self, key):
        return self.settings.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        self.settings[key] = value
        self.save_settings()

    def save_settings(self):
        _write(SETTINGS_FILE, self.settings)

    def save_cache(self):
        _write(CACHE_FILE, self.cache)
