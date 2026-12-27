"""Datos públicos de futuros perpetuos USDT de BingX (vía ccxt). No usa claves API."""
import ccxt.async_support as ccxt

# Acciones, índices, materias primas y divisas que BingX lista junto a las criptos
PREFIJOS_TRADFI = ("NCSK", "NCSI", "NCCO", "NCFX")


def crear_exchange(dominio="bingx.com"):
    return ccxt.bingx({
        "hostname": dominio,
        "enableRateLimit": True,
        "rateLimit": 50,  # unas 20 peticiones/s; el límite de datos de mercado es 500 cada 10 s
        "timeout": 20000,
        "options": {"defaultType": "swap"},
    })


async def listar_simbolos(ex, volumen_min=0.0, excluir=frozenset(), incluir_tradfi=False):
    """[(símbolo, volumen 24 h en USDT)] de todos los contratos activos, por volumen."""
    ex.set_markets(await ex.fetch_swap_markets())
    tickers = await ex.fetch_tickers(params={"type": "swap"})
    lista = []
    for simbolo, m in ex.markets.items():
        if not (m["swap"] and m["linear"] and m["quote"] == "USDT" and m["active"]):
            continue
        if not incluir_tradfi and m["id"].startswith(PREFIJOS_TRADFI):
            continue
        if m["id"] in excluir or m["base"] in excluir:
            continue
        volumen = (tickers.get(simbolo) or {}).get("quoteVolume") or 0.0
        if volumen >= volumen_min:
            lista.append((simbolo, volumen))
    return sorted(lista, key=lambda x: -x[1])
