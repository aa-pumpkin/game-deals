"""Окно «Раздачи и цены»: бесплатные игры и региональные цены Steam. GTK4 + libadwaita."""

import hashlib
import os
import sys
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import __version__, api, background, i18n, notify  # noqa: E402
from .i18n import _  # noqa: E402
from .store import CACHE, Store  # noqa: E402

APP_ID = "dev.pumpkin.GameDeals"
REPO = "https://github.com/aa-pumpkin/game-deals"
ICONS = Path(__file__).resolve().parent / "data" / "icons"
MAX_RECENT = 15
esc = GLib.markup_escape_text

CSS = """
.thumb { border-radius: 8px; background: alpha(currentColor, 0.06); }
.shot { border-radius: 10px; }
.pill { font-size: 0.82em; font-weight: 700; padding: 1px 8px; border-radius: 99px;
        background: alpha(currentColor, 0.12); }
.pill.steam { background: alpha(#66c0f4, 0.28); }
.pill.epic { background: alpha(#e0e0e0, 0.22); }
.pill.gog { background: alpha(#a254d4, 0.38); }
.discount { font-weight: 800; padding: 0 6px; border-radius: 4px; background: #4c6b22; color: #beee11; }
.price { font-feature-settings: "tnum"; }
button.claim, button.claim:backdrop { background: @accent_bg_color; color: @accent_fg_color; font-weight: 700; }
button.claim:hover { background: mix(@accent_bg_color, @window_bg_color, 0.15); }
.cheapest { font-weight: 800; color: @success_color; }
.section-title { font-weight: 800; font-size: 1.05em; margin-top: 10px; }
.game-title { font-weight: 700; font-size: 1.05em; }
row.game { padding: 8px; }
.details { margin: 4px 4px 6px 4px; }
"""


# ---------------- фон и картинки ----------------

def run_bg(fn, done=None, fail=None):
    def work():
        try:
            res = fn()
        except Exception as e:  # сеть, разбор ответа
            if fail:
                GLib.idle_add(fail, e)
            else:
                print("game-deals:", e, file=sys.stderr)
            return
        if done:
            GLib.idle_add(done, res)
    threading.Thread(target=work, daemon=True).start()


class Images:
    """Картинки из сети: память + диск (~/.cache/game-deals/img), по 6 загрузок параллельно."""

    def __init__(self):
        self.dir = CACHE / "img"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.mem = {}
        self.waiting = {}
        self.pool = ThreadPoolExecutor(6)
        self._cleanup()

    def _cleanup(self):
        old = time.time() - 30 * 86400
        for f in self.dir.iterdir():
            try:
                if f.stat().st_mtime < old:
                    f.unlink()
            except OSError:
                pass

    def set(self, picture, url):
        url = api.safe_url(url)
        picture._url = url
        if not url:
            picture.set_paintable(None)
            return
        if url in self.mem:
            picture.set_paintable(self.mem[url])
            return
        picture.set_paintable(None)
        if url in self.waiting:
            self.waiting[url].append(picture)
            return
        self.waiting[url] = [picture]
        self.pool.submit(self._load, url)

    def _load(self, url):
        path = self.dir / hashlib.sha1(url.encode()).hexdigest()
        data = None
        try:
            data = path.read_bytes()
        except OSError:
            for _attempt in range(2):
                try:
                    r = api.session.get(url, timeout=api.TIMEOUT)
                    if r.status_code == 200 and r.content:
                        data = r.content
                        path.write_bytes(data)
                        break
                except Exception:
                    time.sleep(1)
        GLib.idle_add(self._done, url, data)

    def _done(self, url, data):
        tex = None
        if data:
            try:
                tex = Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))
            except GLib.Error:
                tex = None
        if tex:
            self.mem[url] = tex
        for pic in self.waiting.pop(url, []):
            if getattr(pic, "_url", None) == url:
                pic.set_paintable(tex)


class FixedPicture(Gtk.Picture):
    """Картинка ровно заданного размера: обычная Gtk.Picture растягивается до размера файла."""

    def __init__(self, w, h, grow=False):
        super().__init__(content_fit=Gtk.ContentFit.COVER, can_shrink=True)
        self._w, self._h, self._grow = w, h, grow

    def do_measure(self, orientation, for_size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            return (self._w if not self._grow else 0), self._w, -1, -1
        return self._h, self._h, -1, -1


def picture(w, h, css="thumb", grow=False):
    p = FixedPicture(w, h, grow)
    p.set_overflow(Gtk.Overflow.HIDDEN)
    p.add_css_class(css)
    p.set_valign(Gtk.Align.CENTER)
    return p


def label(text="", css=(), xalign=0.0, wrap=False, ellipsize=False, markup=False, lines=0):
    l = Gtk.Label(xalign=xalign)
    if markup:
        l.set_markup(text)
    else:
        l.set_text(text)
    for c in css:
        l.add_css_class(c)
    if wrap:
        l.set_wrap(True)
        l.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
    if ellipsize:
        l.set_ellipsize(Pango.EllipsizeMode.END)
    if lines:
        l.set_lines(lines)
    return l


def open_uri(uri, fallback=None):
    try:
        Gio.AppInfo.launch_default_for_uri(uri, None)
    except GLib.Error:
        if fallback:
            open_uri(fallback)
        elif uri.startswith("https://"):
            webbrowser.open(uri)    # на Windows и macOS GIO иногда не находит браузер


def open_steam(appid):
    appid = int(appid)
    open_uri(f"steam://store/{appid}", f"https://store.steampowered.com/app/{appid}/")


def store_css(store):
    return {"Steam": "steam", "Epic Games": "epic", "GOG": "gog"}.get(store, "")


def scrolled(child):
    clamp = Adw.Clamp(maximum_size=900, tightening_threshold=600, child=child)
    sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, child=clamp)
    return sw


