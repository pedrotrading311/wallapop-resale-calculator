"""Amazon reader (search results and product pages) for 17 marketplaces worldwide.
Selectors battle-tested for months in the Radar de Errores deal bot."""

import random
import re
import time
from dataclasses import dataclass, field
from urllib.parse import quote_plus, urlparse

import requests
from bs4 import BeautifulSoup

# code: (domain, name, currency symbol, currency code, Accept-Language)
MARKETS = {
    "es": ("amazon.es", "Amazon.es 🇪🇸", "€", "EUR", "es-ES,es;q=0.9"),
    "de": ("amazon.de", "Amazon.de 🇩🇪", "€", "EUR", "de-DE,de;q=0.9"),
    "it": ("amazon.it", "Amazon.it 🇮🇹", "€", "EUR", "it-IT,it;q=0.9"),
    "fr": ("amazon.fr", "Amazon.fr 🇫🇷", "€", "EUR", "fr-FR,fr;q=0.9"),
    "nl": ("amazon.nl", "Amazon.nl 🇳🇱", "€", "EUR", "nl-NL,nl;q=0.9"),
    "be": ("amazon.com.be", "Amazon.com.be 🇧🇪", "€", "EUR", "fr-BE,fr;q=0.9,nl;q=0.8"),
    "ie": ("amazon.ie", "Amazon.ie 🇮🇪", "€", "EUR", "en-IE,en;q=0.9"),
    "pl": ("amazon.pl", "Amazon.pl 🇵🇱", "zł", "PLN", "pl-PL,pl;q=0.9"),
    "se": ("amazon.se", "Amazon.se 🇸🇪", "kr", "SEK", "sv-SE,sv;q=0.9"),
    "uk": ("amazon.co.uk", "Amazon.co.uk 🇬🇧", "£", "GBP", "en-GB,en;q=0.9"),
    "us": ("amazon.com", "Amazon.com 🇺🇸", "$", "USD", "en-US,en;q=0.9"),
    "ca": ("amazon.ca", "Amazon.ca 🇨🇦", "C$", "CAD", "en-CA,en;q=0.9"),
    "mx": ("amazon.com.mx", "Amazon.com.mx 🇲🇽", "MX$", "MXN", "es-MX,es;q=0.9"),
    "br": ("amazon.com.br", "Amazon.com.br 🇧🇷", "R$", "BRL", "pt-BR,pt;q=0.9"),
    "in": ("amazon.in", "Amazon.in 🇮🇳", "₹", "INR", "en-IN,en;q=0.9"),
    "au": ("amazon.com.au", "Amazon.com.au 🇦🇺", "A$", "AUD", "en-AU,en;q=0.9"),
    "jp": ("amazon.co.jp", "Amazon.co.jp 🇯🇵", "¥", "JPY", "ja-JP,ja;q=0.9"),
}
DOMAIN_TO_CODE = {v[0]: k for k, v in MARKETS.items()}
PAISES = {k: v[0] for k, v in MARKETS.items()}
NOMBRES = {k: v[1] for k, v in MARKETS.items()}

NAVEGADORES = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
]
CAPTCHA = re.compile(r"/errors/validateCaptcha|captchacharacters|api-services-support@amazon|Type the characters|"
                     r"Introduce los caracteres|Geben Sie die Zeichen|Saisissez les caract|Inserisci i caratteri|"
                     r"Robot Check", re.I)
# Amazon's legally required "lowest price in the last 30 days" (EU Omnibus directive)
REF_30D = re.compile(r"(?:precio m[aá]s bajo de los [uú]ltimos 30 d[ií]as|niedrigster preis der letzten 30 tage|"
                     r"prezzo pi[uù] basso (?:degli|negli) ultimi 30 giorni|prix le plus bas des 30 derniers jours|"
                     r"laagste prijs (?:van|in) de (?:afgelopen|laatste) 30 dagen|najni[żz]sza cena z (?:ostatnich )?30 dni|"
                     r"l[äa]gsta pris(?:et)? (?:under|de) (?:de )?(?:senaste )?30 dagarna|lowest price in the last 30 days)"
                     r"\s*:?\s*([€£$]?\s?\d[\d.,\s]*(?:€|zł|kr)?)", re.I)
