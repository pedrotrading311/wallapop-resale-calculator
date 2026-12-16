# Amazon Price Error & Fake Discount Finder — 17 countries, alerts, affiliate-ready

**Find Amazon price errors and verified real deals on 17 marketplaces — and expose the fake ones before you buy or post them.**

🇪🇸 🇩🇪 🇮🇹 🇫🇷 🇳🇱 🇧🇪 🇮🇪 🇵🇱 🇸🇪 🇬🇧 🇺🇸 🇨🇦 🇲🇽 🇧🇷 🇮🇳 🇦🇺 🇯🇵

Many "-60 %" deals on Amazon are not deals: the crossed-out price was inflated. This Actor checks **every** deal against references a seller cannot fake and gives a clear verdict, a deal score and the evidence:

| Verdict | Meaning |
|---|---|
| 🚨 `PRICE_ERROR` | 60 %+ below the item's real price, a **decimal shift** (49,90 € instead of 499 €) or a **broken variant** (one size at a fraction of the others). Buy fast. |
| ✅ `REAL_DEAL` | Genuinely below what the item really costs (your threshold, default 30 %). |
| 🤡 `INFLATED_LIST_PRICE` | The crossed-out price says -50 %, the real discount is under 15 %. **A fake discount.** |
| ➖ `SMALL_REAL_DISCOUNT` | Real, but small. |
| ❔ `UNVERIFIED` | No independent reference was available. |

## 🚀 Quick start — 1 click, no setup

Pick one of the ready-made tasks (see the **Tasks** section of this page) and press **Start**:

| Task | What it does |
|---|---|
| 🇪🇸 **Amazon Spain Price Errors & Real Deals** | Amazon.es — electronics, home, tools, toys, video games. Results in Spanish. |
| 🇺🇸 **Amazon US Price Errors & Real Deals** | Amazon.com — same categories, fake "List Price" discounts filtered with Typical Price. |
| 🇩🇪 **Amazon Germany Price Errors & Real Deals** | Amazon.de — same categories, EU 30-day lowest price check. Results in German. |

Or open the input, type your own keywords (`Dyson`, `LEGO`, `PS5`…) and choose your marketplaces.

**Example from a real run (Amazon US, keyword "Dyson", ~3 min):** 5 verified deals, including a 🚨 **price error** — a Dyson vacuum at **$269.95 vs a real price of ~$600 (-60 %)** — and 4 real deals between -36 % and -51 %. Products whose crossed-out price was inflated were filtered out automatically.

## ✨ Why this Actor

| | This Actor | Typical Amazon scrapers & price trackers |
|---|---|---|
| Finds deals by keyword or any Amazon URL (no ASIN list needed) | ✅ | ❌ most need ASINs |
| **Verifies the discount** (30-day low + same item in other countries + variants + own history) | ✅ | ❌ trust the crossed-out price |
| Detects **price errors** (decimal shift, broken variant, -60 %+) | ✅ | ❌ |
| **17 marketplaces** in one run, cheapest-country arbitrage | ✅ | usually 1 |
| **Watchlist** with target price + new-low alerts | ✅ | some |
| Built-in **price history** (grows with each scheduled run, no Keepa needed) | ✅ | rarely |
| **Telegram** (chat or channel, with photo), **Discord**, **webhooks** (Make, Zapier, n8n, Slack) | ✅ | rarely |
| **Affiliate tags** per marketplace + **ready-to-post text** in 6 languages | ✅ | ❌ |
| Coupons, rating, reviews, seller, stock | ✅ | partial |
| **Resale profit on Wallapop & Vinted** | ✅ | ❌ |
| **Autopilot categories**, VIP + delayed public channel, quiet hours | ✅ | ❌ |
| **Visual report** (best deals + % of fake discounts) | ✅ | ❌ |
| Smart proxies with automatic residential fallback, blocked runs reported honestly | ✅ | varies |

## 🆕 What makes it indispensable

