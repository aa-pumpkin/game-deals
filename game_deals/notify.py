"""Уведомления о новых раздачах и скидках из вишлиста.

Что уже показано, хранится в ~/.cache/game-deals/notified.json, чтобы не повторяться
между окном и фоновой проверкой (`game-deals --check`, systemd-таймер).
При первом запуске текущее состояние запоминается молча, без потока уведомлений.
"""

import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

from . import api
from .store import CACHE, Store, read_json, write_json

APP_ID = "dev.pumpkin.GameDeals"
APP_NAME = "Раздачи и цены"
STATE_FILE = CACHE / "notified.json"
ROOT = Path(__file__).resolve().parent.parent    # отсюда запускается окно по клику
MAX_SINGLE = 4          # больше — одно общее уведомление


# ---------------- отбор ----------------

def free_matching(items, store, now=None):
    """Раздачи, подходящие под фильтры магазинов и типов из настроек."""
    now = now or time.time()
    stores = store.get("stores")
    return [i for i in items
            if (not i["end"] or i["end"] > now)
            and (store.get("showExtras") or i["type"] == "Game")
            and (store.get("showOther") or i["pc"])
            and api.store_key(i["store"]) in stores]


def wishlist_owned(store, wishlist):
    known = {a["steamId"] for a in store.get("accounts")}
    return [w for w in wishlist if any(o in known for o in w.get("owners", []))]


# ---------------- состояние ----------------

def _state():
    return read_json(STATE_FILE, {})


def new_free(store, items):
    """Новые раздачи, о которых ещё не сообщали; отмечает их как показанные."""
    st = _state()
    current = free_matching(items, store)
    ids = {i["id"] for i in items}
    seen = st.get("free")
    hidden = set(store.get("hidden"))
    fresh = [] if seen is None else [i for i in current if i["id"] not in seen and i["id"] not in hidden]
    # Помним все живые раздачи, и отфильтрованные тоже, чтобы при смене фильтров не всплывали старые.
    st["free"] = sorted(ids)
    write_json(STATE_FILE, st)
    return fresh


def new_sales(store, wishlist, prices):
    """Игры вишлиста, у которых скидка появилась или выросла: [(game, discount)]."""
    st = _state()
    seen = st.get("sales")
    out, now_disc = [], {}
    for w in wishlist_owned(store, wishlist):
        d = api.max_discount(prices.get(str(w["id"])))
        if not d:
            continue
        key = str(w["id"])
        now_disc[key] = d
        if seen is not None and d > seen.get(key, 0):
            out.append((w, d))
    st["sales"] = now_disc          # закончилась скидка — забываем, следующая снова придёт
    write_json(STATE_FILE, st)
    out.sort(key=lambda x: -x[1])
    return out


# ---------------- отправка ----------------

def _icon(url):
    """Путь к картинке из общего кэша окна (качает, если её ещё нет)."""
    url = api.safe_url(url)
    if not url:
        return "applications-games"
    d = CACHE / "img"
    path = d / hashlib.sha1(url.encode()).hexdigest()
    if not path.exists():
        try:
            r = api.session.get(url, timeout=10)
            if r.status_code == 200 and r.content:
                d.mkdir(parents=True, exist_ok=True)
                path.write_bytes(r.content)
        except Exception:
            return "applications-games"
    return str(path) if path.exists() else "applications-games"


