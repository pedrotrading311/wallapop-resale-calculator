"""Amazon Movers & Shakers / Best Sellers lists (all 17 marketplaces) + cross-country matching and the
opportunity maths: which products are taking off in one country and are still missing or small in another,
and how much you can pay for them and still make money."""

import json
import math
import re

from bs4 import BeautifulSoup

from .amazon import MARKETS, _t, leer_precio

ASIN = re.compile(r"^[A-Z0-9]{10}$")
ASIN_IN_LINK = re.compile(r"/dp/([A-Z0-9]{10})")
MS_LINK = re.compile(r"/gp/(?:movers-and-shakers|new-releases|bestsellers)/([^/?#]+)")
# Amazon lists, best trend signal first. Movers & Shakers can be empty ("no movers and shakers available")
LISTS = [("movers-and-shakers", "Movers & Shakers (24 h sales-rank gainers)"),
         ("new-releases", "Hot New Releases (new products already selling)"),
         ("bestsellers", "Best Sellers")]
EMPTY_LIST = re.compile(r"no movers and shakers available|data-client-recs-list=\"\[\]\"", re.I)

# generic category -> words used for it in every marketplace (slug or menu text)
CATEGORY_WORDS = {
    "kitchen": ["kitchen", "cocina", "küche", "kuche", "cuisine", "cucina", "keuken", "kuchnia", "kök", "cozinha"],
    "electronics": ["electronics", "electrónica", "electronica", "elektronik", "électronique", "elettronica",
                    "elektronica", "elektronika", "eletrônicos"],
    "home": ["home", "hogar", "haus", "maison", "casa", "wonen", "dom", "hem", "garden", "jardín"],
    "toys": ["toys", "juguetes", "spielzeug", "jouets", "giocattoli", "speelgoed", "zabawki", "leksaker", "brinquedos"],
    "beauty": ["beauty", "belleza", "beauté", "bellezza", "schoonheid", "uroda", "skönhet", "beleza"],
    "health": ["hpc", "health", "salud", "drogerie", "santé", "salute", "gezondheid", "zdrowie", "hälsa", "saúde"],
    "sports": ["sports", "sporting", "deportes", "sport", "esportes"],
    "pets": ["pet", "mascotas", "haustier", "animaux", "animali", "huisdier", "zwierz", "husdjur"],
    "baby": ["baby", "bebé", "bebe", "bébé", "infanzia", "dziecko"],
    "tools": ["tools", "diy", "hi", "bricolaje", "baumarkt", "bricolage", "fai-da-te", "klussen", "ferramentas"],
    "videogames": ["videogames", "video-games", "videojuegos", "games", "jeux", "videogiochi", "gry", "spel"],
    "computers": ["computers", "pc", "informática", "informatica", "computer", "ordinateurs", "komputery", "datorer"],
    "fashion": ["fashion", "moda", "mode", "abbigliamento", "clothing"],
    "automotive": ["automotive", "auto", "coche", "automobile", "motor", "car"],
    "office": ["office", "oficina", "bürobedarf", "bureau", "ufficio", "kantoor", "biuro", "kontor"],
}
# slugs tried directly when the category menu can't be read
GUESSED_SLUGS = {
    "kitchen": ["kitchen"], "electronics": ["electronics"], "home": ["home", "home-garden", "garden"],
    "toys": ["toys", "toys-and-games"], "beauty": ["beauty"], "health": ["hpc", "drugstore"],
    "sports": ["sports", "sporting-goods"], "pets": ["pet-supplies", "pets"], "baby": ["baby", "baby-products"],
    "tools": ["diy", "hi", "tools"], "videogames": ["videogames"], "computers": ["computers", "pc"],
    "fashion": ["fashion", "clothing"], "automotive": ["automotive"], "office": ["office-products", "officeproduct"],
}
STOP = {"with", "for", "and", "the", "von", "und", "für", "mit", "des", "les", "pour", "avec", "per", "con", "para",
        "del", "los", "las", "una", "uno", "een", "het", "van", "voor", "och", "med", "dla", "pack", "set", "new",
        "nuevo", "neu", "nouveau", "nuovo", "pcs", "piezas", "stück", "pièces", "pezzi"}