- **🤖 Autopilot categories** — no keywords needed: pick Electronics, Video games, Toys & LEGO, Home, Tools, Sports, Beauty, Computers, Baby or Fashion and it scans those departments on every marketplace.
- **💰 Resale profit (EU)** — for every price error and real deal it checks what the item resells for on **Wallapop and Vinted** and gives your **flip profit after shipping** (`resaleValue`, `resaleMarket`, `flipProfit`, `flipRoiPct`).
- **👑 VIP + public channel automation** — every deal goes **instantly** to your VIP chat/channel; your public channel gets it **X minutes later**, best deals first, with a **max posts per run** and **quiet hours**. Run a paid deals channel on autopilot.
- **📊 Visual report** every run — a shareable web page with the best deals as cards and **how many "discounts" were fake** (great content for your audience). Link in the run's OUTPUT (`reportUrl`).
- **No duplicates across countries** — the same product discounted in several marketplaces is reported once, at its deepest discount.

## 🔍 Mode 1 — Discover deals

Add keywords (`Dyson`, `LEGO`, `PS5`, `Makita`, `robot vacuum`…) or any Amazon search/category/deals URL, choose marketplaces and run. Amazon's own minimum-discount filter finds candidates; every candidate is then verified:

1. **Amazon's 30-day lowest price** — legally required in the EU (Omnibus directive).
2. **The same ASIN on other marketplaces of the same currency** — euro deals are always cross-checked on at least 3 EU Amazons.
3. **Sibling variants** — sizes/colours of the same listing.
4. **Price history** — this Actor's own record of the item across your runs.
5. **Outside the EU:** Amazon's **Typical price** (US, CA, AU) and **Was Price** (UK, 90-day median), plus the same item on related marketplaces in other currencies (US↔CA, UK↔DE/FR, JP↔US, IN↔UK/US…) converted with the **European Central Bank's daily rates**. Every country gets a real verification.

## 👀 Mode 2 — Watch your products

Paste ASINs or product URLs with an optional target price:

```
B0CHX3QBCH | 249
https://www.amazon.de/dp/B0D1XD1ZV3 | 899
```

Every run returns the current price, verdict, history and `alert: true` when the price hits your target, sets a new low or becomes a price error.

## 🔔 Turn it into a 24/7 deal bot

1. Turn on **Only new deals** (it remembers for 10 days and re-alerts only on further drops).
2. Add Telegram, Discord or a webhook.
3. Save as a **Task** and add a **Schedule** (e.g. every 30 minutes).

**Telegram in 1 minute:** @BotFather → `/newbot` → paste the token. For alerts to you, ask @userinfobot for your chat ID. **For your channel**, add the bot as admin and use `@yourchannel`. Deals arrive with photo, verdict, evidence and link.

## 💰 For deal channels & affiliates

Add your Amazon Associates tags, e.g. `{"es": "mytag-21", "de": "mytag0b-21", "us": "mytag-20"}`. Every link, alert and the **`postText`** field (ready to paste on Telegram, WhatsApp, X, Facebook or Instagram stories) carries your tag. Choose the language: English, Español, Italiano, Deutsch, Français, Português. **Never post a fake discount again** — your audience will notice the difference.

## 📦 Output (main fields)

`verdict`, `verdictText`, `dealScore` (0–100), `title`, `price`, `currency`, `listPrice`, `listDiscountPct`, **`realDiscountPct`**, `referencePrice`, `lowest30d`, `otherCountries`, `cheapestMarketplace`, `cheapestPrice`, `arbitrage`, `history` (points, median, min, max), `signals` (the evidence, in words), `coupon`, `rating`, `reviews`, `soldByAmazon`, `inStock`, `image`, `url`, **`affiliateUrl`**, **`postText`**, `asin`, `marketplace`, `checkedAt`. Watch mode adds `targetPrice`, `targetReached`, `alert`.

Example:

```json
{
  "verdict": "PRICE_ERROR",
  "dealScore": 95,
  "title": "Dyson V15 Detect Absolute",
  "price": 199,
  "currency": "EUR",
  "listPrice": 599,
  "realDiscountPct": 63.7,
  "lowest30d": 560,
  "otherCountries": {"de": 540, "fr": 545, "it": 550},
  "signals": ["Amazon's 30-day lowest price: 560,00 €", "Same item elsewhere: Amazon.de 🇩🇪 540,00 €, …"],
  "coupon": "Save €10 with coupon",
  "marketplace": "Amazon.es 🇪🇸",
  "affiliateUrl": "https://www.amazon.es/dp/B0XXXXXXXX?tag=mytag-21"
}
```

