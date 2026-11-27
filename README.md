# Раздачи и цены

GTK4 + libadwaita окно для ПК на niri. Замена виджетам из `../plasma-games` (сами виджеты там остались).

- **Бесплатно** — раздачи Steam / Epic / GOG (GamerPower), «Скоро в Epic Games», клик по строке — скриншоты, описание и отзывы Steam; ✓ убирает забранное.
- **Steam цены** — поиск, цены в 🇩🇪 / 🇰🇿 / 🇷🇺, сравнение по курсу ЦБ, недавние, объединённый вишлист аккаунтов.

Запуск: лаунчер → «Раздачи и цены», или `game-deals` (`~/.local/bin/game-deals`, ярлык `~/.local/share/applications/dev.pumpkin.GameDeals.desktop`).
Горячие клавиши: Ctrl+R обновить, Ctrl+F поиск, Ctrl+W закрыть.

Зависимости (уже стоят): `python-gobject gtk4 libadwaita python-requests`.
Настройки `~/.config/game-deals/settings.json`, кэш и картинки `~/.cache/game-deals/`.
Цвета берутся из `~/.config/gtk-4.0/dank-colors.css` (DMS).

Код: `game_deals/api.py` — сеть (порт steam.js и giveaways.js), `store.py` — настройки/кэш и перенос из Plasma, `app.py` — окно.
