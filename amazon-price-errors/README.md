# Amazon EU Price Error & Fake Discount Finder 🇪🇸 🇩🇪 🇮🇹 🇫🇷 🇳🇱

**Find Amazon price errors and real deals across Amazon.es, .de, .it, .fr and .nl — and expose the fake ones.**

Half of the "-60 %" deals on Amazon are not deals at all: the crossed-out price was inflated. This Actor checks **every** deal against references the seller cannot fake, and tells you in plain words what it is:

| Verdict | What it means |
|---|---|
| 🚨 `PRICE_ERROR` | 60 %+ below the item's real price, a decimal shift (49,90 € instead of 499 €) or a broken variant (one size at a fraction of the others). Buy fast. |
| ✅ `REAL_DEAL` | Genuinely below what the item costs (your threshold, default 30 %). |
| 🤡 `INFLATED_LIST_PRICE` | Crossed-out price says -50 %, real discount is under 15 %. A fake discount. |
| ➖ `SMALL_REAL_DISCOUNT` | Real, but small. |
| ❔ `UNVERIFIED` | No independent reference found. |

## How it verifies a deal

1. **Amazon's own 30-day lowest price** — required by EU law (Omnibus directive) and shown on the product page.
2. **The same item (same ASIN) on the other Amazon EU marketplaces** you select.
3. **Sibling variants** of the listing (sizes, colours) — the classic "bed at 18,99 € while the other sizes cost 211,99 €" error.

The crossed-out list price is shown, but never trusted on its own.

## What you get per deal

`verdict`, `verdictText`, `title`, `price`, `listPrice`, `listDiscountPct`, **`realDiscountPct`**, `referencePrice`, `lowest30d`, `otherCountries` (price per marketplace), **`cheapestCountry` / `cheapestPrice`**, `arbitrage` ("Cheaper in Amazon.de: 170 €" — EU, no customs), `signals` (why), `soldByAmazon`, `inStock`, `image`, `url`, `asin`, `checkedAt`.

## Use cases

- **Deal hunters & deal channels** (Telegram, Instagram, WhatsApp): publish only verified deals — never get called out for a fake discount.
- **Resellers / Amazon flippers**: catch price errors and buy in the cheapest EU country.
- **Price-comparison sites & journalists**: measure how many "discounts" are inflated.
- **AI agents**: one call answers "is this Amazon deal real?" with a clear verdict and the evidence.

## How to use

1. Add **keywords** (brands, products or categories): `Dyson`, `LEGO Star Wars`, `PS5`, `Makita`, `robot aspirador`…
2. Pick **marketplaces** (default ES, DE, IT).
3. Run. You get only 🚨 and ✅ by default (change it in *Show*).

### 🔔 Turn it into an alert bot

- Turn on **Only new deals**, save the input as a **Task** and add a **Schedule** (e.g. every 30 min).
- Optional **Telegram**: talk to @BotFather → `/newbot` → paste the token; ask @userinfobot for your chat ID; open your bot and press Start. Each new deal lands on your phone with the verdict, the evidence and the link.

## Pricing

Pay per event, proxies included:

- `search-page` — each Amazon results page scanned.
- `deal-checked` — each candidate verified (its product page + the same item on your other marketplaces).
- `deal-found` — each verified ✅ / ➖ / 🤡 / ❔ result delivered.
- `price-error-found` — each 🚨 likely price error delivered.

Results you filtered out are never charged. Set a maximum cost per run and the Actor stops cleanly when it is reached.

## Good to know

- Amazon blocks datacenter IPs; the default residential proxy is included in the price.
- Price errors are often cancelled by Amazon. The Actor tells you how likely it is a real error; buying is your decision.
- Unofficial tool, not affiliated with Amazon. It reads public product pages only (no login).

---

## 🇪🇸 En español

**Buscador de errores de precio y descuentos falsos en Amazon España, Alemania, Italia, Francia y Países Bajos.** Cada oferta se comprueba con el **precio más bajo de 30 días que muestra Amazon por ley**, con **el mismo producto en los otros Amazon de Europa** y con **las otras tallas o colores** del anuncio. Resultado claro: 🚨 posible error de precio, ✅ chollo real, 🤡 descuento inflado. Además te dice **en qué país de la UE es más barato** (sin aduanas) y puede **avisarte por Telegram** de cada chollo nuevo si lo programas cada 30 minutos.
