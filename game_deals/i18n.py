"""Язык интерфейса: русский или английский.

Строки в коде пишутся по-русски и оборачиваются в _(); для английского берутся из EN.
Язык выбирается в настройках, по умолчанию — как в системе (русский, если система на русском).
"""

import locale
import os
import subprocess
import sys

LANG = "ru"


def _system_lang():
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(var, "")
        if v and v not in ("C", "POSIX") and not v.startswith("C."):
            return v[:2].lower()
    try:
        if sys.platform == "win32":
            import ctypes
            return locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")[:2]
        if sys.platform == "darwin":
            out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"],
                                 capture_output=True, text=True, timeout=3).stdout
            return out.replace("(", "").replace('"', "").split()[0][:2].lower() if out.strip() else ""
    except (OSError, IndexError, subprocess.SubprocessError, AttributeError):
        pass
    return ""


def init(setting="auto"):
    """setting: auto | ru | en."""
    global LANG
    LANG = setting if setting in ("ru", "en") else ("ru" if _system_lang() == "ru" else "en")
    return LANG


def _(s):
    return s if LANG == "ru" else EN.get(s, s)


EN = {
    # окно
    "Раздачи и цены": "Game Deals",
    "Бесплатно": "Free",
    "Steam цены": "Steam prices",
    "Обновить (Ctrl+R)": "Refresh (Ctrl+R)",
    "Меню": "Menu",
    "Настройки": "Settings",
    "О программе": "About",
    "Не удалось обновить: {errors}": "Couldn't refresh: {errors}",
    "Бесплатные раздачи игр и цены Steam по регионам": "Free game giveaways and Steam prices by region",
    # раздачи
    "Вернуть": "Restore",
    "Снова показывать в списке": "Show in the list again",
    "Уже забрал — убрать из списка": "Already claimed, hide from the list",
    "Открыть": "Open",
    "Забрать": "Claim",
    "Отзывы Steam: {text} · {percent}% из {total}": "Steam reviews: {text} · {percent}% of {total}",
    "Страница в Steam": "Steam page",
    "Раздачи: {error}": "Giveaways: {error}",
    "Убрал из списка. Вернуть можно внизу, в «Уже забрал»": "Hidden. You can bring it back below, under “Claimed”",
    "Загружаю раздачи…": "Loading giveaways…",
    "Сейчас бесплатно · {n}": "Free now · {n}",
    "Новых раздач нет — всё уже забрано 🎉": "No new giveaways, you've claimed everything 🎉",
    "Скоро в Epic Games": "Coming to Epic Games",
    "Уже забрал · {n}": "Claimed · {n}",
    "Обновлено {time} · данные GamerPower и Epic Games": "Updated {time} · data from GamerPower and Epic Games",
    # Steam
    "пока не продаётся": "not on sale yet",
    "в вишлисте: {names}": "wishlisted by: {names}",
    "не продаётся": "not sold",
    "дешевле всех": "cheapest",
    "Скидка до {date}": "Sale ends {date}",
    "Открыть в Steam": "Open in Steam",
    "Убрать из недавних": "Remove from recent",
    "Найти игру в Steam…": "Search Steam…",
    "Недавние": "Recent",
    "Вишлист": "Wishlist",
    "Со скидкой": "On sale",
    "Все аккаунты": "All accounts",
    "Поиск: {error}": "Search: {error}",
    "Вишлист · {n} со скидкой": "Wishlist · {n} on sale",
    "Результаты поиска": "Search results",
    "Ничего не нашлось": "Nothing found",
    "Нет аккаунтов": "No accounts",
    "Добавь ссылку на профиль Steam в настройках — здесь появится вишлист с ценами":
        "Add a Steam profile link in Settings to see its wishlist with prices",
    "Открыть настройки": "Open Settings",
    "Под фильтр ничего не попало": "Nothing matches the filter",
    "Вишлист пуст или скрыт настройками приватности Steam": "The wishlist is empty or hidden by Steam privacy settings",
    "Найди игру": "Find a game",
    "Введи название сверху — увидишь цены в Германии, Казахстане и России. Открытые игры остаются здесь":
        "Type a name above to see prices in Germany, Kazakhstan and Russia. Games you open stay here",
    "курс ЦБ на {date}": "Bank of Russia rate for {date}",
    "Обновлено {time}": "Updated {time}",
    # настройки
    "Аккаунты для вишлиста": "Wishlist accounts",
    "Вишлисты объединяются. Профиль и вишлист должны быть открытыми":
        "Wishlists are combined. The profile and the wishlist must be public",
    "Ссылка на профиль, steamid или имя": "Profile link, SteamID or custom URL name",
    "Цены": "Prices",
    "Основная валюта": "Main currency",
    "В ней сравниваются регионы, по курсу ЦБ": "Regions are compared in it, at the Bank of Russia rate",
    "€ евро": "€ euro",
    "₸ тенге": "₸ tenge",
    "₽ рубли": "₽ rubles",
    "Обновлять цены каждые, ч": "Update prices every, hours",
    "Уведомлять о скидках": "Notify about sales",
    "Когда на игру из вишлиста появляется скидка или она растёт": "When a wishlisted game goes on sale or its discount grows",
    "Раздачи": "Giveaways",
    "Уведомления": "Notifications",
    "Уведомлять о новых раздачах": "Notify about new giveaways",
    "Только из выбранных магазинов": "Only from the selected stores",
    "Проверять в фоне": "Check in the background",
    "Когда окно закрыто: раз в час и при входе в систему": "While the window is closed: hourly and at login",
    "Не удалось настроить фоновую проверку: {error}": "Couldn't set up the background check: {error}",
    "Магазины": "Stores",
    "Другие (itch.io, IndieGala и т. д.)": "Others (itch.io, IndieGala, etc.)",
    "Что показывать": "What to show",
    "DLC, бета-тесты и предметы": "DLC, betas and items",
    "Иначе только полные игры": "Otherwise only full games",
    "Мобильные и консольные": "Mobile and console",
    "Иначе только для ПК": "Otherwise only PC",
    "Будущие бесплатные игры Epic": "Upcoming free games on Epic",
    "Удалить": "Remove",
    "Этот аккаунт уже добавлен": "This account is already added",
    "Общие": "General",
    "Язык": "Language",
    "Применится после перезапуска": "Applies after a restart",
    "Как в системе": "System",
    # api
    "Германия": "Germany",
    "Казахстан": "Kazakhstan",
    "Россия": "Russia",
    "По скидке": "By discount",
    "Сначала дешёвые": "Cheapest first",
    "Сначала дорогие": "Most expensive first",
    "Недавно добавленные": "Recently added",
    "По названию": "By name",
    "Steam сейчас не отдаёт профиль — попробуй чуть позже": "Steam isn't returning the profile right now, try again later",
    "Не нашёл такой профиль": "Profile not found",
    "бесплатно": "free",
    "с {date}": "from {date}",
    "без срока": "no end date",
    "заканчивается": "ending",
    "ещё {n} ч": "{n} h left",
    "ещё 1 день": "1 day left",
    "ещё {n} дня": "{n} days left",
    "до {date}": "until {date}",
    "ранний доступ": "early access",
    "другое": "other",
    # уведомления
    "Новые раздачи: {n}": "New giveaways: {n}",
    "{names} и ещё {n}": "{names} and {n} more",
    "было {worth}": "was {worth}",
    "Бесплатно в {store}: {title}": "Free on {store}: {title}",
    "Бесплатно: {title}": "Free: {title}",
    "Скидки в вишлисте: {n}": "Wishlist sales: {n}",
}
