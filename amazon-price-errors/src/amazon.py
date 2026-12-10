"""Lectura de Amazon (búsquedas y fichas) en ES, DE, IT, FR y NL.
Selectores probados durante meses en el bot Radar de Errores."""

import random
import re
import time
from dataclasses import dataclass, field
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

PAISES = {"es": "amazon.es", "de": "amazon.de", "it": "amazon.it", "fr": "amazon.fr", "nl": "amazon.nl"}
NOMBRES = {"es": "Amazon.es 🇪🇸", "de": "Amazon.de 🇩🇪", "it": "Amazon.it 🇮🇹", "fr": "Amazon.fr 🇫🇷",
           "nl": "Amazon.nl 🇳🇱"}
IDIOMAS = {"es": "es-ES,es;q=0.9", "de": "de-DE,de;q=0.9", "it": "it-IT,it;q=0.9", "fr": "fr-FR,fr;q=0.9",
           "nl": "nl-NL,nl;q=0.9"}
NAVEGADORES = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
]
CAPTCHA = re.compile(r"captcha|api-services-support@amazon|Type the characters|Introduce los caracteres|"
                     r"Geben Sie die Zeichen|Saisissez les caract|Inserisci i caratteri", re.I)
# "Precio más bajo de los últimos 30 días": lo calcula Amazon por ley (directiva Ómnibus), no se puede inflar
REF_30D = re.compile(r"(?:precio m[aá]s bajo de los [uú]ltimos 30 d[ií]as|niedrigster preis der letzten 30 tage|"
                     r"prezzo pi[uù] basso (?:degli|negli) ultimi 30 giorni|prix le plus bas des 30 derniers jours|"
                     r"laagste prijs (?:van|in) de (?:afgelopen|laatste) 30 dagen)\s*:?\s*([\d.,]+\s?€)", re.I)
VENDIDO_POR_AMAZON = re.compile(r"vendido por amazon|verkauf durch amazon|verkäufer\s*amazon|vendu par amazon|"
                                r"venduto da amazon|verkocht door amazon|sold by amazon", re.I)
SIN_STOCK = ("no disponible", "nicht verfügbar", "derzeit nicht", "indisponible", "non disponibile",
             "niet beschikbaar", "currently unavailable")


def leer_precio(valor) -> float | None:
    """'1.299,99 €', '1,299.99', '49,9' -> número."""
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


def _t(el) -> str:
    return el.get_text(" ", strip=True) if el else ""


@dataclass
class Anuncio:
    pais: str
    asin: str
    nombre: str
    precio: float
    tachado: float | None
    url: str
    imagen: str | None = None


@dataclass
class Ficha:
    pais: str
    asin: str
    precio: float | None
    tachado: float | None = None
    precio_30d: float | None = None
    vendido_por_amazon: bool | None = None
    en_stock: bool | None = None
    variantes: list = field(default_factory=list)


def busqueda(html: str, pais: str) -> list[Anuncio]:
    soup = BeautifulSoup(html, "html.parser")
    dom = PAISES[pais]
    salida = []
    for el in soup.select('div[data-component-type="s-search-result"][data-asin]'):
        asin = el.get("data-asin")
        nombre = _t(el.select_one("h2"))
        precio = leer_precio(_t(el.select_one("span.a-price:not(.a-text-price) span.a-offscreen")))
        tachado = leer_precio(_t(el.select_one('span.a-price[data-a-strike="true"] span.a-offscreen')))
        if not asin or not nombre or not precio:
            continue
        img = el.select_one("img.s-image")
        salida.append(Anuncio(pais, asin, nombre, precio, tachado, f"https://www.{dom}/dp/{asin}",
                              img.get("src") if img else None))
    return salida


def ficha(html: str, pais: str, asin: str) -> Ficha:
    soup = BeautifulSoup(html, "html.parser")
    precio = None
    for sel in ["#corePriceDisplay_desktop_feature_div span.priceToPay span.a-offscreen",
                "span.a-price.priceToPay span.a-offscreen",
                "#corePrice_feature_div span.a-price span.a-offscreen",
                "#apex_desktop span.a-price span.a-offscreen"]:
        precio = leer_precio(_t(soup.select_one(sel)))
        if precio:
            break
    tachado = None
    for sel in ['#corePriceDisplay_desktop_feature_div span.a-price[data-a-strike="true"] span.a-offscreen',
                ".basisPrice span.a-offscreen"]:
        tachado = leer_precio(_t(soup.select_one(sel)))
        if tachado:
            break
    bloque = _t(soup.select_one("#corePriceDisplay_desktop_feature_div, #corePrice_feature_div, #apex_desktop"))
    m = REF_30D.search(bloque or "")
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
    return Ficha(pais, asin, precio, tachado, leer_precio(m.group(1)) if m else None, por_amazon, stock, variantes)


class Lector:
    """Descarga páginas de Amazon con reintentos y cambio de IP si sale el captcha."""

    def __init__(self, nueva_ip=None, pausa: float = 2.0):
        self.nueva_ip = nueva_ip  # función que devuelve una URL de proxy nueva (o None)
        self.pausa = pausa
        self.paginas = 0
        self.bloqueos = 0

    def get(self, url: str, pais: str) -> str | None:
        for intento in range(3):
            proxy = self.nueva_ip() if self.nueva_ip else None
            cab = {"User-Agent": random.choice(NAVEGADORES), "Accept-Language": IDIOMAS[pais],
                   "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}
            try:
                r = requests.get(url, headers=cab, timeout=25,
                                 proxies={"http": proxy, "https": proxy} if proxy else None)
            except requests.RequestException:
                time.sleep(self.pausa)
                continue
            if r.status_code == 200 and not CAPTCHA.search(r.text[:20000]):
                self.paginas += 1
                time.sleep(self.pausa * random.uniform(0.6, 1.4))
                return r.text
            if r.status_code == 404:
                return None
            self.bloqueos += 1
            time.sleep(self.pausa * (intento + 1))
        return None


def url_busqueda(pais: str, palabras: str, descuento_min: int, pagina: int = 1) -> str:
    # rh=p_8 es el filtro oficial de Amazon "descuento mínimo" (de X a 99 %)
    return (f"https://www.{PAISES[pais]}/s?k={quote_plus(palabras)}&rh=p_8%3A{int(descuento_min)}-99"
            + (f"&page={pagina}" if pagina > 1 else ""))
