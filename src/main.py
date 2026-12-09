import asyncio

from apify import Actor

from .mercados import MERCADOS, tasar_en_mercados


async def main() -> None:
    async with Actor:
        entrada = await Actor.get_input() or {}
        lineas = [l for l in entrada.get("productos", []) if str(l).strip()]
        mercados = [m for m in (entrada.get("mercados") or [f"wallapop_{entrada.get('pais', 'es')}"]) if m in MERCADOS]
        margen = float(entrada.get("margenObjetivo", 30))
        minimo = int(entrada.get("minimoAnuncios", 5))
        if not lineas or not mercados:
            await Actor.push_data({"estado": "error", "mensaje": "Añade al menos un producto y un mercado."})
            return
        proxy = None
        if entrada.get("proxy"):
            try:
                proxy = await Actor.create_proxy_configuration(actor_proxy_input=entrada["proxy"])
            except Exception as e:
                Actor.log.warning("Proxy no disponible (%s): sigo sin proxy", e)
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