VENDIDO_POR_AMAZON = re.compile(r"vendido por amazon|verkauf durch amazon|verkäufer\s*amazon|vendu par amazon|"
                                r"venduto da amazon|verkocht door amazon|sprzedawany przez amazon|säljs av amazon|"
                                r"sold by amazon|vendido pela amazon", re.I)
# Amazon's own "usual price" outside the EU: Typical price (US/CA/AU), Was Price = 90-day median (UK)
TIPICO = re.compile(r"\b(?:typical price|typical|was price|was)\s*:?\s*([£$€]|C\$|A\$)?\s?(\d[\d.,]*)", re.I)
EU = {"es", "de", "it", "fr", "nl", "be", "ie", "pl", "se"}
# words that, near a "30 days" text, mean returns/delivery and NOT the Omnibus price reference
NO_REF_CONTEXT = re.compile(r"return|devoluci|devolver|rückgabe|zurückgeben|reso|restitu|retour|retourn|"
                            r"zwrot|retur|garant|warrant|entrega|delivery|lieferung|consegna|livraison|bezorg|"
                            r"dostaw|leverans|list price|precio de venta|preis:|prezzo:|uvp|rrp", re.I)
PRICE_WORD = re.compile(r"precio|preis|prezzo|prix|prijs|cena|pris|price", re.I)
RECOMENDADO = re.compile(r"(?:precio recomendado|pvp recomendado|pvpr|rrp|uvp|unverb\. preisempf\.?|"
                         r"prezzo consigliato|prix conseill[ée]|adviesprijs|list price|typical price|"
                         r"prezzo più basso recente|precio anterior|ehemaliger preis)\s*:?\s*([€£$]?\s?\d[\d.,\s]*(?:€)?)", re.I)
SIN_STOCK = ("no disponible", "nicht verfügbar", "derzeit nicht", "indisponible", "non disponibile", "niet beschikbaar",
             "currently unavailable", "niedostępny", "inte tillgänglig", "não disponível", "在庫切れ")


try:  # brotli makes Amazon pages ~25 % smaller than gzip -> cheaper proxy traffic
    import brotli  # noqa: F401
    ENCODING = "gzip, deflate, br"
except Exception:
    ENCODING = "gzip, deflate"


def creible_tipico(precio: float, tipico: float, tachado: float | None) -> bool:
    """A 'Typical/Was price' that only repeats the crossed-out price and is >3x today's price is almost always
    a seller-inflated list price shown with Amazon's label (e.g. $19.97 earbuds 'typically' $199.99)."""
    if not precio or not tipico:
        return False
    misma = tachado is not None and abs(tipico - tachado) < 0.01
    return not (misma and tipico > precio * 3)


def leer_precio(valor) -> float | None:
    """'1.299,99 €', '1,299.99', '₹1,299', '1 299 kr', '49,9' -> number."""
    if valor is None:
        return None
    texto = re.sub(r"[^\d,.]", "", str(valor))
    if not texto or not re.search(r"\d", texto):
        return None
    if "," in texto and "." in texto:
        texto = texto.replace(".", "").replace(",", ".") if texto.rfind(",") > texto.rfind(".") else texto.replace(",", "")
    elif "," in texto:
        partes = texto.split(",")
        texto = texto.replace(",", "") if len(partes[-1]) == 3 and len(partes[0]) <= 3 else texto.replace(".", "").replace(",", ".")
    elif texto.count(".") > 1 or (len(texto.split(".")[-1]) == 3 and "." in texto):
        texto = texto.replace(".", "")
    try:
        n = float(texto)
    except ValueError:
        return None
    return n if n > 0 else None


# Generic "…30 days…: 49,99 €" in any language, and labels that mean "previous price" under the EU Omnibus rule
REF_30D_ANY = re.compile(r"30\s*(?:\w+\s+)?(?:d[ií]as|tage[n]?|giorni|jours|dagen|dni|dagar|days)[^\d€£$]{0,30}?"
                         r"([€£$]?\s?\d[\d.,]*\s?(?:€|zł|kr)?)", re.I)
ANTERIOR = re.compile(r"precio anterior|vorher|bisheriger preis|prezzo precedente|prix pr[ée]c[ée]dent|vorige prijs|"
                      r"poprzednia cena|tidigare pris|was price", re.I)


