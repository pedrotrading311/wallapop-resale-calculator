import asyncio

from apify import Actor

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
        Actor.log.info("Tasando %d productos en Wallapop (%s)…", len(lineas), pais)
        for linea in lineas[:200]:
            res = await asyncio.to_thread(tasar, str(linea), pais, margen, minimo)
            # Solo se cobra cuando hay un análisis válido: nunca por errores o falta de datos
            if res.get("estado") == "ok":
                await Actor.push_data(res, charged_event_name="producto-tasado")
            else:
                await Actor.push_data(res)
            Actor.log.info("%s → %s", res["producto"], res.get("precio_mediano", res.get("mensaje")))
            await asyncio.sleep(1.5)  # trato amable con Wallapop
