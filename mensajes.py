"""Texto de los mensajes de Telegram (HTML: los precios se copian con un toque)."""
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

from .estrategia import LONG


def hora(ms, zona):
    return datetime.fromtimestamp(ms / 1000, ZoneInfo(zona)).strftime("%H:%M (%d/%m)")


def tamano_posicion(capital, riesgo_pct, entrada, stop):
    """Misma regla que el backtest: arriesgar un % del capital, sin apalancamiento."""
    cantidad = min(capital * riesgo_pct / 100 / abs(entrada - stop), capital * 0.95 / entrada)
    return cantidad * entrada, cantidad * abs(entrada - stop)


def _compacto(x):
    if x >= 1e6:
        return f"{x / 1e6:,.1f} M"
    return f"{x / 1e3:,.0f} mil" if x >= 1e3 else f"{x:.0f}"


def senal(moneda, tf, s, entrada, stop, objetivo, actual, volumen_24h, expira, cfg):
    """entrada/stop/objetivo/actual llegan como texto, ya con la precisión del contrato."""
    e, sl, tp = float(entrada), float(stop), float(objetivo)
    lineas = [f"{'🟢' if s.lado == LONG else '🔴'} <b>{s.lado} · {escape(moneda)}</b> · {tf}"]
    if s.superextrema:
        lineas.append("⚡ <b>Zona SUPEREXTREMA</b>")
    lineas += [
        "",
        f"Orden límite: <code>{entrada}</code>",
        f"Stop loss: <code>{stop}</code>  (riesgo {abs(e - sl) / e:.2%})",
        f"Take profit: <code>{objetivo}</code>  (beneficio {abs(tp - e) / e:.2%})",
        f"Riesgo/beneficio: 1 : {abs(tp - e) / abs(e - sl):.2f}",
    ]
    if cfg.capital > 0:
        usdt, perdida = tamano_posicion(cfg.capital, cfg.riesgo_pct, e, sl)
        lineas.append(f"Tamaño: <code>{usdt:.2f}</code> USDT (si salta el stop, ≈ -{perdida:.2f} USDT)")
    lineas += [
        "",
        f"Volumen: {s.vol_x:.2f}x" + (" · patrón ★" if s.patron else ""),
        f"Volumen 24 h: {_compacto(volumen_24h)} USDT",
        f"Precio al avisar: {actual}",
        "",
        f"⌛ Si no se ejecuta antes de las {hora(expira, cfg.zona)}, cancélala.",
    ]
    return "\n".join(lineas)


def seguimiento(seg, evento, zona):
    cabecera = (f"{escape(seg['moneda'])} · {seg['lado']} {seg['tf']} · "
                f"orden límite <code>{seg['entrada_txt']}</code>\n"
                f"Señal: {hora(seg['vela_senal'] + seg['tf_ms'], zona)}")
    rb = abs(seg["objetivo"] - seg["entrada"]) / abs(seg["entrada"] - seg["stop"])
    titulo, detalle = {
        "expirada": ("⌛ <b>CANCELA la orden límite</b>", "No se ha ejecutado a tiempo."),
        "cancelar_objetivo": ("❌ <b>CANCELA la orden límite</b>",
                              "El precio llegó al objetivo sin tocar tu entrada."),
        "objetivo": ("✅ <b>Objetivo alcanzado</b>", f"Resultado teórico: +{rb:.2f}R"),
        "stop": ("🛑 <b>Stop alcanzado</b>", "Resultado teórico: -1R"),
    }[evento]
    return f"{titulo}\n{cabecera}\n{detalle}"
