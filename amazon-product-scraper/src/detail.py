"""Full Amazon product page parser (all 17 marketplaces) + search-page extras.
Builds on amazon.py (prices, 30-day low, Typical/Was price, seller, stock) and adds everything else
a product scraper is expected to return."""

import json
import re

from bs4 import BeautifulSoup

from . import amazon
from .amazon import MARKETS, _t, leer_precio

SPONSORED = re.compile(r"^\s*(sponsored|patrocinado|gesponsert|sponsorisé|sponsorizzato|gesponsord|sponsorowane|"
                       r"sponsrad|patrocinados|スポンサー)", re.I)
BRAND_PREFIX = re.compile(r"^(visit the|visita la tienda de|besuche den|visitez la boutique|visita lo store di|"
                          r"bezoek de|odwiedź sklep|besök|visite a loja|brand|marca|marke|marque|merk)\s*:?\s*", re.I)
BRAND_SUFFIX = re.compile(r"\s*(store|tienda|-store|shop|boutique|winkel|sklep|butik|loja)\s*$", re.I)
BSR_KEY = re.compile(r"best sellers rank|clasificaci[oó]n en los m[aá]s vendidos|bestseller-rang|"
                     r"classement des meilleures ventes|posizione nella classifica bestseller|plaats in bestsellerlijst|"
                     r"ranking najlepiej sprzedaj|placering i bästsäljarlistan|ranking dos mais vendidos|"
                     r"amazon 売れ筋ランキング|amazon bestsellers rank", re.I)
BSR_ITEM = re.compile(r"(?:n\.?º|nº|#|nr\.?|n\.|nr|plats|n°)\s?([\d.,\s]+?)\s+(?:en|in|dans|w|i|em|-)\s+([^#(\n]+?)"
                      r"(?=\s*(?:\(|#|n\.?º|nº|nr\.?|n°|$))", re.I)
REVIEW_ROW = re.compile(r"(\d)\s*(?:stars?|estrellas?|sterne?n?|stelle|étoiles?|sterren|gwiazdk\w*|stjärn\w*|"
                        r"estrelas?|つ星)\D{0,40}?(\d{1,3})\s?%", re.I)
TRASH_KEYS = re.compile(r"customer reviews|opiniones de los clientes|kundenrezensionen|recensioni|commentaires client|"
                        r"klantenrecensies|opinie klient|kundrecensioner|avaliações|カスタマーレビュー", re.I)


def _clean(s: str) -> str:
    return re.sub(r"[‎‏‪-‮]", "", re.sub(r"\s+", " ", s or "")).strip(" :‎")


def search_extras(html: str) -> dict:
    """asin -> {position, sponsored, badge} for a search results page."""
    soup = BeautifulSoup(html, "html.parser")
    out, pos = {}, 0
    for el in soup.select('div[data-component-type="s-search-result"][data-asin]'):
        asin = el.get("data-asin")
        if not asin:
            continue
        pos += 1
        label = _t(el.select_one(".puis-sponsored-label-text, .s-sponsored-label-text, span.s-label-popover-default"))
        sponsored = bool(SPONSORED.search(label)) or bool(el.select_one('[aria-label*="Sponsored"]'))
        badge = _t(el.select_one(".a-badge-text, span[data-a-badge-type] .a-badge-text")) or None
        out.setdefault(asin, {"position": pos, "sponsored": sponsored, "badge": badge})
    return out


def _specs(soup) -> dict:
    specs: dict = {}
    for tr in soup.select("#productDetails_techSpec_section_1 tr, #productDetails_techSpec_section_2 tr, "
                          "#productDetails_detailBullets_sections1 tr, #productOverview_feature_div tr, "
                          "#technicalSpecifications_section_1 tr"):
        k, v = _clean(_t(tr.select_one("th, td.a-span3"))), _clean(_t(tr.select_one("td:last-child")))
        if k and v and k != v and len(k) < 80:
            specs.setdefault(k, v[:500])
    for li in soup.select("#detailBullets_feature_div li, #detailBulletsWrapper_feature_div li"):
        b = li.select_one("span.a-text-bold")
        if not b:
            continue
        k = _clean(_t(b))
        v = _clean(_t(li).replace(_t(b), "", 1))
        if k and v and len(k) < 80:
            specs.setdefault(k, v[:500])
    return {k: v for k, v in specs.items() if not TRASH_KEYS.search(k)}


