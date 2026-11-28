"""Уведомления о новых раздачах и скидках из вишлиста.

Что уже показано, хранится в notified.json в папке кэша, чтобы не повторяться
между окном и фоновой проверкой (`game-deals --check`, см. background.py).
При первом запуске текущее состояние запоминается молча, без потока уведомлений.
Linux — notify-send, Windows — всплывающее уведомление через PowerShell, macOS — osascript.
"""

import base64
import hashlib
import os
import shutil
import subprocess
import sys
import time

import requests

from . import api, background, i18n
from .i18n import _
from .store import CACHE, Store, read_json, write_json

APP_ID = "dev.pumpkin.GameDeals"
STATE_FILE = CACHE / "notified.json"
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
    """Путь к картинке из общего кэша окна (качает, если её ещё нет), или ""."""
    url = api.safe_url(url)
    if not url:
        return ""
    d = CACHE / "img"
    path = d / hashlib.sha1(url.encode()).hexdigest()
    if not path.exists():
        try:
            r = api.session.get(url, timeout=10)
            if r.status_code == 200 and r.content:
                d.mkdir(parents=True, exist_ok=True)
                path.write_bytes(r.content)
        except Exception:
            return ""
    if not path.exists():
        return ""
    if sys.platform == "win32":
        # Windows узнаёт картинку по расширению.
        head = path.read_bytes()[:4]
        ext = ".png" if head.startswith(b"\x89PNG") else ".jpg" if head.startswith(b"\xff\xd8") else ""
        if not ext:
            return ""
        named = path.with_name(path.name + ext)
        if not named.exists():
            shutil.copyfile(path, named)
        return str(named)
    return str(path)


def _detached(args, env=None):
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL,
          "env": dict(os.environ, **(env or {}))}
    if sys.platform == "win32":
        kw["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
    else:
        kw["start_new_session"] = True
    try:
        subprocess.Popen(args, **kw)
    except OSError as e:
        print("game-deals: notification:", e, file=sys.stderr)


def _send_linux(title, body, url, image):
    cmd = ["notify-send", "-a", _("Раздачи и цены"), "-i", _icon(image) or "applications-games",
           "-h", f"string:desktop-entry:{APP_ID}", "-A", "default=" + _("Открыть"), "--", title, body]
    # Ждём клика в отдельном процессе, чтобы не держать окно или проверку.
    script = 'a=$("$@"); [ "$a" = default ] && exec xdg-open "$GD_URL"' if url else '"$@" >/dev/null'
    _detached(["sh", "-c", script, "sh", *cmd], {"GD_URL": url})


WIN_TOAST = r"""
$ErrorActionPreference = 'Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null
$x = New-Object Windows.Data.Xml.Dom.XmlDocument
$x.LoadXml('<toast><visual><binding template="ToastGeneric"><text/><text/></binding></visual></toast>')
$t = $x.GetElementsByTagName('text')
$t.Item(0).AppendChild($x.CreateTextNode($env:GD_TITLE)) > $null
$t.Item(1).AppendChild($x.CreateTextNode($env:GD_BODY)) > $null
if ($env:GD_URL) {
  $x.DocumentElement.SetAttribute('activationType', 'protocol')
  $x.DocumentElement.SetAttribute('launch', $env:GD_URL)
}
if ($env:GD_IMG) {
  $i = $x.CreateElement('image')
  $i.SetAttribute('placement', 'appLogoOverride')
  $i.SetAttribute('src', $env:GD_IMG)
  $x.GetElementsByTagName('binding').Item(0).AppendChild($i) > $null
}
$n = New-Object Windows.UI.Notifications.ToastNotification $x
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:GD_AUMID).Show($n)
"""
# Без ярлыка установщика Windows не покажет уведомление от имени программы — тогда от PowerShell.
PS_AUMID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"


def _send_windows(title, body, url, image):
    programs = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs")
    aumid = APP_ID if os.path.exists(os.path.join(programs, "Game Deals.lnk")) else PS_AUMID
    enc = base64.b64encode(WIN_TOAST.encode("utf-16-le")).decode()
    _detached(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
               "-EncodedCommand", enc],
              {"GD_TITLE": title, "GD_BODY": body, "GD_URL": url, "GD_IMG": _icon(image), "GD_AUMID": aumid})