def _t(el) -> str:
    return el.get_text(" ", strip=True) if el else ""


def _num(texto: str) -> float | None:
    m = re.search(r"\d+(?:[.,]\d+)?", texto or "")
    return float(m.group().replace(",", ".")) if m else None


@dataclass
class Anuncio:
    pais: str
    asin: str
    nombre: str
    precio: float
    tachado: float | None
    url: str
    imagen: str | None = None
    rating: float | None = None
    reviews: int | None = None
    coupon: str | None = None
    tipo_tachado: str | None = None  # "typical"/"was" (Amazon-computed, trustworthy) or "list"/"rrp" (seller-set)


@dataclass
class Ficha:
    pais: str
    asin: str
    precio: float | None
    nombre: str | None = None
    tachado: float | None = None
    precio_30d: float | None = None
    precio_tipico: float | None = None   # US/CA/AU "Typical price", UK "Was Price" (90-day median)
    vendido_por_amazon: bool | None = None
    en_stock: bool | None = None
    variantes: list = field(default_factory=list)
    imagen: str | None = None
    rating: float | None = None
    reviews: int | None = None
    coupon: str | None = None
    texto_precio: str = ""


def busqueda(html: str, pais: str) -> list[Anuncio]:
    soup = BeautifulSoup(html, "html.parser")
    dom = MARKETS[pais][0]
    salida = []
    for el in soup.select('div[data-component-type="s-search-result"][data-asin]'):
        asin = el.get("data-asin")
        nombre = _t(el.select_one("h2"))
        precio = leer_precio(_t(el.select_one("span.a-price:not(.a-text-price) span.a-offscreen")))
        strike = el.select_one('span.a-price[data-a-strike="true"]')
        tachado = leer_precio(_t(strike.select_one("span.a-offscreen"))) if strike else None
        tipo = None
        if strike is not None:
            etiqueta = (_t(strike.parent) if strike.parent else "").lower()
            prev = strike.find_previous(string=True)
            etiqueta += " " + (str(prev).lower() if prev else "")
            tipo = ("typical" if "typical" in etiqueta else "was" if "was" in etiqueta
                    else "rrp" if "rrp" in etiqueta else "list" if "list" in etiqueta else None)
        if not tachado:  # "Precio recomendado / RRP / UVP" shown as secondary text-price
            for t in el.select("span.a-price.a-text-price span.a-offscreen"):
                v = leer_precio(_t(t))
                if v and v > (precio or 0) * 1.05:
                    tachado = v
                    break
        if not tachado:
            m = RECOMENDADO.search(_t(el))
            if m:
                v = leer_precio(m.group(1))
                if v and precio and v > precio * 1.05:
                    tachado = v
        if not asin or not nombre or not precio:
            continue
        img = el.select_one("img.s-image")
        rating = _num(_t(el.select_one("span.a-icon-alt")))
        rev_txt = re.sub(r"\D", "", _t(el.select_one('a[href*="customerReviews"] span, span.s-underline-text')))
        coupon = _t(el.select_one(".s-coupon-unclipped, .s-coupon-clipped")) or None
        salida.append(Anuncio(pais, asin, nombre, precio, tachado, f"https://www.{dom}/dp/{asin}",
                              img.get("src") if img else None, rating if rating and rating <= 5 else None,
                              int(rev_txt) if rev_txt else None, coupon, tipo))
    return salida


