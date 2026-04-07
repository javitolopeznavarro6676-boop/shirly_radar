# -*- coding: utf-8 -*-
"""
modulo_dia_operable.py — Shirly Trading Intelligence

OBJETIVO:
Detectar si el mercado está "OPERABLE" o "NO OPERABLE" en modo bebé.
NO opera, NO conecta, NO toca memoria.
Solo clasifica el estado del mercado:

- MUERTO: casi no se mueve (sin recorrido)
- RUIDO: se mueve pero sin intención (va y viene)
- OK: hay movimiento suficiente para que tenga sentido vigilar

ENTRADAS:
- simbolo (str)
- precio_actual (float)
- historial_precios (list[float]) opcional (últimos precios)
- historial_segundos (list[float]) opcional (timestamps)
- ventana_seg (int) ventana de análisis (por defecto 10 min)

SALIDA (dict):
- operable (bool)
- razon ("OK"|"MUERTO"|"RUIDO")
- mensaje (str)
- debug (dict)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass
class DiaOperableConfig:
    ventana_seg: int = 600  # 10 minutos

    # Si el rango en 10 min es menor que esto -> MUERTO
    rango_muerto_pct: float = 0.002  # 0.2%

    # Si hay movimiento pero va y viene (muchos cambios de dirección) -> RUIDO
    cambios_dir_ruido: int = 6

    # Si el rango supera esto -> OK directo
    rango_ok_pct: float = 0.005  # 0.5%


DEFAULT_CFG = DiaOperableConfig()


def _pct(a: float, b: float) -> float:
    if a == 0:
        return 0.0
    return (b - a) / a


def _filtrar_ventana(hist_p: List[float], hist_t: List[float], ventana_seg: int) -> Tuple[List[float], List[float]]:
    if not hist_p or not hist_t or len(hist_p) != len(hist_t):
        return [], []
    t_last = hist_t[-1]
    p2 = []
    t2 = []
    for p, t in zip(hist_p, hist_t):
        if (t_last - t) <= ventana_seg:
            try:
                p2.append(float(p))
                t2.append(float(t))
            except Exception:
                pass
    return p2, t2


def _contar_cambios_direccion(series: List[float]) -> int:
    # cuenta cuántas veces cambia el signo del delta
    if len(series) < 4:
        return 0
    cambios = 0
    prev_sign = 0
    for i in range(1, len(series)):
        d = series[i] - series[i - 1]
        sign = 1 if d > 0 else (-1 if d < 0 else 0)
        if sign == 0:
            continue
        if prev_sign == 0:
            prev_sign = sign
            continue
        if sign != prev_sign:
            cambios += 1
            prev_sign = sign
    return cambios


def evaluar_dia_operable(
    simbolo: str,
    precio_actual: float,
    historial_precios: Optional[List[float]] = None,
    historial_segundos: Optional[List[float]] = None,
    cfg: DiaOperableConfig = DEFAULT_CFG,
) -> Dict:
    hist_p = historial_precios or []
    hist_t = historial_segundos or []

    debug = {
        "simbolo": simbolo,
        "precio_actual": float(precio_actual) if precio_actual is not None else None,
        "hist_len": len(hist_p),
        "ventana_seg": cfg.ventana_seg,
    }

    # Si no hay historial, no podemos concluir: lo tratamos como OK (vigilar)
    if not hist_p or not hist_t or len(hist_p) != len(hist_t):
        return {
            "operable": True,
            "razon": "OK",
            "mensaje": "Sin historial suficiente: seguimos vigilando.",
            "debug": debug,
        }

    p_win, t_win = _filtrar_ventana(hist_p, hist_t, cfg.ventana_seg)
    debug["hist_win_len"] = len(p_win)

    if len(p_win) < 5:
        return {
            "operable": True,
            "razon": "OK",
            "mensaje": "Pocos datos recientes: seguimos vigilando.",
            "debug": debug,
        }

    p_min = min(p_win)
    p_max = max(p_win)
    rango_pct = abs(_pct(p_min, p_max))
    cambios_dir = _contar_cambios_direccion(p_win)

    debug["p_min"] = p_min
    debug["p_max"] = p_max
    debug["rango_pct"] = rango_pct
    debug["cambios_direccion"] = cambios_dir

    # MUERTO: rango muy pequeño
    if rango_pct < cfg.rango_muerto_pct:
        return {
            "operable": False,
            "razon": "MUERTO",
            "mensaje": "Mercado muerto: sin movimiento suficiente.",
            "debug": debug,
        }

    # OK: rango grande (hay chicha)
    if rango_pct >= cfg.rango_ok_pct:
        return {
            "operable": True,
            "razon": "OK",
            "mensaje": "Mercado activo: hay movimiento para vigilar.",
            "debug": debug,
        }

    # RUIDO: movimiento medio pero muchos cambios de dirección (va y viene)
    if cambios_dir >= cfg.cambios_dir_ruido:
        return {
            "operable": False,
            "razon": "RUIDO",
            "mensaje": "Movimiento sin intención: ruido (va y viene).",
            "debug": debug,
        }

    # Si no cae en ninguna: operable pero con prudencia
    return {
        "operable": True,
        "razon": "OK",
        "mensaje": "Movimiento moderado: vigilar con prudencia.",
        "debug": debug,
    }