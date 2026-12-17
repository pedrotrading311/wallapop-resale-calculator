# Amazon Trend Arbitrage – Products Rising Abroad, Not Yet Sold Here

**Find products that are taking off on Amazon in one country and are still missing or small in yours — and know the most you can pay for them and still make money.**

Every day Amazon publishes its *Movers & Shakers*: the products whose sales rank jumped the most in the last 24 hours. Trends usually start in one country (often the US) and reach the others weeks later. This Actor reads those lists in any of **17 marketplaces**, checks every rising product in the countries where **you** sell, and tells you in one line whether you are early:

| Verdict | Meaning |
|---|---|
| 🟢 `NOT_SOLD_HERE_YET` | Rising in the source country, not found in yours. First-mover window. |
| 🟢 `EARLY_OPPORTUNITY` | Already listed in your country but still small (low sales rank or few reviews). |
| 🟡 `LISTED_NO_OFFER` | The same product page exists in your country but shows no price or sales rank (probably unavailable / out of stock). Worth a manual look. |
| 🟡 `GROWING_HERE` | Selling in your country and growing: competition is forming. |
| 🔴 `ALREADY_POPULAR` | Already a best seller in your country: probably too late. |
| ⛔ `NO_MARGIN` | At this selling price, after fees, shipping and your profit, there is nothing left to pay for the product. |

If Amazon's *Movers & Shakers* list is empty for a category (Amazon sometimes shows "no movers and shakers available"), the Actor automatically uses **Hot New Releases** (new products already selling), then **Best Sellers**. Every row says which list it came from (`sourceList`). The source price is read from the product page itself (`sourcePriceOnList` shows the list-card price when it differed).

Results come **sorted best first** with an `opportunityScore` (0–100) that combines momentum, presence in your country and margin.

## 🚀 Quick start — 1 click

Press **Start** with the default input: it scans the US *Movers & Shakers* in Kitchen, Home and Toys and checks every product in Spain and Germany. Change the countries and categories to your own.

## 💰 The number other product-research tools don't give you

Product-research tools tell you *what* sells. They don't tell you whether **you** can make money with it. For every product and country this Actor returns:

- **`maxBuyCost`** — the most you can pay your supplier per unit:
  `selling price × (1 − platform fees − your profit %) − shipping`.
  You set the fees, shipping and profit for your platform (TikTok Shop, Amazon, eBay, your store…).
- **`importProfitPerUnit` / `importMarginPct`** — what you would keep buying it on the source Amazon and reselling it in your country (before customs, VAT and international shipping).
- Prices converted with **today's European Central Bank exchange rates**.

## 🌍 17 marketplaces

🇺🇸 US · 🇬🇧 UK · 🇩🇪 DE · 🇪🇸 ES · 🇮🇹 IT · 🇫🇷 FR · 🇳🇱 NL · 🇧🇪 BE · 🇮🇪 IE · 🇵🇱 PL · 🇸🇪 SE · 🇨🇦 CA · 🇲🇽 MX · 🇧🇷 BR · 🇮🇳 IN · 🇦🇺 AU · 🇯🇵 JP

Any country can be the source and any country the target. Each marketplace is read from an IP in its own country, so prices and availability are the local ones.

## 👥 Who it's for

- **TikTok Shop sellers and affiliates** looking for the next product before it saturates in their country.
- **Amazon FBA and eBay sellers** looking for products to bring to their marketplace.
- **Dropshippers and resellers** who want proof of demand and a price ceiling before ordering stock.
- **Content creators** looking for "trending in the US, coming soon here" product videos.

## 📥 Input

| Field | What it does |
|---|---|
| Source countries | Where to spot rising products (default 🇺🇸). |
| Target countries | Where you sell (default 🇪🇸 🇩🇪). |
| Categories | `kitchen`, `home`, `toys`, `beauty`, `health`, `electronics`, `sports`, `pets`, `baby`, `tools`, `videogames`, `computers`, `fashion`, `automotive`, `office` — the same words work in every country. |
| Rising products per category | Top N of each list (up to 100). |
| Only show opportunities | Return (and pay for) only 🟢 results. |
| Platform fees / shipping / profit you want | Your own numbers for `maxBuyCost`. |
| Start URLs | Or paste any Amazon Movers & Shakers / Best Sellers page. |