def ms_url(cc: str, slug: str = "", kind: str = "movers-and-shakers") -> str:
    return f"https://www.{MARKETS[cc][0]}/gp/{kind}/{slug}".rstrip("/") + ("/" if not slug else "")


def categories_menu(html: str) -> list:
    """[(slug, name)] from the category menu of a Movers & Shakers page."""
    soup = BeautifulSoup(html, "html.parser")
    out, seen = [], set()
    for a in soup.select('a[href*="movers-and-shakers/"], a[href*="new-releases/"], a[href*="bestsellers/"]'):
        m = MS_LINK.search(a.get("href", ""))
        if not m:
            continue
        slug = m.group(1)
        if slug in seen or slug.startswith("ref=") or len(slug) > 60 or not re.fullmatch(r"[\w-]+", slug):
            continue
        name = _t(a)
        if not name or len(name) > 80:
            continue
        seen.add(slug)
        out.append((slug, name))
    return out


def pick_categories(menu: list, wanted: list) -> list:
    """Match generic categories ('kitchen', 'toys', or any word/slug) against the marketplace menu."""
    picked = []
    for w in wanted:
        key = str(w).strip().lower()
        words = CATEGORY_WORDS.get(key, [key])
        best = None
        taken = {p[0] for p in picked}
        free = [(s, n) for s, n in menu if s not in taken]
        for slug, name in free:  # 1st: the category code (slug) itself
            s = slug.lower()
            if any(x == s or x in s.split("-") for x in words):
                best = (slug, name, key)
                break
        if not best:  # 2nd: a whole word in the category name
            for slug, name in free:
                if any(re.search(rf"(?<!\w){re.escape(x)}(?!\w)", name.lower()) for x in words):
                    best = (slug, name, key)
                    break
        if best and best[0] not in [p[0] for p in picked]:
            picked.append(best)
    return picked


def _int(txt: str) -> int | None:
    d = re.sub(r"\D", "", txt or "")
    return int(d) if d else None


def _recs_json(soup) -> dict:
    """asin -> metadata from the data-client-recs-list JSON Amazon embeds in list pages."""
    out: dict = {}
    for el in soup.select("[data-client-recs-list]"):
        try:
            items = json.loads(el.get("data-client-recs-list") or "[]")
        except Exception:
            continue
        for it in items if isinstance(items, list) else []:
            asin = str(it.get("id") or "")
            if not ASIN.match(asin):
                continue
            meta = {}
            for k, v in (it.get("metadataMap") or {}).items():
                kl = k.lower()
                if kl.endswith(".rank") or kl.endswith("zg.rank"):
                    meta["position"] = _int(str(v))
                elif "percent" in kl:
                    meta["gainPct"] = _int(str(v))
                elif "previous" in kl:
                    meta["before"] = _int(str(v))
                elif "salesrank" in kl or "current" in kl:
                    meta["now"] = _int(str(v))
            out[asin] = meta
    return out


def _container_asin(el) -> str | None:
    for x in [el] + el.select("[id], [data-asin]"):
        for v in (x.get("id"), x.get("data-asin")):
            if v and ASIN.match(v):
                return v
    a = el.select_one('a[href*="/dp/"]')
    m = ASIN_IN_LINK.search(a.get("href", "")) if a else None
    return m.group(1) if m else None


SALES_MOVE = re.compile(r":\s*(\d[\d.,\s]*)\s*\(([^)]*)\)")
PCT = re.compile(r"(\d[\d.,\s]*)\s?%")


