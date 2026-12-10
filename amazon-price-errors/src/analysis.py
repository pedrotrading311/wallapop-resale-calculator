"""Verdict engine: is this Amazon deal a PRICE ERROR, a REAL DEAL or an INFLATED list price?

Three independent references, none of which the seller can fake:
  1. Amazon's own "lowest price in the last 30 days" (EU Omnibus directive, shown on the product page).
  2. The SAME ASIN on the other Amazon EU marketplaces (ES, DE, IT, FR, NL).
  3. Sibling variants of the same listing (sizes/colours) — catches "broken variant" errors.
The crossed-out list price is shown but never trusted on its own.
"""

import statistics

from .amazon import NOMBRES

VERDICT_TEXT = {
    "PRICE_ERROR": "🚨 Likely price error — buy fast, it may be cancelled or fixed",
    "REAL_DEAL": "✅ Real deal — verified below what this item really costs",
    "INFLATED_LIST_PRICE": "🤡 Fake discount — the crossed-out price is inflated",
    "SMALL_REAL_DISCOUNT": "➖ Real but small discount",
    "UNVERIFIED": "❔ Not verified — only Amazon's crossed-out price is available",
}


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
    """offer: {price, listPrice, lowest30d, variants, otherCountries: {cc: price}, country}.
    Returns the offer enriched with reference, realDiscountPct, verdict, signals and arbitrage."""
    price = offer["price"]
    list_price = offer.get("listPrice")
    others = {cc: p for cc, p in (offer.get("otherCountries") or {}).items() if p}
    refs = [r for r in [offer.get("lowest30d"), *others.values()] if r and r > 0]
    signals = []

    reference = statistics.median(refs) if refs else None
    real = round((1 - price / reference) * 100, 1) if reference else None
    list_disc = round((1 - price / list_price) * 100, 1) if list_price and list_price > price else None

    if decimal_shift(price, reference or list_price):
        signals.append("Decimal shift: price is ~10× below the reference")
    sib = broken_variant(price, offer.get("variants") or [])
    if sib:
        signals.append(f"Broken variant: other options of this listing cost from {sib:.2f} €")
    if offer.get("lowest30d"):
        signals.append(f"Amazon's 30-day lowest price: {offer['lowest30d']:.2f} €")
    if others:
        signals.append("Same item elsewhere: " + ", ".join(f"{NOMBRES[c]} {p:.2f} €" for c, p in sorted(others.items(), key=lambda x: x[1])))

    if sib or (signals and signals[0].startswith("Decimal")) or (real is not None and real >= 60):
        verdict = "PRICE_ERROR"
    elif real is None:
        verdict = "UNVERIFIED"
    elif real >= min_real_discount:
        verdict = "REAL_DEAL"
    elif list_disc and list_disc >= 30 and real < 15:
        verdict = "INFLATED_LIST_PRICE"
        signals.append(f"Crossed-out price says -{list_disc:.0f} %, real discount is only {max(real, 0):.0f} %")
    else:
        verdict = "SMALL_REAL_DISCOUNT"

    all_prices = {offer["country"]: price, **others}
    cheapest = min(all_prices, key=all_prices.get)
    arbitrage = None
    if cheapest != offer["country"]:
        arbitrage = f"Cheaper in {NOMBRES[cheapest]}: {all_prices[cheapest]:.2f} € (EU, no customs)"
    elif others:
        dearest = max(others, key=others.get)
        gap = others[dearest] - price
        if gap >= 15:
            arbitrage = f"{gap:.0f} € cheaper than {NOMBRES[dearest]} ({others[dearest]:.2f} €)"

    return {**offer, "referencePrice": round(reference, 2) if reference else None,
            "listDiscountPct": list_disc, "realDiscountPct": real,
            "verdict": verdict, "verdictText": VERDICT_TEXT[verdict], "signals": signals,
            "cheapestCountry": NOMBRES[cheapest], "cheapestPrice": all_prices[cheapest], "arbitrage": arbitrage}


def telegram_text(d: dict) -> str:
    import html
    lines = [f"<b>{html.escape(d['verdictText'])}</b>",
             html.escape(d["title"][:110]),
             f"💶 <b>{d['price']:.2f} €</b> on {d['marketplace']}"
             + (f" · real -{d['realDiscountPct']:.0f} %" if d.get("realDiscountPct") is not None else "")
             + (f" (list {d['listPrice']:.2f} €)" if d.get("listPrice") else "")]
    lines += [f"• {html.escape(s)}" for s in d.get("signals", [])[:4]]
    if d.get("arbitrage"):
        lines.append(f"🌍 {html.escape(d['arbitrage'])}")
    if d.get("soldByAmazon") is False:
        lines.append("⚠️ Not sold by Amazon (third-party seller)")
    lines.append(d["url"])
    return "\n".join(lines)
