"""Amazon Trend Arbitrage — products taking off in one country (Amazon Movers & Shakers) that are still
missing or small in another, with the maximum price you can pay for them and still make your profit."""

import asyncio
import os
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests
from apify import Actor

from . import amazon, detail, movers
from .amazon import MARKETS

# Approximate fallback rates (units per 1 EUR) used only if the European Central Bank feed can't be read.
FX_FALLBACK = {"EUR": 1.0, "USD": 1.08, "GBP": 0.85, "PLN": 4.3, "SEK": 11.3, "CAD": 1.5, "MXN": 20.0,
               "BRL": 6.0, "INR": 92.0, "AUD": 1.65, "JPY": 165.0}
ECB = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
GREEN = ("NOT_SOLD_HERE_YET", "EARLY_OPPORTUNITY")


def seconds_left() -> float:
    at = os.environ.get("ACTOR_TIMEOUT_AT") or os.environ.get("APIFY_TIMEOUT_AT")
    if not at:
        return 1e9
    try:
        return (datetime.fromisoformat(at.replace("Z", "+00:00")) - datetime.now(timezone.utc)).total_seconds()
    except Exception:
        return 1e9


def load_fx() -> tuple:
    try:
        r = requests.get(ECB, timeout=15)
        root = ET.fromstring(r.content)
        rates = {"EUR": 1.0}
        for el in root.iter():
            if el.get("currency") and el.get("rate"):
                rates[el.get("currency")] = float(el.get("rate"))
        if len(rates) > 5:
            return rates, "European Central Bank (today)"
    except Exception:
        pass
    return dict(FX_FALLBACK), "approximate built-in rates (ECB feed unavailable)"


