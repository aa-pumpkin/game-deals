"""Сеть: Steam (цены по регионам, вишлисты), ЦБ РФ (курсы), GamerPower и Epic (раздачи).

Всё из сети — недоверенные данные: ссылки пропускаем только https (safe_url),
текст в интерфейсе выводим как обычный текст, без разметки.
"""

import json
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import requests

from . import i18n
from .i18n import _

TIMEOUT = 20
session = requests.Session()
session.headers.update({"User-Agent": "game-deals"})


def steam_lang():
    return "russian" if i18n.LANG == "ru" else "english"


def epic_locale():
    return "ru" if i18n.LANG == "ru" else "en-US"

# code, валюта, символ, флаг, название
REGIONS = [
    ("DE", "EUR", "€", "🇩🇪", "Германия"),
    ("KZ", "KZT", "₸", "🇰🇿", "Казахстан"),
    ("RU", "RUB", "₽", "🇷🇺", "Россия"),
]
REGION = {r[0]: r for r in REGIONS}

SORTS = [
    ("discount", "По скидке"),
    ("cheap", "Сначала дешёвые"),
    ("expensive", "Сначала дорогие"),
    ("added", "Недавно добавленные"),
    ("name", "По названию"),
]

ASSETS = "https://shared.akamai.steamstatic.com/store_item_assets/"


def safe_url(url):
    url = str(url or "")
    return url if re.fullmatch(r"https://\S+", url, re.I) else ""


def get(url, ok=(200,)):
    r = session.get(url, timeout=TIMEOUT)
    if r.status_code not in ok:
        raise RuntimeError(f"HTTP {r.status_code}")
    return r


def get_json(url, ok=(200,)):
    return get(url, ok).json()


# ---------------- Steam ----------------

def search(term):
    q = urllib.parse.quote(term)
    js = get_json(f"https://store.steampowered.com/api/storesearch/?term={q}&cc=de&l={steam_lang()}")
    return [
        {"id": int(it["id"]), "name": it.get("name", ""), "image": safe_url(it.get("tiny_image"))}
        for it in js.get("items", [])
        if it.get("type") == "app"
    ]


def _parse_item(o):
    if o.get("success") != 1 or o.get("visible") is False:
        return None, {"t": "na"}
    image = ""
    a = o.get("assets") or {}
    f = a.get("small_capsule") or a.get("header") or ""
    if f:
        image = safe_url(ASSETS + str(a.get("asset_url_format", "")).replace("${FILENAME}", f))
    game = {"id": int(o["id"]), "name": o.get("name", ""), "image": image}
    opt = o.get("best_purchase_option") or {}
    if "final_price_in_cents" in opt:
        final = int(opt["final_price_in_cents"]) / 100
        initial = int(opt.get("original_price_in_cents", opt["final_price_in_cents"])) / 100
        disc = opt.get("active_discounts") or []
        end = int(disc[0].get("discount_end_date") or 0) if disc else 0
        price = {"t": "paid", "f": final, "i": initial, "d": int(opt.get("discount_pct") or 0), "e": end}
    elif o.get("is_free"):
        price = {"t": "free"}
    else:
        price = {"t": "na"}
    return game, price


def _items(ids, cc):
    inp = {
        "ids": [{"appid": i} for i in ids],
        "context": {"language": steam_lang(), "country_code": cc},
        "data_request": {"include_assets": True},
    }
    q = urllib.parse.quote(json.dumps(inp))
    js = get_json(f"https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json={q}")
    out = {}
    for o in (js.get("response") or {}).get("store_items", []):
        out[int(o["id"])] = _parse_item(o)
    return out


def fetch_prices(ids):
    """-> (games {id: game}, prices {id: {DE: price, KZ:…, RU:…}})"""
    games, prices = {}, {}
    ids = list(dict.fromkeys(int(i) for i in ids))
    with ThreadPoolExecutor(len(REGIONS)) as pool:
        # Пачки по очереди, регионы внутри пачки параллельно — чтобы не упереться в лимиты Steam.
        for k in range(0, len(ids), 50):
            chunk = ids[k:k + 50]
            by_region = list(pool.map(lambda cc: _items(chunk, cc), [r[0] for r in REGIONS]))
            for i in chunk:
                p = {}
                for (code, *_), res in zip(REGIONS, by_region):
                    it = res.get(i)
                    p[code] = it[1] if it else {"t": "na"}
                    if it and it[0] and i not in games:
                        games[i] = it[0]
                prices[i] = p
    return games, prices


