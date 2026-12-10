import asyncio
import time
from datetime import datetime, timezone

import requests
from apify import Actor

from . import amazon
from .analysis import judge, telegram_text

SEEN_STORE = "amazon-price-errors-seen"
FORGET_DAYS = 10
DEFAULT_SHOW = ["PRICE_ERROR", "REAL_DEAL"]


def _telegram(token: str, chat: str, text: str) -> None:
    try:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=15,
                      json={"chat_id": chat, "text": text, "parse_mode": "HTML"})
    except Exception:
        pass


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        keywords = [str(k).strip() for k in inp.get("keywords", []) if str(k).strip()][:30]
        countries = [c for c in (inp.get("countries") or ["es", "de", "it"]) if c in amazon.PAISES]
        min_disc = max(10, min(90, int(inp.get("minDiscount", 50))))
        pages = max(1, min(5, int(inp.get("maxPagesPerSearch", 1))))
        verify = bool(inp.get("verifyDeals", True))
        max_verify = int(inp.get("maxDealsToVerify", 25))
        min_price = float(inp.get("minPrice", 20))
        min_real = float(inp.get("minRealDiscount", 30))
        show = set(inp.get("show") or DEFAULT_SHOW)
        only_amazon = bool(inp.get("onlySoldByAmazon", False))
        only_new = bool(inp.get("onlyNewDeals", False))
        token, chat = (inp.get("telegramBotToken") or "").strip(), str(inp.get("telegramChatId") or "").strip()
        if not keywords or not countries:
            await Actor.push_data({"error": "Add at least one keyword and one country."})
            return

        proxy_cfg = None
        proxy_input = inp.get("proxy") or {"useApifyProxy": True, "apifyProxyGroups": ["RESIDENTIAL"]}
        if proxy_input.get("useApifyProxy") or proxy_input.get("proxyUrls"):
            try:
                proxy_cfg = await Actor.create_proxy_configuration(actor_proxy_input=proxy_input)
            except Exception as e:
                Actor.log.warning("Proxy unavailable (%s) — running without proxy, Amazon may block.", e)
        loop = asyncio.get_running_loop()

        def new_ip():
            if not proxy_cfg:
                return None
            return asyncio.run_coroutine_threadsafe(proxy_cfg.new_url(), loop).result(30)

        reader = amazon.Lector(new_ip, pausa=float(inp.get("delaySeconds", 2)))

        store = await Actor.open_key_value_store(name=SEEN_STORE)
        seen: dict = (await store.get_value("seen") or {}) if only_new else {}
        now = time.time()
        seen = {k: v for k, v in seen.items() if now - v.get("t", 0) < FORGET_DAYS * 86400}

        # 1) Search: Amazon's own "minimum discount" filter does the heavy lifting
        candidates: dict[tuple, amazon.Anuncio] = {}
        stop = False
        for kw in keywords:
            for cc in countries:
                for page in range(1, pages + 1):
                    html = await asyncio.to_thread(reader.get, amazon.url_busqueda(cc, kw, min_disc, page), cc)
                    if html is None:
                        Actor.log.warning("%s · %s p%d: blocked or empty", amazon.NOMBRES[cc], kw, page)
                        break
                    found = amazon.busqueda(html, cc)
                    r = await Actor.charge("search-page")
                    stop = bool(r and r.event_charge_limit_reached)
                    for a in found:
                        if a.precio >= min_price and a.tachado and (1 - a.precio / a.tachado) * 100 >= min_disc - 1:
                            candidates.setdefault((cc, a.asin), a)
                    Actor.log.info("%s · '%s' p%d → %d products, %d candidates so far",
                                   amazon.NOMBRES[cc], kw, page, len(found), len(candidates))
                    if len(found) < 10 or stop:
                        break
                if stop:
                    break
            if stop:
                break

        # Biggest crossed-out discounts first
        ordered = sorted(candidates.values(), key=lambda a: a.precio / a.tachado)
        delivered = 0
        for i, a in enumerate(ordered):
            if stop:
                break
            offer = {"asin": a.asin, "title": a.nombre, "country": a.pais, "marketplace": amazon.NOMBRES[a.pais],
                     "url": a.url, "image": a.imagen, "price": a.precio, "listPrice": a.tachado,
                     "lowest30d": None, "variants": [], "otherCountries": {}, "soldByAmazon": None, "inStock": None,
                     "checkedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            # 2) Verify against references the seller cannot fake
            if verify and i < max_verify:
                html = await asyncio.to_thread(reader.get, a.url, a.pais)
                if html:
                    f = amazon.ficha(html, a.pais, a.asin)
                    if f.precio:
                        offer["price"] = f.precio
                    offer.update({"lowest30d": f.precio_30d, "variants": f.variantes,
                                  "soldByAmazon": f.vendido_por_amazon, "inStock": f.en_stock})
                for cc in countries:
                    if cc == a.pais:
                        continue
                    h = await asyncio.to_thread(reader.get, f"https://www.{amazon.PAISES[cc]}/dp/{a.asin}", cc)
                    if h:
                        f2 = amazon.ficha(h, cc, a.asin)
                        if f2.precio and f2.en_stock is not False:
                            offer["otherCountries"][cc] = f2.precio
                r = await Actor.charge("deal-checked")  # verificar gasta proxy: se cobra aunque luego se descarte
                stop = bool(r and r.event_charge_limit_reached)
            result = judge(offer, min_real)
            result.pop("variants", None)
            if result["verdict"] not in show:
                continue
            if only_amazon and result.get("soldByAmazon") is False:
                continue
            if result.get("inStock") is False:
                continue
            key = f"{a.pais}:{a.asin}"
            if only_new:
                before = seen.get(key)
                if before and result["price"] >= before["price"] * 0.97:
                    continue
                seen[key] = {"t": now, "price": result["price"]}
                await store.set_value("seen", seen)
            event = "price-error-found" if result["verdict"] == "PRICE_ERROR" else "deal-found"
            await Actor.push_data(result, charged_event_name=event)
            delivered += 1
            if token and chat:
                _telegram(token, chat, telegram_text(result))
            Actor.log.info("%s · %s · %.2f € (real %s %%) → %s", result["marketplace"], a.asin, result["price"],
                           result.get("realDiscountPct"), result["verdict"])

        summary = {"keywords": len(keywords), "countries": countries, "pagesRead": reader.paginas,
                   "blocks": reader.bloqueos, "candidates": len(candidates), "delivered": delivered}
        await Actor.set_value("OUTPUT", summary)
        Actor.log.info("Done: %s", summary)
