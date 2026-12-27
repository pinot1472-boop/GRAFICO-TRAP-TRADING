# This Source Code Form is subject to the terms of the Mozilla Public License, v. 2.0.
# If a copy of the MPL was not distributed with this file, You can obtain one at
# https://mozilla.org/MPL/2.0/
"""Patrón de agotamiento por volumen, basado en "Volume Reversals" © EagleVSniper."""


def patron_agotamiento(apertura, cierre, volumen, velas_patron, exigir_creciente=False):
    """
    Varias velas seguidas en contra y giro con menos volumen que la vela anterior,
    pero más que dos velas atrás. Devuelve (alcista, bajista): un bool por vela.
    """
    n = len(cierre)
    alcista, bajista = [False] * n, [False] * n
    rojas = verdes = vol_sube = 0
    for i in range(n):
        prev_rojas, prev_verdes, prev_vol_sube = rojas, verdes, vol_sube
        rojas = rojas + 1 if cierre[i] < apertura[i] else 0
        verdes = verdes + 1 if cierre[i] > apertura[i] else 0
        vol_sube = vol_sube + 1 if i > 0 and volumen[i] > volumen[i - 1] else 0
        if i < 2:
            continue
        giro = volumen[i - 2] < volumen[i] < volumen[i - 1]
        escalera = not exigir_creciente or prev_vol_sube >= velas_patron - 1
        alcista[i] = cierre[i] > apertura[i] and prev_rojas >= velas_patron and giro and escalera
        bajista[i] = cierre[i] < apertura[i] and prev_verdes >= velas_patron and giro and escalera
    return alcista, bajista
