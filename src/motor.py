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
    r"no funciona|para reparar|bloquead|icloud|pegatina|skin|vinilo|minifigura|minifig|instrucciones|manual|"
    r"kit de luces|luces led|led kit|bolsa|pieza|repuesto|sticker|mando suelto|solo mando|base de carga)\b", re.I)

# Variantes de modelo: si el anuncio lleva una que NO está en la búsqueda, es otro producto (PS5 Pro ≠ PS5 Slim)
VARIANTES = {"pro", "max", "plus", "mini", "lite", "ultra", "oled", "slim", "digital", "fat", "se", "air", "xl"}


def _norm(t: str) -> str:
    t = t.lower()
    for a, b in zip("áéíóúüàèìòùâêîôû", "aeiouuaeiouaeiou"):
        t = t.replace(a, b)
    return t


SINONIMOS = [(r"play ?station ?(\d)", r"ps\1"), (r"play ?(\d)\b", r"ps\1"), (r"i ?phone", "iphone")]


def _palabras(t: str) -> list[str]:
    t = _norm(t)
    for a, b in SINONIMOS:
        t = re.sub(a, b, t)
    return re.findall(r"[a-z0-9ñ]+", t)


def es_el_producto(producto: str, titulo: str) -> bool:
    if NO_ES_EL_PRODUCTO.search(titulo):
        return False
    buscadas = [p for p in _palabras(producto) if len(p) > 1 or p.isdigit()]
    en_titulo = set(_palabras(titulo))
    texto = " ".join(_palabras(titulo))
    faltan = [p for p in buscadas if p not in en_titulo and p not in texto]
    # Los números (modelo, nº de set) son obligatorios; de las palabras, puede faltar una si la búsqueda es larga
    # (p. ej. la marca: "switch oled" también es una "nintendo switch oled")
    if any(any(c.isdigit() for c in p) for p in faltan) or len(faltan) > (1 if len(buscadas) >= 3 else 0):
        return False
    return not ((en_titulo & VARIANTES) - set(buscadas))  # sin variantes de otro modelo


def _anuncios(query: str, pais: str = "es", timeout: int = 15, proxies: dict | None = None,
              orden: str = "most_relevance") -> list[dict]:
    dominio = DOMINIOS.get(pais, DOMINIOS["es"])
    cab = {"User-Agent": random.choice(NAVEGADORES), "Accept": "application/json, text/plain, */*",
           "Accept-Language": f"{pais}-{pais.upper()},{pais};q=0.9", "X-DeviceOS": "0",
           "Origin": f"https://{dominio}", "Referer": f"https://{dominio}/"}
    lat, lon = CENTROS.get(pais, CENTROS["es"])
    r = requests.get("https://api.wallapop.com/api/v3/search",
                     params={"keywords": query, "source": "search_box", "order_by": orden,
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
                    flags = x.get("flags") if isinstance(x.get("flags"), dict) else {}
                    estado = x.get("condition") or x.get("item_condition")
                    if isinstance(estado, dict):
                        estado = estado.get("text") or estado.get("value")
                    salida.append({"id": f"wp-{x.get('id')}" if x.get("id") else None,
                                   "titulo": str(titulo), "precio": float(valor),
                                   "url": f"https://{dominio}/item/{slug}" if slug else None,
                                   "estado_articulo": str(estado) if estado else None,
                                   "reservado": bool(flags.get("reserved") or flags.get("sold")),
                                   "envio": bool((x.get("shipping") or {}).get("item_is_shippable"))
                                   if isinstance(x.get("shipping"), dict) else None})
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
    buenos = [a for a in anuncios if es_el_producto(producto, a["titulo"])]
    precios = [a["precio"] for a in buenos]
    # 1) Fuera lo que está muy lejos del precio típico (accesorios que se cuelan, lotes enormes)
    if len(precios) >= 3:
        m = statistics.median(precios)
        precios = [p for p in precios if 0.35 * m <= p <= 3 * m]
    # 2) Regla de Tukey para los precios extremos que queden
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
        "muestra_anuncios": [f"{a['precio']:.0f} € · {a['titulo'][:60]}" for a in
                             sorted((a for a in buenos if a["precio"] in precios), key=lambda a: a["precio"])][:12],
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
