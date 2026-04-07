# -*- coding: utf-8 -*-
"""
modulo_chispas.py — Shirly Trading Intelligence

OBJETIVO (MODO BEBÉ):
Este módulo NO opera, NO conecta, NO toca memoria.
Solo detecta "CHISPAS" de mercado para que Shirly no se quede esperando eternamente.

¿Qué es una chispa?
- Movimiento fuerte (impulso) en poco tiempo
- Barrida / limpieza cerca de HOD o LOD
- "Fin de tramo" (subió hasta zona alta y pierde fuerza -> empieza a girar)
- Riesgo horario (cierre USA cerca -> NO confiar)

ENTRADAS:
- simbolo (str)
- precio_actual (float)
- contexto (dict opcional): hod, lod, sesion, zona_rango, rango, hora_local (HH:MM), minutos_desde_apertura_usa
- historial_precios (list[float] opcional): últimos precios (ordenados)
- historial_segundos (list[int|float] opcional): timestamps segundos, mismo tamaño que historial_precios

SALIDA:
dict con:
- chispa (bool)
- nivel ("BAJA"|"MEDIA"|"ALTA")
- etiqueta (str)
- mensaje (str)  -> frase corta tipo niño
- debug (dict)   -> números para entender por qué saltó
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import math


# ------------------------------------------------------------
# Config "suave" (ajustable sin tocar motor/cerebro)
# ------------------------------------------------------------
@dataclass
class ChispasConfig:
    # Cerca de extremos (HOD/LOD). Ej: 0.006 = 0.6%
    cerca_extremo_pct: float = 0.006

    # Impulso fuerte: cambio % en ventana corta
    impulso_pct_bajo: float = 0.003   # 0.3%
    impulso_pct_medio: float = 0.006  # 0.6%
    impulso_pct_alto: float = 0.010   # 1.0%

    # Ventana para calcular impulso (segundos)
    ventana_impulso_seg: int = 180  # 3 min

    # Fin de tramo: si llega cerca de extremo y luego retrocede X%
    retroceso_fin_tramo_pct: float = 0.004  # 0.4%

    # Bloqueo horario: si estamos muy cerca del cierre USA (minutos)
    # (esto no decide operar, solo avisa riesgo)
    cierre_usa_riesgo_min: int = 30


DEFAULT_CFG = ChispasConfig()


# ------------------------------------------------------------
# Helpers
# ------------------------------------------------------------
def _safe_float(x, default=None):
    try:
        if x is None:
            return default
        return float(x)
    except Exception:
        return default


def _pct_change(a: float, b: float) -> float:
    # % cambio de a -> b
    if a == 0:
        return 0.0
    return (b - a) / a


def _near(value: float, target: float, pct: float) -> bool:
    if value is None or target is None:
        return False
    if target == 0:
        return False
    return abs(value - target) / abs(target) <= pct


def _minmax(lista: List[float]) -> Tuple[Optional[float], Optional[float]]:
    if not lista:
        return None, None
    return min(lista), max(lista)


def _impulso_en_ventana(hist_p: List[float], hist_t: List[float], ventana_s: int) -> Optional[float]:
    """
    Devuelve el % cambio desde el precio más antiguo dentro de ventana_s hasta el último.
    Si no hay datos suficientes -> None
    """
    if not hist_p or not hist_t or len(hist_p) != len(hist_t):
        return None
    if len(hist_p) < 2:
        return None

    t_last = hist_t[-1]
    p_last = hist_p[-1]

    # buscamos el primer punto que esté dentro de la ventana
    idx = None
    for i in range(len(hist_t) - 1, -1, -1):
        if (t_last - hist_t[i]) > ventana_s:
            idx = i + 1
            break
    if idx is None:
        idx = 0

    if idx >= len(hist_p) - 1:
        return None

    p_old = hist_p[idx]
    return _pct_change(p_old, p_last)


# ------------------------------------------------------------
# Núcleo: detectar chispas
# ------------------------------------------------------------
def detectar_chispas(
    simbolo: str,
    precio_actual: float,
    contexto: Optional[Dict] = None,
    historial_precios: Optional[List[float]] = None,
    historial_segundos: Optional[List[float]] = None,
    cfg: ChispasConfig = DEFAULT_CFG,
) -> Dict:
    contexto = contexto or {}
    hist_p = historial_precios or []
    hist_t = historial_segundos or []

    precio_actual = _safe_float(precio_actual, default=0.0)
    hod = _safe_float(contexto.get("hod"))
    lod = _safe_float(contexto.get("lod"))
    sesion = (contexto.get("sesion") or "").strip()
    zona_rango = (contexto.get("zona_rango") or "").strip()
    rango_txt = (contexto.get("rango") or "").strip()
    hora_local = (contexto.get("hora_local") or "").strip()
    min_desde_open_usa = contexto.get("minutos_desde_apertura_usa")

    debug = {
        "precio_actual": precio_actual,
        "hod": hod,
        "lod": lod,
        "sesion": sesion,
        "zona_rango": zona_rango,
        "rango": rango_txt,
        "hora_local": hora_local,
        "min_desde_open_usa": min_desde_open_usa,
        "hist_len": len(hist_p),
    }

    # 1) Impulso (si tenemos historial)
    impulso = _impulso_en_ventana(hist_p, hist_t, cfg.ventana_impulso_seg)
    debug["impulso_pct_ventana"] = impulso

    nivel_impulso = None
    if impulso is not None:
        abs_imp = abs(impulso)
        if abs_imp >= cfg.impulso_pct_alto:
            nivel_impulso = "ALTO"
        elif abs_imp >= cfg.impulso_pct_medio:
            nivel_impulso = "MEDIO"
        elif abs_imp >= cfg.impulso_pct_bajo:
            nivel_impulso = "BAJO"
        else:
            nivel_impulso = "NULO"
    debug["nivel_impulso"] = nivel_impulso

    # 2) Cerca de extremos (HOD/LOD)
    cerca_hod = _near(precio_actual, hod, cfg.cerca_extremo_pct) if hod else False
    cerca_lod = _near(precio_actual, lod, cfg.cerca_extremo_pct) if lod else False
    debug["cerca_hod"] = cerca_hod
    debug["cerca_lod"] = cerca_lod

    # 3) Fin de tramo (solo si tenemos historial mínimo)
    # Idea: si recientemente tocó cerca de HOD y ahora está retrocediendo X% -> FIN_TRAMO_ARRIBA
    fin_tramo_arriba = False
    fin_tramo_abajo = False
    if hist_p:
        p_min, p_max = _minmax(hist_p[-50:])  # miramos los últimos ~50 puntos como “mini historia”
        debug["mini_min"] = p_min
        debug["mini_max"] = p_max

        if hod and p_max and _near(p_max, hod, cfg.cerca_extremo_pct):
            # retroceso desde ese máximo local
            retroceso = _pct_change(p_max, precio_actual)
            debug["retroceso_desde_max_local"] = retroceso
            if retroceso <= -cfg.retroceso_fin_tramo_pct:
                fin_tramo_arriba = True

        if lod and p_min and _near(p_min, lod, cfg.cerca_extremo_pct):
            # rebote desde mínimo local
            rebote = _pct_change(p_min, precio_actual)
            debug["rebote_desde_min_local"] = rebote
            if rebote >= cfg.retroceso_fin_tramo_pct:
                fin_tramo_abajo = True

    # 4) Riesgo por cierre USA (si nos lo pasan)
    riesgo_cierre_usa = False
    if isinstance(min_desde_open_usa, (int, float)):
        # Aproximación: sesión USA “activa” ~390 min (6h30)
        mins_restantes = 390 - float(min_desde_open_usa)
        debug["mins_restantes_usa_aprox"] = mins_restantes
        if mins_restantes <= cfg.cierre_usa_riesgo_min:
            riesgo_cierre_usa = True
    debug["riesgo_cierre_usa"] = riesgo_cierre_usa

    # --------------------------------------------------------
    # Decisión de chispa (NO orden operativa, solo alerta)
    # --------------------------------------------------------
    # Prioridad:
    # - Fin de tramo (arriba/abajo) = chispa ALTA
    # - Impulso ALTO/MEDIO = chispa MEDIA/ALTA
    # - Cerca de extremos + impulso BAJO/MEDIO = chispa MEDIA
    # - Riesgo cierre usa = chispa BAJA (solo aviso)
    chispa = False
    nivel = "BAJA"
    etiqueta = "SIN_CHISPA"
    mensaje = "Sin chispa clara (mercado normal)."

    if fin_tramo_arriba:
        chispa = True
        nivel = "ALTA"
        etiqueta = "FIN_TRAMO_ARRIBA"
        mensaje = "Llegó arriba y pierde fuerza: ojo posible giro."
    elif fin_tramo_abajo:
        chispa = True
        nivel = "ALTA"
        etiqueta = "FIN_TRAMO_ABAJO"
        mensaje = "Llegó abajo y rebota: ojo posible giro."
    elif nivel_impulso in ("ALTO",):
        chispa = True
        nivel = "ALTA"
        etiqueta = "IMPULSO_FUERTE"
        mensaje = "Movimiento fuerte: mercado acelerando."
    elif nivel_impulso in ("MEDIO",):
        chispa = True
        nivel = "MEDIA"
        etiqueta = "IMPULSO_MEDIO"
        mensaje = "Movimiento notable: vigilar dirección."
    elif (cerca_hod or cerca_lod) and nivel_impulso in ("BAJO", "MEDIO", "ALTO"):
        chispa = True
        nivel = "MEDIA"
        etiqueta = "EXTREMO_CON_MOVIMIENTO"
        mensaje = "Está en zona extrema con movimiento: atención."
    elif riesgo_cierre_usa:
        chispa = True
        nivel = "BAJA"
        etiqueta = "RIESGO_CIERRE_USA"
        mensaje = "Cerca del cierre USA: cuidado con giros raros."

    return {
        "chispa": chispa,
        "nivel": nivel,
        "etiqueta": etiqueta,
        "mensaje": mensaje,
        "debug": debug,
    }