## 📤 Output (one row per product × target country)

Field names and what they hold (values below are only an illustration of the format):

```json
{
  "verdict": "EARLY_OPPORTUNITY",
  "opportunityScore": 83,
  "title": "…",
  "category": "Kitchen & Dining",
  "sourceCountry": "us",
  "rankGainPct": 900,
  "salesRankNow": 300,
  "salesRankBefore": 2900,
  "isNewEntry": false,
  "sourcePrice": 8.49,
  "sourceCurrency": "USD",
  "targetCountry": "es",
  "matchType": "SAME_ASIN",
  "targetMainRank": 95000,
  "targetReviews": 3,
  "sellPrice": 14.99,
  "targetCurrency": "EUR",
  "maxBuyCost": 9.74,
  "importProfitPerUnit": 4.88,
  "notes": ["Taking off in the source country but still small here (low sales rank or few reviews)."]
}
```

`matchType` tells you how the product was found in your country: `SAME_ASIN` (exact listing), `SIMILAR_TITLE` (close match found by title, with `matchSimilarity`) or `NOT_FOUND`.

## 💵 Pricing

**You pay mostly when we find something.**

| Event | When |
|---|---|
| Run start | Once per run (reading the rising-product lists). |
| `opportunity-checked` | Each product × country checked and returned. Small fee. |
| `opportunity-found` | Extra, **only** for 🟢 `NOT_SOLD_HERE_YET` / `EARLY_OPPORTUNITY` results. |

See the exact prices in the *Pricing* tab. Rows that could not be checked because Amazon blocked the request are **not returned and not charged**. Use *Only show opportunities* to skip paying for 🟡/🔴 rows, and set a spending limit in Apify if you want a hard cap.

## ⚠️ Good to know

- A product rising in one country is a **signal, not a guarantee** that it will sell in yours. Check the product, your supplier and your platform's rules before buying stock.
- `NOT_FOUND` can also mean it is sold here under a very different name. Turn on *Find the same product under another listing* (default) to reduce this.
- Best Sellers Rank depends on the category, so `targetMainRank` is a guide, not an exact comparison.
- Fees change: enter the current fees of the platform where you sell.

## 🔗 Works great with

- [Amazon Product Scraper](https://apify.com/glittering_ranking/amazon-product-scraper) — full product data, reviews and a real-discount check for any product you find here.
- [Amazon Price Error & Fake Discount Finder](https://apify.com/glittering_ranking/amazon-price-error-finder) — real price errors and genuine deals across 17 countries.

📖 Walkthrough with a real run: [How I find products trending in the US that nobody sells in Spain yet](https://dev.to/glittering_ranking/how-i-find-products-trending-in-the-us-that-nobody-sells-in-spain-yet-368e)

## ❓ FAQ

**Is this TikTok Shop data?** No. It uses Amazon's public sales-rank movements, which show real buying demand. Many products that explode on TikTok Shop show up here too, and you can sell what you find on any platform.

**How fresh is it?** Amazon updates Movers & Shakers hourly. Schedule the Actor daily to catch new risers.

**Can I use it through the API or with AI agents?** Yes, like any Apify Actor (API, schedules, integrations, Apify MCP server).

---

*🇪🇸 Encuentra productos que están despegando en Amazon en otro país y aún no han llegado al tuyo, con el precio máximo de compra para ganar dinero.*
*🇩🇪 Finde Produkte, die in einem anderen Land auf Amazon durchstarten und bei dir noch fehlen – mit dem maximalen Einkaufspreis.*
*🇫🇷 Trouvez les produits qui décollent sur Amazon à l'étranger et pas encore chez vous, avec le prix d'achat maximum.*
*🇮🇹 Trova i prodotti che decollano su Amazon all'estero e non ancora nel tuo paese, con il prezzo massimo di acquisto.*