def _bsr(soup, specs: dict) -> list:
    text = ""
    for k, v in specs.items():
        if BSR_KEY.search(k):
            text = v
            break
    if not text:
        el = soup.select_one("#SalesRank, #detailBulletsWrapper_feature_div")
        t = _t(el)
        m = BSR_KEY.search(t)
        text = t[m.end():m.end() + 400] if m else ""
    ranks = []
    for num, cat in BSR_ITEM.findall(text):
        n = re.sub(r"\D", "", num)
        cat = _clean(re.sub(r"\b(see top 100|ver el top 100|siehe top 100|voir les 100|visualizza i top 100).*", "",
                            cat, flags=re.I))
        if n and cat:
            ranks.append({"rank": int(n), "category": cat[:120]})
    return ranks[:5]


def _images(html: str, soup) -> list:
    imgs = []
    for u in re.findall(r'"hiRes"\s*:\s*"(https://[^"]+)"', html) + re.findall(r'"large"\s*:\s*"(https://[^"]+)"', html):
        if u not in imgs:
            imgs.append(u)
    if not imgs:
        el = soup.select_one("#landingImage, #imgBlkFront")
        dyn = el.get("data-a-dynamic-image") if el else None
        if dyn:
            try:
                imgs = list(json.loads(dyn).keys())
            except Exception:
                pass
    return imgs[:12]


def _variants(html: str) -> list:
    m = re.search(r'"dimensionValuesDisplayData"\s*:\s*(\{.*?\})\s*,\s*"', html, re.S)
    out = []
    if m:
        try:
            data = json.loads(m.group(1))
            for asin, vals in data.items():
                out.append({"asin": asin, "options": vals if isinstance(vals, list) else [vals]})
        except Exception:
            pass
    return out[:100]


def _reviews(soup, limit: int) -> list:
    out = []
    for r in soup.select('[data-hook="review"]'):
        stars = _t(r.select_one('[data-hook="review-star-rating"], [data-hook="cmps-review-star-rating"], '
                                 'i.review-rating'))
        m = re.search(r"\d+(?:[.,]\d)?", stars)
        title_el = r.select_one('[data-hook="review-title"]')
        title = ""
        if title_el:
            spans = [s for s in title_el.select("span") if _t(s) and not re.search(r"\d[.,]\d .* 5", _t(s))]
            title = _t(spans[-1]) if spans else _t(title_el)
        body = _t(r.select_one('[data-hook="review-body"]'))
        if not body:
            continue
        out.append({"rating": float(m.group().replace(",", ".")) if m else None,
                    "title": _clean(title)[:300] or None,
                    "text": _clean(body)[:3000],
                    "date": _clean(_t(r.select_one('[data-hook="review-date"]'))) or None,
                    "verifiedPurchase": bool(r.select_one('[data-hook="avp-badge"], [data-hook="avp-badge-linkless"]')),
                    "helpfulVotes": _clean(_t(r.select_one('[data-hook="helpful-vote-statement"]'))) or None})
        if len(out) >= limit:
            break
    return out


def _histogram(soup) -> dict:
    text = " ".join(_t(x) for x in soup.select("#histogramTable, #cm_cr_dp_d_rating_histogram, .a-histogram-row"))
    hist = {}
    for star, pct in REVIEW_ROW.findall(text):
        hist.setdefault(f"{star}star", int(pct))
    if not hist:
        for a in soup.select("#histogramTable a[aria-label], .a-histogram-row a[aria-label]"):
            m = REVIEW_ROW.search(a.get("aria-label", ""))
            if m:
                hist.setdefault(f"{m.group(1)}star", int(m.group(2)))
    return hist


