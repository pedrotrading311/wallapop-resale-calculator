"""Lector de Vinted (80M+ miembros, mercados europeos en euros). Devuelve anuncios con el mismo formato que Wallapop:
[{"titulo", "precio", "url"}]. Vinted pide primero una visita a la portada para dar la cookie de sesión."""

import random

import requests

from .resale_motor import NAVEGADORES

DOMINIOS = {"es": "www.vinted.es", "fr": "www.vinted.fr", "it": "www.vinted.it", "de": "www.vinted.de",
            "pt": "www.vinted.pt", "nl": "www.vinted.nl", "be": "www.vinted.be", "at": "www.vinted.at"}
_sesiones: dict[str, requests.Session] = {}


def _sesion(pais: str, proxies: dict | None) -> requests.Session:
    if pais not in _sesiones:
        s = requests.Session()
        s.headers.update({"User-Agent": random.choice(NAVEGADORES), "Accept-Language": f"{pais}-{pais.upper()},{pais};q=0.9",
                          "Accept": "text/html,application/json,*/*"})
        s.proxies = proxies or {}
        s.get(f"https://{DOMINIOS[pais]}/", timeout=15)  # da la cookie access_token_web
        _sesiones[pais] = s
    return _sesiones[pais]


def _numero(v) -> float | None:
    if isinstance(v, dict):
        v = v.get("amount")
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def anuncios(query: str, pais: str = "es", proxies: dict | None = None, timeout: int = 15,
             orden: str = "relevance") -> list[dict]:
    dominio = DOMINIOS.get(pais, DOMINIOS["es"])
    for intento in range(2):
        s = _sesion(pais, proxies)
        r = s.get(f"https://{dominio}/api/v2/catalog/items",
                  params={"search_text": query, "per_page": 96, "order": orden, "page": 1},
                  headers={"Accept": "application/json, text/plain, */*", "Referer": f"https://{dominio}/"},
                  timeout=timeout)
        if r.status_code == 401 and intento == 0:  # sesión caducada: pedir otra
            _sesiones.pop(pais, None)
            continue
        r.raise_for_status()
        break
    salida = []
    for it in (r.json().get("items") or []):
        precio = _numero(it.get("price"))
        if precio and precio > 0 and it.get("title"):
            salida.append({"id": f"vt-{pais}-{it.get('id')}" if it.get("id") else None,
                           "titulo": str(it["title"]), "precio": precio,
                           "url": it.get("url") or f"https://{dominio}/items/{it.get('id')}",
                           "estado_articulo": it.get("status"),
                           "favoritos": it.get("favourite_count"),
                           "reservado": bool(it.get("is_reserved"))})
    return salida