def _send_mac(title, body, url, image):
    tn = shutil.which("terminal-notifier")
    if tn:      # умеет открывать ссылку по клику
        args = [tn, "-title", _("Раздачи и цены"), "-subtitle", title, "-message", body, "-group", url or title]
        if url:
            args += ["-open", url]
        _detached(args)
        return
    script = "on run argv\ndisplay notification (item 2 of argv) with title (item 1 of argv)\nend run"
    _detached(["osascript", "-e", script, title, body])


def send(title, body, url="", image=""):
    """Системное уведомление; клик открывает ссылку, где система это умеет."""
    url = api.safe_url(url)
    if sys.platform == "win32":
        _send_windows(title, body, url, image)
    elif sys.platform == "darwin":
        _send_mac(title, body, url, image)
    else:
        _send_linux(title, body, url, image)


def _more(names, n):
    return _("{names} и ещё {n}").format(names=names, n=n)


def announce_free(items):
    if not items:
        return
    if len(items) > MAX_SINGLE:
        names = ", ".join(i["title"] for i in items[:3])
        send(_("Новые раздачи: {n}").format(n=len(items)), _more(names, len(items) - 3))
        return
    for i in items:
        bits = [api.when(i)]
        if i.get("worth"):
            bits.append(_("было {worth}").format(worth=i["worth"]))
        title = (_("Бесплатно в {store}: {title}").format(store=i["store"], title=i["title"]) if i["store"]
                 else _("Бесплатно: {title}").format(title=i["title"]))
        send(title, " · ".join(bits), i.get("url"), i.get("image"))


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
        parts.append(_("до {date}").format(date=api.short_date(end)))
    return " · ".join(parts)


def announce_sales(sales, prices, rates, base):
    if not sales:
        return
    if len(sales) > MAX_SINGLE:
        names = ", ".join(f"{w['name']} −{d}%" for w, d in sales[:3])
        send(_("Скидки в вишлисте: {n}").format(n=len(sales)), _more(names, len(sales) - 3))
        return
    for w, d in sales:
        send(f"−{d}%: {w['name']}", sale_text(prices.get(str(w["id"])), rates, base),
             f"https://store.steampowered.com/app/{int(w['id'])}/", w.get("image"))


# ---------------- фоновая проверка ----------------

def _retry(fn):
    """Сразу после входа в систему сети может ещё не быть: пробуем ещё пару раз."""
    for attempt in range(3):
        try:
            return fn()
        except requests.ConnectionError:
            if attempt == 2:
                raise
            time.sleep(30)


def check():
    if background.window_running():
        return 0      # окно открыто — оно само проверяет и сообщает
    store = Store()
    i18n.init(store.get("lang"))
    now = time.time()
    errors = 0

    if store.get("notifyFree"):
        try:
            r = _retry(api.fetch_giveaways)
            c = store.cache.get("free", {})
            store.cache["free"] = {"current": r["current"],
                                   "upcoming": r["upcoming"] if r["upcoming"] is not None else c.get("upcoming", []),
                                   "updatedAt": now}
            store.save_cache()
            announce_free(new_free(store, r["current"]))
        except Exception as e:
            print("game-deals: giveaways:", e, file=sys.stderr)
            errors += 1

    c = store.cache.get("steam", {})
    stale = now - c.get("updatedAt", 0) > store.get("refreshHours") * 3600
    if store.get("notifySales") and store.get("accounts") and stale:
        try:
            rt = _retry(api.rates)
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
