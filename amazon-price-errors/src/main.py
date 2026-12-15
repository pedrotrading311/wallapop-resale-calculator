import asyncio
import os
import re
import time
from datetime import datetime, timezone

import requests
from apify import Actor

from . import amazon
from .amazon import MARKETS
from .analysis import VERDICTS, judge, post_text, telegram_html
from .categories import category_url
from .fx import FX
from .report import build as build_report
from .resale import resale_value

SEEN_STORE = "amazon-price-errors-seen"
QUEUE_STORE = "amazon-price-errors-queue"
HISTORY_STORE = "amazon-price-history"
FORGET_DAYS = 10
HISTORY_POINTS = 60
HISTORY_ITEMS = 5000
EUR_HELPERS = ["de", "fr", "it", "es"]


# ----------------------------------------------------------------------------- delivery
def _post(url: str, **kw) -> bool:
    try:
        return requests.post(url, timeout=15, **kw).ok
    except Exception:
        return False


def tg_send(token: str, chat: str, d: dict, lang: str) -> bool:
    payload = {"chat_id": chat, "parse_mode": "HTML"}
    if d.get("image") and _post(f"https://api.telegram.org/bot{token}/sendPhoto",
                                json={**payload, "photo": d["image"], "caption": telegram_html(d, lang)[:1020]}):
        return True
    return _post(f"https://api.telegram.org/bot{token}/sendMessage", json={**payload, "text": telegram_html(d, lang)})


def deliver_instant(d: dict, cfg: dict) -> None:
    """VIP chat, Discord and webhooks get every deal immediately."""
    if cfg["tg_token"] and cfg["vip"]:
        tg_send(cfg["tg_token"], cfg["vip"], d, cfg["lang"])
    if cfg["discord"]:
        _post(cfg["discord"], json={"content": post_text(d, cfg["lang"])[:1900]})
    if cfg["webhook"]:
        _post(cfg["webhook"], json=d)


def in_quiet_hours(ts: float, quiet: tuple | None, tz: str) -> bool:
    if not quiet:
        return False
    try:
        from zoneinfo import ZoneInfo
        h = datetime.fromtimestamp(ts, ZoneInfo(tz)).hour
    except Exception:
        h = datetime.fromtimestamp(ts, timezone.utc).hour
    a, b = quiet
    return a <= h < b if a < b else (h >= a or h < b)


def parse_quiet(text: str | None) -> tuple | None:
    import re
    m = re.match(r"^\s*(\d{1,2})\s*[-–]\s*(\d{1,2})\s*$", text or "")
    return (int(m.group(1)) % 24, int(m.group(2)) % 24) if m else None


