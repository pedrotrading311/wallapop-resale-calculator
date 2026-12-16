# Amazon Product Scraper — 17 countries, keywords, reviews & real-discount check

**Scrape Amazon products by keyword, URL or ASIN on 17 marketplaces — full product data, top reviews, and the one thing no other Amazon scraper tells you: whether the discount is real.**

🇺🇸 🇬🇧 🇩🇪 🇫🇷 🇮🇹 🇪🇸 🇳🇱 🇧🇪 🇮🇪 🇵🇱 🇸🇪 🇨🇦 🇲🇽 🇧🇷 🇮🇳 🇦🇺 🇯🇵

## 🚀 Quick start — 30 seconds

1. Type a keyword (`wireless earbuds`, `air fryer`, `LEGO Technic`…), pick your marketplaces and press **Start**.
2. Or paste any Amazon search / category / bestseller / product URL.
3. Or paste a list of ASINs (`B0CHX3QBCH`, or `de:B0CHX3QBCH` for one marketplace).

No Amazon account, no API key, no URL tricks.

## ✨ Why this scraper

| | This Actor | Typical Amazon scrapers |
|---|---|---|
| Search by **keyword** (no URL needed) | ✅ | ❌ most need URLs |
| **17 marketplaces** in one run | ✅ | usually 1 per run |
| **Local IP per country** (local prices & delivery, fewer blocks) | ✅ | ❌ |
| **Real-discount check**: EU 30-day lowest price & US/UK Typical/Was price vs the crossed-out price | ✅ | ❌ |
| Top reviews + rating histogram included | ✅ | separate tool |
| Brand, bullet points, description, all images, specifications | ✅ | ✅ |
| Best Sellers Rank (all categories), badges (Amazon's Choice, Best Seller) | ✅ | partial |
| Seller, ships from, sold by Amazon, Prime, stock, coupon | ✅ | partial |
| Variants (ASIN + options) | ✅ | partial |
| Search position + sponsored flag | ✅ | rarely |
| **Blocked pages are never charged** | ✅ | varies |
| Reviews count as an **integer** (1234, not 1.234) | ✅ | ❌ |

## 🤡 The real-discount check

Many "-50 %" crossed-out prices on Amazon are set by the seller. For every product this Actor compares the price with references Amazon itself computes:

- **EU** (ES, DE, FR, IT, NL, BE, IE, PL, SE): the legally required *lowest price in the last 30 days* (Omnibus directive).
- **US, CA, AU, UK**: Amazon's *Typical price* / *Was price*.

| `discountCheck` | Meaning |
|---|---|
| `REAL_DISCOUNT` | At least 10 % below the 30-day low / typical price |
| `INFLATED_LIST_PRICE` | Crossed-out price says -20 % or more, real discount is under 10 % — **a fake discount** |
| `NO_REAL_DISCOUNT` | Reference found, no meaningful discount |
| `NO_REFERENCE` | Amazon showed no reference on this page |

Perfect for deal sites, price-monitoring dashboards, affiliate content and consumer research.

## 📦 Output (main fields)

`asin`, `title`, `brand`, `price`, `currency`, `listPrice`, `listDiscountPct`, `lowest30d`, `typicalPrice`, `realDiscountPct`, `discountCheck`, `coupon`, `inStock`, `availability`, `seller`, `shipsFrom`, `soldByAmazon`, `isPrime`, `rating`, `reviewsCount`, `ratingHistogram`, `badges`, `bestSellersRank`, `breadcrumbs`, `features`, `description`, `specifications`, `image`, `images`, `variants`, `topReviews`, `searchQuery`, `searchPosition`, `sponsored`, `marketplace`, `url`, `scrapedAt`.

```json
{
  "asin": "B0AAAAAAA1",
  "title": "Wireless Earbuds Pro X with Active Noise Cancelling",
  "brand": "SoundMax",
  "price": 49.99,
  "currency": "EUR",
  "listPrice": 99.99,
  "listDiscountPct": 50.0,
  "lowest30d": 52.0,
  "realDiscountPct": 3.9,
  "discountCheck": "INFLATED_LIST_PRICE",
  "rating": 4.3,
  "reviewsCount": 1234,
  "ratingHistogram": {"5star": 70, "4star": 15, "1star": 5},
  "bestSellersRank": [{"rank": 1234, "category": "Electronics"}, {"rank": 12, "category": "In-Ear Headphones"}],
  "soldByAmazon": true,
  "topReviews": [{"rating": 5.0, "title": "Amazing", "text": "Great sound and the battery lasts forever.", "verifiedPurchase": true}],
  "marketplace": "Amazon.es 🇪🇸",
  "url": "https://www.amazon.es/dp/B0AAAAAAA1"
}
```
*(Illustrative example of the output format.)*

## ⚡ Two speeds

- **Full product details** (default): opens each product page — everything above.
- **Search results only** (`Full product details` off): price, list price, rating, reviews count, image, position and sponsored flag straight from the results pages. Much faster and cheaper — ideal for rank tracking and catalog monitoring.

## 💵 Pricing — pay only for what you get

| Event | When |
|---|---|
| `product-details` | A product delivered with its full product page data |
| `product-search-result` | A product delivered from search results only (fast mode, or when its product page was blocked) |

No monthly fee. Proxies included. Products whose page could not be read are never charged as full details. Set a **maximum cost per run** and the Actor stops cleanly when it is reached. Try it with Apify's free credit.

## 🔗 Works great with

- **[Amazon Price Error & Fake Discount Finder](https://apify.com/glittering_ranking/amazon-price-error-finder)** — finds price errors and verified real deals automatically, with Telegram/Discord alerts.
- **[Amazon Trend Arbitrage – Rising Abroad, Not Yet Sold Here](https://apify.com/glittering_ranking/amazon-trend-arbitrage)** — products taking off on Amazon in one country that are still missing or small in yours, with the max price you can pay your supplier and still profit.

## ❓ FAQ

**Do I need an Amazon account or API key?** No. The Actor reads public product pages like a normal visitor.

**How many reviews can I get?** The top reviews Amazon shows on the product page (usually 8-13). Amazon only shows the full review list to logged-in users.

**What if Amazon blocks a request?** Each marketplace is read from a residential IP in its own country, with retries. A product whose page stays blocked is delivered with its search data and charged only as a search result — or not charged at all if there is no data.

**Can AI agents use it?** Yes, through the Apify API or the Apify MCP server: "find the 20 best-rated air fryers on Amazon Germany under 100 € and tell me which discounts are real".

**Is it legal?** It reads publicly available pages without logging in. It is an unofficial tool, not affiliated with Amazon. Use the data responsibly.

---

🇪🇸 **Español** — Extrae productos de Amazon por palabra clave, URL o ASIN en 17 países: precio, precio tachado, **comprobación del descuento real** (precio más bajo de 30 días), marca, ficha técnica, ranking de ventas, imágenes, variantes, vendedor, stock y mejores reseñas.

🇩🇪 **Deutsch** — Amazon-Produkte per Suchbegriff, URL oder ASIN auf 17 Marktplätzen: Preis, Streichpreis, **Prüfung des echten Rabatts** (30-Tage-Tiefstpreis), Marke, Spezifikationen, Bestseller-Rang, Bilder, Varianten, Verkäufer, Lagerbestand und Top-Bewertungen.

🇫🇷 **Français** — Produits Amazon par mot-clé, URL ou ASIN sur 17 marketplaces : prix, prix barré, **vérification de la vraie remise** (prix le plus bas des 30 jours), marque, caractéristiques, classement des ventes, images, variantes, vendeur, stock et meilleurs avis.

🇮🇹 **Italiano** — Prodotti Amazon per parola chiave, URL o ASIN su 17 marketplace: prezzo, prezzo barrato, **verifica dello sconto reale** (prezzo più basso degli ultimi 30 giorni), marca, specifiche, classifica, immagini, varianti, venditore, disponibilità e recensioni migliori.

🇧🇷 **Português** — Produtos da Amazon por palavra-chave, URL ou ASIN em 17 marketplaces: preço, preço riscado, **verificação do desconto real**, marca, especificações, ranking de vendas, imagens, variantes, vendedor, estoque e principais avaliações.
