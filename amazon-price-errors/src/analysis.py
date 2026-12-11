"""Verdict engine: is this Amazon deal a PRICE ERROR, a REAL DEAL or an INFLATED list price?

Independent references, none of which a seller can fake:
  1. Amazon's own "lowest price in the last 30 days" (EU Omnibus directive, shown on the product page).
  2. The SAME ASIN on the other Amazon marketplaces of the same currency (e.g. ES, DE, IT, FR, NL, BE, IE).
  3. Sibling variants of the same listing (sizes/colours) — catches "broken variant" errors.
  4. The Actor's own price history for this item (built up automatically across your scheduled runs).
The crossed-out list price is shown but never trusted on its own.
"""

import html as _html
import statistics

from .amazon import MARKETS

VERDICTS = ["PRICE_ERROR", "REAL_DEAL", "SMALL_REAL_DISCOUNT", "INFLATED_LIST_PRICE", "UNVERIFIED"]

TEXTS = {
    "en": {"PRICE_ERROR": "🚨 Likely PRICE ERROR", "REAL_DEAL": "✅ Verified real deal",
           "SMALL_REAL_DISCOUNT": "➖ Small real discount", "INFLATED_LIST_PRICE": "🤡 Fake discount (inflated list price)",
           "UNVERIFIED": "❔ Discount not verified", "NO_DISCOUNT": "⛔ No real discount", "was": "was", "real": "real discount", "on": "on",
           "cheaper_in": "Cheaper in", "coupon": "Coupon", "not_amazon": "Sold by a third-party seller",
           "hurry": "Price errors get fixed fast ⏳", "target": "Target price reached", "low": "Lowest price seen"},
    "es": {"PRICE_ERROR": "🚨 Posible ERROR DE PRECIO", "REAL_DEAL": "✅ Chollo real verificado",
           "SMALL_REAL_DISCOUNT": "➖ Descuento real pequeño", "INFLATED_LIST_PRICE": "🤡 Descuento falso (precio tachado inflado)",
           "UNVERIFIED": "❔ Descuento sin verificar", "NO_DISCOUNT": "⛔ Sin descuento real", "was": "antes", "real": "descuento real", "on": "en",
           "cheaper_in": "Más barato en", "coupon": "Cupón", "not_amazon": "Lo vende un vendedor externo",
           "hurry": "Los errores de precio duran poco ⏳", "target": "Precio objetivo alcanzado", "low": "Precio más bajo visto"},
    "it": {"PRICE_ERROR": "🚨 Possibile ERRORE DI PREZZO", "REAL_DEAL": "✅ Offerta reale verificata",
           "SMALL_REAL_DISCOUNT": "➖ Piccolo sconto reale", "INFLATED_LIST_PRICE": "🤡 Sconto falso (prezzo barrato gonfiato)",
           "UNVERIFIED": "❔ Sconto non verificato", "NO_DISCOUNT": "⛔ Nessuno sconto reale", "was": "prima", "real": "sconto reale", "on": "su",
           "cheaper_in": "Più economico su", "coupon": "Coupon", "not_amazon": "Venduto da un venditore terzo",
           "hurry": "Gli errori di prezzo durano poco ⏳", "target": "Prezzo obiettivo raggiunto", "low": "Prezzo più basso visto"},
    "de": {"PRICE_ERROR": "🚨 Möglicher PREISFEHLER", "REAL_DEAL": "✅ Geprüftes echtes Angebot",
           "SMALL_REAL_DISCOUNT": "➖ Kleiner echter Rabatt", "INFLATED_LIST_PRICE": "🤡 Fake-Rabatt (überhöhter Streichpreis)",
           "UNVERIFIED": "❔ Rabatt nicht geprüft", "NO_DISCOUNT": "⛔ Kein echter Rabatt", "was": "statt", "real": "echter Rabatt", "on": "bei",
           "cheaper_in": "Günstiger bei", "coupon": "Coupon", "not_amazon": "Verkauf durch Drittanbieter",
           "hurry": "Preisfehler sind schnell weg ⏳", "target": "Zielpreis erreicht", "low": "Tiefster gesehener Preis"},
    "fr": {"PRICE_ERROR": "🚨 Possible ERREUR DE PRIX", "REAL_DEAL": "✅ Bon plan réel vérifié",
           "SMALL_REAL_DISCOUNT": "➖ Petite réduction réelle", "INFLATED_LIST_PRICE": "🤡 Fausse promo (prix barré gonflé)",
           "UNVERIFIED": "❔ Réduction non vérifiée", "NO_DISCOUNT": "⛔ Pas de vraie réduction", "was": "au lieu de", "real": "réduction réelle", "on": "sur",
           "cheaper_in": "Moins cher sur", "coupon": "Coupon", "not_amazon": "Vendu par un vendeur tiers",
           "hurry": "Les erreurs de prix partent vite ⏳", "target": "Prix cible atteint", "low": "Prix le plus bas vu"},
    "pt": {"PRICE_ERROR": "🚨 Possível ERRO DE PREÇO", "REAL_DEAL": "✅ Oferta real verificada",
           "SMALL_REAL_DISCOUNT": "➖ Pequeno desconto real", "INFLATED_LIST_PRICE": "🤡 Desconto falso (preço riscado inflado)",
           "UNVERIFIED": "❔ Desconto não verificado", "NO_DISCOUNT": "⛔ Sem desconto real", "was": "antes", "real": "desconto real", "on": "na",
           "cheaper_in": "Mais barato na", "coupon": "Cupom", "not_amazon": "Vendido por vendedor terceiro",
           "hurry": "Erros de preço acabam rápido ⏳", "target": "Preço alvo atingido", "low": "Menor preço visto"},
}


