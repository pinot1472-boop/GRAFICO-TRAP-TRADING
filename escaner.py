"""Un escaneo: descarga las velas de cada contrato, busca señales y avisa."""
import asyncio
import logging
import time

import ccxt.async_support as ccxt

from . import mensajes, seguimiento
from .estrategia import LONG, calcular_senales
from .mercado import listar_simbolos

log = logging.getLogger("escaner")


class Escaner:
    def __init__(self, ex, cfg, telegram, estado):
        self.ex, self.cfg, self.telegram, self.estado = ex, cfg, telegram, estado
        self.simbolos = []  # [(símbolo, volumen 24 h)]
        self._lista_de = 0.0
        self._ultimo_aviso = 0.0

    async def actualizar_simbolos(self, cada=1800):
        """Refresca la lista de contratos (nuevos listados y volúmenes)."""
        if self.simbolos and time.time() - self._lista_de < cada:
            return
        self.simbolos = await listar_simbolos(
            self.ex, self.cfg.volumen_min, self.cfg.excluir, self.cfg.incluir_tradfi)
        self._lista_de = time.time()

    async def _velas(self, simbolo, tf):
        try:
            return await self.ex.fetch_ohlcv(simbolo, tf, limit=self.cfg.velas_historico)
        except ccxt.OperationFailed:  # red, límite de peticiones o bloqueo temporal
            await asyncio.sleep(3)
            return await self.ex.fetch_ohlcv(simbolo, tf, limit=self.cfg.velas_historico)

    async def escanear(self, tf):
        inicio = time.time()
        tf_ms = ccxt.Exchange.parse_timeframe(tf) * 1000
        volumenes = dict(self.simbolos)
        for clave, seg in list(self.estado.seguimientos.items()):
            if seg["simbolo"] not in self.ex.markets:  # contrato retirado por BingX
                del self.estado.seguimientos[clave]
        en_seguimiento = {s["simbolo"] for s in self.estado.seguimientos.values() if s["tf"] == tf}
        lista = list(volumenes) + sorted(en_seguimiento - set(volumenes))
        turno = asyncio.Semaphore(self.cfg.concurrencia)
        cuenta = {"señales": 0, "errores": 0, "ok": 0}
        primer_error = []

        async def tarea(simbolo):
            try:
                async with turno:  # los de más volumen van primero
                    if cuenta["errores"] >= 20 and not cuenta["ok"]:
                        return  # BingX no responde: no insistir con todos los demás
                    velas = await self._velas(simbolo, tf)
                cuenta["ok"] += 1
                if await self._procesar(simbolo, tf, tf_ms, velas, volumenes.get(simbolo)):
                    cuenta["señales"] += 1
            except Exception as e:  # un contrato con problemas no para el resto
                cuenta["errores"] += 1
                if not primer_error:
                    primer_error.append(f"{simbolo}: {type(e).__name__}: {e}"[:300])

        await asyncio.gather(*(tarea(s) for s in lista))
        self.estado.guardar()
        log.info("Escaneo %s: %d contratos, %d señales, %d errores, %.0f s",
                 tf, len(lista), cuenta["señales"], cuenta["errores"], time.time() - inicio)
        if primer_error:
            log.warning("Primer error del escaneo: %s", primer_error[0])
        caido = cuenta["errores"] and (not cuenta["ok"] or cuenta["errores"] > len(lista) / 2)
        if caido and time.time() - self._ultimo_aviso > 3600:
            self._ultimo_aviso = time.time()
            await self.telegram.enviar(
                f"⚠️ El escaneo de {tf} está fallando ({cuenta['errores']} errores). Revisa los logs.")
        return cuenta

    async def _procesar(self, simbolo, tf, tf_ms, velas, volumen):
        """Devuelve True si envía una señal nueva. volumen=None: solo seguimiento."""
        ahora = self.ex.milliseconds()
        cerradas = [v for v in velas if v[0] + tf_ms <= ahora]
        en_curso = velas[len(cerradas):]
        if not cerradas:
            return False
        await self._seguir(simbolo, tf, tf_ms, cerradas)
        if volumen is None:
            return False

        # Solo la vela que acaba de cerrar: una señal vieja ya no vale para una orden
        if ahora - (cerradas[-1][0] + tf_ms) > min(tf_ms // 2, 20 * 60_000):
            return False
        senales = calcular_senales(cerradas, self.cfg.estrategia)
        if not senales or senales[-1].indice != len(cerradas) - 1:
            return False
        s = senales[-1]
        clave = f"{simbolo}|{tf}|{s.tiempo}"
        if clave in self.estado.enviadas:
            return False

        limite = s.cierre - self.cfg.retroceso * (s.cierre - s.stop)
        entrada, stop, objetivo = (self.ex.price_to_precision(simbolo, x)
                                   for x in (limite, s.stop, s.objetivo))
        e, sl, tp = float(entrada), float(stop), float(objetivo)
        if e == sl or e == tp:
            return False
        actual = s.cierre
        if en_curso:
            _, _, alto, bajo, actual, _ = en_curso[-1]
            if (bajo <= sl or alto >= tp) if s.lado == LONG else (alto >= sl or bajo <= tp):
                log.info("%s %s: señal descartada, el precio ya tocó stop u objetivo", simbolo, tf)
                return False

        moneda = self.ex.market(simbolo)["id"]
        expira = s.tiempo + (self.cfg.velas_validez + 1) * tf_ms
        texto = mensajes.senal(moneda, tf, s, entrada, stop, objetivo,
                               self.ex.price_to_precision(simbolo, actual),
                               volumen, expira, self.cfg)
        if not await self.telegram.enviar(texto):
            return False
        self.estado.enviadas[clave] = time.time()
        if self.cfg.avisos_seguimiento:
            self.estado.seguimientos[clave] = {
                "simbolo": simbolo, "moneda": moneda, "tf": tf, "tf_ms": tf_ms, "lado": s.lado,
                "entrada": e, "entrada_txt": entrada, "stop": sl, "objetivo": tp,
                "vela_senal": s.tiempo, "revisada": s.tiempo, "expira": expira, "activa": False,
            }
        self.estado.guardar()
        return True

    async def _seguir(self, simbolo, tf, tf_ms, cerradas):
        for clave, seg in list(self.estado.seguimientos.items()):
            if seg["simbolo"] != simbolo or seg["tf"] != tf:
                continue
            evento = seg.get("evento") or seguimiento.actualizar(seg, cerradas, tf_ms)
            if not evento:
                continue
            seg["evento"] = evento  # si Telegram falla, se reintenta en el siguiente escaneo
            if evento == "olvidar" or await self.telegram.enviar(
                    mensajes.seguimiento(seg, evento, self.cfg.zona)):
                self.estado.seguimientos.pop(clave, None)
