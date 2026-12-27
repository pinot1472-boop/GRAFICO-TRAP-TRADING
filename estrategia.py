# Adaptado de "Reversal Trap Probability Bands" © BigBeluga
# Licencia CC BY-NC-SA 4.0: https://creativecommons.org/licenses/by-nc-sa/4.0/ (uso no comercial)
# Cambios: portado a Python desde la versión en Pine "TRAP 4+ · Reversión en extremos".
"""Señales TRAP 4+. Misma lógica que el script de TradingView, sobre velas cerradas."""
from dataclasses import dataclass

from .patron_volumen import patron_agotamiento

LONG, SHORT = "LONG", "SHORT"
FILTROS = ("ninguno", "pico", "patron", "pico o patron")


@dataclass(frozen=True)
class Parametros:
    ema_len: int = 55
    mult: float = 4.0
    desv_min: float = 4.0
    ventana: int = 10
    separacion: int = 10
    rsi_len: int = 20
    rsi_long: float = 30.0
    rsi_short: float = 70.0
    stop_atr: float = 0.5
    min_rb: float = 1.0
    vol_min_x: float = 0.0
    filtro_volumen: str = "pico o patron"
    pico_volumen_x: float = 1.5
    velas_patron: int = 3
    patron_vol_creciente: bool = False
    mult_super: float = 6.0
    solo_super: bool = False

    @property
    def velas_minimas(self):
        return max(self.ema_len * 3, 150)


@dataclass(frozen=True)
class Senal:
    lado: str
    indice: int
    tiempo: int          # apertura de la vela de señal (ms)
    cierre: float
    stop: float
    objetivo: float
    vol_x: float
    patron: bool
    superextrema: bool


def ema(valores, n):
    alfa, previo, salida = 2 / (n + 1), None, []
    for x in valores:
        previo = x if previo is None else alfa * x + (1 - alfa) * previo
        salida.append(previo)
    return salida


def rma(valores, n):
    """Como ta.rma de Pine: arranca con la media simple de los n primeros valores."""
    salida = [None] * len(valores)
    suma, cuenta, previo = 0.0, 0, None
    for i, x in enumerate(valores):
        if x is None:
            continue
        if previo is None:
            suma, cuenta = suma + x, cuenta + 1
            if cuenta == n:
                previo = salida[i] = suma / n
        else:
            previo = salida[i] = (x + (n - 1) * previo) / n
    return salida


def atr(alto, bajo, cierre, n):
    tr = [alto[0] - bajo[0]] + [
        max(alto[i] - bajo[i], abs(alto[i] - cierre[i - 1]), abs(bajo[i] - cierre[i - 1]))
        for i in range(1, len(cierre))
    ]
    return rma(tr, n)


def rsi(cierre, n):
    sube = [None] + [max(cierre[i] - cierre[i - 1], 0.0) for i in range(1, len(cierre))]
    baja = [None] + [max(cierre[i - 1] - cierre[i], 0.0) for i in range(1, len(cierre))]
    salida = []
    for s, b in zip(rma(sube, n), rma(baja, n)):
        if s is None:
            salida.append(None)
        elif b == 0:
            salida.append(100.0)
        else:
            salida.append(100 - 100 / (1 + s / b))
    return salida


def _volumen_ok(filtro, pico, patron):
    if filtro == "pico":
        return pico
    if filtro == "patron":
        return patron
    if filtro == "pico o patron":
        return pico or patron
    return True


def calcular_senales(velas, p: Parametros):
    """
    velas: [[ms, apertura, máximo, mínimo, cierre, volumen], ...], solo CERRADAS
    y ordenadas de la más antigua a la más nueva. Devuelve todas las señales del
    tramo (hace falta recorrerlo entero para respetar SEPARACION_SENALES).
    """
    if len(velas) < p.velas_minimas:
        return []
    tiempo, apertura, alto, bajo, cierre, vol = (list(c) for c in zip(*velas))
    base = ema(cierre, p.ema_len)
    atr_banda = atr(alto, bajo, cierre, p.ema_len)
    atr_stop = atr(alto, bajo, cierre, 100)
    r = rsi(cierre, p.rsi_len)
    patron_long, patron_short = patron_agotamiento(
        apertura, cierre, vol, p.velas_patron, p.patron_vol_creciente)

    senales, ultima = [], None
    arriba = abajo = 0              # velas seguidas fuera de la banda
    desv_sup, desv_inf = [], []     # distancia a la base, en ATR
    for i in range(len(velas)):
        previas_arriba, previas_abajo = arriba, abajo
        a = atr_banda[i]
        if not a:                   # sin datos todavía, o mercado sin movimiento
            arriba = abajo = 0
            desv_sup.append(float("-inf"))
            desv_inf.append(float("-inf"))
            continue
        sup, inf = base[i] + p.mult * a, base[i] - p.mult * a
        arriba = arriba + 1 if alto[i] > sup else 0
        abajo = abajo + 1 if bajo[i] < inf else 0
        desv_sup.append((alto[i] - base[i]) / a)
        desv_inf.append((base[i] - bajo[i]) / a)

        if i < p.velas_minimas - 1 or atr_stop[i] is None or r[i - 2] is None:
            continue
        if ultima is not None and i - ultima < p.separacion:
            continue
        media = sum(vol[i - 20:i]) / 20
        vol_x = max(vol[i - 1], vol[i]) / media if media > 0 else 0.0
        if vol_x < p.vol_min_x:
            continue
        pico = vol_x >= p.pico_volumen_x
        c, o, previo = cierre[i], apertura[i], cierre[i - 1]
        senal = None

        if (c < sup and c < o and previas_arriba <= p.ventana
                and ((alto[i] > sup and previo < sup) or previo > sup)):
            n = min(max(previas_arriba, 1), max(p.ventana, 1)) + 1
            desv = max(desv_sup[i - n + 1:i + 1])
            stop = max(alto[i - 1], alto[i]) + p.stop_atr * atr_stop[i]
            rb = (c - base[i]) / (stop - c) if stop > c else None
            extrema = desv >= p.mult_super
            if (desv >= p.desv_min and max(r[i - 2:i + 1]) >= p.rsi_short
                    and rb is not None and rb >= p.min_rb
                    and _volumen_ok(p.filtro_volumen, pico, patron_short[i])
                    and (extrema or not p.solo_super)):
                senal = Senal(SHORT, i, tiempo[i], c, stop, base[i], vol_x,
                              patron_short[i], extrema)

        elif (c > inf and c > o and previas_abajo <= p.ventana
                and ((bajo[i] < inf and previo > inf) or previo < inf)):
            n = min(max(previas_abajo, 1), max(p.ventana, 1)) + 1
            desv = max(desv_inf[i - n + 1:i + 1])
            stop = min(bajo[i - 1], bajo[i]) - p.stop_atr * atr_stop[i]
            rb = (base[i] - c) / (c - stop) if c > stop else None
            extrema = desv >= p.mult_super
            if (desv >= p.desv_min and min(r[i - 2:i + 1]) <= p.rsi_long
                    and stop > 0 and rb is not None and rb >= p.min_rb
                    and _volumen_ok(p.filtro_volumen, pico, patron_long[i])
                    and (extrema or not p.solo_super)):
                senal = Senal(LONG, i, tiempo[i], c, stop, base[i], vol_x,
                              patron_long[i], extrema)

        if senal:
            senales.append(senal)
            ultima = i
    return senales
