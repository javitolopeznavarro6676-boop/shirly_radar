# -*- coding: utf-8 -*-
"""
modo_cognitivo.py — Clasificación de contexto de mercado
Shirly Trading Intelligence

Este módulo NO da entradas.
Solo decide si el mercado es operable.
"""

from statistics import mean


def clasificar_fase_global(klines_4h, klines_1d):
    """Determina la fase principal del mercado"""

    if len(klines_4h) < 20 or len(klines_1d) < 10:
        return "NO_OPERABLE"

    cierres_4h = [k["close"] for k in klines_4h[-20:]]
    cierres_1d = [k["close"] for k in klines_1d[-10:]]

    pendiente_4h = cierres_4h[-1] - cierres_4h[0]
    pendiente_1d = cierres_1d[-1] - cierres_1d[0]

    if pendiente_4h > 0 and pendiente_1d > 0:
        return "TENDENCIA_ALCISTA"

    if pendiente_4h < 0 and pendiente_1d < 0:
        return "TENDENCIA_BAJISTA"

    return "RANGO"


def clasificar_intencion(klines_1h, klines_15m):
    """Qué está haciendo el precio dentro de la fase"""

    cierres_1h = [k["close"] for k in klines_1h[-6:]]
    cierres_15 = [k["close"] for k in klines_15m[-6:]]

    velas_1h = cierres_1h[-1] - cierres_1h[0]
    velas_15 = cierres_15[-1] - cierres_15[0]

    if abs(velas_15) < abs(velas_1h) * 0.25:
        return "RUIDO"

    if velas_15 > 0:
        return "IMPULSO_ALCISTA"

    if velas_15 < 0:
        return "IMPULSO_BAJISTA"

    return "RUIDO"


def decision_operativa(fase, intencion):
    """Orden final del sistema"""

    if fase == "RANGO":
        return "NO_OPERABLE"

    if fase == "TENDENCIA_ALCISTA" and intencion == "IMPULSO_ALCISTA":
        return "OPERABLE_FAVOR_TENDENCIA"

    if fase == "TENDENCIA_BAJISTA" and intencion == "IMPULSO_BAJISTA":
        return "OPERABLE_FAVOR_TENDENCIA"

    if intencion.startswith("IMPULSO"):
        return "ESPERAR_CONFIRMACION"

    return "NO_OPERABLE"


def evaluar_contexto(klines_4h, klines_1d, klines_1h, klines_15m):
    fase = clasificar_fase_global(klines_4h, klines_1d)
    intencion = clasificar_intencion(klines_1h, klines_15m)
    decision = decision_operativa(fase, intencion)

    return {
        "fase": fase,
        "intencion": intencion,
        "decision": decision
    }