def money(v: float | None, country: str) -> str:
    if v is None:
        return "—"
    sym = MARKETS[country][2]
    if MARKETS[country][3] in ("JPY",):
        return f"{sym}{v:,.0f}"
    s = f"{v:,.2f}"
    if MARKETS[country][3] in ("EUR", "PLN", "SEK", "BRL"):
        s = s.replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{s} {sym}"
    return f"{sym}{s}"


def decimal_shift(price: float, ref: float | None, min_ref: float = 40) -> bool:
    """49,90 instead of 499: price is ~10x below a reliable reference."""
    return bool(ref and ref >= min_ref and 0.07 <= price / ref <= 0.13)


def broken_variant(price: float, variants: list[float], min_ref: float = 40, ratio: float = 0.25) -> float | None:
    """One size/colour priced at a fraction of its siblings (the bed at 18,99 € vs 211,99 €)."""
    others = [v for v in variants if abs(v - price) > 0.01]
    if not others:
        return None
    sibling = min(others)
    return sibling if sibling >= min_ref and price < ratio * sibling else None


def judge(offer: dict, min_real_discount: float = 30.0) -> dict:
    """offer: {country, price, listPrice, lowest30d, variants, otherCountries, history:{median,min,points}}."""
    cc = offer["country"]
    price = offer["price"]
    list_price = offer.get("listPrice")
    others = {c: p for c, p in (offer.get("otherCountries") or {}).items() if p}
    hist = offer.get("history") or {}
    foreign = {c: v["converted"] for c, v in (offer.get("foreignPrices") or {}).items() if v.get("converted")}
    refs = [r for r in [offer.get("lowest30d"), offer.get("typicalPrice"), *others.values()] if r and r > 0]
    if not refs and foreign:
        # Weaker evidence (prices differ by region, taxes and shipping): only when nothing else exists
        refs = list(foreign.values())
    if hist.get("points", 0) >= 3 and hist.get("median"):
        refs.append(hist["median"])
    signals = []
    if offer.get("productPagePrice"):
        signals.append(f"Product page shows {money(offer['productPagePrice'], cc)} (other variant or seller): "
                       f"check the option you buy")
    if list_price and list_price <= price:
        list_price = None
        offer = {**offer, "listPrice": None}

    reference = statistics.median(refs) if refs else None
    real = round((1 - price / reference) * 100, 1) if reference else None
    list_disc = round((1 - price / list_price) * 100, 1) if list_price and list_price > price else None

    shift = decimal_shift(price, reference or list_price)
    if shift:
        signals.append("Decimal shift: price is ~10× below the reference")
    sib = broken_variant(price, offer.get("variants") or [])
    if sib:
        signals.append(f"Broken variant: other options of this listing cost from {money(sib, cc)}")
    if offer.get("lowest30d"):
        signals.append(f"Amazon's 30-day lowest price: {money(offer['lowest30d'], cc)}")
    if offer.get("typicalPrice"):
        signals.append(f"Amazon's typical/was price: {money(offer['typicalPrice'], cc)}")
    if foreign:
        signals.append("Same item abroad (converted at ECB rates): " + ", ".join(
            f"{MARKETS[c][1]} {money(v['price'], c)} ≈ {money(v['converted'], cc)}"
            for c, v in (offer.get("foreignPrices") or {}).items()))
    if others:
        signals.append("Same item elsewhere: " + ", ".join(
            f"{MARKETS[c][1]} {money(p, c)}" for c, p in sorted(others.items(), key=lambda x: x[1])))
    if hist.get("points", 0) >= 3:
        signals.append(f"Price history ({hist['points']} checks): median {money(hist['median'], cc)}, "
                       f"lowest {money(hist['min'], cc)}")
        if price < hist["min"] - 0.01:
            signals.append("New lowest price ever seen by this Actor")

    if sib or shift or (real is not None and real >= 60):
        verdict = "PRICE_ERROR"
    elif real is None:
        verdict = "UNVERIFIED"
    elif real >= min_real_discount:
        verdict = "REAL_DEAL"
    elif list_disc and list_disc >= 30 and real < 15:
        verdict = "INFLATED_LIST_PRICE"
        signals.append(f"Crossed-out price says -{list_disc:.0f} %, real discount is only {max(real, 0):.0f} %")
    elif real >= 10:
        verdict = "SMALL_REAL_DISCOUNT"
    else:
        verdict = "NO_DISCOUNT"  # not a deal at all: never shown

    all_prices = {cc: price, **others}
    cheapest = min(all_prices, key=all_prices.get)
    arbitrage = None
    if cheapest != cc:
        arbitrage = f"Cheaper on {MARKETS[cheapest][1]}: {money(all_prices[cheapest], cheapest)}"
    elif others:
        dearest = max(others, key=others.get)
        gap = others[dearest] - price
        if gap >= 15:
            arbitrage = f"{money(gap, cc)} cheaper than {MARKETS[dearest][1]} ({money(others[dearest], dearest)})"

    score = 0
    if verdict == "PRICE_ERROR":
        score = 90
    elif verdict == "REAL_DEAL":
        score = 60 + min(25, int((real or 0) - min_real_discount))
    elif verdict == "SMALL_REAL_DISCOUNT":
        score = 35
    elif verdict == "UNVERIFIED":
        score = 25
    if offer.get("soldByAmazon"):
        score += 5
    if (offer.get("rating") or 0) >= 4.3 and (offer.get("reviews") or 0) >= 100:
        score += 5
    if offer.get("soldByAmazon") is False:
        score -= 10

    return {**offer, "currency": MARKETS[cc][3], "referencePrice": round(reference, 2) if reference else None,
            "listDiscountPct": list_disc, "realDiscountPct": real, "dealScore": max(0, min(100, score)),
            "verdict": verdict, "signals": signals,
            "cheapestMarketplace": MARKETS[cheapest][1], "cheapestPrice": all_prices[cheapest], "arbitrage": arbitrage}


