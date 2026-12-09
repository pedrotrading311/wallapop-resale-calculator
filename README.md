# Wallapop Resale Calculator – Real Price & Profit Margin

**Know what something really sells for on Wallapop before you buy it, sell it, or flip it.**

Most Wallapop scrapers dump raw listings. This Actor does the math for you: it cleans the listings (no cases, chargers, "compro", broken units, bundles or dream prices) and gives you **one clear answer per product**.

## What you get for each product

| Field | Meaning |
|---|---|
| `precio_mediano` | Real market price (median of clean listings) |
| `precio_venta_rapida` | Price to sell fast (25th percentile) |
| `precio_alto` | Price if you can wait (75th percentile) |
| `precio_compra_maximo` | Maximum you should pay to reach your target margin |
| `margen_pct` / `beneficio_estimado` | Your margin if you entered a purchase price |
| `veredicto` | ✅ RENTABLE · ⚠️ MARGEN BAJO · ❌ PIERDES DINERO |
| `anuncio_mas_barato` | Cheapest clean listing, with link |
| `anuncios_analizados` | How many listings the price is based on |

## How to use

One product per line. Optionally add `| purchase price` to check a deal:

```
PS5 Slim | 399
Nintendo Switch OLED
LEGO 75192
Thermomix TM6 | 650
```

Choose the market (Spain, Italy, Portugal) and your target margin (default 30 %).

## Who is it for

- **Resellers / flippers**: check if a deal on Amazon, MediaMarkt or a clearance is worth buying.
- **Sellers**: price your item right — fast-sale price vs. patient price.
- **Buyers**: know if a Wallapop listing is cheap or overpriced.
- **Price-tracking & deal bots**: add real resale value to your alerts.

## Good to know

Prices come from **active Wallapop listings** (asking prices), cleaned of accessories, other models and outliers. Each result includes a sample of the listings used and the cheapest one with its link, so you can check it yourself.

## Pricing

You pay only for products that get a valid price (`producto-tasado` event). Products with too few listings or errors are **free**.

---

## 🇪🇸 En español

**Calculadora de reventa en Wallapop.** Escribe un producto y te dice su **precio real de segunda mano** (mediana de anuncios limpios), el precio para venderlo rápido, **lo máximo que debes pagar** para ganar tu margen y si una oferta es **rentable o no**. Solo pagas por los productos con precio válido.
