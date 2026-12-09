"""Motor de reventa: precio REAL de un producto en Wallapop y margen al revenderlo.
Sin dependencias de Apify, para poder probarlo y reutilizarlo (Radar de Errores, Tasador web)."""

import random
import re
import statistics

import requests

NAVEGADORES = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36",
]
DOMINIOS = {"es": "es.wallapop.com", "it": "it.wallapop.com", "pt": "pt.wallapop.com"}
# Wallapop busca alrededor de una ubicación: sin ella, desde servidores fuera de España no devuelve nada
CENTROS = {"es": (40.4168, -3.7038), "it": (45.4642, 9.1900), "pt": (38.7223, -9.1393)}
ULTIMA_RESPUESTA = {}  # diagnóstico: qué devolvió Wallapop la última vez

# Anuncios que no son el producto (accesorios, piezas, compras, cajas vacías...)
NO_ES_EL_PRODUCTO = re.compile(
    r"\b(funda|carcasa|protector|cristal templado|cargador|cable|soporte|caja vac[ií]a|solo caja|"
    r"compro|busco|cambio|alquil|r[ée]plica|replica|copia|piezas|despiece|roto|rota|averiad|"
    r"no funciona|para reparar|bloquead|icloud|pegatina|skin|vinilo)\b", re.I)


def _anuncios(query: str, pais: str = "es", timeout: int = 15, proxies: dict | None = None) -> list[dict]:
    dominio = DOMINIOS.get(pais, DOMINIOS["es"])
    cab = {"User-Agent": random.choice(NAVEGADORES), "Accept": "application/json, text/plain, */*",
           "Accept-Language": f"{pais}-{pais.upper()},{pais};q=0.9", "X-DeviceOS": "0",
           "Origin": f"https://{dominio}", "Referer": f"https://{dominio}/"}
    lat, lon = CENTROS.get(pais, CENTROS["es"])
    r = requests.get("https://api.wallapop.com/api/v3/search",
                     params={"keywords": query, "source": "search_box", "order_by": "most_relevance",
                             "latitude": lat, "longitude": lon, "country_code": pais.upper()},
                     headers=cab, timeout=timeout, proxies=proxies)
    r.raise_for_status()
    datos = r.json()
    anuncios = extraer(datos, dominio)
    ULTIMA_RESPUESTA.update({"http": r.status_code, "bytes": len(r.content), "anuncios_brutos": len(anuncios),
                             "claves": list(datos)[:8] if isinstance(datos, dict) else type(datos).__name__})
    return anuncios


def extraer(datos, dominio: str = "es.wallapop.com") -> list[dict]:
    """Saca (título, precio, enlace) de la respuesta de Wallapop, sea cual sea su forma exacta."""
    salida, vistos = [], set()

    def recorrer(x):
        if isinstance(x, dict):
            pr, titulo = x.get("price"), x.get("title")
            valor = pr.get("amount") if isinstance(pr, dict) else pr
            if titulo and isinstance(valor, (int, float)) and valor > 0:
                ident = x.get("id") or (titulo, valor)
                if ident not in vistos:
                    vistos.add(ident)
                    slug = x.get("web_slug")
                    salida.append({"titulo": str(titulo), "precio": float(valor),
                                   "url": f"https://{dominio}/item/{slug}" if slug else None})
            for v in x.values():
                recorrer(v)
        elif isinstance(x, list):
            for v in x:
                recorrer(v)
    recorrer(datos)
    return salida


def _cuantil(v: list[float], q: float) -> float:
    if not v:
        return 0.0
    v = sorted(v)
    i = (len(v) - 1) * q
    a, b = int(i), min(int(i) + 1, len(v) - 1)
    return v[a] + (v[b] - v[a]) * (i - a)


def analizar(producto: str, anuncios: list[dict], precio_compra: float | None = None,
             margen_objetivo: float = 30.0, minimo_anuncios: int = 5) -> dict:
    """Limpia los anuncios y calcula el precio real y el margen."""
    palabras = [p for p in re.findall(r"[\wáéíóúñü]+", producto.lower()) if len(p) > 1]
    buenos = [a for a in anuncios if not NO_ES_EL_PRODUCTO.search(a["titulo"])
              and sum(p in a["titulo"].lower() for p in palabras) >= max(1, len(palabras) // 2)]
    precios = [a["precio"] for a in buenos]
    # Quitar precios absurdos (packs, precios soñados, accesorios que se cuelan): regla de Tukey
    if len(precios) >= 4:
        q1, q3 = _cuantil(precios, .25), _cuantil(precios, .75)
        rango = q3 - q1
        precios = [p for p in precios if q1 - 1.5 * rango <= p <= q3 + 1.5 * rango]
    res = {"producto": producto, "anuncios_analizados": len(precios), "anuncios_descartados": len(anuncios) - len(precios)}
    if len(precios) < minimo_anuncios:
        res.update({"estado": "pocos_datos", "mensaje": f"Solo {len(precios)} anuncios fiables (mínimo {minimo_anuncios})."})
        return res
    mediana = statistics.median(precios)
    res.update({
        "estado": "ok",
        "precio_mediano": round(mediana, 2),
        "precio_venta_rapida": round(_cuantil(precios, .25), 2),
        "precio_alto": round(_cuantil(precios, .75), 2),
        "precio_minimo": round(min(precios), 2),
        "precio_maximo": round(max(precios), 2),
        "margen_objetivo_pct": margen_objetivo,
        "precio_compra_maximo": round(mediana / (1 + margen_objetivo / 100), 2),
        "anuncio_mas_barato": min((a for a in buenos if a["precio"] in precios), key=lambda a: a["precio"], default=None),
    })
    if precio_compra:
        beneficio = mediana - precio_compra
        res.update({"precio_compra": precio_compra, "beneficio_estimado": round(beneficio, 2),
                    "margen_pct": round(beneficio / precio_compra * 100, 1),
                    "veredicto": ("✅ RENTABLE" if beneficio / precio_compra * 100 >= margen_objetivo
                                  else "⚠️ MARGEN BAJO" if beneficio > 0 else "❌ PIERDES DINERO")})
    return res


def leer_linea(linea: str) -> tuple[str, float | None]:
    """'PS5 Slim | 399' -> ('PS5 Slim', 399.0). El precio de compra es opcional."""
    if "|" in linea:
        nombre, precio = linea.split("|", 1)
        try:
            return nombre.strip(), float(precio.strip().replace("€", "").replace(",", "."))
        except ValueError:
            return nombre.strip(), None
    return linea.strip(), None


def tasar(linea: str, pais: str = "es", margen_objetivo: float = 30.0, minimo_anuncios: int = 5,
          proxy_url: str | None = None) -> dict:
    producto, compra = leer_linea(linea)
    try:
        anuncios = _anuncios(producto, pais, proxies={"http": proxy_url, "https": proxy_url} if proxy_url else None)
    except Exception as e:
        return {"producto": producto, "estado": "error", "mensaje": f"Wallapop no respondió ({type(e).__name__})."}
    return analizar(producto, anuncios, compra, margen_objetivo, minimo_anuncios)