def resolve_profile(text):
    """Ссылка на профиль, steamid64 или короткое имя -> {steamId, name, avatar}."""
    s = str(text).strip().rstrip("/")
    by_id = re.search(r"/profiles/(\d{17})", s)
    by_name = re.search(r"/id/([^/?#]+)", s)
    if by_id:
        path = "profiles/" + by_id.group(1)
    elif by_name:
        path = "id/" + urllib.parse.quote(by_name.group(1))
    elif re.fullmatch(r"\d{17}", s):
        path = "profiles/" + s
    else:
        path = "id/" + urllib.parse.quote(s)
    xml = get(f"https://steamcommunity.com/{path}/?xml=1").text
    m = re.search(r"<steamID64>(\d+)</steamID64>", xml)
    if not m:
        if re.search(r"<error>[\s\S]*try again", xml, re.I):
            raise RuntimeError(_("Steam сейчас не отдаёт профиль — попробуй чуть позже"))
        raise RuntimeError(_("Не нашёл такой профиль"))
    name = re.search(r"<steamID><!\[CDATA\[([\s\S]*?)\]\]></steamID>", xml)
    avatar = re.search(r"<avatarMedium><!\[CDATA\[([\s\S]*?)\]\]></avatarMedium>", xml)
    return {
        "steamId": m.group(1),
        "name": name.group(1) if name else m.group(1),
        "avatar": safe_url(avatar.group(1)) if avatar else "",
    }


def _wishlist(steam_id):
    js = get_json("https://api.steampowered.com/IWishlistService/GetWishlist/v1/?steamid="
                  + urllib.parse.quote(steam_id))
    return [{"appid": int(it["appid"]), "added": int(it.get("date_added") or 0)}
            for it in (js.get("response") or {}).get("items", [])]


def wishlists(accounts):
    """Объединённый вишлист: [{id, owners: [steamId], added}]."""
    if not accounts:
        return []
    with ThreadPoolExecutor(4) as pool:
        lists = list(pool.map(lambda a: _wishlist(a["steamId"]), accounts))
    by_id, order = {}, []
    for acc, lst in zip(accounts, lists):
        for w in lst:
            e = by_id.get(w["appid"])
            if not e:
                e = by_id[w["appid"]] = {"id": w["appid"], "owners": [], "added": 0}
                order.append(e)
            e["owners"].append(acc["steamId"])
            e["added"] = max(e["added"], w["added"])
    return order


def rates():
    """{rubPer: {RUB: 1, EUR: …, KZT: …}, date}"""
    js = get_json("https://www.cbr-xml-daily.ru/daily_json.js")
    rub = {"RUB": 1.0}
    for code in ("EUR", "KZT"):
        v = js["Valute"][code]
        rub[code] = v["Value"] / v["Nominal"]
    return {"rubPer": rub, "date": str(js.get("Date", ""))[:10]}


# ---------------- форматирование цен ----------------

def _group(digits):
    return re.sub(r"\B(?=(\d{3})+(?!\d))", " ", digits)


def money(amount, code):
    if code == "DE":
        whole, frac = f"{amount:.2f}".split(".")
        return f"{_group(whole)},{frac} €"
    return f"{_group(str(round(amount)))} {REGION[code][2]}"


def convert(amount, frm, to, rt):
    if not rt:
        return None
    a = rt["rubPer"].get(REGION[frm][1])
    b = rt["rubPer"].get(REGION[to][1])
    return amount * a / b if a and b else None


def max_discount(prices):
    return max((p.get("d", 0) for p in (prices or {}).values() if p.get("t") == "paid"), default=0)


def converted(prices, rt, base):
    out = {}
    for code, *_ in REGIONS:
        p = (prices or {}).get(code)
        if p and p.get("t") == "paid":
            v = convert(p["f"], code, base, rt)
            if v is not None:
                out[code] = v
    return out


def cheapest(conv):
    if len(conv) < 2:
        return ""
    return min(conv, key=conv.get)


def best_value(prices, rt, base):
    conv = converted(prices, rt, base)
    return min(conv.values()) if conv else None


def price_text(price, code):
    if not price:
        return "…"
    if price.get("t") == "paid":
        return money(price["f"], code)
    if price.get("t") == "free":
        return _("бесплатно")
    return "—"


def discount_end(prices):
    return max((p.get("e", 0) for p in (prices or {}).values() if p.get("t") == "paid"), default=0)