def send(title, body, url="", image=""):
    """Уведомление через notify-send; клик по нему открывает ссылку (или окно программы)."""
    cmd = ["notify-send", "-a", APP_NAME, "-i", _icon(image),
           "-h", f"string:desktop-entry:{APP_ID}", "-A", "default=Открыть", "--", title, body]
    env = dict(os.environ, GD_URL=api.safe_url(url), GD_PY=sys.executable)
    # Ждём клика в отдельном процессе, чтобы не держать окно или проверку.
    script = 'a=$("$@"); [ "$a" = default ] || exit 0; ' \
             'if [ -n "$GD_URL" ]; then exec xdg-open "$GD_URL"; else exec "$GD_PY" -m game_deals; fi'
    try:
        subprocess.Popen(["sh", "-c", script, "sh", *cmd], env=env, start_new_session=True, cwd=ROOT,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        print("game-deals: notify-send:", e, file=sys.stderr)


def announce_free(items):
    if not items:
        return
    if len(items) > MAX_SINGLE:
        names = ", ".join(i["title"] for i in items[:3])
        send(f"Новые раздачи: {len(items)}", f"{names} и ещё {len(items) - 3}")
        return
    for i in items:
        bits = [api.when(i)]
        if i.get("worth"):
            bits.append(f"было {i['worth']}")
        send(f"Бесплатно в {i['store'] or 'магазине'}: {i['title']}", " · ".join(bits), i.get("url"), i.get("image"))


def sale_text(prices, rates, base):
    p = prices or {}
    bp = p.get(base)
    parts = []
    if bp and bp.get("t") == "paid":
        parts.append(f"{api.REGION[base][3]} {api.price_text(bp, base)}")
    best = api.cheapest(api.converted(p, rates, base))
    if best and best != base:
        v = api.convert(p[best]["f"], best, base, rates)
        if v is not None:
            parts.append(f"{api.REGION[best][3]} ≈ {api.money(v, base)}")
    end = api.discount_end(p)
    if end:
        parts.append("до " + api.short_date(end))
    return " · ".join(parts)


def announce_sales(sales, prices, rates, base):
    if not sales:
        return
    if len(sales) > MAX_SINGLE:
        names = ", ".join(f"{w['name']} −{d}%" for w, d in sales[:3])
        send(f"Скидки в вишлисте: {len(sales)}", f"{names} и ещё {len(sales) - 3}")
        return
    for w, d in sales:
        send(f"−{d}%: {w['name']}", sale_text(prices.get(str(w["id"])), rates, base),
             f"https://store.steampowered.com/app/{int(w['id'])}/", w.get("image"))


# ---------------- фоновая проверка ----------------

def _window_running():
    """Окно открыто — оно само проверяет и сообщает, фону делать нечего."""
    try:
        r = subprocess.run(["busctl", "--user", "status", APP_ID], capture_output=True, timeout=5)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def check():
    if _window_running():
        return 0
    store = Store()
    now = time.time()
    errors = 0

    if store.get("notifyFree"):
        try:
            r = api.fetch_giveaways()
            c = store.cache.get("free", {})
            store.cache["free"] = {"current": r["current"],
                                   "upcoming": r["upcoming"] if r["upcoming"] is not None else c.get("upcoming", []),
                                   "updatedAt": now}
            store.save_cache()
            announce_free(new_free(store, r["current"]))
        except Exception as e:
            print("game-deals: раздачи:", e, file=sys.stderr)
            errors += 1

    c = store.cache.get("steam", {})
    stale = now - c.get("updatedAt", 0) > store.get("refreshHours") * 3600
    if store.get("notifySales") and store.get("accounts") and stale:
        try:
            rt = api.rates()
            wishes = api.wishlists(store.get("accounts"))
            recent = c.get("recent", [])
            games, prices = api.fetch_prices([g["id"] for g in recent] + [w["id"] for w in wishes])
            old = {w["id"]: w for w in c.get("wishlist", [])}
            wl = []
            for e in wishes:
                g = games.get(e["id"]) or old.get(e["id"])
                if g:
                    wl.append({"id": e["id"], "name": g["name"], "image": g.get("image", ""),
                               "owners": e["owners"], "added": e["added"]})
            allp = {str(k): v for k, v in (c.get("prices") or {}).items()}
            allp.update({str(k): v for k, v in prices.items()})
            keep = {str(g["id"]) for g in recent + wl}
            store.cache["steam"] = {"recent": [games.get(g["id"], g) for g in recent], "wishlist": wl,
                                    "prices": {k: v for k, v in allp.items() if k in keep},
                                    "rates": rt, "updatedAt": now}
            store.save_cache()
            announce_sales(new_sales(store, wl, allp), allp, rt, store.get("base"))
        except Exception as e:
            print("game-deals: Steam:", e, file=sys.stderr)
            errors += 1
    return 1 if errors else 0
