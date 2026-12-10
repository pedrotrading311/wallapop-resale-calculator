"""Tasa un producto en varios mercados a la vez (Wallapop + Vinted, varios países)
y dice dónde comprar más barato y dónde vender más caro."""

from . import motor, vinted

MERCADOS = {
    "wallapop_es": ("Wallapop España", lambda q, px, nuevos=False: motor._anuncios(
        q, "es", proxies=px, orden="newest" if nuevos else "most_relevance")),
    "wallapop_it": ("Wallapop Italia", lambda q, px, nuevos=False: motor._anuncios(
        q, "it", proxies=px, orden="newest" if nuevos else "most_relevance")),
    "wallapop_pt": ("Wallapop Portugal", lambda q, px, nuevos=False: motor._anuncios(
        q, "pt", proxies=px, orden="newest" if nuevos else "most_relevance")),
    **{f"vinted_{p}": (f"Vinted {n}", (lambda p: lambda q, px, nuevos=False: vinted.anuncios(
        q, p, proxies=px, orden="newest_first" if nuevos else "relevance"))(p))
       for p, n in [("es", "España"), ("fr", "Francia"), ("it", "Italia"), ("de", "Alemania"),
                    ("pt", "Portugal"), ("nl", "Países Bajos"), ("be", "Bélgica"), ("at", "Austria")]},
}


def tasar_en_mercados(linea: str, mercados: list[str], margen_objetivo: float = 30.0, minimo_anuncios: int = 5,
                      proxy_url: str | None = None) -> dict:
    producto, compra = motor.leer_linea(linea)
    px = {"http": proxy_url, "https": proxy_url} if proxy_url else None
    res = {"producto": producto, "mercados": {}}
    ok = {}
    for clave in mercados:
        if clave not in MERCADOS:
            continue
        nombre, leer = MERCADOS[clave]
        try:
            r = motor.analizar(producto, leer(producto, px), compra, margen_objetivo, minimo_anuncios)
        except Exception as e:
            r = {"estado": "error", "mensaje": f"No respondió ({type(e).__name__})."}
        r.pop("producto", None)
        r["mercado"] = nombre
        res["mercados"][clave] = r
        if r.get("estado") == "ok":
            ok[clave] = r
            res[f"precio_{clave}"] = r["precio_mediano"]  # columnas planas para la tabla
    res["mercados_con_precio"] = len(ok)
    if not ok:
        res["estado"] = "pocos_datos"
        return res
    res["estado"] = "ok"
    venta = max(ok, key=lambda k: ok[k]["precio_mediano"])
    compra_barata = min(ok, key=lambda k: ok[k]["precio_venta_rapida"])
    res["mejor_mercado_venta"] = f"{ok[venta]['mercado']} (~{ok[venta]['precio_mediano']:.0f} €)"
    res["mejor_mercado_compra"] = f"{ok[compra_barata]['mercado']} (desde ~{ok[compra_barata]['precio_venta_rapida']:.0f} €)"
    res["precio_mediano"] = ok[venta]["precio_mediano"]
    res["precio_compra_maximo"] = round(ok[venta]["precio_mediano"] / (1 + margen_objetivo / 100), 2)
    if len(ok) > 1 and venta != compra_barata:
        b = ok[venta]["precio_mediano"] - ok[compra_barata]["precio_venta_rapida"]
        res["arbitraje"] = (f"Compra en {ok[compra_barata]['mercado']} y vende en {ok[venta]['mercado']}: "
                            f"~{b:.0f} € ({b / ok[compra_barata]['precio_venta_rapida'] * 100:.0f} %) antes de envío")
    if compra:
        b = ok[venta]["precio_mediano"] - compra
        res.update({"precio_compra": compra, "beneficio_estimado": round(b, 2), "margen_pct": round(b / compra * 100, 1),
                    "veredicto": ("✅ RENTABLE" if b / compra * 100 >= margen_objetivo
                                  else "⚠️ MARGEN BAJO" if b > 0 else "❌ PIERDES DINERO")})
    return res