# ---------------- раздачи ----------------

class GiveawayRow(Gtk.ListBoxRow):
    def __init__(self, page, item, claimed=False):
        super().__init__(activatable=True)
        self.page, self.item = page, item
        self.add_css_class("game")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_child(box)

        top = Gtk.Box(spacing=12)
        box.append(top)
        pic = picture(150, 72)
        page.images.set(pic, item["image"])
        top.append(pic)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True, valign=Gtk.Align.CENTER)
        top.append(info)
        info.append(label(item["title"], ("game-title",), ellipsize=True))
        meta = Gtk.Box(spacing=8)
        info.append(meta)
        if item["store"]:
            pill = label(item["store"], ("pill", store_css(item["store"])) if store_css(item["store"]) else ("pill",))
            meta.append(pill)
        if item["worth"]:
            meta.append(label(f"<s>{esc(item['worth'], -1)}</s>", ("dim-label",), markup=True))
        tt = api.type_title(item["type"])
        if tt:
            meta.append(label(tt, ("dim-label",)))
        w = label(api.when(item), ())
        if not item["upcoming"] and item["end"] and item["end"] - time.time() < 86400:
            w.add_css_class("error")
        else:
            w.add_css_class("dim-label")
        meta.append(w)

        btns = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        top.append(btns)
        if claimed:
            b = Gtk.Button(label=_("Вернуть"), tooltip_text=_("Снова показывать в списке"))
            b.connect("clicked", lambda *_: page.unclaim(item["id"]))
            btns.append(b)
        else:
            if not item["upcoming"]:
                b = Gtk.Button(icon_name="object-select-symbolic", tooltip_text=_("Уже забрал — убрать из списка"))
                b.add_css_class("flat")
                b.add_css_class("circular")
                b.connect("clicked", lambda *_: page.claim(item["id"]))
                btns.append(b)
            if item["url"]:
                b = Gtk.Button(label=_("Открыть") if item["upcoming"] else _("Забрать"))
                b.add_css_class("pill")
                if not item["upcoming"]:
                    b.add_css_class("claim")
                b.connect("clicked", lambda *_: open_uri(item["url"]))
                btns.append(b)

        self.revealer = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN)
        box.append(self.revealer)
        self.loaded = False

    def toggle(self):
        open_ = not self.revealer.get_reveal_child()
        if open_ and not self.loaded:
            self.loaded = True
            spin = Adw.Spinner(height_request=32, margin_top=8, margin_bottom=8)
            self.revealer.set_child(spin)
            cached = self.page.details.get(self.item["id"])
            if cached:
                self._show(cached)
            else:
                run_bg(lambda: api.giveaway_details(self.item), self._show)
        self.revealer.set_reveal_child(open_)
        return open_

    def _show(self, d):
        self.page.details[self.item["id"]] = d
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=10)
        box.add_css_class("details")
        shots = d.get("screenshots") or []
        if shots:
            car = Adw.Carousel(spacing=12, allow_scroll_wheel=True, halign=Gtk.Align.CENTER)
            for s in shots:
                p = picture(560, 315, "shot")
                p.set_cursor(Gdk.Cursor.new_from_name("pointer"))
                self.page.images.set(p, s["thumb"])
                click = Gtk.GestureClick()
                click.connect("released", lambda *_a, u=s["full"]: open_uri(u))
                p.add_controller(click)
                car.append(p)
            box.append(car)
            if len(shots) > 1:
                box.append(Adw.CarouselIndicatorDots(carousel=car))
        if d.get("description"):
            box.append(label(d["description"], wrap=True))
        facts = [x for x in (d.get("genres"), d.get("developer"), d.get("released")) if x]
        if facts:
            box.append(label(" · ".join(facts), ("dim-label",), wrap=True))
        r = d.get("reviews")
        if r:
            n = api._group(str(r["total"]))
            css = "success" if r["percent"] >= 70 else "warning" if r["percent"] >= 40 else "error"
            box.append(label(_("Отзывы Steam: {text} · {percent}% из {total}").format(
                text=r["text"], percent=r["percent"], total=n), (css,), wrap=True))
        if d.get("steamUrl"):
            b = Gtk.Button(label=_("Страница в Steam"), halign=Gtk.Align.START)
            b.add_css_class("pill")
            appid = d["steamUrl"].rstrip("/").rsplit("/", 1)[-1]
            b.connect("clicked", lambda *_: open_steam(appid))
            box.append(b)
        self.revealer.set_child(box)