def list_items(html: str, cc: str) -> list:
    """Products on a Movers & Shakers (or Best Sellers) page, in page order."""
    soup = BeautifulSoup(html, "html.parser")
    recs = _recs_json(soup)
    boxes = soup.select('[id="gridItemRoot"]') or soup.select(".zg-grid-general-faceout") \
        or soup.select("li.zg-item-immersion, div.zg-item") or soup.select("[data-asin]") \
        or _boxes_from_links(soup)
    dom = MARKETS[cc][0]
    out, seen = [], set()
    for box in boxes:
        asin = _container_asin(box)
        if not asin or asin in seen:
            continue
        seen.add(asin)
        text = _t(box)
        meta = recs.get(asin, {})
        pos = _int(_t(box.select_one(".zg-bdg-text"))) or meta.get("position")
        pct_txt = _t(box.select_one(".zg-percent-change, .zg-grid-pct-change"))
        m = PCT.search(pct_txt) or PCT.search(text)
        gain = _int(m.group(1)) if m else meta.get("gainPct")
        move = _t(box.select_one(".zg-sales-movement")) or text
        mm = SALES_MOVE.search(move)
        now = _int(mm.group(1)) if mm else meta.get("now")
        before = (_int(mm.group(2)) if mm else meta.get("before"))
        new_entry = bool(mm) and before is None
        links = [a for a in box.select('a[href*="/dp/"]') if _t(a)]
        title = max((_t(a) for a in links), key=len, default="")
        img = box.select_one("img")
        if (not title or len(title) < 8) and img is not None:
            title = img.get("alt") or title
        price = None
        for p in box.select('[class*="p13n-sc-price"], span.a-price span.a-offscreen, .a-color-price'):
            price = leer_precio(_t(p))
            if price:
                break
        rating = None
        ra = _t(box.select_one(".a-icon-alt"))
        r = re.search(r"\d(?:[.,]\d)?", ra)
        if r:
            v = float(r.group().replace(",", "."))
            rating = v if v <= 5 else None
        reviews = None
        for s in box.select("span.a-size-small"):
            t = _t(s)
            if re.fullmatch(r"[\d.,\s]+", t or ""):
                reviews = _int(t)
                break
        out.append({
            "asin": asin, "title": re.sub(r"\s+", " ", title or "").strip() or None,
            "listPosition": pos or len(out) + 1, "salesRankNow": now, "salesRankBefore": before,
            "rankGainPct": gain, "isNewEntry": new_entry, "price": price, "rating": rating,
            "reviewsCount": reviews, "image": img.get("src") if img is not None else None,
            "url": f"https://www.{dom}/dp/{asin}",
        })
    # last resort: products only present in the embedded JSON (no visible cards)
    for asin, meta in recs.items():
        if asin in seen:
            continue
        seen.add(asin)
        out.append({"asin": asin, "title": None, "listPosition": meta.get("position") or len(out) + 1,
                    "salesRankNow": meta.get("now"), "salesRankBefore": meta.get("before"),
                    "rankGainPct": meta.get("gainPct"), "isNewEntry": bool(meta.get("now") and not meta.get("before")),
                    "price": None, "rating": None, "reviewsCount": None, "image": None,
                    "url": f"https://www.{dom}/dp/{asin}"})
    out.sort(key=lambda x: x["listPosition"] or 999)
    return out


def _boxes_from_links(soup) -> list:
    """Cards rebuilt from product links when Amazon changes its CSS classes: for each product link, climb to
    the nearest ancestor that holds exactly one product."""
    boxes, seen = [], set()
    for a in soup.select('a[href*="/dp/"]'):
        href = a.get("href", "")
        m = ASIN_IN_LINK.search(href)
        if not m or m.group(1) in seen or "zg" not in href:  # only list links (ref=zg_...), never footer/ads
            continue
        seen.add(m.group(1))
        box = a
        for _ in range(6):
            par = box.parent
            if par is None:
                break
            asins = {x.group(1) for x in (ASIN_IN_LINK.search(l.get("href", ""))
                                          for l in par.select('a[href*="/dp/"]')) if x}
            if len(asins) > 1:
                break
            box = par
        boxes.append(box)
    return boxes


