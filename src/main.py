import asyncio
import time

import requests
from apify import Actor

from .cazador import cazar_producto, mensaje_telegram
from .mercados import MERCADOS, tasar_en_mercados

ALMACEN_VISTOS = "resale-deal-finder-seen"  # almacén con nombre: sobrevive entre ejecuciones programadas
OLVIDAR_DIAS = 14


def _telegram(token: str, chat: str, texto: str) -> bool:
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=15,
                          json={"chat_id": chat, "text": texto, "parse_mode": "HTML",
                                "disable_web_page_preview": False})
        return r.ok
    except Exception:
        return False


async def _proxy(entrada: dict):
    if not entrada.get("proxy"):
        return None
    try:
        return await Actor.create_proxy_configuration(actor_proxy_input=entrada["proxy"])
    except Exception as e:
        Actor.log.warning("Proxy no disponible (%s): sigo sin proxy", e)
        return None


async def modo_tasar(entrada: dict, lineas: list[str], mercados: list[str]) -> None:
    margen = float(entrada.get("margenObjetivo", 30))
    minimo = int(entrada.get("minimoAnuncios", 5))
    proxy = await _proxy(entrada)
    Actor.log.info("Tasando %d productos en %s…", len(lineas), ", ".join(mercados))
    for linea in lineas[:200]:
        proxy_url = await proxy.new_url() if proxy else None
        res = await asyncio.to_thread(tasar_en_mercados, str(linea), mercados, margen, minimo, proxy_url)
        await Actor.push_data(res)
        # Se cobra una tasación por cada mercado con precio válido: nunca por errores o falta de datos
        if res.get("mercados_con_precio"):
            cobro = await Actor.charge("producto-tasado", count=res["mercados_con_precio"])
            if cobro and cobro.event_charge_limit_reached:
                Actor.log.info("Límite de gasto que fijó el usuario alcanzado: paro aquí.")
                break
        Actor.log.info("%s → %s", res["producto"],
                       {k: v.get("precio_mediano", v.get("estado")) for k, v in res["mercados"].items()})
        await asyncio.sleep(1.0)  # trato amable con los mercados


async def modo_vigilar(entrada: dict, lineas: list[str], mercados: list[str]) -> None:
    desc = float(entrada.get("descuentoMinimo", 30))
    benef = float(entrada.get("beneficioMinimo", 20))
    envio = float(entrada.get("envioEstimado", 6))
    minimo = int(entrada.get("minimoAnuncios", 5))
    solo_nuevos = bool(entrada.get("soloNuevos", False))
    token, chat = (entrada.get("telegramBotToken") or "").strip(), str(entrada.get("telegramChatId") or "").strip()
    proxy = await _proxy(entrada)

    almacen = await Actor.open_key_value_store(name=ALMACEN_VISTOS)
    clave = "vistos"
    vistos: dict = await almacen.get_value(clave) or {}
    ahora = time.time()
    vistos = {k: v for k, v in vistos.items() if ahora - v.get("t", 0) < OLVIDAR_DIAS * 86400}

    Actor.log.info("Vigilando %d productos en %s (≥%.0f %% bajo mercado y ≥%.0f € de beneficio)…",
                   len(lineas), ", ".join(mercados), desc, benef)
    nuevos_total, parar = 0, False
    for linea in lineas[:50]:
        proxy_url = await proxy.new_url() if proxy else None
        res = await asyncio.to_thread(cazar_producto, str(linea), mercados, desc, benef, envio, minimo,
                                      solo_nuevos, proxy_url)
        if res["mercados_leidos"]:
            # Vigilar cuesta poco y cubre el coste de la ejecución aunque no haya chollos
            cobro = await Actor.charge("producto-vigilado")
            if cobro and cobro.event_charge_limit_reached:
                parar = True
        nuevos = []
        for c in res["chollos"]:
            antes = vistos.get(c["id"])
            if antes and c["precio"] >= antes["precio"] * 0.95:
                continue  # ya avisado y no ha bajado de precio
            c["novedad"] = "📉 Ha bajado de precio" if antes else "🆕 Nuevo anuncio"
            nuevos.append(c)
            vistos[c["id"]] = {"t": ahora, "precio": c["precio"]}
        for c in nuevos:
            await Actor.push_data(c, charged_event_name="chollo-encontrado")  # solo se cobra lo que se entrega
            if token and chat:
                _telegram(token, chat, f"{c['novedad']}\n" + mensaje_telegram(c))
            nuevos_total += 1
        Actor.log.info("%s → mercado %s · %d chollos nuevos", res["producto"],
                       {k: round(v) for k, v in res["precios"].items()} or res.get("errores"), len(nuevos))
        await almacen.set_value(clave, vistos)  # se guarda tras cada producto: si algo falla no se repiten avisos
        if parar:
            Actor.log.info("Límite de gasto que fijó el usuario alcanzado: paro aquí.")
            break
        await asyncio.sleep(1.0)
    Actor.log.info("Hecho: %d chollos nuevos. Programa esta tarea (Schedules) para que vigile sola.", nuevos_total)
    await Actor.set_value("OUTPUT", {"chollos_nuevos": nuevos_total, "productos": len(lineas)})


async def main() -> None:
    async with Actor:
        entrada = await Actor.get_input() or {}
        lineas = [str(l) for l in entrada.get("productos", []) if str(l).strip()]
        mercados = [m for m in (entrada.get("mercados") or [f"wallapop_{entrada.get('pais', 'es')}"]) if m in MERCADOS]
        if not lineas or not mercados:
            await Actor.push_data({"estado": "error", "mensaje": "Añade al menos un producto y un mercado."})
            return
        if entrada.get("modo") == "vigilar":
            await modo_vigilar(entrada, lineas, mercados)
        else:
            await modo_tasar(entrada, lineas, mercados)
