import asyncio

from apify import Actor

from . import motor
from .motor import tasar


async def main() -> None:
    async with Actor:
        entrada = await Actor.get_input() or {}
        lineas = [l for l in entrada.get("productos", []) if str(l).strip()]
        pais = entrada.get("pais", "es")
        margen = float(entrada.get("margenObjetivo", 30))
        minimo = int(entrada.get("minimoAnuncios", 5))
        if not lineas:
            await Actor.push_data({"estado": "error", "mensaje": "Añade al menos un producto en 'productos'."})
            return
        proxy = None
        if entrada.get("proxy"):
            try:
                proxy = await Actor.create_proxy_configuration(actor_proxy_input=entrada["proxy"])
            except Exception as e:
                Actor.log.warning("Proxy no disponible (%s): sigo sin proxy", e)
        Actor.log.info("Tasando %d productos en Wallapop (%s)…", len(lineas), pais)
        for linea in lineas[:200]:
            motor.ULTIMA_RESPUESTA.clear()
            proxy_url = await proxy.new_url() if proxy else None
            res = await asyncio.to_thread(tasar, str(linea), pais, margen, minimo, proxy_url)
            Actor.log.info("Diagnóstico Wallapop: %s", motor.ULTIMA_RESPUESTA)
            # Solo se cobra cuando hay un análisis válido: nunca por errores o falta de datos
            if res.get("estado") == "ok":
                cobro = await Actor.push_data(res, charged_event_name="producto-tasado")
                if cobro and cobro.event_charge_limit_reached:
                    Actor.log.info("Límite de gasto que fijó el usuario alcanzado: paro aquí.")
                    break
            else:
                res["diagnostico"] = dict(motor.ULTIMA_RESPUESTA)
                await Actor.push_data(res)
            Actor.log.info("%s → %s", res["producto"], res.get("precio_mediano", res.get("mensaje")))
            await asyncio.sleep(1.5)  # trato amable con Wallapop
