"""Resale value of an Amazon deal on Wallapop and Vinted (EU second-hand market).
Answers: "if I buy this price error, how much do I make reselling it?" """

import re
import statistics

from . import resale_motor as motor
from . import resale_vinted as vinted

# Which second-hand markets to check for each Amazon marketplace
MARKETS_FOR = {
    "es": [("Wallapop ES", "wp", "es"), ("Vinted ES", "vt", "es")],
    "it": [("Wallapop IT", "wp", "it"), ("Vinted IT", "vt", "it")],
    "pt": [("Wallapop PT", "wp", "pt")],
    "fr": [("Vinted FR", "vt", "fr")],
    "de": [("Vinted DE", "vt", "de")],
    "nl": [("Vinted NL", "vt", "nl")],
    "be": [("Vinted BE", "vt", "be")],
    "ie": [("Vinted FR", "vt", "fr")],
}
RUIDO = re.compile(r"[\(\[].*?[\)\]]|[,|/–-].*$")
VACIAS = {"de", "del", "la", "el", "con", "para", "y", "and", "with", "for", "the", "und", "mit", "für", "per", "e",
          "di", "avec", "pour", "et", "nuevo", "new", "original", "oficial", "pack", "kit"}


def short_query(title: str) -> str:
    """'Dyson V15 Detect Absolute Aspiradora sin cable, 60 min…' -> 'Dyson V15 Detect Absolute'."""
    base = RUIDO.sub("", title).strip() or title
    palabras = [p for p in re.findall(r"[\wÀ-ÿ+]+", base) if p.lower() not in VACIAS]
    if not palabras:
        return title[:40]
    elegidas = [palabras[0]]
    for p in palabras[1:]:
        if any(c.isdigit() for c in p) or len(elegidas) < 4:
            elegidas.append(p)
        if len(elegidas) >= 4:
            break
    return " ".join(elegidas)


def resale_value(title: str, country: str, price: float, shipping: float = 6.0, min_listings: int = 4) -> dict | None:
    mercados = MARKETS_FOR.get(country)
    if not mercados:
        return None
    q = short_query(title)
    medianas, muestras = {}, 0
    for nombre, tipo, pais in mercados:
        try:
            anuncios = motor._anuncios(q, pais) if tipo == "wp" else vinted.anuncios(q, pais)
        except Exception:
            continue
        r = motor.analizar(q, anuncios, None, 0, min_listings)
        if r.get("estado") == "ok":
            medianas[nombre] = r["precio_mediano"]
            muestras += r["anuncios_analizados"]
    if not medianas:
        return {"resaleQuery": q, "resaleValue": None}
    mejor = max(medianas, key=medianas.get)
    valor = medianas[mejor]
    beneficio = valor - price - shipping
    return {"resaleQuery": q, "resaleValue": round(valor, 2), "resaleMarket": mejor,
            "resaleByMarket": medianas, "resaleListings": muestras,
            "flipProfit": round(beneficio, 2), "flipRoiPct": round(beneficio / price * 100, 1)}