class FreePage(Gtk.Box):
    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win, self.store, self.images = win, win.store, win.images
        self.details = {}
        self.expanded = set()
        c = self.store.cache.get("free", {})
        self.current = c.get("current", [])
        self.upcoming = c.get("upcoming", [])
        self.updated = c.get("updatedAt", 0)

        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                               margin_top=12, margin_bottom=18, margin_start=12, margin_end=12)
        self.append(scrolled(self.content))
        self.render()

    # данные
    def matching(self):
        items = notify.free_matching(self.current, self.store)
        return sorted(items, key=lambda i: (i["end"] or float("inf"), i["title"].lower()))

    def count(self):
        hidden = set(self.store.get("hidden"))
        return sum(1 for i in self.matching() if i["id"] not in hidden)

    def refresh(self, done):
        def ok(r):
            self.current = r["current"]
            if r["upcoming"] is not None:
                self.upcoming = r["upcoming"]
            self.updated = time.time()
            ids = {i["id"] for i in self.current}
            self.store.set("hidden", [h for h in self.store.get("hidden") if h in ids])
            self.store.cache["free"] = {"current": self.current, "upcoming": self.upcoming, "updatedAt": self.updated}
            self.store.save_cache()
            fresh = notify.new_free(self.store, self.current)
            if self.store.get("notifyFree") and fresh:
                run_bg(lambda: notify.announce_free(fresh))   # картинки для уведомлений качаются из сети
            self.render()
            done(None)

        run_bg(api.fetch_giveaways, ok, lambda e: done(_("Раздачи: {error}").format(error=e)))

    def claim(self, gid):
        self.store.set("hidden", self.store.get("hidden") + [gid])
        self.render()
        self.win.toast(_("Убрал из списка. Вернуть можно внизу, в «Уже забрал»"))

    def unclaim(self, gid):
        self.store.set("hidden", [h for h in self.store.get("hidden") if h != gid])
        self.render()

    # вид
    def _list(self, items, claimed=False):
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lb.add_css_class("boxed-list")
        for it in items:
            row = GiveawayRow(self, it, claimed)
            lb.append(row)
            if it["id"] in self.expanded:
                row.toggle()
        lb.connect("row-activated", self._activated)
        return lb

    def _activated(self, _lb, row):
        if row.toggle():
            self.expanded.add(row.item["id"])
        else:
            self.expanded.discard(row.item["id"])

    def render(self):
        while (ch := self.content.get_first_child()):
            self.content.remove(ch)
        hidden = set(self.store.get("hidden"))
        match = self.matching()
        avail = [i for i in match if i["id"] not in hidden]
        claimed = [i for i in match if i["id"] in hidden]
        now = time.time()
        soon = [i for i in self.upcoming if i["start"] > now] if self.store.get("showUpcoming") else []

        if not self.current and not self.updated:
            self.content.append(Adw.StatusPage(icon_name="folder-download-symbolic", title=_("Загружаю раздачи…")))
            return

        self.content.append(label(_("Сейчас бесплатно · {n}").format(n=len(avail)), ("section-title",)))
        if avail:
            self.content.append(self._list(avail))
        else:
            self.content.append(label(_("Новых раздач нет — всё уже забрано 🎉"), ("dim-label",)))

        if soon:
            self.content.append(label(_("Скоро в Epic Games"), ("section-title",)))
            self.content.append(self._list(soon))

        if claimed:
            exp = Gtk.Expander(label=_("Уже забрал · {n}").format(n=len(claimed)), margin_top=8)
            exp.set_child(self._list(claimed, claimed=True))
            self.content.append(exp)

        if self.updated:
            when = time.strftime("%d.%m %H:%M", time.localtime(self.updated))
            self.content.append(label(_("Обновлено {time} · данные GamerPower и Epic Games").format(time=when),
                                      ("dim-label", "caption"), xalign=0.5, wrap=True))
        self.win.update_badges()


# ---------------- Steam ----------------

class GameRow(Gtk.ListBoxRow):
    def __init__(self, page, game, kind):
        super().__init__(activatable=True)
        self.page, self.game, self.kind = page, game, kind
        self.add_css_class("game")
        gid = str(game["id"])
        prices = page.prices.get(gid)
        base, rt = page.store.get("base"), page.rates
        conv = api.converted(prices, rt, base)
        best = api.cheapest(conv)
        disc = api.max_discount(prices)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_child(box)
        top = Gtk.Box(spacing=12)
        box.append(top)
        pic = picture(128, 48)
        page.images.set(pic, game.get("image"))
        top.append(pic)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True, valign=Gtk.Align.CENTER)
        top.append(info)
        title = Gtk.Box(spacing=8)
        info.append(title)
        title.append(label(game.get("name", ""), ("game-title",), ellipsize=True))
        if disc:
            title.append(label(f"−{disc}%", ("discount",)))

        line = Gtk.Box(spacing=16)
        info.append(line)
        if prices and all(p.get("t") == "na" for p in prices.values()):
            line.append(label(_("пока не продаётся"), ("dim-label",)))
        for code, _cur, _sym, flag, _t in ([] if line.get_first_child() else api.REGIONS):
            p = (prices or {}).get(code)
            l = label(f"{flag} {api.price_text(p, code)}", ("price",))
            if code == best:
                l.add_css_class("cheapest")
            elif not p or p.get("t") != "paid":
                l.add_css_class("dim-label")
            line.append(l)

        if kind == "wish" and len(page.store.get("accounts")) > 1:
            names = [page.account_name(o) for o in game.get("owners", [])]
            info.append(label(_("в вишлисте: {names}").format(names=", ".join(n for n in names if n)),
                               ("dim-label", "caption")))

        self.revealer = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN)
        box.append(self.revealer)
        self.built = False

    def toggle(self):
        open_ = not self.revealer.get_reveal_child()
        if open_ and not self.built:
            self.built = True
            self.revealer.set_child(self._details())
        self.revealer.set_reveal_child(open_)
        return open_

    def _details(self):
        page, game = self.page, self.game
        prices = page.prices.get(str(game["id"]))
        base, rt = page.store.get("base"), page.rates
        conv = api.converted(prices, rt, base)
        best = api.cheapest(conv)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=10)
        box.add_css_class("details")

        grid = Gtk.Grid(column_spacing=18, row_spacing=6)
        box.append(grid)
        for r, (code, _cur, _sym, flag, title) in enumerate(api.REGIONS):
            p = (prices or {}).get(code)
            grid.attach(label(f"{flag}  {_(title)}"), 0, r, 1, 1)
            if not p or p.get("t") == "na":
                grid.attach(label(_("не продаётся") if p else "…", ("dim-label",)), 1, r, 1, 1)
                continue
            if p and p.get("t") == "paid" and p.get("d"):
                txt = f"<b>{esc(api.money(p['f'], code), -1)}</b>  <s>{esc(api.money(p['i'], code), -1)}</s>"
            else:
                txt = f"<b>{esc(api.price_text(p, code), -1)}</b>"
            grid.attach(label(txt, ("price",), markup=True), 1, r, 1, 1)
            note = ""
            if code in conv:
                if code != base:
                    note = "≈ " + api.money(conv[code], base)
                if best:
                    if code == best:
                        note += ("  ·  " if note else "") + _("дешевле всех")
                    else:
                        note += ("  ·  " if note else "") + f"+{round((conv[code] / conv[best] - 1) * 100)}%"
            nl = label(note, ("price",))
            nl.add_css_class("cheapest" if code == best else "dim-label")
            grid.attach(nl, 2, r, 1, 1)

        end = api.discount_end(prices)
        if end:
            box.append(label(_("Скидка до {date}").format(date=api.short_date(end)), ("dim-label",)))

        btns = Gtk.Box(spacing=8)
        box.append(btns)
        b = Gtk.Button(label=_("Открыть в Steam"))
        b.add_css_class("pill")
        b.connect("clicked", lambda *_: open_steam(game["id"]))
        btns.append(b)
        if self.kind == "recent":
            b = Gtk.Button(label=_("Убрать из недавних"))
            b.add_css_class("pill")
            b.add_css_class("flat")
            b.connect("clicked", lambda *_: page.remove_recent(game["id"]))
            btns.append(b)
        return box