def fingerprint(html: str) -> str:
    """Short description of a page we could not read, for the log (to adapt the parser quickly)."""
    if not html:
        return "empty page"
    soup = BeautifulSoup(html, "html.parser")
    title = _t(soup.title) if soup.title else ""
    marks = {k: html.count(k) for k in ("/dp/", "data-asin", "gridItemRoot", "zg-bdg", "p13n",
                                        "data-client-recs-list", "movers-and-shakers", "zg_bsms", "%")}
    parts = [f"title={title[:90]!r} size={len(html)} marks={marks}"]
    for key, before, after in (("data-client-recs-list", 0, 1400), ("zg-bdg", 600, 900),
                               ("movers-and-shakers/", 300, 500)):
        i = html.find(key)
        if i >= 0:
            parts.append(f"[{key}] " + re.sub(r"\s+", " ", html[max(0, i - before): i + after]))
    return "\n".join(parts)


def log_chunks(log, prefix: str, text: str, size: int = 700) -> None:
    """Apify cuts very long log lines: print in short pieces."""
    for n, i in enumerate(range(0, len(text), size)):
        log.warning("%s #%d: %s", prefix, n, text[i:i + size].replace("\n", " | "))


def tokens(s: str) -> list:
    return [w for w in re.findall(r"[a-z0-9äöüßéèêàáíóúñçøåł]{3,}", (s or "").lower()) if w not in STOP]


def similarity(a: str, b: str) -> float:
    ta, tb = set(tokens(a)[:14]), set(tokens(b)[:14])
    if not ta or not tb:
        return 0.0
    return round(len(ta & tb) / len(ta | tb), 2)


def search_query(title: str) -> str:
    return " ".join((title or "").split()[:7])


def main_rank(bsr: list) -> int | None:
    """Best Sellers Rank in the broadest category shown (the first one)."""
    return bsr[0]["rank"] if bsr else None


def verdict(match: str, target: dict | None, source: dict, max_buy: float | None) -> tuple:
    """(verdict, presence factor, notes)."""
    notes = []
    if max_buy is not None and max_buy <= 0:
        return "NO_MARGIN", 0.0, ["After fees, shipping and your target profit there is nothing left to pay "
                                  "for the product at this selling price."]
    if match == "NOT_FOUND":
        notes.append("Not found on this marketplace: nobody is selling it here yet (or it is listed under another "
                     "name). First-mover opportunity if you can source it.")
        return "NOT_SOLD_HERE_YET", 1.0, notes
    r_t = main_rank((target or {}).get("bestSellersRank") or [])
    if match == "SAME_ASIN" and not (target or {}).get("price") and r_t is None:
        notes.append("The same product page exists here but shows no price and no sales rank: probably unavailable "
                     "or out of stock right now. Worth a manual look, not a confirmed opportunity.")
        return "LISTED_NO_OFFER", 0.45, notes
    rev_t = (target or {}).get("reviewsCount")
    rev_s = source.get("reviewsCount")
    # Amazon pools reviews of the same ASIN across countries, so reviews only help for a different listing
    few_reviews = match != "SAME_ASIN" and rev_s and rev_t is not None and rev_t < rev_s * 0.2
    early = (r_t is not None and r_t > 5000) or few_reviews or (r_t is None and (target or {}).get("price"))
    if early:
        notes.append("Taking off in the source country but still small here (low sales rank or few reviews).")
        return "EARLY_OPPORTUNITY", 0.8, notes
    if r_t is not None and r_t <= 1000:
        notes.append("Already a best seller here: the window is probably closed.")
        return "ALREADY_POPULAR", 0.2, notes
    notes.append("Already selling here and growing: competition is forming.")
    return "GROWING_HERE", 0.5, notes


def score(source: dict, presence: float, margin_ratio: float | None) -> int:
    gain = source.get("rankGainPct") or 0
    if source.get("isNewEntry"):
        momentum = 1.0
    elif gain:
        momentum = min(1.0, math.log10(max(gain, 1)) / 4)  # 10,000 % -> 1
    else:  # lists without rank gain: the higher in the list, the stronger the signal
        momentum = max(0.2, 0.8 - (source.get("listPosition") or 50) / 125)
    m = 0.5 if margin_ratio is None else max(0.0, min(1.0, margin_ratio / 0.5))
    return int(round(100 * (0.4 * presence + 0.35 * momentum + 0.25 * m)))