def _link(d: dict) -> str:
    return d.get("affiliateUrl") or d["url"]


def post_text(d: dict, lang: str = "en") -> str:
    """Plain-text post, ready to paste on Telegram, WhatsApp, X, Facebook or Instagram stories."""
    t = TEXTS.get(lang, TEXTS["en"])
    cc = d["country"]
    lines = [t[d["verdict"]] if d.get("verdict") else "", d["title"][:120],
             f"💶 {money(d['price'], cc)}" + (f" ({t['was']} {money(d['listPrice'], cc)})" if d.get("listPrice") else "")
             + (f" · {t['real']} -{d['realDiscountPct']:.0f} %" if d.get("realDiscountPct") is not None
                and d["realDiscountPct"] > 0 else "")]
    if d.get("coupon"):
        lines.append(f"🎟️ {t['coupon']}: {d['coupon'][:60]}")
    if d.get("targetReached"):
        lines.append(f"🎯 {t['target']}")
    if d.get("verdict") == "PRICE_ERROR":
        lines.append(t["hurry"])
    if d.get("soldByAmazon") is False:
        lines.append(f"⚠️ {t['not_amazon']}")
    lines.append(f"🛒 {_link(d)}")
    return "\n".join(l for l in lines if l)


def telegram_html(d: dict, lang: str = "en") -> str:
    t = TEXTS.get(lang, TEXTS["en"])
    cc = d["country"]
    lines = [f"<b>{_html.escape(t[d['verdict']])}</b>", _html.escape(d["title"][:120]),
             f"💶 <b>{money(d['price'], cc)}</b> {t['on']} {MARKETS[cc][1]}"
             + (f" · <s>{money(d['listPrice'], cc)}</s>" if d.get("listPrice") else "")
             + (f" · {t['real']} <b>-{d['realDiscountPct']:.0f} %</b>" if d.get("realDiscountPct") is not None
                and d["realDiscountPct"] > 0 else "")]
    if d.get("coupon"):
        lines.append(f"🎟️ {t['coupon']}: {_html.escape(d['coupon'][:60])}")
    if d.get("targetReached"):
        lines.append(f"🎯 {t['target']}")
    lines += [f"• {_html.escape(s)}" for s in d.get("signals", [])[:4]]
    if d.get("arbitrage"):
        lines.append(f"🌍 {_html.escape(d['arbitrage'])}")
    if d.get("soldByAmazon") is False:
        lines.append(f"⚠️ {t['not_amazon']}")
    lines.append(_link(d))
    return "\n".join(lines)


# Backwards compatibility
def telegram_text(d: dict) -> str:
    return telegram_html(d, "en")