class SteamPage(Gtk.Box):
    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win, self.store, self.images = win, win.store, win.images
        c = self.store.cache.get("steam", {})
        self.recent = c.get("recent", [])
        self.wishlist = c.get("wishlist", [])
        self.prices = {str(k): v for k, v in (c.get("prices") or {}).items()}
        self.rates = c.get("rates")
        self.updated = c.get("updatedAt", 0)
        self.results = None       # результаты поиска или None
        self.search_seq = 0
        self.expanded = set()

        bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                      margin_top=12, margin_start=12, margin_end=12)
        clamp = Adw.Clamp(maximum_size=900, tightening_threshold=600, child=bar)
        self.append(clamp)

        self.search = Gtk.SearchEntry(placeholder_text=_("Найти игру в Steam…"))
        self.search.connect("search-changed", self._search_changed)
        self.search.connect("stop-search", lambda *_: self.search.set_text(""))
        bar.append(self.search)

        row = Gtk.Box(spacing=8)
        bar.append(row)
        self.view = Adw.ToggleGroup()
        self.view.add(Adw.Toggle(name="recent", label=_("Недавние")))
        self.wish_toggle = Adw.Toggle(name="wish", label=_("Вишлист"))
        self.view.add(self.wish_toggle)
        self.view.set_active_name(self.store.get("steamView"))
        self.view.connect("notify::active-name", self._view_changed)
        row.append(self.view)

        self.filters = Gtk.Box(spacing=8, hexpand=True, halign=Gtk.Align.END)
        row.append(self.filters)
        self.sort = Gtk.DropDown.new_from_strings([_(t) for _k, t in api.SORTS])
        keys = [k for k, _t in api.SORTS]
        self.sort.set_selected(keys.index(self.store.get("wishSort")) if self.store.get("wishSort") in keys else 0)
        self.sort.connect("notify::selected", lambda *_: (self.store.set("wishSort", keys[self.sort.get_selected()]),
                                                          self.render()))
        self.filters.append(self.sort)
        self.account = Gtk.DropDown()
        self.account.connect("notify::selected", self._account_changed)
        self.filters.append(self.account)
        self.only = Gtk.ToggleButton(label=_("Со скидкой"), active=self.store.get("onlyDiscount"))
        self.only.connect("toggled", lambda b: (self.store.set("onlyDiscount", b.get_active()), self.render()))
        self.filters.append(self.only)

        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                               margin_top=10, margin_bottom=18, margin_start=12, margin_end=12)
        self.append(scrolled(self.content))
        self.fill_accounts()
        self.render()

    # --- данные ---
    def account_name(self, sid):
        return next((a["name"] for a in self.store.get("accounts") if a["steamId"] == sid), "")

    def fill_accounts(self):
        accs = self.store.get("accounts")
        self._filling = True
        self.account.set_model(Gtk.StringList.new([_("Все аккаунты")] + [a["name"] for a in accs]))
        cur = self.store.get("wishAccount")
        idx = next((k + 1 for k, a in enumerate(accs) if a["steamId"] == cur), 0)
        self.account.set_selected(idx)
        self.account.set_visible(len(accs) > 1)
        self._filling = False

    def _account_changed(self, *_):
        if getattr(self, "_filling", False):
            return
        i = self.account.get_selected()
        accs = self.store.get("accounts")
        self.store.set("wishAccount", accs[i - 1]["steamId"] if 0 < i <= len(accs) else "")
        self.render()

    def discount_count(self):
        return sum(1 for w in self.visible_wishlist(filters=False) if api.max_discount(self.prices.get(str(w["id"]))))

    def visible_wishlist(self, filters=True):
        known = [a["steamId"] for a in self.store.get("accounts")]
        only = self.store.get("wishAccount") if filters else ""
        only_disc = self.store.get("onlyDiscount") if filters else False
        lst = []
        for w in self.wishlist:
            owners = [o for o in w.get("owners", []) if o in known]
            if not owners:
                continue
            if only_disc and not api.max_discount(self.prices.get(str(w["id"]))):
                continue
            if only and only in known and only not in owners:
                continue
            lst.append(dict(w, owners=owners))
        if not filters:
            return lst
        base = self.store.get("base")

        def best(w):
            return api.best_value(self.prices.get(str(w["id"])), self.rates, base)

        sort = self.store.get("wishSort")
        if sort in ("cheap", "expensive"):
            sign = 1 if sort == "cheap" else -1
            lst.sort(key=lambda w: (best(w) is None, sign * (best(w) or 0)))
        elif sort == "added":
            lst.sort(key=lambda w: -w.get("added", 0))
        elif sort == "name":
            lst.sort(key=lambda w: w.get("name", "").lower())
        else:
            lst.sort(key=lambda w: (-api.max_discount(self.prices.get(str(w["id"]))), -w.get("added", 0)))
        return lst

    def refresh(self, done):
        accounts = self.store.get("accounts")
        recent_ids = [g["id"] for g in self.recent]

        def work():
            rt = api.rates()
            wishes = api.wishlists(accounts)
            games, prices = api.fetch_prices(recent_ids + [w["id"] for w in wishes])
            return rt, wishes, games, prices

        def ok(res):
            rt, wishes, games, prices = res
            self.rates = rt
            old = {w["id"]: w for w in self.wishlist}
            wl = []
            for e in wishes:
                g = games.get(e["id"]) or old.get(e["id"])
                if g:
                    wl.append({"id": e["id"], "name": g["name"], "image": g.get("image", ""),
                               "owners": e["owners"], "added": e["added"]})
            self.wishlist = wl
            self.recent = [games.get(g["id"], g) for g in self.recent]
            self.prices.update({str(k): v for k, v in prices.items()})
            self.updated = time.time()
            self.save()
            sales = notify.new_sales(self.store, self.wishlist, self.prices)
            if self.store.get("notifySales") and sales:
                prices, rates, base = dict(self.prices), self.rates, self.store.get("base")
                run_bg(lambda: notify.announce_sales(sales, prices, rates, base))
            self.render()
            done(None)

        run_bg(work, ok, lambda e: done(f"Steam: {e}"))

    def save(self):
        keep = {str(g["id"]) for g in self.recent + self.wishlist}
        self.store.cache["steam"] = {
            "recent": self.recent, "wishlist": self.wishlist,
            "prices": {k: v for k, v in self.prices.items() if k in keep},
            "rates": self.rates, "updatedAt": self.updated,
        }
        self.store.save_cache()

    def open_game(self, game):
        g = {"id": int(game["id"]), "name": game["name"], "image": game.get("image", "")}
        self.recent = [g] + [x for x in self.recent if x["id"] != g["id"]]
        self.recent = self.recent[:MAX_RECENT]
        self.save()

    def remove_recent(self, gid):
        self.recent = [g for g in self.recent if g["id"] != gid]
        self.expanded.discard(("recent", gid))
        self.save()
        self.render()

    # --- поиск ---
    def _search_changed(self, entry):
        self.search_seq += 1
        seq = self.search_seq
        term = entry.get_text().strip()
        if not term:
            self.results = None
            self.render()
            return

        def found(res):
            if seq != self.search_seq:
                return
            self.results = res[:10]
            self.render()
            ids = [r["id"] for r in self.results if str(r["id"]) not in self.prices]
            if ids:
                def priced(r):
                    games, prices = r
                    self.prices.update({str(k): v for k, v in prices.items()})
                    for g in self.results or []:
                        if g["id"] in games and games[g["id"]].get("image"):
                            g["image"] = games[g["id"]]["image"]
                    if seq == self.search_seq:
                        self.render()
                need_rates = self.rates is None

                def work():
                    if need_rates:
                        self.rates = api.rates()
                    return api.fetch_prices(ids)
                run_bg(work, priced)

        def failed(e):
            if seq == self.search_seq:
                self.win.toast(_("Поиск: {error}").format(error=e))

        run_bg(lambda: api.search(term), found, failed)

    def _view_changed(self, *_):
        self.store.set("steamView", self.view.get_active_name())
        self.render()

    # --- вид ---
    def _list(self, games, kind):
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lb.add_css_class("boxed-list")
        for g in games:
            row = GameRow(self, g, kind)
            lb.append(row)
            if (kind, g["id"]) in self.expanded:
                row.toggle()
        lb.connect("row-activated", self._activated)
        return lb

    def _activated(self, _lb, row):
        key = (row.kind, row.game["id"])
        if row.toggle():
            self.expanded.add(key)
            if row.kind == "search":
                self.open_game(row.game)
        else:
            self.expanded.discard(key)

    def render(self):
        while (ch := self.content.get_first_child()):
            self.content.remove(ch)
        view = self.view.get_active_name()
        searching = self.results is not None
        n = self.discount_count()
        self.wish_toggle.set_label(_("Вишлист · {n} со скидкой").format(n=n) if n else _("Вишлист"))
        self.filters.set_visible(view == "wish" and not searching)
        self.win.update_badges()

        if searching:
            if self.results:
                self.content.append(label(_("Результаты поиска"), ("section-title",)))
                self.content.append(self._list(self.results, "search"))
            else:
                self.content.append(label(_("Ничего не нашлось"), ("dim-label",)))
        elif view == "wish":
            if not self.store.get("accounts"):
                st = Adw.StatusPage(icon_name="starred-symbolic", title=_("Нет аккаунтов"),
                                    description=_("Добавь ссылку на профиль Steam в настройках — "
                                                  "здесь появится вишлист с ценами"))
                b = Gtk.Button(label=_("Открыть настройки"), halign=Gtk.Align.CENTER)
                b.add_css_class("pill")
                b.add_css_class("suggested-action")
                b.connect("clicked", lambda *_: self.win.show_settings())
                st.set_child(b)
                self.content.append(st)
            else:
                lst = self.visible_wishlist()
                if lst:
                    self.content.append(self._list(lst, "wish"))
                elif self.wishlist:
                    self.content.append(label(_("Под фильтр ничего не попало"), ("dim-label",)))
                else:
                    self.content.append(label(_("Вишлист пуст или скрыт настройками приватности Steam"),
                                              ("dim-label",), wrap=True))
        else:
            if self.recent:
                self.content.append(self._list(self.recent, "recent"))
            else:
                self.content.append(Adw.StatusPage(
                    icon_name="system-search-symbolic", title=_("Найди игру"),
                    description=_("Введи название сверху — увидишь цены в Германии, Казахстане и России. "
                                  "Открытые игры остаются здесь")))

        foot = []
        if self.rates:
            d = str(self.rates.get("date", ""))
            d = ".".join(reversed(d.split("-"))) if d.count("-") == 2 else d
            foot.append(api.rate_text(self.rates, self.store.get("base")) + "  ·  " + _("курс ЦБ на {date}").format(date=d))
        if self.updated:
            foot.append(_("Обновлено {time}").format(time=time.strftime("%d.%m %H:%M", time.localtime(self.updated))))
        if foot:
            self.content.append(label("\n".join(foot), ("dim-label", "caption"), xalign=0.5, wrap=True))