def rate_text(rt, base):
    if not rt:
        return ""
    parts = []
    for code, _, sym, *_ in REGIONS:
        if code == base:
            continue
        v = convert(1, code, base, rt)
        if v is None:
            continue
        unit = 1
        while v * unit < 1:
            unit *= 10
        parts.append(f"{_group(str(unit))} {sym} = {v * unit:.2f}".replace(".", ",") + f" {REGION[base][2]}")
    return "  ·  ".join(parts)


# ---------------- раздачи ----------------

STORES = ["Steam", "Epic Games Store", "GOG", "Ubisoft", "Battle.net", "Origin", "Itch.io", "DRM-Free"]
PC_PLATFORMS = ["PC"] + STORES
MAIN_STORES = ["Steam", "Epic Games", "GOG"]
STORE_NAMES = {
    "steam": "Steam", "epic games": "Epic Games", "epic games store": "Epic Games", "gog": "GOG",
    "itch.io": "itch.io", "itchio": "itch.io", "indiegala": "IndieGala", "ubisoft": "Ubisoft",
    "origin": "EA", "ea app": "EA", "battle.net": "Battle.net", "stove": "Stove", "drm-free": "DRM-Free",
}


def store_name(s):
    return STORE_NAMES.get(str(s).lower(), s)


def store_key(store):
    return store if store in MAIN_STORES else "other"


def _parse_date(s):
    """«2026-10-05 23:59:00» (местное время) -> unix; «N/A» -> 0."""
    if not s or not re.match(r"\d{4}-", s):
        return 0
    try:
        return time.mktime(time.strptime(s, "%Y-%m-%d %H:%M:%S"))
    except ValueError:
        return 0


def _parse_iso(s):
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0


def _parse_title(raw, platforms):
    title = re.sub(r"\s+Giveaway\s*$", "", str(raw), flags=re.I)
    store = ""
    changed = True
    while changed:
        changed = False
        key = re.search(r"\s+(Steam\s+)?Key$", title, re.I)
        if key:
            if key.group(1) and not store:
                store = "Steam"
            title = title[:key.start()]
            changed = True
        m = re.search(r"\s*\(([^)]+)\)\s*$", title)
        if m and not re.search(r"beta|playtest|demo", m.group(1), re.I):
            store = store or m.group(1)
            title = title[:m.start()]
            changed = True
    if not store:
        store = next((s for s in STORES if s in platforms), "")
    return title.strip(), store_name(store)


def gamerpower():
    r = get("https://www.gamerpower.com/api/giveaways", ok=(200, 201))
    lst = r.json() if r.status_code == 200 else []
    if not isinstance(lst, list):
        return []
    now = time.time()
    out = []
    for g in lst:
        end = _parse_date(g.get("end_date"))
        if g.get("status") != "Active" or (end and end <= now):
            continue
        platforms = str(g.get("platforms", "")).split(", ")
        title, store = _parse_title(g.get("title", ""), platforms)
        worth = g.get("worth") or ""
        out.append({
            "id": f"gp-{g.get('id')}",
            "title": title,
            "store": store,
            "image": safe_url(g.get("thumbnail")),
            "imageLarge": safe_url(g.get("image") or g.get("thumbnail")),
            "worth": "" if worth == "N/A" else worth,
            "type": g.get("type") or "Game",
            "pc": any(p in PC_PLATFORMS for p in platforms),
            "end": end,
            "start": 0,
            "url": safe_url(g.get("open_giveaway_url") or g.get("gamerpower_url")),
            "description": g.get("description") or "",
            "upcoming": False,
        })
    return out


def _epic_image(images):
    for kind in ("OfferImageWide", "DieselStoreFrontWide", "Thumbnail", "OfferImageTall"):
        for im in images:
            if im.get("type") == kind:
                return im.get("url", "")
    return ""


def epic_upcoming():
    js = get_json("https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
                  f"?locale={epic_locale()}&country=DE&allowCountries=DE")
    out = []
    for e in js["data"]["Catalog"]["searchStore"].get("elements") or []:
        for grp in ((e.get("promotions") or {}).get("upcomingPromotionalOffers") or []):
            for o in grp.get("promotionalOffers") or []:
                if (o.get("discountSetting") or {}).get("discountPercentage") != 0:
                    continue
                maps = (e.get("catalogNs") or {}).get("mappings") or []
                slug = maps[0].get("pageSlug") if maps else re.sub(r"/home$", "", str(e.get("productSlug") or ""))
                slug = urllib.parse.quote(slug or "")
                price = (e.get("price") or {}).get("totalPrice") or {}
                img = safe_url(_epic_image(e.get("keyImages") or []))
                out.append({
                    "id": f"epic-{e.get('id')}-{o.get('startDate')}",
                    "title": e.get("title", ""),
                    "store": "Epic Games",
                    "image": img,
                    "imageLarge": img,
                    "worth": (price.get("fmtPrice") or {}).get("originalPrice", ""),
                    "type": "Game",
                    "pc": True,
                    "end": _parse_iso(o.get("endDate")),
                    "start": _parse_iso(o.get("startDate")),
                    "url": f"https://store.epicgames.com/{epic_locale()}/p/{slug}" if slug
                    else f"https://store.epicgames.com/{epic_locale()}/free-games",
                    "description": e.get("description") or "",
                    "upcoming": True,
                })
    return sorted(out, key=lambda i: i["start"])


