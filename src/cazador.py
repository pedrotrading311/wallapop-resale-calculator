"""Vigilante de chollos: busca anuncios RECIÉN publicados que están muy por debajo del precio de mercado
en Wallapop y Vinted (varios países), calcula el beneficio real al revenderlos y avisa sin repetir.

Sin dependencias de Apify (se prueba solo). main.py se encarga de guardar los vistos, cobrar y avisar."""

import re
import statistics

from . import motor
from .mercados import MERCADOS

# Palabras de "nuevo" en los idiomas de Wallapop y Vinted (solo se usan si el mercado da el estado)
NUEVO = re.compile(r"\b(nuevo|nueva|new|neuf|neuve|nuovo|nuova|neu|novo|nova|nieuw|precintad|sin abrir|"
                   r"con etiquetas|with tags|avec [ée]tiquette|sealed)\b", re.I)


def _es_nuevo(estado: str | None) -> bool | None:
    if not estado:
        return None  # el mercado no lo dice
    return bool(NUEVO.search(str(estado)))


def cazar_producto(linea: str, mercados: list[str], descuento_minimo: float = 30.0, beneficio_minimo: float = 20.0,
                   envio: float = 6.0, minimo_anuncios: int = 5, solo_nuevos: bool = False,
                   proxy_url: str | None = None, leer=None) -> dict:
    """Devuelve {"producto", "precios": {mercado: mediana}, "chollos": [...], "mercados_leidos": n}.

    Un chollo es un anuncio del producto (filtrado: ni accesorios ni otro modelo ni reservado) que:
      · está al menos `descuento_minimo` % por debajo de la mediana de SU mercado, y
      · deja al menos `beneficio_minimo` € al revenderlo al precio mediano del mercado que mejor paga,
        descontando `envio` € de gastos.
    """
    producto, _ = motor.leer_linea(linea)
    px = {"http": proxy_url, "https": proxy_url} if proxy_url else None
    leer = leer or (lambda clave, q: MERCADOS[clave][1](q, px, True))
    lecturas, medianas, errores = {}, {}, {}
    for clave in mercados:
        if clave not in MERCADOS:
            continue
        try:
            anuncios = leer(clave, producto)
        except Exception as e:
            errores[clave] = type(e).__name__
            continue
        buenos = [a for a in anuncios if motor.es_el_producto(producto, a["titulo"])]
        lecturas[clave] = buenos
        r = motor.analizar(producto, anuncios, None, 0, minimo_anuncios)
        if r.get("estado") == "ok":
            medianas[clave] = r["precio_mediano"]
    res = {"producto": producto, "precios": medianas, "chollos": [], "mercados_leidos": len(lecturas),
           "errores": errores}
    if not medianas:
        return res
    venta = max(medianas, key=medianas.get)
    precio_reventa = medianas[venta]
    for clave, anuncios in lecturas.items():
        ref = medianas.get(clave) or statistics.median(medianas.values())
        for a in anuncios:
            if a.get("reservado") or not a.get("id"):
                continue
            nuevo = _es_nuevo(a.get("estado_articulo"))
            if solo_nuevos and nuevo is False:
                continue
            p = a["precio"]
            if p < 0.25 * ref:  # casi siempre accesorio, pieza o estafa
                continue
            descuento = (1 - p / ref) * 100
            beneficio = precio_reventa - p - envio
            if descuento < descuento_minimo or beneficio < beneficio_minimo:
                continue
            avisos = []
            if p < 0.45 * ref:
                avisos.append("Precio muy bajo: revisa fotos, vendedor y valoraciones (posible estafa)")
            if nuevo is None:
                avisos.append("El mercado no indica el estado")
            res["chollos"].append({
                "producto": producto,
                "mercado": MERCADOS[clave][0],
                "titulo": a["titulo"],
                "precio": round(p, 2),
                "precio_mercado": round(ref, 2),
                "descuento_pct": round(descuento, 1),
                "revender_en": f"{MERCADOS[venta][0]} (~{precio_reventa:.0f} €)",
                "beneficio_estimado": round(beneficio, 2),
                "rentabilidad_pct": round(beneficio / p * 100, 1),
                "estado_articulo": a.get("estado_articulo"),
                "favoritos": a.get("favoritos"),
                "veredicto": ("⚠️ REVISAR ANTES" if p < 0.45 * ref
                              else "🔥 COMPRAR YA" if descuento >= descuento_minimo + 15
                              else "✅ BUEN CHOLLO"),
                "aviso": " · ".join(avisos) or None,
                "url": a.get("url"),
                "id": a["id"],
            })
    res["chollos"].sort(key=lambda c: (c["veredicto"].startswith("⚠️"), -c["beneficio_estimado"]))
    return res


def mensaje_telegram(c: dict) -> str:
    """Texto corto para el aviso (HTML de Telegram)."""
    import html
    lineas = [f"{c['veredicto']} · <b>{html.escape(c['producto'])}</b>",
              f"{html.escape(c['titulo'][:90])}",
              f"💶 <b>{c['precio']:.0f} €</b> en {c['mercado']} (mercado ~{c['precio_mercado']:.0f} €, -{c['descuento_pct']:.0f} %)",
              f"📈 Revende en {c['revender_en']} → <b>+{c['beneficio_estimado']:.0f} €</b> ({c['rentabilidad_pct']:.0f} %)"]
    if c.get("favoritos"):
        lineas.append(f"❤️ {c['favoritos']} favoritos")
    if c.get("aviso"):
        lineas.append(f"⚠️ {html.escape(c['aviso'])}")
    if c.get("url"):
        lineas.append(c["url"])
    return "\n".join(lineas)