def ficha(html: str, pais: str, asin: str) -> Ficha:
    soup = BeautifulSoup(html, "html.parser")
    precio = None
    for sel in ["#corePriceDisplay_desktop_feature_div span.priceToPay span.a-offscreen",
                "span.a-price.priceToPay span.a-offscreen",
                "#corePrice_feature_div span.a-price span.a-offscreen",
                "#apex_desktop span.a-price span.a-offscreen",
                "#priceblock_ourprice", "#priceblock_dealprice"]:
        precio = leer_precio(_t(soup.select_one(sel)))
        if precio:
            break
    tachado = None
    for sel in ['#corePriceDisplay_desktop_feature_div span.a-price[data-a-strike="true"] span.a-offscreen',
                ".basisPrice span.a-offscreen"]:
        tachado = leer_precio(_t(soup.select_one(sel)))
        if tachado:
            break
    bloque = " ".join(_t(x) for x in soup.select(
        "#corePriceDisplay_desktop_feature_div, #corePrice_feature_div, #apex_desktop, #apex_offerDisplay_desktop, "
        "#buybox, #desktop_buybox"))
    m = REF_30D.search(bloque or "") if pais in EU else None
    if not m and pais in EU:
        # generic "…30 days…: 49,99 €" only with a price word just before and no returns/delivery/list-price text
        for g in REF_30D_ANY.finditer(bloque or ""):
            ctx = (bloque or "")[max(0, g.start() - 60):g.end()]
            if PRICE_WORD.search(ctx) and not NO_REF_CONTEXT.search(ctx):
                m = g
                break
    ref_anterior = None
    for b in soup.select(".basisPrice, [data-a-strike='true']"):
        etiqueta = _t(b.parent) if b.parent else ""
        if ANTERIOR.search(etiqueta):
            ref_anterior = leer_precio(_t(b.select_one(".a-offscreen")) or etiqueta)
            break
    mt = TIPICO.search(bloque or "") if pais not in EU else None  # Typical/Was: Amazon US, CA, AU, UK, …
    vendedor = _t(soup.select_one('[offer-display-feature-name="desktop-merchant-info"] .offer-display-feature-text'))
    if vendedor:
        por_amazon = "amazon" in vendedor.lower()
    else:
        info = _t(soup.select_one("#merchantInfo, #merchant-info, #tabular-buybox"))
        por_amazon = bool(VENDIDO_POR_AMAZON.search(info)) if info else None
    disp = _t(soup.select_one("#availability")).lower()
    stock = False if any(s in disp for s in SIN_STOCK) else (True if soup.select_one("#add-to-cart-button") else None)
    variantes = []
    for zona in soup.select("#twister_feature_div, #twisterContainer, #tp-inline-twister-dim-values-container, "
                            "[id^='inline-twister-row'], [id^='variation_']"):
        for el in zona.select(".a-offscreen, .twisterSwatchPrice, .a-color-price, .twister_swatch_price"):
            v = leer_precio(_t(el))
            if v and v not in variantes:
                variantes.append(v)
    img = soup.select_one("#landingImage, #imgBlkFront")
    imagen = (img.get("data-old-hires") or img.get("src")) if img else None
    rating = _num(_t(soup.select_one("#acrPopover span.a-icon-alt, #averageCustomerReviews span.a-icon-alt")))
    reviews = re.sub(r"\D", "", _t(soup.select_one("#acrCustomerReviewText")))
    coupon = _t(soup.select_one("#promoPriceBlockMessage_feature_div, .couponLabelText")) or None
    f = Ficha(pais, asin, precio, _t(soup.select_one("#productTitle")) or None, tachado,
                 (leer_precio(m.group(1)) if m else None) or ref_anterior, leer_precio(mt.group(2)) if mt else None,
                 por_amazon, stock, variantes,
                 imagen if imagen and imagen.startswith("http") else None,
                 rating if rating and rating <= 5 else None, int(reviews) if reviews else None, coupon)
    if f.precio_tipico and f.precio and not creible_tipico(f.precio, f.precio_tipico, f.tachado):
        f.precio_tipico = None
    f.texto_precio = re.sub(r"\s+", " ", bloque)[:500]
    return f


# Signs that Amazon shows the page to a visitor ABROAD (wrong prices, no EU 30-day reference)
FUERA = re.compile(r"Gravámenes a la importación|Cargos de importación|Importgebühren|Einfuhrabgaben|"
                   r"Liefern nach (?!Deutschland)|indirizzo di consegna: (?!Italia)|Oneri di importazione|"
                   r"Frais d'importation|Livraison (?:à|en) (?:États-Unis|Estonie)|"
                   r"Invoerkosten|Import Fees Deposit|Import Charges|AmazonGlobal", re.I)

SIN_RESULTADOS = re.compile(r"s-no-results|No results for|No hay resultados|Keine Ergebnisse|Nessun risultato|"
                            r"Aucun résultat|Geen resultaten|Brak wyników|Inga resultat|did not match any products|"
                            r"no ha coincidido con ningún producto|ergab keine Treffer|non ha prodotto risultati", re.I)