def fetch_giveaways():
    """{current, upcoming}; падение Epic не мешает показать раздачи GamerPower (upcoming=None)."""
    with ThreadPoolExecutor(2) as pool:
        f_epic = pool.submit(epic_upcoming)
        current = gamerpower()
        try:
            upcoming = f_epic.result()
        except Exception:
            upcoming = None
    return {"current": current, "upcoming": upcoming}


def _normalize(s):
    s = re.sub(r"[™®©]", "", str(s).lower())
    return re.sub(r"[^a-zа-яё0-9]+", " ", s).strip()


def _find_steam_app(title):
    try:
        apps = search(title)
    except Exception:
        return 0
    want = _normalize(title)
    for a in apps:
        if _normalize(a["name"]) == want:
            return a["id"]
    for a in apps:
        n = _normalize(a["name"])
        if n.startswith(want) or want.startswith(n):
            return a["id"]
    return 0


def _steam_details(appid):
    appid = int(appid)
    d = get_json(f"https://store.steampowered.com/api/appdetails?appids={appid}&l={steam_lang()}&cc=de")
    entry = d.get(str(appid))
    if not entry or not entry.get("success"):
        return None
    data = entry["data"]
    try:
        q = get_json(f"https://store.steampowered.com/appreviews/{appid}?json=1&language=all"
                     f"&purchase_type=all&num_per_page=0&l={steam_lang()}").get("query_summary")
    except Exception:
        q = None
    reviews = None
    if q and q.get("total_reviews", 0) > 0:
        reviews = {
            "text": q.get("review_score_desc", ""),
            "percent": round(q["total_positive"] * 100 / q["total_reviews"]),
            "total": q["total_reviews"],
        }
    shots = []
    for s in (data.get("screenshots") or [])[:12]:
        t, f = safe_url(s.get("path_thumbnail")), safe_url(s.get("path_full"))
        if t and f:
            shots.append({"thumb": t, "full": f})
    return {
        "steamUrl": f"https://store.steampowered.com/app/{appid}/",
        "description": data.get("short_description", ""),
        "genres": ", ".join(g.get("description", "") for g in data.get("genres") or []),
        "developer": ", ".join(data.get("developers") or []),
        "released": (data.get("release_date") or {}).get("date", ""),
        "reviews": reviews,
        "screenshots": shots,
    }


def giveaway_details(item):
    fallback = {
        "steamUrl": "", "description": item.get("description", ""),
        "genres": "", "developer": "", "released": "", "reviews": None,
        "screenshots": [{"thumb": item["imageLarge"], "full": item["imageLarge"]}] if item.get("imageLarge") else [],
    }
    try:
        appid = _find_steam_app(item["title"])
        return (_steam_details(appid) if appid else None) or fallback
    except Exception:
        return fallback


# ---------------- даты ----------------

MONTHS = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def short_date(ts):
    t = time.localtime(ts)
    if i18n.LANG == "ru":
        return f"{t.tm_mday} {MONTHS[t.tm_mon - 1]}"
    return f"{MONTHS_EN[t.tm_mon - 1]} {t.tm_mday}"


def when(item, now=None):
    now = now or time.time()
    if item.get("upcoming"):
        return _("с {date}").format(date=short_date(item["start"]))
    if not item.get("end"):
        return _("без срока")
    hours = (item["end"] - now) / 3600
    if hours <= 0:
        return _("заканчивается")
    if hours < 24:
        return _("ещё {n} ч").format(n=max(1, int(hours)))
    if hours < 72:
        d = int(hours // 24)
        return _("ещё 1 день") if d == 1 else _("ещё {n} дня").format(n=d)
    return _("до {date}").format(date=short_date(item["end"]))


def type_title(t):
    return {"DLC": "DLC", "Early Access": _("ранний доступ"), "Other": _("другое")}.get(t, "")
