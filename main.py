"""Bot TRAP 4+: escanea los futuros USDT de BingX al cierre de cada vela y avisa por Telegram."""
import asyncio
import logging
import sys
import time
from html import escape

import ccxt.async_support as ccxt

from bot.config import cargar
from bot.escaner import Escaner
from bot.mercado import crear_exchange
from bot.seguimiento import Estado
from bot.telegram import Telegram

MARGEN = 5  # segundos tras el cierre para que BingX consolide la vela
log = logging.getLogger("bot")


async def arrancar(escaner, telegram, cfg):
    avisado = False
    while True:
        try:
            await escaner.actualizar_simbolos()
            if escaner.simbolos:
                break
            raise RuntimeError("ningún contrato cumple los filtros")
        except Exception as e:
            log.error("No se pudo cargar la lista de BingX: %s", e)
            if not avisado:
                avisado = await telegram.enviar(
                    f"⚠️ No puedo leer BingX: <code>{escape(str(e)[:300])}</code>\n"
                    "Reintento cada minuto. Si es un 403 o un bloqueo por región, mira el README.")
            await asyncio.sleep(60)
    filtro = cfg.estrategia.filtro_volumen
    texto = (f"🤖 <b>Bot TRAP 4+ en marcha</b>\n{len(escaner.simbolos)} contratos · "
             f"{', '.join(cfg.temporalidades)} · filtro de volumen: {filtro}")
    log.info("%d contratos; temporalidades %s", len(escaner.simbolos), cfg.temporalidades)
    if not await telegram.enviar(texto):
        raise SystemExit("Telegram no acepta mensajes: revisa TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID")


async def bucle(escaner, cfg):
    segundos = {tf: ccxt.Exchange.parse_timeframe(tf) for tf in cfg.temporalidades}
    hechas = dict.fromkeys(segundos, 0)
    while True:
        ahora = time.time() - MARGEN
        pendientes = sorted((tf for tf, s in segundos.items() if ahora // s > hechas[tf]),
                            key=segundos.get)
        if not pendientes:
            proximo = min((hechas[tf] + 1) * s for tf, s in segundos.items())
            await asyncio.sleep(max(proximo + MARGEN - time.time(), 1))
            continue
        try:
            await escaner.actualizar_simbolos()
        except Exception as e:
            log.warning("No se actualizó la lista, sigo con la anterior: %s", e)
        for tf in pendientes:
            hechas[tf] = (time.time() - MARGEN) // segundos[tf]
            await escaner.escanear(tf)


async def principal():
    logging.basicConfig(level=logging.INFO, stream=sys.stdout,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = cargar()
    ex = crear_exchange(cfg.dominio)
    telegram = Telegram(cfg.token, cfg.chat_id, cfg.simular)
    escaner = Escaner(ex, cfg, telegram, Estado(cfg.carpeta_datos))
    try:
        await arrancar(escaner, telegram, cfg)
        await bucle(escaner, cfg)
    finally:
        await ex.close()
        await telegram.cerrar()


if __name__ == "__main__":
    try:
        asyncio.run(principal())
    except KeyboardInterrupt:
        pass
