"""Настройки и кэш в JSON: ~/.config/game-deals/settings.json, ~/.cache/game-deals/cache.json."""

import json
import os
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "game-deals"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "game-deals"
SETTINGS_FILE = CONFIG / "settings.json"
CACHE_FILE = CACHE / "cache.json"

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
    "notifyFree": True,     # уведомления о новых раздачах
    "notifySales": True,    # и о скидках в вишлисте
    "hidden": [],           # id раздач, которые уже забрал
    "width": 760,
    "height": 860,
}


def read_json(path, fallback):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return fallback


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    tmp.replace(path)


class Store:
    def __init__(self):
        self.settings = dict(DEFAULTS)
        self.settings.update(read_json(SETTINGS_FILE, {}))
        self.cache = read_json(CACHE_FILE, {})

    def get(self, key):
        return self.settings.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        self.settings[key] = value
        self.save_settings()

    def save_settings(self):
        write_json(SETTINGS_FILE, self.settings)

    def save_cache(self):
        write_json(CACHE_FILE, self.cache)
