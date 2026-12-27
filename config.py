"""Configuración desde variables de entorno (los ajustes se llaman como en TradingView)."""
import os
import unicodedata
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from .estrategia import FILTROS, Parametros

TEMPORALIDADES = ("5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d")


def _texto(nombre, defecto=""):
    return os.getenv(nombre, "").strip() or defecto


def _numero(nombre, defecto, tipo=float):
    valor = _texto(nombre)
    if not valor:
        return defecto
    try:
        return tipo(float(valor.replace(",", ".")))
    except ValueError:
        raise SystemExit(f"La variable {nombre}={valor!r} no es un número")


def _si(nombre, defecto=False):
    valor = _texto(nombre).lower()
    return valor in ("1", "true", "si", "sí", "yes", "on") if valor else defecto


def _sin_acentos(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                   if not unicodedata.combining(c))


def cargar_estrategia():
    d = Parametros()
    filtro = _sin_acentos(_texto("FILTRO_VOLUMEN", d.filtro_volumen))
    if filtro not in FILTROS:
        raise SystemExit("FILTRO_VOLUMEN debe ser: Ninguno, Pico, Patrón o Pico o patrón")
    return Parametros(
        ema_len=_numero("EMA_LEN", d.ema_len, int),
        mult=_numero("MULTIPLICADOR_BANDA", d.mult),
        desv_min=_numero("DESVIACION_MIN", d.desv_min),
        ventana=_numero("VENTANA_TRAMPA", d.ventana, int),
        separacion=_numero("SEPARACION_SENALES", d.separacion, int),
        rsi_len=_numero("RSI_LEN", d.rsi_len, int),
        rsi_long=_numero("RSI_LONG", d.rsi_long),
        rsi_short=_numero("RSI_SHORT", d.rsi_short),
        stop_atr=_numero("STOP_ATR", d.stop_atr),
        min_rb=_numero("MIN_RB", d.min_rb),
        vol_min_x=_numero("VOLUMEN_MIN_X", d.vol_min_x),
        filtro_volumen=filtro,
        pico_volumen_x=_numero("PICO_VOLUMEN_X", d.pico_volumen_x),
        velas_patron=_numero("VELAS_PATRON", d.velas_patron, int),
        patron_vol_creciente=_si("PATRON_VOL_CRECIENTE"),
        mult_super=_numero("MULTIPLICADOR_SUPER", d.mult_super),
        solo_super=_si("SOLO_SUPER"),
    )


@dataclass(frozen=True)
class Config:
    token: str
    chat_id: str
    simular: bool
    temporalidades: tuple
    volumen_min: float
    excluir: frozenset
    incluir_tradfi: bool
    velas_historico: int
    retroceso: float
    velas_validez: int
    avisos_seguimiento: bool
    capital: float
    riesgo_pct: float
    zona: str
    carpeta_datos: str
    dominio: str
    concurrencia: int
    estrategia: Parametros


def cargar():
    simular = _si("SIMULAR")
    token, chat_id = _texto("TELEGRAM_BOT_TOKEN"), _texto("TELEGRAM_CHAT_ID")
    if not simular and not (token and chat_id):
        raise SystemExit("Faltan TELEGRAM_BOT_TOKEN y/o TELEGRAM_CHAT_ID")

    temporalidades = tuple(dict.fromkeys(
        t.strip().lower() for t in _texto("TEMPORALIDADES", "15m").split(",") if t.strip()))
    if not temporalidades or any(t not in TEMPORALIDADES for t in temporalidades):
        raise SystemExit(f"TEMPORALIDADES admite: {', '.join(TEMPORALIDADES)}")

    estrategia = cargar_estrategia()
    zona = _texto("ZONA_HORARIA", "Europe/Madrid")
    ZoneInfo(zona)  # falla al arrancar si está mal escrita

    return Config(
        token=token,
        chat_id=chat_id,
        simular=simular,
        temporalidades=temporalidades,
        volumen_min=_numero("VOLUMEN_24H_MIN", 0.0),
        excluir=frozenset(x.strip().upper() for x in _texto("EXCLUIR").split(",") if x.strip()),
        incluir_tradfi=_si("INCLUIR_TRADFI"),
        velas_historico=min(max(_numero("VELAS_HISTORICO", 600, int),
                                estrategia.velas_minimas + 20), 1400),
        retroceso=min(max(_numero("RETROCESO_ENTRADA", 0.0), 0.0), 0.9),
        velas_validez=max(_numero("VELAS_VALIDEZ", 3, int), 1),
        avisos_seguimiento=_si("AVISOS_SEGUIMIENTO", True),
        capital=_numero("CAPITAL_USDT", 0.0),
        riesgo_pct=_numero("RIESGO_PCT", 1.0),
        zona=zona,
        carpeta_datos=_texto("DATA_DIR") or _texto("RAILWAY_VOLUME_MOUNT_PATH", "data"),
        dominio=_texto("BINGX_DOMINIO", "bingx.com"),
        concurrencia=max(_numero("CONCURRENCIA", 8, int), 1),
        estrategia=estrategia,
    )
