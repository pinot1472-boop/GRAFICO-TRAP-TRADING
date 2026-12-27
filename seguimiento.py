"""Sigue cada señal enviada: avisa si hay que cancelar la orden o si tocó stop/objetivo."""
import json
import logging
import os
import time
from pathlib import Path

from .estrategia import LONG

log = logging.getLogger("estado")
MAX_VELAS = 500  # pasado este plazo, una señal se deja de seguir sin avisar


def actualizar(seg, velas, tf_ms):
    """
    Procesa las velas cerradas que aún no se habían mirado. Devuelve el evento
    ("expirada", "cancelar_objetivo", "objetivo", "stop", "olvidar") o None.
    """
    largo = seg["lado"] == LONG
    for ts, apertura, alto, bajo, _, _ in velas:
        if ts <= seg["revisada"]:
            continue
        seg["revisada"] = ts
        toca_stop = bajo <= seg["stop"] if largo else alto >= seg["stop"]
        toca_objetivo = alto >= seg["objetivo"] if largo else bajo <= seg["objetivo"]
        if seg["activa"]:
            if toca_stop:  # si toca las dos cosas en la misma vela, se cuenta la mala
                return "stop"
            if toca_objetivo:
                return "objetivo"
            if ts - seg["vela_senal"] > MAX_VELAS * tf_ms:
                return "olvidar"
            continue
        if ts >= seg["expira"]:
            return "expirada"
        if bajo <= seg["entrada"] if largo else alto >= seg["entrada"]:
            if toca_stop:
                return "stop"
            # El objetivo de esta vela solo cuenta si la orden entró ya en la apertura
            al_abrir = apertura <= seg["entrada"] if largo else apertura >= seg["entrada"]
            if al_abrir and toca_objetivo:
                return "objetivo"
            seg["activa"] = True
            continue
        if toca_objetivo:
            return "cancelar_objetivo"
        if ts + tf_ms >= seg["expira"]:
            return "expirada"
    return None


class Estado:
    """Señales ya enviadas y en seguimiento, guardadas en un JSON."""

    def __init__(self, carpeta):
        self.ruta = Path(carpeta) / "estado.json"
        self.enviadas, self.seguimientos = {}, {}
        try:
            datos = json.loads(self.ruta.read_text(encoding="utf-8"))
            self.enviadas, self.seguimientos = datos["enviadas"], datos["seguimientos"]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError) as e:
            log.warning("No se pudo leer %s (%s); empiezo de cero", self.ruta, e)

    def guardar(self):
        limite = time.time() - 7 * 86400
        self.enviadas = {k: t for k, t in self.enviadas.items() if t > limite}
        try:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            temporal = self.ruta.with_suffix(".tmp")
            temporal.write_text(json.dumps(
                {"enviadas": self.enviadas, "seguimientos": self.seguimientos}), encoding="utf-8")
            os.replace(temporal, self.ruta)
        except OSError as e:
            log.warning("No se pudo guardar el estado: %s", e)