def convert(amount, cur_from: str, cur_to: str, fx: dict):
    if amount is None or cur_from not in fx or cur_to not in fx:
        return None
    return round(amount / fx[cur_from] * fx[cur_to], 2)


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        sources = [c for c in (inp.get("sourceCountries") or ["us"]) if c in MARKETS] or ["us"]
        targets = [c for c in (inp.get("targetCountries") or ["es", "de"]) if c in MARKETS] or ["es"]
        wanted = [str(c).strip() for c in (inp.get("categories") or ["kitchen", "home", "toys"]) if str(c).strip()]
        urls = [(u.get("url") if isinstance(u, dict) else str(u)).strip() for u in (inp.get("startUrls") or [])]
        per_cat = max(1, min(100, int(inp.get("maxProductsPerCategory") or 10)))
        min_gain = float(inp.get("minRankGainPct") or 0)
        only_opps = bool(inp.get("onlyOpportunities", False))
        fee = max(0.0, min(80.0, float(inp.get("platformFeePct", 15)))) / 100
        shipping = max(0.0, float(inp.get("shippingCostPerUnit") or 0))
        profit = max(0.0, min(90.0, float(inp.get("targetProfitPct", 20)))) / 100
        similar = bool(inp.get("matchSimilarProducts", True))
        concurrency = max(1, min(8, int(inp.get("maxConcurrency") or 4)))

        fx, fx_source = await asyncio.to_thread(load_fx)

        # ------------------------------------------------------------ proxies (same scheme as our other Actors)
        loop = asyncio.get_running_loop()
        needed = set(sources) | set(targets) | {amazon.pais_de_url(u) for u in urls if amazon.pais_de_url(u)}
        proxy_input = inp.get("proxy") or {"useApifyProxy": True}
        cc_code = {"uk": "GB"}
        main_cfgs: dict = {}
        res_cfgs: dict = {}
        try:
            if proxy_input.get("proxyUrls") or proxy_input.get("apifyProxyGroups"):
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

        # ------------------------------------------------------------ 1) rising products in the source countries
        lists: list = []  # (cc, category slug or full URL, category label)
        for u in urls:
            cc = amazon.pais_de_url(u)
            if cc:
                lists.append((cc, u, u.split("?")[0].rstrip("/").rsplit("/", 1)[-1] or "list"))
            else:
                Actor.log.warning("Not an Amazon URL from a supported marketplace, skipped: %s", u)
        if not urls:
            for cc in sources:
                menu = []
                for kind, _ in movers.LISTS:  # category menu from whichever list page shows it
                    root = await asyncio.to_thread(reader.get, movers.ms_url(cc, "", kind), cc)
                    menu = movers.categories_menu(root) if root else []
                    if menu:
                        break
                picked = movers.pick_categories(menu, wanted) if menu else []
                found = {p[2] for p in picked}
                for slug, name, _key in picked:
                    lists.append((cc, slug, name))
                for key in wanted:  # menu unreadable or category not in it: try the usual slug
                    if key.lower() not in found:
                        lists.append((cc, movers.GUESSED_SLUGS.get(key.lower(), [key.lower()])[0], key))
                Actor.log.info("[%s] categories: %s", cc, ", ".join(x[2] for x in lists if x[0] == cc) or "none")

        risers: list = []  # (cc, category, item)
        seen: set = set()
        failed_lists = 0
        for cc, target, label in lists:
            if seconds_left() < 120:
                break
            if target.startswith("http"):  # user URL: read as given
                tries = [(target, "your URL")]
            else:  # category: Movers & Shakers first, then the next best list if it is empty
                tries = [(movers.ms_url(cc, target, kind), name) for kind, name in movers.LISTS]
            items, used, last_html = [], None, None
            for url, list_name in tries:
                html = await asyncio.to_thread(reader.get, url, cc)
                last_html = html or last_html
                items = movers.list_items(html, cc) if html else []
                if items:
                    used = list_name
                    break
                why = "empty list" if html and movers.EMPTY_LIST.search(html) else "nothing readable"
                Actor.log.info("[%s] %s: %s (%s), trying the next list", cc, label, list_name, why)
            if not items:
                failed_lists += 1
                Actor.log.warning("[%s] no products read for %s", cc, label)
                if last_html:
                    movers.log_chunks(Actor.log, f"[{cc}] page", movers.fingerprint(last_html))
                continue
            got = 0
            for it in items:
                if got >= per_cat:
                    break
                if (cc, it["asin"]) in seen:
                    continue
                if min_gain and it["rankGainPct"] is not None and not it["isNewEntry"] \
                        and it["rankGainPct"] < min_gain:
                    continue
                seen.add((cc, it["asin"]))
                it["sourceList"] = used
                risers.append((cc, label, it))
                got += 1
            Actor.log.info("[%s] %s: %d products from %s", cc, label, got, used)

        # ------------------------------------------------------------ 2) check every product in every target country
        sem = asyncio.Semaphore(concurrency)
        rows: list = []
        state = {"checked": 0, "blocked": 0}

        async def fetch_product(cc: str, asin: str):
            html = await asyncio.to_thread(reader.get, f"https://www.{MARKETS[cc][0]}/dp/{asin}", cc)
            return detail.product(html, cc, asin, 0) if html else None

        src_details: dict = {}

        async def source_detail(src: str, it: dict) -> None:
            """Exact price/reviews from the source product page (list cards can show a variant's price)."""
            key = (src, it["asin"])
            if key not in src_details:
                src_details[key] = asyncio.ensure_future(fetch_product(src, it["asin"]))
            d = await src_details[key]
            if d and not it.get("_detailed"):
                it["_detailed"] = True
                if d.get("price"):
                    if it.get("price") and abs(d["price"] - it["price"]) > 0.01:
                        it["listCardPrice"] = it["price"]
                    it["price"] = d["price"]
                it["reviewsCount"] = d.get("reviewsCount") or it.get("reviewsCount")
                it["rating"] = d.get("rating") or it.get("rating")
                it["title"] = d.get("title") or it.get("title")

        async def check(src: str, category: str, it: dict, tgt: str) -> None:
            if seconds_left() < 45:
                return
            async with sem:
                if seconds_left() < 45:
                    return
                await source_detail(src, it)
                match, sim, target = "NOT_FOUND", None, None
                target = await fetch_product(tgt, it["asin"])
                if target:
                    match, sim = "SAME_ASIN", 1.0
                elif similar and it.get("title"):
                    q = movers.search_query(it["title"])
                    html = await asyncio.to_thread(reader.get, amazon.url_busqueda(tgt, q, 0).split("&rh=")[0], tgt)
                    if html is None:
                        state["blocked"] += 1
                        return  # can't tell "not sold" from "blocked": skip, not charged
                    best, best_sim = None, 0.0
                    for a in amazon.busqueda(html, tgt)[:10]:
                        s = movers.similarity(it["title"], a.nombre)
                        if s > best_sim:
                            best, best_sim = a, s
                    if best and best_sim >= 0.45:
                        match, sim = "SIMILAR_TITLE", best_sim
                        target = await fetch_product(tgt, best.asin) or detail.from_search(best, {})
            src_cur, tgt_cur = MARKETS[src][3], MARKETS[tgt][3]
            src_price_conv = convert(it.get("price"), src_cur, tgt_cur, fx)
            sell = (target or {}).get("price") or src_price_conv
            sell_from = "target listing" if (target or {}).get("price") else "source price converted"
            max_buy = round(sell * (1 - fee - profit) - shipping, 2) if sell else None
            # only meaningful with a real local price (with the converted source price it would just equal -fees)
            local = (target or {}).get("price")
            import_profit = round(local * (1 - fee) - shipping - src_price_conv, 2) if local and src_price_conv else None
            v, presence, notes = movers.verdict(match, target, it, max_buy)
            if sell_from == "source price converted" and sell:
                notes.append("No local price here: selling price estimated from the source-country price.")
            if import_profit is not None:
                notes.append("Import profit = buying it in the source marketplace and reselling here, before "
                             "customs, VAT and shipping between countries.")
            bsr = (target or {}).get("bestSellersRank") or []
            row = {
                "verdict": v,
                "opportunityScore": movers.score(it, presence, (max_buy / sell) if max_buy is not None and sell else None),
                "title": it.get("title"),
                "image": it.get("image"),
                "category": category,
                "sourceList": it.get("sourceList"),
                "sourceCountry": src,
                "sourceMarketplace": MARKETS[src][1],
                "listPosition": it.get("listPosition"),
                "salesRankNow": it.get("salesRankNow"),
                "salesRankBefore": it.get("salesRankBefore"),
                "rankGainPct": it.get("rankGainPct"),
                "isNewEntry": it.get("isNewEntry"),
                "sourcePrice": it.get("price"),
                "sourcePriceOnList": it.get("listCardPrice"),
                "sourceCurrency": src_cur,
                "sourceRating": it.get("rating"),
                "sourceReviews": it.get("reviewsCount"),
                "sourceUrl": it.get("url"),
                "targetCountry": tgt,
                "targetMarketplace": MARKETS[tgt][1],
                "matchType": match,
                "matchSimilarity": sim,
                "targetTitle": (target or {}).get("title"),
                "targetUrl": (target or {}).get("url"),
                "targetPrice": (target or {}).get("price"),
                "targetCurrency": tgt_cur,
                "targetReviews": (target or {}).get("reviewsCount"),
                "targetMainRank": movers.main_rank(bsr),
                "targetBestSellersRank": bsr,
                "sellPrice": sell,
                "sellPriceSource": sell_from if sell else None,
                "maxBuyCost": max_buy,
                "sourcePriceConverted": src_price_conv,
                "importProfitPerUnit": import_profit,
                "importMarginPct": round(import_profit / sell * 100, 1) if import_profit is not None and sell else None,
                "assumptions": {"platformFeePct": round(fee * 100, 1), "shippingCostPerUnit": shipping,
                                "targetProfitPct": round(profit * 100, 1), "exchangeRates": fx_source},
                "notes": notes,
                "checkedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            state["checked"] += 1
            if only_opps and v not in GREEN:
                return
            rows.append(row)

        await asyncio.gather(*(check(src, cat, it, tgt) for src, cat, it in risers for tgt in targets if tgt != src))

        # ------------------------------------------------------------ 3) best opportunities first
        rows.sort(key=lambda r: -r["opportunityScore"])
        pushed, stopped, found = 0, False, 0
        for r in rows:
            res = await Actor.push_data(r, charged_event_name="opportunity-checked")
            pushed += 1
            if res is not None and getattr(res, "event_charge_limit_reached", False):
                stopped = True
                break
            if r["verdict"] in GREEN:  # extra event only when we actually found an opportunity
                try:
                    res = await Actor.charge(event_name="opportunity-found", count=1)
                    found += 1
                except Exception as e:  # event not configured (e.g. free/own runs): never fail the run
                    Actor.log.debug("opportunity-found not charged: %s", e)
                    res = None
                if res is not None and getattr(res, "event_charge_limit_reached", False):
                    stopped = True
                    break
        counts: dict = {}
        for r in rows[:pushed]:
            counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
        summary = {"risingProductsFound": len(risers), "countryChecks": state["checked"], "results": pushed,
                   "opportunitiesFound": found,
                   "verdicts": counts, "listsUnreadable": failed_lists, "checksSkippedBlocked": state["blocked"],
                   "exchangeRates": fx_source, "pagesFetched": reader.paginas, "blockedRequests": reader.bloqueos,
                   "usedResidential": reader.respaldo,
                   "networkErrors": reader.errores, "lastNetworkError": reader.ultimo_error, "stoppedByChargeLimit": stopped,
                   "top": [{k: r[k] for k in ("verdict", "opportunityScore", "title", "sourceCountry", "targetCountry",
                                              "maxBuyCost", "targetCurrency")} for r in rows[:10]]}
        await Actor.set_value("OUTPUT", summary)
        Actor.log.info("Done: %s", {k: v for k, v in summary.items() if k != "top"})
        if not risers:
            msg = ("Could not read any rising products. Amazon may have blocked the requests (nothing was charged): "
                   "try again in a few minutes, or paste a Movers & Shakers URL in 'Start URLs'.")
            await Actor.set_status_message(msg)
            Actor.log.warning(msg)
        elif pushed == 0:
            await Actor.set_status_message("No opportunities matched your filters this time (nothing charged).")
