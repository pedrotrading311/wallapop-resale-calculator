# Resale Price Calculator – Wallapop & Vinted (Price, Margin, Arbitrage)

**Know what something really sells for second-hand — and where to buy it cheap and sell it high — across Wallapop and Vinted in Spain, France, Italy, Germany, Portugal, the Netherlands, Belgium and Austria.**

Most marketplace scrapers dump raw listings. This Actor does the math for you: it cleans the listings (no cases, chargers, "wanted" posts, broken units, other models, bundles or dream prices) and gives you **one clear answer per product and market**.

## What you get

For each product:

| Field | Meaning |
|---|---|
| `mejor_mercado_compra` | Where it's cheapest to buy (fast-sale price) |
| `mejor_mercado_venta` | Where it sells highest (median price) |
| `arbitraje` | "Buy in X, sell in Y: ~€Z (N %) before shipping" |
| `precio_compra_maximo` | Maximum you should pay to reach your target margin |
| `margen_pct` / `veredicto` | Your margin if you entered a purchase price: ✅ PROFITABLE · ⚠️ LOW MARGIN · ❌ LOSING MONEY |
| `precio_<market>` | Median price in each market (e.g. `precio_vinted_fr`) |
| `mercados` | Full detail per market: median, fast-sale (P25), high (P75), min, max, number of listings, sample of listings and the cheapest listing with its link |

## How to use

One product per line. Optionally add `| purchase price` to check a deal:

```
PS5 Slim | 420
Nintendo Switch OLED
LEGO 75192
Nike Dunk Low Panda
```

Pick the markets (default: Wallapop Spain + Vinted Spain) and your target margin (default 30 %).

## Who is it for

- **Resellers / flippers**: is this deal worth buying, and where should I sell it?
- **Cross-border arbitrage**: spot price gaps between countries inside the EU (no customs).
- **Sellers**: price your item right — fast-sale price vs. patient price.
- **Deal bots & price trackers**: add real resale value to your alerts via API.

## Good to know

Prices come from **active listings** (asking prices), cleaned of accessories, other models and outliers. Each result includes a sample of the listings used and the cheapest one with its link, so you can check it yourself.

## Pricing

You pay per **valid valuation**: one product priced in one market (`producto-tasado` event). Markets with too few listings or errors are **free**. Set a maximum cost per run and the Actor stops cleanly when it is reached.

---

## 🇪🇸 En español

**Calculadora de reventa para Wallapop y Vinted** (España, Francia, Italia, Alemania, Portugal, Países Bajos, Bélgica y Austria). Escribe un producto y te dice su **precio real de segunda mano** en cada mercado, **dónde comprarlo más barato y dónde venderlo más caro**, lo máximo que debes pagar para ganar tu margen y si una oferta es **rentable o no**. Solo pagas por las tasaciones con precio válido.