# ----------------------------------------------------------------------------- helpers
def _plain(t: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def seconds_left() -> float:
    """Apify kills the run at its timeout: stop early to save results, history and the report."""
    at = os.environ.get("ACTOR_TIMEOUT_AT") or os.environ.get("APIFY_TIMEOUT_AT")
    if not at:
        return 1e9
    try:
        return (datetime.fromisoformat(at.replace("Z", "+00:00")) - datetime.now(timezone.utc)).total_seconds()
    except Exception:
        return 1e9


def ratio(a) -> float:
    """Price / list price (unknown list price goes after the known deep discounts)."""
    return a.precio / a.tachado if a.tachado else 0.6


ACCESSORY = re.compile(r"\b(fur|para|per|pour|for|voor|compatible|compatibles|kompatibel|compatibile|adatto|"
                       r"geeignet|apto|replacement|ersatz|recambio|ricambio)\b[^.]{0,25}$")


def matches(keyword: str, title: str) -> bool:
    """Every word of the keyword must appear in the title (accents and case ignored),
    and the keyword must not be the TARGET of an accessory ('stand for Dyson', 'filtro para Dyson')."""
    t = _plain(title)
    words = _plain(keyword).split()
    if not all(w in t for w in words):
        return False
    before = t[:t.find(words[0])]
    return not ACCESSORY.search(before)


# Related marketplaces in OTHER currencies that usually share ASINs (used when no same-currency peer exists)
RELATED = {"us": ["ca", "uk"], "ca": ["us"], "mx": ["us"], "br": ["us"], "uk": ["de", "fr"], "in": ["uk", "us"],
           "au": ["us", "uk"], "jp": ["us"], "pl": ["de"], "se": ["de"], "ie": [], "es": [], "de": [], "it": [],
           "fr": [], "nl": [], "be": []}


def cross_countries(cc: str, selected: list[str]) -> list[str]:
    cur = MARKETS[cc][3]
    same = [c for c in selected if c != cc and MARKETS[c][3] == cur]
    if not same and cur == "EUR":
        same = [c for c in EUR_HELPERS if c != cc][:3]
    return same


def history_stats(points: list) -> dict:
    prices = [p for _, p in points]
    if not prices:
        return {"points": 0}
    s = sorted(prices)
    return {"points": len(s), "median": s[len(s) // 2], "min": s[0], "max": s[-1]}


def with_tag(url: str, cc: str, tags: dict) -> str | None:
    tag = (tags or {}).get(cc) or (tags or {}).get("default")
    return f"{url}?tag={tag}" if tag else None


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        mode = inp.get("mode", "discover")
        countries = [c for c in (inp.get("countries") or ["es", "de", "it"]) if c in MARKETS]
        keywords = [str(k).strip() for k in inp.get("keywords", []) if str(k).strip()][:50]
        start_urls = [(u.get("url") if isinstance(u, dict) else str(u)).strip() for u in inp.get("startUrls", [])]
        start_urls = [u for u in start_urls if u and amazon.pais_de_url(u)][:50]
        products = [str(p).strip() for p in inp.get("products", []) if str(p).strip()][:500]
        min_disc = max(10, min(90, int(inp.get("minDiscount", 50))))
        pages = max(1, min(10, int(inp.get("maxPagesPerSearch", 1))))
        verify = bool(inp.get("verifyDeals", True))
        max_verify = int(inp.get("maxDealsToVerify", 15))
        min_price = float(inp.get("minPrice", 20))
        max_price = float(inp.get("maxPrice") or 0)
        min_rating = float(inp.get("minRating") or 0)
        min_real = float(inp.get("minRealDiscount", 30))
        show = set(inp.get("show") or ["PRICE_ERROR", "REAL_DEAL"]) & set(VERDICTS)
        only_amazon = bool(inp.get("onlySoldByAmazon", False))
        only_new = bool(inp.get("onlyNewDeals", False))
        tags = inp.get("affiliateTags") or {}
        cfg = {"tg_token": (inp.get("telegramBotToken") or "").strip(),
               "tg_chat": str(inp.get("telegramChatId") or "").strip(),
               "discord": (inp.get("discordWebhookUrl") or "").strip(),
               "webhook": (inp.get("webhookUrl") or "").strip(),
               "lang": inp.get("language", "en"),
               "vip": str(inp.get("vipTelegramChatId") or "").strip(),
               "delay": max(0, int(inp.get("publicDelayMinutes") or 0)),
               "max_posts": max(1, int(inp.get("maxPostsPerRun") or 10)),
               "quiet": parse_quiet(inp.get("quietHours")),
               "tz": inp.get("timezone") or "Europe/Madrid"}
        categories = [c for c in (inp.get("categories") or [])]
        resale_check = bool(inp.get("resaleCheck", True))
        strict = bool(inp.get("strictKeywordMatch", True))
        cross_ccy = bool(inp.get("crossCurrencyCheck", True))
        max_resale = int(inp.get("maxResaleChecks", 15))
        shipping = float(inp.get("resaleShippingCost", 6))

        if mode == "watch" and not products:
            await Actor.fail(status_message="Watch mode: add at least one ASIN or Amazon product URL in 'Products'.")
            return
        if mode != "watch" and not (keywords or start_urls or categories):
            # First-run friendly: nothing to search for -> autopilot on the most popular departments
            categories = ["electronics", "videogames", "home", "toys", "tools"]
            Actor.log.info("No keywords, categories or URLs given: using autopilot categories "
                           "(electronics, video games, home, toys, tools). Add your own keywords to focus the search.")

        # Proxies: every marketplace is visited from an IP in ITS OWN country, so Amazon shows local prices,
        # local delivery and the EU 30-day reference (from abroad it adds import fees and hides them).
        loop = asyncio.get_running_loop()
        proxy_input = inp.get("proxy") or {"useApifyProxy": True}
        country_code = {"uk": "GB"}
        needed = set(countries) | set(EUR_HELPERS) | {c for cc in countries for c in RELATED.get(cc, [])}
        main_cfgs: dict = {}
        local_cfgs: dict = {}
        custom = bool(proxy_input.get("proxyUrls"))
        try:
            if custom or (proxy_input.get("useApifyProxy") and proxy_input.get("apifyProxyGroups")):
                shared = await Actor.create_proxy_configuration(actor_proxy_input=proxy_input)
                main_cfgs = {c: shared for c in needed}
            elif proxy_input.get("useApifyProxy", True):
                for c in needed:  # default: local residential IPs (most reliable for Amazon)
                    try:
                        local_cfgs[c] = await Actor.create_proxy_configuration(
                            groups=["RESIDENTIAL"], country_code=country_code.get(c, c.upper()))
                    except Exception as e:
                        Actor.log.warning("No local proxy for %s (%s)", c, e)
                main_cfgs = dict(local_cfgs)
                if not main_cfgs:
                    shared = await Actor.create_proxy_configuration(actor_proxy_input=proxy_input)
                    main_cfgs = {c: shared for c in needed}
        except Exception as e:
            Actor.log.warning("Proxy setup: %s", e)
        if custom or proxy_input.get("apifyProxyGroups"):
            for c in needed:  # user chose its own proxies: local residential only as fallback
                try:
                    local_cfgs[c] = await Actor.create_proxy_configuration(
                        groups=["RESIDENTIAL"], country_code=country_code.get(c, c.upper()))
                except Exception:
                    pass

        def ip_from(cfgs: dict):
            if not cfgs:
                return None

            def f(pais):
                c = cfgs.get(pais) or next(iter(cfgs.values()))
                return asyncio.run_coroutine_threadsafe(c.new_url(), loop).result(30)
            return f

        backup = local_cfgs if (inp.get("residentialFallback", True) and local_cfgs is not main_cfgs) else {}
        fx = await asyncio.to_thread(FX)
        Actor.log.info("Exchange rates: %s", fx.source)
        reader = amazon.Lector(ip_from(main_cfgs), ip_from(backup) if backup else None,
                               pausa=float(inp.get("delaySeconds", 1)))

        seen_store = await Actor.open_key_value_store(name=SEEN_STORE)
        hist_store = await Actor.open_key_value_store(name=HISTORY_STORE)
        now = time.time()
        seen: dict = (await seen_store.get_value("seen") or {}) if only_new else {}
        seen = {k: v for k, v in seen.items() if now - v.get("t", 0) < FORGET_DAYS * 86400}
        history: dict = await hist_store.get_value("history") or {}
        state = {"stop": False, "delivered": 0, "checked": 0, "posted": 0, "resale": 0}
        diag = {"abroad_ok": 0, "abroad_missing": 0, "abroad_fail": 0, "unverified_logged": 0}
        q_store = await Actor.open_key_value_store(name=QUEUE_STORE)
        queue: list = await q_store.get_value("queue") or []
        judged_all: list[dict] = []
        delivered_all: list[dict] = []

        async def flush_queue() -> None:
            """Public channel: post what is due, respecting quiet hours and the per-run limit."""
            nonlocal queue
            if not (cfg["tg_token"] and cfg["tg_chat"]):
                return
            t = time.time()
            keep = []
            for item in sorted(queue, key=lambda x: (-x["deal"].get("dealScore", 0), x["due"])):
                if item["due"] <= t and not in_quiet_hours(t, cfg["quiet"], cfg["tz"]) \
                        and state["posted"] < cfg["max_posts"] and t - item["due"] < 12 * 3600:
                    if tg_send(cfg["tg_token"], cfg["tg_chat"], item["deal"], cfg["lang"]):
                        state["posted"] += 1
                        continue
                if t - item["due"] < 12 * 3600:  # stale deals (12 h+) are dropped
                    keep.append(item)
            queue = keep[:300]
            await q_store.set_value("queue", queue)

        async def route(d: dict) -> None:
            deliver_instant(d, cfg)
            if cfg["tg_token"] and cfg["tg_chat"]:
                queue.append({"due": time.time() + cfg["delay"] * 60, "deal": d})
                await flush_queue()

        await flush_queue()

        async def charge(event: str) -> None:
            r = await Actor.charge(event)
            if r and r.event_charge_limit_reached:
                state["stop"] = True

        async def price_abroad(c2: str, asin: str) -> float | None:
            url = f"https://www.{MARKETS[c2][0]}/s?k={asin}"
            html = await asyncio.to_thread(reader.get, url, c2)
            if html and amazon.pagina_vacia_sospechosa(html):
                html = await asyncio.to_thread(reader.get, url, c2)
            if not html:
                diag["abroad_fail"] += 1
                return None
            found = amazon.busqueda(html, c2)
            for x in found:
                if x.asin == asin:
                    diag["abroad_ok"] += 1
                    return x.precio
            diag["abroad_missing"] += 1
            return None

        async def build_offer(cc: str, asin: str, base: dict, do_verify: bool) -> dict:
            offer = {"asin": asin, "country": cc, "marketplace": MARKETS[cc][1], "url": f"https://www.{MARKETS[cc][0]}/dp/{asin}",
                     "lowest30d": None, "variants": [], "otherCountries": {}, "soldByAmazon": None, "inStock": None,
                     "checkedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), **base}
            if do_verify:
                html = await asyncio.to_thread(reader.get, offer["url"], cc)
                if html:
                    f = amazon.ficha(html, cc, asin)
                    if f.precio:
                        seen_price = offer.get("price")
                        if seen_price and not (0.7 * seen_price <= f.precio <= 1.3 * seen_price):
                            # Product page shows another variant/seller: keep the price the deal was found at
                            offer["productPagePrice"] = f.precio
                        else:
                            offer["price"] = f.precio
                    for k, v in {"title": f.nombre, "listPrice": f.tachado, "image": f.imagen, "rating": f.rating,
                                 "reviews": f.reviews, "coupon": f.coupon}.items():
                        if v and not offer.get(k):
                            offer[k] = v
                    offer["_priceText"] = f.texto_precio
                    offer.update({"lowest30d": f.precio_30d, "typicalPrice": f.precio_tipico or offer.get("typicalPrice"),
                                  "variants": f.variantes,
                                  "soldByAmazon": f.vendido_por_amazon, "inStock": f.en_stock})
                # Same item on other marketplaces: a search by ASIN (search pages are rarely blocked,
                # product pages often are), all countries in parallel
                peers = cross_countries(cc, countries)
                prices = await asyncio.gather(*[price_abroad(c2, asin) for c2 in peers])
                for c2, p2 in zip(peers, prices):
                    if p2:
                        offer["otherCountries"][c2] = p2
                if not offer["otherCountries"] and cross_ccy:
                    # No same-currency peer (US, UK, CA, JP, IN…): same ASIN abroad, converted at ECB rates
                    rel = RELATED.get(cc, [])
                    prices = await asyncio.gather(*[price_abroad(c2, asin) for c2 in rel])
                    for c2, p2 in zip(rel, prices):
                        conv = fx.convert(p2, MARKETS[c2][3], MARKETS[cc][3]) if p2 else None
                        if conv:
                            offer.setdefault("foreignPrices", {})[c2] = {
                                "price": p2, "currency": MARKETS[c2][3], "converted": round(conv, 2)}
            key = f"{cc}:{asin}"
            pts = history.get(key, [])
            offer["history"] = history_stats(pts)
            if offer.get("price"):
                if not pts or now - pts[-1][0] > 3600 or abs(pts[-1][1] - offer["price"]) > 0.01:
                    pts.append([now, offer["price"]])
                history[key] = pts[-HISTORY_POINTS:]
            offer["affiliateUrl"] = with_tag(offer["url"], cc, tags)
            return offer

        def finalize(result: dict) -> dict:
            result.pop("variants", None)
            result["verdictText"] = {"PRICE_ERROR": "🚨 Likely price error", "REAL_DEAL": "✅ Real deal",
                                     "SMALL_REAL_DISCOUNT": "➖ Small real discount",
                                     "INFLATED_LIST_PRICE": "🤡 Fake discount", "UNVERIFIED": "❔ Unverified",
                                     "NO_DISCOUNT": "⛔ No real discount"}[result["verdict"]]
            result["postText"] = post_text(result, cfg["lang"])
            return result

        # ============================================================ WATCH MODE (ASIN watchlist + target price)
        if mode == "watch":
            await Actor.set_status_message(f"Checking {len(products)} products…")
            for line in products:
                if state["stop"]:
                    break
                ref, _, target = line.partition("|")
                asin = amazon.asin_de(ref)
                cc = amazon.pais_de_url(ref) or countries[0]
                if not asin:
                    Actor.log.warning("Not an ASIN or Amazon product URL: %s", ref)
                    continue
                target_price = amazon.leer_precio(target) if target else None
                offer = await build_offer(cc, asin, {"title": asin, "price": None}, True)
                if not offer.get("price"):
                    await Actor.push_data({"asin": asin, "marketplace": MARKETS[cc][1], "url": offer["url"],
                                           "status": "blocked_or_unavailable",
                                           "message": "Amazon did not show a price (blocked, out of stock or removed). Not charged."})
                    continue
                result = judge(offer, min_real)
                result["targetPrice"] = target_price
                result["targetReached"] = bool(target_price and result["price"] <= target_price)
                new_low = any(s.startswith("New lowest") for s in result["signals"])
                result["alert"] = result["targetReached"] or new_low or result["verdict"] in show - {"UNVERIFIED"}
                result["status"] = "ok"
                finalize(result)
                await Actor.push_data(result, charged_event_name="product-checked")
                state["checked"] += 1
                key = f"watch:{cc}:{asin}"
                before = seen.get(key)
                if result["alert"] and not (only_new and before and result["price"] >= before["price"] * 0.97):
                    await route(result)
                    seen[key] = {"t": now, "price": result["price"]}
            await hist_store.set_value("history", dict(list(history.items())[-HISTORY_ITEMS:]))
            await seen_store.set_value("seen", seen)
            await Actor.set_status_message(f"Done: {state['checked']} products checked.")
            await Actor.set_value("OUTPUT", {"mode": "watch", "checked": state["checked"],
                                             "pagesRead": reader.paginas, "blocks": reader.bloqueos})
            return

        # ============================================================ DISCOVER MODE (find deals)
        searches = [(cc, amazon.url_busqueda(cc, kw, min_disc, 1), kw) for kw in keywords for cc in countries]
        searches += [(amazon.pais_de_url(u), u, u) for u in start_urls]
        for cat in categories:
            for cc in countries:
                u = category_url(cc, MARKETS[cc][0], cat, min_disc)
                if u:
                    searches.append((cc, u, f"[{cat}]"))
        candidates: dict[tuple, amazon.Anuncio] = {}
        await Actor.set_status_message(f"Scanning {len(searches)} searches…")
        for cc, url, label in searches:
            for page in range(1, pages + 1):
                if state["stop"] or seconds_left() < 90:
                    break
                u = amazon.con_pagina(url, page)
                html = await asyncio.to_thread(reader.get, u, cc)
                for _ in range(2):  # disguised block (200 OK, no products, no "no results" text): new IP
                    if html is None or not amazon.pagina_vacia_sospechosa(html):
                        break
                    reader.bloqueos += 1
                    Actor.log.info("   %s: empty page without 'no results' message — retrying with a new IP",
                                   MARKETS[cc][1])
                    html = await asyncio.to_thread(reader.get, u, cc)
                if html is None:
                    Actor.log.warning("%s · %s p%d: blocked or empty", MARKETS[cc][1], label[:60], page)
                    break
                found = amazon.busqueda(html, cc)
                if not found and state.get("debug_saved", 0) < 3:
                    # Keep a copy of empty pages: tells a real "no results" from a soft block
                    state["debug_saved"] = state.get("debug_saved", 0) + 1
                    await Actor.set_value(f"DEBUG-empty-{cc}-{state['debug_saved']}", html[:400000],
                                          content_type="text/html")
                await charge("search-page")
                why = {"no crossed-out price": 0, "discount too small": 0, "price out of range": 0,
                       "low rating": 0, "not your keyword": 0}
                for a in found:
                    disc = (1 - a.precio / a.tachado) * 100 if a.tachado else 0
                    if a.precio < min_price or (max_price and a.precio > max_price):
                        why["price out of range"] += 1
                        continue
                    if min_rating and a.rating and a.rating < min_rating:
                        why["low rating"] += 1
                        continue
                    if strict and label in keywords and not matches(label, a.nombre):
                        why["not your keyword"] += 1  # Amazon pads results with unrelated products
                        continue
                    if not a.tachado:
                        if "rh=p_8" in u:
                            # Amazon's own discount filter said it is discounted but the card hides the list
                            # price: keep it, the product page will tell the real reference
                            candidates.setdefault((cc, a.asin), a)
                        else:
                            why["no crossed-out price"] += 1
                    elif disc >= min_disc - 1:
                        candidates.setdefault((cc, a.asin), a)
                    else:
                        why["discount too small"] += 1
                skipped = ", ".join(f"{v} {k}" for k, v in why.items() if v)
                if skipped:
                    Actor.log.info("   skipped: %s", skipped)
                Actor.log.info("%s · '%s' p%d → %d products, %d candidates", MARKETS[cc][1], label[:60], page,
                               len(found), len(candidates))
                if len(found) < 10:
                    break

        if reader.paginas == 0:
            msg = ("Amazon blocked every request in this run. Nothing was charged except the attempt. "
                   "Try again later, lower the number of searches or enable residential proxy.")
            await Actor.push_data({"status": "blocked", "message": msg})
            await Actor.set_status_message(msg)
            return

        best_by_asin: dict = {}
        for a in candidates.values():  # same product discounted in several countries: keep the deepest discount
            k = (a.asin, MARKETS[a.pais][3])
            if k not in best_by_asin or ratio(a) < ratio(best_by_asin[k]):
                best_by_asin[k] = a
        ordered = sorted(best_by_asin.values(), key=ratio)
        await Actor.set_status_message(f"Verifying {min(len(ordered), max_verify)} of {len(ordered)} candidates…")
        # Verify several candidates at once (each request gets its own IP)
        sem = asyncio.Semaphore(max(1, min(8, int(inp.get("concurrency", 4)))))
        warned = {"t": False}

        async def verify_one(i, a):
            base = {"title": a.nombre, "price": a.precio, "listPrice": a.tachado, "image": a.imagen,
                    "rating": a.rating, "reviews": a.reviews, "coupon": a.coupon}
            if a.tipo_tachado in ("typical", "was") and a.tachado:
                if amazon.creible_tipico(a.precio, a.tachado, a.tachado):
                    base["typicalPrice"] = a.tachado  # Amazon-computed usual price (US Typical / UK Was Price)
            do_verify = verify and i < max_verify
            async with sem:
                if state["stop"] or (do_verify and seconds_left() < 45):
                    if not warned["t"] and seconds_left() < 45:
                        warned["t"] = True
                        Actor.log.warning("Run timeout is close: stopping verification to save results. Raise the "
                                          "Timeout in Run options or lower 'Max deals to verify'.")
                    return a, None, False
                offer = await build_offer(a.pais, a.asin, base, do_verify)
                if do_verify:
                    await charge("deal-checked")
                return a, offer, do_verify

        for fut in asyncio.as_completed([verify_one(i, a) for i, a in enumerate(ordered)]):
            a, offer, do_verify = await fut  # deliver each deal as soon as it is verified
            if offer is None:
                continue
            result = judge(offer, min_real)
            price_text = result.pop("_priceText", "")
            if do_verify and result["verdict"] == "UNVERIFIED" and diag["unverified_logged"] < 3:
                diag["unverified_logged"] += 1
                Actor.log.info("   🔎 diagnostic %s: price block seen = %r", a.asin, price_text[:400])
            if do_verify:
                judged_all.append(result)
                if result["verdict"] not in show:
                    Actor.log.info("   %s · %s · %s → %s (real %s %%, not in 'Show me')", MARKETS[a.pais][1], a.asin,
                                   result["price"], result["verdict"], result.get("realDiscountPct"))
            if result["verdict"] not in show or result.get("inStock") is False:
                continue
            if only_amazon and result.get("soldByAmazon") is False:
                continue
            key = f"{a.pais}:{a.asin}"
            if only_new:
                before = seen.get(key)
                if before and result["price"] >= before["price"] * 0.97:
                    continue
                seen[key] = {"t": now, "price": result["price"]}
            if resale_check and result["verdict"] in ("PRICE_ERROR", "REAL_DEAL") and state["resale"] < max_resale:
                rv = await asyncio.to_thread(resale_value, result["title"], a.pais, result["price"], shipping)
                state["resale"] += 1
                if rv:
                    result.update(rv)
            finalize(result)
            delivered_all.append(result)
            event = "price-error-found" if result["verdict"] == "PRICE_ERROR" else "deal-found"
            await Actor.push_data(result, charged_event_name=event)
            state["delivered"] += 1
            await route(result)
            Actor.log.info("%s · %s · %s (real %s %%) → %s", MARKETS[a.pais][1], a.asin, result["price"],
                           result.get("realDiscountPct"), result["verdict"])

        await hist_store.set_value("history", dict(list(history.items())[-HISTORY_ITEMS:]))
        if only_new:
            await seen_store.set_value("seen", seen)
        await flush_queue()
        report_url = None
        try:
            await Actor.set_value("REPORT", build_report(judged_all, delivered_all), content_type="text/html")
            kv = await Actor.open_key_value_store()
            report_url = f"https://api.apify.com/v2/key-value-stores/{kv.id}/records/REPORT"
            Actor.log.info("📊 Visual report: %s", report_url)
        except Exception as e:
            Actor.log.warning("Report not saved: %s", e)
        summary = {"reportUrl": report_url, "sameItemAbroad": {k: v for k, v in diag.items() if k != "unverified_logged"}, "postedToChannel": state["posted"], "queuedForChannel": len(queue),
                   "fakeDiscountsFound": sum(1 for d in judged_all if d["verdict"] == "INFLATED_LIST_PRICE"),
                   "verified": len(judged_all), "mode": "discover", "searches": len(searches), "pagesRead": reader.paginas,
                   "blocks": reader.bloqueos, "usedResidentialFallback": reader.respaldo,
                   "abroadPagesFixed": reader.fuera,
                   "candidates": len(candidates), "delivered": state["delivered"]}
        await Actor.set_value("OUTPUT", summary)
        await Actor.set_status_message(f"Done: {state['delivered']} deals delivered from {len(candidates)} candidates.")
        Actor.log.info("Done: %s", summary)
