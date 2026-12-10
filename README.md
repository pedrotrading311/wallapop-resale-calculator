# Resale Deal Finder – Wallapop & Vinted (Deal Alerts, Resale Price, Arbitrage)

**🔔 Get a Telegram alert the moment someone lists a product far below market price on Wallapop or Vinted — with the real profit you'd make reselling it.** Plus a resale calculator for any product.

## 🔔 Mode 1 – Deal alerts (`modo: vigilar`)

Tell it what you hunt (`PS5 Slim`, `LEGO 75192`, `Dyson V15`, `North Face Nuptse`…). On every run it reads the **newest listings** in the markets you choose and returns **only new deals** that are:

- at least **X % below the median price of their own market** (default 30 %), and
- leave at least **€Y profit** reselling at the median of the **best-paying market**, after shipping (default €20).

What makes it different:

| | This Actor | Plain scrapers |
|---|---|---|
| Market price computed for you (accessories, other models, "wanted" posts and outliers removed) | ✅ | ❌ |
| Wallapop **and** Vinted, several EU countries in one run | ✅ | ❌ one site |
| Real **profit after shipping** and **where to resell** | ✅ | ❌ |
| **Never repeats** a deal (remembers 14 days) — but alerts again if the price drops 5 %+ | ✅ | ❌ |
| Skips **reserved** items, flags **suspiciously cheap** ones (possible scams) | ✅ | ❌ |
| **Telegram alert** on your phone, free (your own bot) | ✅ | rarely |
| Optional **new/sealed only** filter, Vinted **favourites** as demand signal | ✅ | ❌ |

**Set it and forget it:** save your input as a Task and add a **Schedule** (every 15–60 min). You only get messages when there is something worth buying.

**Telegram in 1 minute:** talk to @BotFather → `/newbot` → paste the token in *Telegram bot token*. Talk to @userinfobot → paste your number in *Telegram chat ID*. Open your bot and press **Start** once.

## 💰 Mode 2 – Resale calculator (`modo: tasar`)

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

- **Deal alerts:** a tiny fee per product watched per run (`producto-vigilado`) + a fee per **new deal delivered** (`chollo-encontrado`). Repeated deals are never charged.
- **Calculator:** per **valid valuation**: one product priced in one market (`producto-tasado`). Markets with too few listings or errors are **free**.
- Set a maximum cost per run and the Actor stops cleanly when it is reached.

---

## 🇪🇸 En español

**🔔 Vigilante de chollos:** te avisa por Telegram cuando alguien publica en Wallapop o Vinted un producto muy por debajo de su precio de mercado, con el **beneficio real** al revenderlo (envío descontado) y **dónde venderlo más caro**. Solo anuncios nuevos, nunca repite (salvo que bajen de precio), salta los reservados y marca los sospechosos de estafa. Prográmalo cada 15-60 minutos y olvídate.

**Calculadora de reventa para Wallapop y Vinted** (España, Francia, Italia, Alemania, Portugal, Países Bajos, Bélgica y Austria). Escribe un producto y te dice su **precio real de segunda mano** en cada mercado, **dónde comprarlo más barato y dónde venderlo más caro**, lo máximo que debes pagar para ganar tu margen y si una oferta es **rentable o no**. Solo pagas por las tasaciones con precio válido.