# ---------------- настройки ----------------

class Settings(Adw.PreferencesDialog):
    def __init__(self, win):
        super().__init__(title=_("Настройки"), search_enabled=False)
        self.win, self.store = win, win.store

        # --- общие ---
        page = Adw.PreferencesPage(title=_("Общие"), icon_name="emblem-system-symbolic")
        self.add(page)
        g = Adw.PreferencesGroup()
        page.add(g)
        langs = ["auto", "ru", "en"]
        lang = Adw.ComboRow(title=_("Язык"), subtitle=_("Применится после перезапуска"),
                            model=Gtk.StringList.new([_("Как в системе"), "Русский", "English"]))
        lang.set_selected(langs.index(self.store.get("lang")) if self.store.get("lang") in langs else 0)
        lang.connect("notify::selected", lambda r, _p: self.store.set("lang", langs[r.get_selected()]))
        g.add(lang)

        g = Adw.PreferencesGroup(title=_("Уведомления"))
        page.add(g)
        g.add(self._switch("notifyFree", _("Уведомлять о новых раздачах"), _("Только из выбранных магазинов")))
        g.add(self._switch("notifySales", _("Уведомлять о скидках"),
                           _("Когда на игру из вишлиста появляется скидка или она растёт")))
        if background.supported():
            self.bg = Adw.SwitchRow(title=_("Проверять в фоне"),
                                    subtitle=_("Когда окно закрыто: раз в час и при входе в систему"),
                                    active=background.enabled())
            self.bg.connect("notify::active", self._background_changed)
            g.add(self.bg)

        # --- Steam ---
        page = Adw.PreferencesPage(title="Steam", icon_name="applications-games-symbolic")
        self.add(page)
        self.accs = Adw.PreferencesGroup(title=_("Аккаунты для вишлиста"),
                                         description=_("Вишлисты объединяются. Профиль и вишлист должны быть открытыми"))
        page.add(self.accs)
        self.acc_rows = []
        self.entry = Adw.EntryRow(title=_("Ссылка на профиль, steamid или имя"), show_apply_button=True)
        self.entry.connect("apply", self._add_account)
        self.fill_accounts()

        g = Adw.PreferencesGroup(title=_("Цены"))
        page.add(g)
        self.base = Adw.ComboRow(title=_("Основная валюта"), subtitle=_("В ней сравниваются регионы, по курсу ЦБ"),
                                 model=Gtk.StringList.new([_("€ евро"), _("₸ тенге"), _("₽ рубли")]))
        codes = [r[0] for r in api.REGIONS]
        self.base.set_selected(codes.index(self.store.get("base")))
        self.base.connect("notify::selected", lambda r, _p: (self.store.set("base", codes[r.get_selected()]),
                                                             win.steam.render()))
        g.add(self.base)
        hours = Adw.SpinRow.new_with_range(1, 24, 1)
        hours.set_title(_("Обновлять цены каждые, ч"))
        hours.set_value(self.store.get("refreshHours"))
        hours.connect("notify::value", lambda r, _p: self.store.set("refreshHours", int(r.get_value())))
        g.add(hours)

        # --- раздачи ---
        page = Adw.PreferencesPage(title=_("Раздачи"), icon_name="folder-download-symbolic")
        self.add(page)
        g = Adw.PreferencesGroup(title=_("Магазины"))
        page.add(g)
        for key, title in (("Steam", "Steam"), ("Epic Games", "Epic Games"), ("GOG", "GOG"),
                           ("other", _("Другие (itch.io, IndieGala и т. д.)"))):
            g.add(self._store_switch(key, title))
        g = Adw.PreferencesGroup(title=_("Что показывать"))
        page.add(g)
        for key, title, sub in (("showExtras", _("DLC, бета-тесты и предметы"), _("Иначе только полные игры")),
                                ("showOther", _("Мобильные и консольные"), _("Иначе только для ПК")),
                                ("showUpcoming", _("Скоро в Epic Games"), _("Будущие бесплатные игры Epic"))):
            row = Adw.SwitchRow(title=title, subtitle=sub, active=self.store.get(key))
            row.connect("notify::active", lambda r, _p, k=key: (self.store.set(k, r.get_active()), win.free.render()))
            g.add(row)

    def _background_changed(self, row, _p):
        on = row.get_active()
        if on == background.enabled():
            return

        def fail(e):
            row.set_active(background.enabled())
            self.add_toast(Adw.Toast(title=_("Не удалось настроить фоновую проверку: {error}").format(error=e),
                                     timeout=6))

        run_bg(lambda: background.set_enabled(on), None, fail)

    def _switch(self, key, title, sub):
        row = Adw.SwitchRow(title=title, subtitle=sub, active=self.store.get(key))
        row.connect("notify::active", lambda r, _p: self.store.set(key, r.get_active()))
        return row

    def _store_switch(self, key, title):
        row = Adw.SwitchRow(title=title, active=key in self.store.get("stores"))

        def changed(r, _p):
            st = [s for s in self.store.get("stores") if s != key]
            if r.get_active():
                st.append(key)
            self.store.set("stores", st)
            self.win.free.render()
        row.connect("notify::active", changed)
        return row

    def fill_accounts(self):
        for r in self.acc_rows:
            self.accs.remove(r)
        self.acc_rows = []
        for a in self.store.get("accounts"):
            row = Adw.ActionRow(title=GLib.markup_escape_text(a["name"]), subtitle=a["steamId"])
            av = Adw.Avatar(size=32, text=a["name"], show_initials=True)
            row.add_prefix(av)
            if a.get("avatar"):
                pic = Gtk.Picture()
                pic._url = None

                def apply(*_x, av=av, pic=pic):
                    p = pic.get_paintable()
                    if p:
                        av.set_custom_image(p)
                pic.connect("notify::paintable", apply)
                self.win.images.set(pic, a["avatar"])
                apply()
                row._pic = pic
            b = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text=_("Удалить"))
            b.add_css_class("flat")
            b.connect("clicked", lambda *_x, sid=a["steamId"]: self._remove(sid))
            row.add_suffix(b)
            self.accs.add(row)
            self.acc_rows.append(row)
        self.accs.add(self.entry)
        self.acc_rows.append(self.entry)

    def _remove(self, sid):
        self.store.set("accounts", [a for a in self.store.get("accounts") if a["steamId"] != sid])
        self.fill_accounts()
        self.win.accounts_changed()

    def _add_account(self, entry):
        text = entry.get_text().strip()
        if not text:
            return
        entry.set_sensitive(False)

        def ok(acc):
            entry.set_sensitive(True)
            accs = self.store.get("accounts")
            if any(a["steamId"] == acc["steamId"] for a in accs):
                self.add_toast(Adw.Toast(title=_("Этот аккаунт уже добавлен")))
                return
            self.store.set("accounts", accs + [acc])
            entry.set_text("")
            self.fill_accounts()
            self.win.accounts_changed()

        def fail(e):
            entry.set_sensitive(True)
            self.add_toast(Adw.Toast(title=str(e)))

        run_bg(lambda: api.resolve_profile(text), ok, fail)