def product(html: str, pais: str, asin: str, reviews_limit: int = 10) -> dict | None:
    """Everything on the product page. None if it isn't a real product page (disguised block)."""
    soup = BeautifulSoup(html, "html.parser")
    title = _clean(_t(soup.select_one("#productTitle")))
    if not title:
        return None
    base = amazon.ficha(html, pais, asin)
    specs = _specs(soup)
    brand = _clean(_t(soup.select_one("#bylineInfo")))
    brand = BRAND_SUFFIX.sub("", BRAND_PREFIX.sub("", brand)) if brand else None
    if not brand:
        for k, v in specs.items():
            if re.fullmatch(r"brand|marca|marke|marque|merk|marka|märke|ブランド", k, re.I):
                brand = v
                break
    features = [_clean(_t(li)) for li in soup.select("#feature-bullets li span.a-list-item, "
                                                     "#feature-bullets li:not(.aok-hidden)")]
    features = [f for i, f in enumerate(features) if f and f not in features[:i]][:15]
    seller = _clean(_t(soup.select_one('[offer-display-feature-name="desktop-merchant-info"] '
                                       '.offer-display-feature-text, #sellerProfileTriggerId')))
    ships = _clean(_t(soup.select_one('[offer-display-feature-name="desktop-fulfiller-info"] '
                                      '.offer-display-feature-text')))
    crumbs = [_clean(_t(a)) for a in soup.select("#wayfinding-breadcrumbs_feature_div a")]
    badges = [b for b in (_clean(_t(soup.select_one("#acBadge_feature_div .ac-badge-text-primary, #acBadge_feature_div"))),
                          _clean(_t(soup.select_one("#zeitgeistBadge_feature_div .badge-text, "
                                                    "#zeitgeistBadge_feature_div a"))),
                          _clean(_t(soup.select_one("#dealBadge_feature_div, #dealBadgeSupportingText"))))
              if b][:3]
    ref = base.precio_30d or base.precio_tipico
    price = base.precio
    list_price = base.tachado if base.tachado and price and base.tachado > price else None
    list_disc = round((list_price - price) / list_price * 100, 1) if list_price else None
    real_disc = round((ref - price) / ref * 100, 1) if ref and price and ref > 0 else None
    if list_disc and list_disc >= 20 and ref is not None and (real_disc or 0) < 10:
        check = "INFLATED_LIST_PRICE"
    elif ref is not None and real_disc is not None and real_disc >= 10:
        check = "REAL_DISCOUNT"
    elif ref is not None:
        check = "NO_REAL_DISCOUNT"
    else:
        check = "NO_REFERENCE"
    dom, mname, _sym, cur, _ = MARKETS[pais]
    return {
        "asin": asin,
        "title": title,
        "brand": brand or None,
        "url": f"https://www.{dom}/dp/{asin}",
        "marketplace": mname,
        "country": pais,
        "price": price,
        "currency": cur,
        "listPrice": list_price,
        "listDiscountPct": list_disc,
        "lowest30d": base.precio_30d,
        "typicalPrice": base.precio_tipico,
        "realDiscountPct": real_disc,
        "discountCheck": check,
        "coupon": base.coupon,
        "inStock": base.en_stock,
        "availability": _clean(_t(soup.select_one("#availability")))[:200] or None,
        "seller": seller or None,
        "shipsFrom": ships or None,
        "soldByAmazon": base.vendido_por_amazon,
        "isPrime": bool(soup.select_one("#apex_desktop i.a-icon-prime, #corePrice_feature_div i.a-icon-prime, "
                                        "#deliveryBlockMessage i.a-icon-prime")),
        "rating": base.rating,
        "reviewsCount": base.reviews,
        "ratingHistogram": _histogram(soup) or None,
        "badges": badges,
        "bestSellersRank": _bsr(soup, specs),
        "breadcrumbs": " > ".join(c for c in crumbs if c) or None,
        "features": features,
        "description": _clean(_t(soup.select_one("#productDescription")))[:5000] or None,
        "specifications": specs,
        "image": base.imagen,
        "images": _images(html, soup),
        "variants": _variants(html),
        "topReviews": _reviews(soup, reviews_limit) if reviews_limit else [],
    }


def from_search(a: amazon.Anuncio, extra: dict) -> dict:
    """Search-card-only record (cheap mode, or fallback when the product page is blocked)."""
    dom, mname, _sym, cur, _ = MARKETS[a.pais]
    list_price = a.tachado if a.tachado and a.tachado > a.precio else None
    return {
        "asin": a.asin,
        "title": a.nombre,
        "url": f"https://www.{dom}/dp/{a.asin}",
        "marketplace": mname,
        "country": a.pais,
        "price": a.precio,
        "currency": cur,
        "listPrice": list_price,
        "listPriceType": a.tipo_tachado,
        "listDiscountPct": round((list_price - a.precio) / list_price * 100, 1) if list_price else None,
        "coupon": a.coupon,
        "rating": a.rating,
        "reviewsCount": a.reviews,
        "image": a.imagen,
        "searchPosition": extra.get("position"),
        "sponsored": extra.get("sponsored"),
        "badge": extra.get("badge"),
    }


def search_cards_without_price(html: str, pais: str) -> list:
    """Products shown without a price (unavailable, 'see options'): still useful for catalog research."""
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for el in soup.select('div[data-component-type="s-search-result"][data-asin]'):
        asin = el.get("data-asin")
        if asin and not leer_precio(_t(el.select_one("span.a-price:not(.a-text-price) span.a-offscreen"))):
            name = _t(el.select_one("h2"))
            if name:
                out.append((asin, name))
    return out
