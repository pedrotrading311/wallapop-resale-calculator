"""Amazon Product Scraper — 17 marketplaces, keywords / URLs / ASINs, full product data, top reviews
and a real-discount check (EU 30-day lowest price, Typical/Was price) no other Amazon scraper gives."""

import asyncio
import math
import os
from datetime import datetime, timezone
from urllib.parse import quote_plus

from apify import Actor

from . import amazon, detail
from .amazon import MARKETS

SORTS = {"relevance": None, "price_low": "price-asc-rank", "price_high": "price-desc-rank",
         "reviews": "review-rank", "newest": "date-desc-rank", "bestsellers": "exact-aware-popularity-rank"}
PER_PAGE = 40  # products with a price per search page (Amazon shows ~48 incl. ads and price-less cards)


def seconds_left() -> float:
    at = os.environ.get("ACTOR_TIMEOUT_AT") or os.environ.get("APIFY_TIMEOUT_AT")
    if not at:
        return 1e9
    try:
        return (datetime.fromisoformat(at.replace("Z", "+00:00")) - datetime.now(timezone.utc)).total_seconds()
    except Exception:
        return 1e9


def search_url(cc: str, term: str, sort: str | None) -> str:
    return f"https://www.{MARKETS[cc][0]}/s?k={quote_plus(term)}" + (f"&s={sort}" if sort else "")


