"""Envío de mensajes a Telegram."""
import asyncio
import logging

import aiohttp

log = logging.getLogger("telegram")


class Telegram:
    def __init__(self, token, chat_id, simular=False):
        self.token, self.chat_id, self.simular = token, chat_id, simular
        self._sesion = None
        self._turno = asyncio.Lock()

    async def enviar(self, texto):
        """Envía un mensaje HTML. Devuelve True si Telegram lo ha aceptado."""
        if self.simular:
            print(f"\n{texto}\n", flush=True)
            return True
        async with self._turno:
            if self._sesion is None:
                self._sesion = aiohttp.ClientSession(
                    timeout=aiohttp.ClientTimeout(total=20), trust_env=True)
            for intento in range(4):
                try:
                    async with self._sesion.post(
                        f"https://api.telegram.org/bot{self.token}/sendMessage",
                        json={"chat_id": self.chat_id, "text": texto, "parse_mode": "HTML"},
                    ) as resp:
                        datos = await resp.json(content_type=None)
                    if datos.get("ok"):
                        await asyncio.sleep(1.1)  # límite de Telegram por chat
                        return True
                    if resp.status == 429:
                        await asyncio.sleep(datos.get("parameters", {}).get("retry_after", 5) + 1)
                        continue
                    log.error("Telegram rechazó el mensaje: %s %s",
                              resp.status, datos.get("description"))
                    if resp.status < 500:
                        return False
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
                    # Solo el tipo de error: el texto puede incluir la URL con el token
                    log.warning("Fallo al enviar a Telegram (%s)", type(e).__name__)
                await asyncio.sleep(2 ** intento)
            return False

    async def cerrar(self):
        if self._sesion:
            await self._sesion.close()