## 💵 Pricing — pay only for what you use

| Event | When |
|---|---|
| `search-page` | Each Amazon results page scanned |
| `deal-checked` | Each candidate verified (its page + the same item on other marketplaces) |
| `deal-found` | Each ✅ / ➖ / 🤡 / ❔ result delivered |
| `price-error-found` | Each 🚨 likely price error delivered |
| `product-checked` | Each watchlist product checked (Watch mode) |

Proxies are included. Filtered-out results are never charged. Set a **maximum cost per run** and the Actor stops cleanly when it is reached. Try it with the free Apify credit.

## 🔗 Works great with

- **[Amazon Product Scraper – 17 Countries, Reviews, Real Discounts](https://apify.com/glittering_ranking/amazon-product-scraper)** — full product data (brand, specs, Best Sellers Rank, images, variants, seller, top reviews) by keyword, URL or ASIN, with the same real-discount check.
- **[Amazon Trend Arbitrage – Rising Abroad, Not Yet Sold Here](https://apify.com/glittering_ranking/amazon-trend-arbitrage)** — products taking off on Amazon in one country that are still missing or small in yours, with the max price you can pay your supplier and still profit.

## ❓ FAQ

**Will Amazon honour a price error?** Sometimes. Price errors are often cancelled; the Actor tells you how likely it is a real error — buying is your decision. Items sold by Amazon are safer (`Only sold by Amazon`).

**Why "fake discount"?** The crossed-out price is set by the seller. If Amazon's own 30-day low and the same item in other countries cost about the same as the "deal", the discount is fake.

**Do I need Keepa or an Amazon API key?** No. Reference prices come from Amazon pages, and the Actor builds its own price history across your runs.

**Can AI agents use it?** Yes — via the Apify API or MCP server. One call answers "is this Amazon deal real?" with a verdict and evidence.

**What if Amazon blocks a request?** The Actor rotates IPs, retries and falls back to residential proxies automatically. Blocked products are reported clearly and not charged as results.

**Is it legal?** It reads public product pages, without login, like a normal visitor. Unofficial tool, not affiliated with Amazon.

---

**🇪🇸 Español** — Encuentra **errores de precio y chollos reales en 17 Amazon del mundo** y destapa los **descuentos falsos**: cada oferta se verifica con el precio más bajo de 30 días, el mismo producto en otros países, las otras tallas y el historial propio. Modo vigilancia con precio objetivo, alertas por Telegram (también a tu canal), Discord y webhooks, **etiquetas de afiliado** y **texto listo para publicar** en español.

**🇮🇹 Italiano** — Trova **errori di prezzo e offerte reali su 17 Amazon** e smaschera gli **sconti falsi** (prezzo minimo 30 giorni, stesso prodotto in altri paesi, varianti, storico). Avvisi Telegram/Discord, tag affiliato, testo pronto da pubblicare in italiano.

**🇩🇪 Deutsch** — Findet **Preisfehler und echte Angebote auf 17 Amazon-Marktplätzen** und entlarvt **Fake-Rabatte** (30-Tage-Tiefstpreis, gleicher Artikel in anderen Ländern, Varianten, Preisverlauf). Telegram/Discord-Alarme, Affiliate-Tags, fertige Posts auf Deutsch.

**🇫🇷 Français** — Trouve les **erreurs de prix et les vrais bons plans sur 17 Amazon** et démasque les **fausses promos** (prix le plus bas 30 jours, même produit dans d'autres pays, variantes, historique). Alertes Telegram/Discord, tags d'affiliation, textes prêts à publier en français.

**🇧🇷 Português** — Encontra **erros de preço e ofertas reais em 17 Amazons** e expõe **descontos falsos**. Alertas no Telegram/Discord, tags de afiliado e texto pronto para postar em português.