def parse_asin_line(line: str, default: list) -> list:
    """'B0CHX3QBCH', 'de:B0CHX3QBCH', 'https://www.amazon.de/dp/B0CHX3QBCH' -> [(cc, asin)]."""
    s = str(line).strip()
    if not s:
        return []
    cc = amazon.pais_de_url(s) if "amazon." in s else None
    if not cc and ":" in s[:4]:
        pref, s = s.split(":", 1)
        cc = pref.strip().lower() if pref.strip().lower() in MARKETS else None
    asin = amazon.asin_de(s.strip())
    if not asin:
        return []
    return [(cc, asin)] if cc else [(c, asin) for c in default]


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        markets = [c for c in (inp.get("marketplaces") or ["us"]) if c in MARKETS] or ["us"]
        terms = [str(t).strip() for t in (inp.get("searchTerms") or []) if str(t).strip()][:100]
        urls = [(u.get("url") if isinstance(u, dict) else str(u)).strip() for u in (inp.get("startUrls") or [])]
        asin_lines = inp.get("asins") or []
        max_items = max(1, int(inp.get("maxItemsPerSearch") or 50))
        details = bool(inp.get("scrapeProductDetails", True))
        reviews_limit = max(0, min(20, int(inp.get("maxReviewsPerProduct", 10)))) if inp.get("includeReviews", True) else 0
        sort = SORTS.get(inp.get("sortBy") or "relevance")
        min_price = inp.get("minPrice")
        max_price = inp.get("maxPrice")
        min_rating = float(inp.get("minRating") or 0)
        skip_sponsored = bool(inp.get("excludeSponsored", False))
        only_discounted = bool(inp.get("onlyDiscounted", False))
        concurrency = max(1, min(8, int(inp.get("maxConcurrency") or 4)))

        products: list = []  # (cc, asin)
        for line in asin_lines:
            products += parse_asin_line(line, markets)
        searches: list = []  # (cc, url, label)
        for u in urls:
            cc = amazon.pais_de_url(u)
            if not cc:
                Actor.log.warning("Not an Amazon URL from a supported marketplace, skipped: %s", u)
                continue
            asin = amazon.asin_de(u) if ("/dp/" in u or "/gp/" in u) else None
            if asin:
                products.append((cc, asin))
            else:
                searches.append((cc, u, u))
        for t in terms:
            for cc in markets:
                searches.append((cc, search_url(cc, t, sort), t))
        if not searches and not products:
            searches = [(cc, search_url(cc, "best sellers", sort), "best sellers") for cc in markets]
            Actor.log.info("No search terms, URLs or ASINs given: showing a sample search for 'best sellers'. "
                           "Add your own keywords, Amazon URLs or ASINs.")

        # Proxies: every marketplace from an IP in its own country -> local prices, local delivery, EU 30-day low
        loop = asyncio.get_running_loop()
        needed = {cc for cc, *_ in searches} | {cc for cc, _ in products}
        proxy_input = inp.get("proxy") or {"useApifyProxy": True}
        # Cost control: cheap datacenter IPs first (from the marketplace's country when available);
        # the Lector switches to local residential IPs automatically after repeated blocks or when
        # Amazon shows the page as seen from abroad (import fees, foreign delivery address).
        cc_code = {"uk": "GB"}
        main_cfgs: dict = {}
        res_cfgs: dict = {}
        custom = bool(proxy_input.get("proxyUrls") or proxy_input.get("apifyProxyGroups"))
        try:
            if custom:
                shared = await Actor.create_proxy_configuration(actor_proxy_input=proxy_input)
                main_cfgs = {c: shared for c in needed}
            elif proxy_input.get("useApifyProxy", True):
                for c in needed:
                    try:
                        res_cfgs[c] = await Actor.create_proxy_configuration(
                            groups=["RESIDENTIAL"], country_code=cc_code.get(c, c.upper()))
                    except Exception as e:
                        Actor.log.warning("No residential proxy for %s (%s)", c, e)
                    try:
                        main_cfgs[c] = await Actor.create_proxy_configuration(country_code=cc_code.get(c, c.upper()))
                    except Exception:
                        pass
                if not main_cfgs:
                    try:
                        shared = await Actor.create_proxy_configuration()
                        main_cfgs = {c: shared for c in needed}
                    except Exception:
                        main_cfgs = dict(res_cfgs)
                if not inp.get("residentialFallback", True):
                    res_cfgs = {}
        except Exception as e:
            Actor.log.warning("Proxy setup: %s", e)

        def ip_from(cfgs: dict):
            if not cfgs:
                return None

            def f(pais):
                c = cfgs.get(pais) or next(iter(cfgs.values()))
                return asyncio.run_coroutine_threadsafe(c.new_url(), loop).result(30)
            return f

        reader = amazon.Lector(ip_from(main_cfgs), ip_from(res_cfgs) if res_cfgs is not main_cfgs else None,
                               pausa=float(inp.get("delaySeconds", 0.5)))
        state = {"stop": False, "items": 0, "details": 0, "search_only": 0, "blocked_details": 0,
                 "search_pages": 0, "failed_searches": 0}
        seen: set = set()
        candidates: list = []  # (cc, asin, search_record or None)

        def keep(rec: dict) -> bool:
            p = rec.get("price")
            if min_price is not None and (p is None or p < float(min_price)):
                return False
            if max_price is not None and (p is None or p > float(max_price)):
                return False
            if min_rating and (rec.get("rating") or 0) < min_rating:
                return False
            if skip_sponsored and rec.get("sponsored"):
                return False
            if only_discounted and not rec.get("listPrice"):
                return False
            return True

        # ---------------------------------------------------------------- 1) search pages
        for cc, url, label in searches:
            got = 0
            for page in range(1, max(1, math.ceil(max_items / PER_PAGE)) + 2):
                if got >= max_items or seconds_left() < 60:
                    break
                page_url = amazon.con_pagina(url, page)
                html = await asyncio.to_thread(reader.get, page_url, cc)
                if html and amazon.pagina_vacia_sospechosa(html):
                    html = await asyncio.to_thread(reader.get, page_url, cc)  # disguised block: one more IP
                if not html:
                    state["failed_searches"] += 1
                    Actor.log.warning("[%s] blocked or empty: %s (page %d)", cc, label, page)
                    break
                state["search_pages"] += 1
                cards = amazon.busqueda(html, cc)
                if not cards:
                    break
                extra = detail.search_extras(html)
                for a in cards:
                    if got >= max_items:
                        break
                    if (cc, a.asin) in seen:
                        continue
                    rec = detail.from_search(a, extra.get(a.asin, {}))
                    rec["searchQuery"] = label
                    if not keep(rec):
                        continue
                    seen.add((cc, a.asin))
                    candidates.append((cc, a.asin, rec))
                    got += 1
            Actor.log.info("[%s] '%s': %d products", cc, label, got)
        for cc, asin in products:
            if (cc, asin) not in seen:
                seen.add((cc, asin))
                candidates.append((cc, asin, None))

        # ---------------------------------------------------------------- 2) product pages + output
        sem = asyncio.Semaphore(concurrency)

        async def push(rec: dict, event: str) -> None:
            rec["scrapedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            r = await Actor.push_data(rec, charged_event_name=event)
            state["items"] += 1
            if r is not None and getattr(r, "event_charge_limit_reached", False):
                state["stop"] = True

        async def one(cc: str, asin: str, rec: dict | None) -> None:
            if state["stop"] or seconds_left() < 40:
                return
            if not details and rec is not None:
                await push(rec, "product-search-result")
                state["search_only"] += 1
                return
            async with sem:
                if state["stop"] or seconds_left() < 40:
                    return
                url = f"https://www.{MARKETS[cc][0]}/dp/{asin}"
                full = None
                for _ in range(2):
                    html = await asyncio.to_thread(reader.get, url, cc)
                    if html is None:
                        break
                    full = await asyncio.to_thread(detail.product, html, cc, asin, reviews_limit)
                    if full:
                        break
            if full:
                if rec:  # keep search context (position, sponsored, query)
                    for k in ("searchQuery", "searchPosition", "sponsored", "listPriceType"):
                        if rec.get(k) is not None:
                            full[k] = rec[k]
                    if full.get("price") is None:
                        full["price"] = rec.get("price")
                if rec is None and not keep(full):
                    return
                full["detailsStatus"] = "ok"
                await push(full, "product-details")
                state["details"] += 1
            elif rec:
                rec["detailsStatus"] = "blocked: search data only (charged as a search result)"
                await push(rec, "product-search-result")
                state["blocked_details"] += 1
            else:
                state["blocked_details"] += 1
                await Actor.push_data({"asin": asin, "marketplace": MARKETS[cc][1], "url": url,
                                       "detailsStatus": "not available (blocked, removed or wrong marketplace). "
                                                        "Not charged."})

        await asyncio.gather(*(one(cc, asin, rec) for cc, asin, rec in candidates))

        summary = {"products": state["items"], "withFullDetails": state["details"],
                   "searchResultsOnly": state["search_only"], "productPagesBlocked": state["blocked_details"],
                   "searchPagesRead": state["search_pages"], "searchesBlocked": state["failed_searches"],
                   "pagesFetched": reader.paginas, "blockedRequests": reader.bloqueos, "usedResidential": reader.respaldo,
                   "stoppedByChargeLimit": state["stop"]}
        await Actor.set_value("OUTPUT", summary)
        Actor.log.info("Done: %s", summary)
        if state["items"] == 0:
            msg = ("No products found. Check the keywords/URLs/ASINs and the marketplace. "
                   "If Amazon blocked the requests, nothing was charged; try again in a few minutes.")
            await Actor.set_status_message(msg)
            Actor.log.warning(msg)