def pagina_vacia_sospechosa(html: str) -> bool:
    """A results page with no products and no 'no results' message is a disguised block."""
    return 's-search-result' not in html and not SIN_RESULTADOS.search(html)


class Lector:
    """Fetches Amazon pages with retries, IP rotation and automatic fallback to residential proxies."""

    def __init__(self, nueva_ip=None, nueva_ip_respaldo=None, pausa: float = 2.0):
        self.nueva_ip = nueva_ip                    # cheap proxy (datacenter): Amazon blocks it less than residential
        self.nueva_ip_respaldo = nueva_ip_respaldo  # residential, after repeated blocks
        self.pausa = pausa
        self.paginas = 0
        self.bloqueos = 0
        self.seguidos = 0
        self.respaldo = False
        self.fuera = 0
        self.errores = 0          # network/proxy errors (not Amazon blocks)
        self.ultimo_error = None

    def _proxy(self, pais: str):
        f = self.nueva_ip_respaldo if (self.respaldo and self.nueva_ip_respaldo) else self.nueva_ip
        return f(pais) if f else None

    def get(self, url: str, pais: str) -> str | None:
        for intento in range(4):
            try:
                proxy = self._proxy(pais)
            except Exception:
                proxy = None
            cab = {"User-Agent": random.choice(NAVEGADORES), "Accept-Language": MARKETS[pais][4],
                   "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                   "Accept-Encoding": ENCODING, "Upgrade-Insecure-Requests": "1"}
            try:
                r = requests.get(url, headers=cab, timeout=25,
                                 proxies={"http": proxy, "https": proxy} if proxy else None)
            except requests.RequestException as e:
                # proxy/connection error (e.g. no cheap IP in that country): count it like a block so we
                # switch to residential IPs instead of failing silently
                self.errores += 1
                self.ultimo_error = f"{type(e).__name__}: {str(e)[:160]}"
                self.seguidos += 1
                if self.seguidos >= 2 and self.nueva_ip_respaldo and not self.respaldo:
                    self.respaldo = True
                time.sleep(self.pausa)
                continue
            if r.status_code == 200 and FUERA.search(r.text) and self.nueva_ip_respaldo and not self.respaldo \
                    and intento < 3:
                # Amazon thinks we are abroad (import fees, foreign delivery address): local residential IP
                self.fuera += 1
                if self.fuera >= 2:
                    self.respaldo = True
                continue
            if r.status_code == 200 and not CAPTCHA.search(r.text[:30000]):
                self.paginas += 1
                self.seguidos = 0
                time.sleep(self.pausa * random.uniform(0.6, 1.4))
                return r.text
            if r.status_code == 404:
                return None
            self.bloqueos += 1
            self.seguidos += 1
            if self.seguidos >= 3 and self.nueva_ip_respaldo and not self.respaldo:
                self.respaldo = True
            time.sleep(self.pausa * (intento + 1))
        return None


def url_busqueda(pais: str, palabras: str, descuento_min: int, pagina: int = 1) -> str:
    # rh=p_8 is Amazon's own "minimum discount" filter (X to 99 %)
    return (f"https://www.{MARKETS[pais][0]}/s?k={quote_plus(palabras)}&rh=p_8%3A{int(descuento_min)}-99"
            + (f"&page={pagina}" if pagina > 1 else ""))


def pais_de_url(url: str) -> str | None:
    host = urlparse(url).netloc.lower()
    host = host[4:] if host.startswith("www.") else host
    return DOMAIN_TO_CODE.get(host)


def asin_de(texto: str) -> str | None:
    m = re.search(r"(?:/dp/|/gp/product/|/gp/aw/d/|^)([A-Z0-9]{10})(?:[/?&#]|$)", texto.strip())
    return m.group(1) if m else None


def con_pagina(url: str, pagina: int) -> str:
    if pagina <= 1:
        return url
    if re.search(r"[?&]page=\d+", url):
        return re.sub(r"([?&])page=\d+", rf"\g<1>page={pagina}", url)
    return url + ("&" if "?" in url else "?") + f"page={pagina}"