# ---------------- окно ----------------

class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=_("Раздачи и цены"), icon_name=APP_ID)
        self.store = app.store
        self.images = app.images
        self.set_default_size(self.store.get("width"), self.store.get("height"))
        self.set_size_request(420, 400)
        self.loading = 0
        self.errors = []

        self.toasts = Adw.ToastOverlay()
        tv = Adw.ToolbarView()
        self.toasts.set_child(tv)
        self.set_content(self.toasts)

        header = Adw.HeaderBar()
        tv.add_top_bar(header)
        self.stack = Adw.ViewStack()
        tv.set_content(self.stack)
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        self.refresh_btn = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text=_("Обновить (Ctrl+R)"))
        self.refresh_btn.connect("clicked", lambda *_: self.refresh())
        self.spinner = Adw.Spinner(visible=False)
        header.pack_start(self.refresh_btn)
        header.pack_start(self.spinner)
        menu = Gio.Menu()
        menu.append(_("Настройки"), "win.settings")
        menu.append(_("О программе"), "win.about")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text=_("Меню"),
                                       primary=True))

        self.free = FreePage(self)
        self.steam = SteamPage(self)
        self.p_free = self.stack.add_titled_with_icon(self.free, "free", _("Бесплатно"), "folder-download-symbolic")
        self.p_steam = self.stack.add_titled_with_icon(self.steam, "steam", _("Steam цены"), "applications-games-symbolic")
        self.stack.set_visible_child_name(self.store.get("tab"))
        self.stack.connect("notify::visible-child-name",
                           lambda *_: self.store.set("tab", self.stack.get_visible_child_name()))
        self.update_badges()

        self.connect("close-request", self._closing)
        self._add_action("refresh", lambda *_: self.refresh(), ["<Ctrl>r", "F5"])
        self._add_action("search", self._focus_search, ["<Ctrl>f"])
        self._add_action("close", lambda *_: self.close(), ["<Ctrl>w", "<Ctrl>q"])
        self._add_action("settings", lambda *_: self.show_settings(), ["<Ctrl>comma"])
        self._add_action("about", lambda *_: self.show_about(), [])

        GLib.timeout_add_seconds(5 * 60, self._tick)
        GLib.idle_add(self._startup_refresh)

    def _add_action(self, name, cb, accels):
        a = Gio.SimpleAction.new(name, None)
        a.connect("activate", cb)
        self.add_action(a)
        self.get_application().set_accels_for_action("win." + name, accels)

    def _focus_search(self, *_):
        self.stack.set_visible_child_name("steam")
        self.steam.search.grab_focus()

    def _closing(self, *_):
        w, h = self.get_default_size()
        if not self.is_maximized() and w > 0:
            self.store.settings.update(width=w, height=h)
            self.store.save_settings()
        return False

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(text), timeout=4))

    def update_badges(self):
        if not hasattr(self, "p_steam"):
            return
        self.p_free.set_badge_number(self.free.count())
        self.p_free.set_needs_attention(self.free.count() > 0)
        self.p_steam.set_badge_number(self.steam.discount_count())

    def show_settings(self):
        Settings(self).present(self)

    def show_about(self):
        Adw.AboutDialog(
            application_name=_("Раздачи и цены"), application_icon=APP_ID, version=__version__,
            developer_name="pumpkin_aa", website=REPO, issue_url=REPO + "/issues",
            license_type=Gtk.License.MIT_X11, comments=_("Бесплатные раздачи игр и цены Steam по регионам"),
        ).present(self)

    def accounts_changed(self):
        self.steam.fill_accounts()
        self.refresh(steam_only=True)

    def _stale(self):
        now = time.time()
        return (now - self.free.updated > 30 * 60,
                now - self.steam.updated > self.store.get("refreshHours") * 3600)

    def _startup_refresh(self):
        free, steam = self._stale()
        if free or steam:
            self.refresh(free=free, steam=steam)
        return False

    def _tick(self):
        free, steam = self._stale()
        if (free or steam) and not self.loading:
            self.refresh(free=free, steam=steam, quiet=True)
        self.free.render() if not self.loading else None
        return True

    def refresh(self, free=True, steam=True, steam_only=False, quiet=False):
        if steam_only:
            free = False
        if self.loading:
            return
        jobs = [p for p, on in ((self.free, free), (self.steam, steam)) if on]
        if not jobs:
            return
        self.loading = len(jobs)
        self.errors = []
        self.refresh_btn.set_visible(False)
        self.spinner.set_visible(True)

        def done(err):
            if err:
                self.errors.append(err)
            self.loading -= 1
            if self.loading == 0:
                self.refresh_btn.set_visible(True)
                self.spinner.set_visible(False)
                if self.errors and not quiet:
                    self.toast(_("Не удалось обновить: {errors}").format(errors="; ".join(self.errors)))

        for p in jobs:
            p.refresh(done)


class App(Adw.Application):
    def __init__(self, smoke=False):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.win = None
        self.smoke = smoke
        self.smoke_ok = False

    def do_startup(self):
        Adw.Application.do_startup(self)
        self.store = Store()
        i18n.init(self.store.get("lang"))
        self.images = Images()
        display = Gdk.Display.get_default()
        Gtk.IconTheme.get_for_display(display).add_search_path(str(ICONS))
        Gtk.Window.set_default_icon_name(APP_ID)
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(display, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        # Если есть цвета DankMaterialShell (matugen), окно берёт их, чтобы быть в общей теме.
        dank = Path.home() / ".config/gtk-4.0/dank-colors.css"
        if dank.exists():
            p = Gtk.CssProvider()
            p.load_from_path(str(dank))
            Gtk.StyleContext.add_provider_for_display(display, p, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        if not self.smoke:
            background.hold_window_lock()

    def do_activate(self):
        if not self.win:
            self.win = Window(self)
        self.win.present()
        if self.smoke:
            GLib.timeout_add_seconds(8, self._smoke_done)

    def _smoke_done(self):
        """Проверка сборки: окно открылось, вкладки и настройки строятся без ошибок."""
        self.smoke_ok = self.win.get_mapped()
        shot = os.environ.get("GAME_DEALS_SMOKE_SHOT")     # снимок окна для проверки сборки в CI
        if shot:
            for name in ("free", "steam"):
                self.win.stack.set_visible_child_name(name)
                while GLib.MainContext.default().iteration(False):
                    pass
                snap = Gtk.Snapshot()
                Gtk.WidgetPaintable.new(self.win).snapshot(snap, self.win.get_width(), self.win.get_height())
                node = snap.to_node()
                if node:        # снимок не обязателен: без него проверка всё равно считается
                    self.win.get_renderer().render_texture(node, None).save_to_png(f"{shot}-{name}.png")
        self.win.stack.set_visible_child_name("steam")
        Settings(self.win)
        print("smoke:", "ok" if self.smoke_ok else "window not shown", flush=True)
        self.quit()
        return False


def main(smoke=False):
    app = App(smoke)
    if smoke:
        sys.excepthook = lambda *a: (sys.__excepthook__(*a), os._exit(1))
        code = app.run([sys.argv[0]])
        return code or (0 if app.smoke_ok else 1)
    return app.run([sys.argv[0]])
