# -*- coding: utf-8 -*-
"""
detector_redefinicion_rango.py — SHIRLY / SEEDLY TRADING INTELLIGENCE
FASE 1: Detector objetivo de REDEFINICIÓN de rango diario (HOD/LOD) sin tocar el motor.

- Calcula HOD/LOD del día (zona Europe/Madrid) usando Binance klines 1m.
- Compara contra el rango "previo" guardado localmente.
- Dispara evento SOLO si hay redefinición estructural:
  1) Nuevo HOD significativo
  2) Nuevo LOD significativo
  3) Expansión del rango superior a X% vs rango previo
  4) Aceptación fuera del rango previo (cierres consecutivos, no mecha)
  5) "Nuevo máximo más bajo" o "nuevo mínimo más alto" (aprox objetiva)

NO ES señal de entrada. ES validación estructural.
"""

import os
import json
import time
import requests
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from typing import Dict, Any, Optional, Tuple, List

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"


# -----------------------------
# Config quirúrgica (ajustable)
# -----------------------------
@dataclass
class RangoConfig:
    symbol: str = "BTCUSDC"

    # Umbral "significativo" (porcentaje sobre precio) para considerar nuevo HOD/LOD como cambio real
    # Ej: 0.15 => 0.15%
    significativo_pct: float = 0.15

    # Expansión del rango vs rango previo (porcentaje)
    # Ej: 12.0 => si el rango actual es 12% mayor que el rango previo, se considera expansión relevante
    expansion_vs_prev_pct: float = 12.0

    # Aceptación: nº de cierres 1m consecutivos fuera del rango previo
    aceptacion_cierres_consecutivos: int = 3

    # Margen para "fuera del rango" (evitar falsos positivos por 1-2$)
    # Ej: 0.03 => 0.03% del precio
    aceptacion_margen_pct: float = 0.03

    # Cooldown para no repetir el mismo evento cada ciclo
    cooldown_evento_sec: int = 60 * 20  # 20 min

    # Fuente del "día": Europe/Madrid
    tz_name: str = "Europe/Madrid"


def _now_madrid(cfg: RangoConfig) -> datetime:
    return datetime.now(ZoneInfo(cfg.tz_name))


def _start_of_day_madrid_to_utc_ms(cfg: RangoConfig) -> int:
    """
    Devuelve timestamp ms UTC del inicio del día en Madrid (00:00 Madrid).
    """
    now_mad = _now_madrid(cfg)
    sod_mad = now_mad.replace(hour=0, minute=0, second=0, microsecond=0)
    sod_utc = sod_mad.astimezone(timezone.utc)
    return int(sod_utc.timestamp() * 1000)


def _pct(a: float, b: float) -> float:
    """Porcentaje de diferencia absoluta entre a y b respecto a b."""
    if b == 0:
        return 0.0
    return abs(a - b) / b * 100.0


def _safe_float(x, default=0.0) -> float:
    try:
        return float(x)
    except Exception:
        return default


def _fetch_klines_1m(symbol: str, start_ms: int, limit: int = 1000, timeout: int = 12) -> List[list]:
    """
    Binance klines 1m desde startTime.
    Nota: Binance limita a 1000 velas por request; para el día completo puede requerir paginación.
    """
    params = {
        "symbol": symbol,
        "interval": "1m",
        "startTime": start_ms,
        "limit": limit
    }
    r = requests.get(BINANCE_KLINES_URL, params=params, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _fetch_day_klines_1m(symbol: str, start_ms: int, timeout: int = 12) -> List[list]:
    """
    Descarga velas 1m desde el inicio del día (Madrid) hasta "ahora" (aprox) paginando.
    """
    all_klines: List[list] = []
    cursor = start_ms
    max_loops = 10_000  # seguridad
    loops = 0

    while loops < max_loops:
        loops += 1
        chunk = _fetch_klines_1m(symbol, cursor, limit=1000, timeout=timeout)
        if not chunk:
            break
        all_klines.extend(chunk)

        # Si el chunk trae menos de 1000, ya no hay más
        if len(chunk) < 1000:
            break

        # Avanzar cursor al siguiente minuto (closeTime + 1ms)
        last_close_time = int(chunk[-1][6])
        cursor = last_close_time + 1

        # Pequeño respiro
        time.sleep(0.10)

    return all_klines


def calcular_hod_lod_desde_klines(klines: List[list]) -> Tuple[float, float, float]:
    """
    Devuelve (HOD, LOD, rango_abs) usando highs/lows de las velas.
    """
    if not klines:
        return 0.0, 0.0, 0.0

    highs = [_safe_float(k[2]) for k in klines]  # high
    lows = [_safe_float(k[3]) for k in klines]   # low
    hod = max(highs) if highs else 0.0
    lod = min(lows) if lows else 0.0
    rango = max(0.0, hod - lod)
    return hod, lod, rango


def _ultimos_cierres(klines: List[list], n: int) -> List[float]:
    if not klines:
        return []
    tail = klines[-n:] if len(klines) >= n else klines[:]
    return [_safe_float(k[4]) for k in tail]  # close


def _aceptacion_fuera_rango(
    cierres: List[float],
    prev_hod: float,
    prev_lod: float,
    margen_abs: float,
    consecutivos: int
) -> Optional[str]:
    """
    Retorna "ARRIBA" / "ABAJO" si hay aceptación fuera del rango previo por cierres consecutivos.
    """
    if len(cierres) < consecutivos:
        return None

    # Comprobar últimos 'consecutivos' cierres
    ult = cierres[-consecutivos:]

    arriba = all(c > (prev_hod + margen_abs) for c in ult)
    abajo = all(c < (prev_lod - margen_abs) for c in ult)

    if arriba:
        return "ARRIBA"
    if abajo:
        return "ABAJO"
    return None


def _aprox_nuevo_max_bajo_o_min_alto(
    hod: float,
    lod: float,
    prev_hod: float,
    prev_lod: float,
    precio_ref: float,
    significativo_pct: float
) -> Optional[str]:
    """
    Aproximación objetiva:
    - "NUEVO_MAXIMO_MAS_BAJO" si el HOD actual cae significativamente por debajo del HOD previo
    - "NUEVO_MINIMO_MAS_ALTO" si el LOD actual sube significativamente por encima del LOD previo
    """
    umbral_abs = precio_ref * (significativo_pct / 100.0)

    if prev_hod > 0 and (prev_hod - hod) > umbral_abs:
        return "NUEVO_MAXIMO_MAS_BAJO"

    if prev_lod > 0 and (lod - prev_lod) > umbral_abs:
        return "NUEVO_MINIMO_MAS_ALTO"

    return None


def cargar_estado(path: str) -> Dict[str, Any]:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f) or {}
    except Exception:
        return {}


def guardar_estado(path: str, data: Dict[str, Any]) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def evaluar_redefinicion_rango(cfg: RangoConfig, estado_path: str) -> Dict[str, Any]:
    """
    Devuelve dict con:
    - trigger: bool
    - msg: str (si trigger)
    - snapshot: hod/lod/rango + prev + motivos
    """
    now_mad = _now_madrid(cfg)
    start_ms = _start_of_day_madrid_to_utc_ms(cfg)

    klines = _fetch_day_klines_1m(cfg.symbol, start_ms)
    hod, lod, rango_abs = calcular_hod_lod_desde_klines(klines)

    # Precio de referencia: último cierre
    cierres_tail = _ultimos_cierres(klines, 10)
    last_close = cierres_tail[-1] if cierres_tail else 0.0
    precio_ref = last_close if last_close > 0 else (hod if hod > 0 else 0.0)

    # Estado previo guardado
    st = cargar_estado(estado_path)
    prev = st.get("prev_rango", {})
    prev_hod = _safe_float(prev.get("hod"), 0.0)
    prev_lod = _safe_float(prev.get("lod"), 0.0)
    prev_rango_abs = _safe_float(prev.get("rango_abs"), 0.0)
    last_event_ts = int(st.get("last_event_ts", 0))

    # Si no hay baseline previo, lo inicializamos (sin disparar)
    if prev_hod == 0.0 or prev_lod == 0.0 or prev_rango_abs == 0.0:
        st["prev_rango"] = {
            "hod": hod,
            "lod": lod,
            "rango_abs": rango_abs,
            "fecha_madrid": now_mad.strftime("%Y-%m-%d %H:%M:%S"),
        }
        st["last_snapshot"] = {
            "hod": hod,
            "lod": lod,
            "rango_abs": rango_abs,
            "close": last_close,
        }
        guardar_estado(estado_path, st)
        return {
            "trigger": False,
            "msg": "",
            "snapshot": {
                "init": True,
                "hod": hod,
                "lod": lod,
                "rango_abs": rango_abs,
                "close": last_close,
                "fecha_madrid": now_mad.strftime("%Y-%m-%d %H:%M:%S"),
            }
        }

    # Cooldown anti-spam
    now_ts = int(time.time())
    if (now_ts - last_event_ts) < cfg.cooldown_evento_sec:
        return {
            "trigger": False,
            "msg": "",
            "snapshot": {
                "cooldown": True,
                "hod": hod,
                "lod": lod,
                "rango_abs": rango_abs,
                "close": last_close,
                "prev_hod": prev_hod,
                "prev_lod": prev_lod,
                "prev_rango_abs": prev_rango_abs,
            }
        }

    # Umbrales
    umbral_abs = precio_ref * (cfg.significativo_pct / 100.0)
    margen_abs = precio_ref * (cfg.aceptacion_margen_pct / 100.0)

    # Motivos
    motivos: List[str] = []

    # 1) Nuevo HOD significativo
    if (hod - prev_hod) > umbral_abs:
        motivos.append("NUEVO_HOD_SIGNIFICATIVO")

    # 2) Nuevo LOD significativo
    if (prev_lod - lod) > umbral_abs:
        motivos.append("NUEVO_LOD_SIGNIFICATIVO")

    # 3) Expansión del rango vs previo
    if prev_rango_abs > 0:
        expansion_pct = ((rango_abs - prev_rango_abs) / prev_rango_abs) * 100.0
        if expansion_pct >= cfg.expansion_vs_prev_pct:
            motivos.append(f"EXPANSION_RANGO_{expansion_pct:.2f}%")
    else:
        expansion_pct = 0.0

    # 4) Aceptación fuera del rango previo (cierres consecutivos)
    acept = _aceptacion_fuera_rango(
        cierres=_ultimos_cierres(klines, max(10, cfg.aceptacion_cierres_consecutivos + 2)),
        prev_hod=prev_hod,
        prev_lod=prev_lod,
        margen_abs=margen_abs,
        consecutivos=cfg.aceptacion_cierres_consecutivos
    )
    if acept == "ARRIBA":
        motivos.append("ACEPTACION_FUERA_RANGO_ARRIBA")
    elif acept == "ABAJO":
        motivos.append("ACEPTACION_FUERA_RANGO_ABAJO")

    # 5) Nuevo máximo más bajo / nuevo mínimo más alto (aprox)
    estructura = _aprox_nuevo_max_bajo_o_min_alto(
        hod=hod, lod=lod, prev_hod=prev_hod, prev_lod=prev_lod,
        precio_ref=precio_ref, significativo_pct=cfg.significativo_pct
    )
    if estructura:
        motivos.append(estructura)

    trigger = len(motivos) > 0

    # Si dispara: actualizar baseline (hipótesis previa invalidada)
    if trigger:
        msg = (
            "⚠️ RANGO DIARIO REDEFINIDO\n"
            f"- Nuevo HOD: {hod:.2f}\n"
            f"- Nuevo LOD: {lod:.2f}\n"
            f"- Rango actual: {rango_abs:.2f}\n"
            "- Hipótesis anterior invalidada.\n"
            f"- Motivos: {', '.join(motivos)}\n"
            f"- Fecha (Madrid): {now_mad.strftime('%Y-%m-%d %H:%M:%S')}"
        )

        st["last_event_ts"] = now_ts
        st["prev_rango"] = {
            "hod": hod,
            "lod": lod,
            "rango_abs": rango_abs,
            "fecha_madrid": now_mad.strftime("%Y-%m-%d %H:%M:%S"),
            "motivos": motivos
        }
        st["last_snapshot"] = {
            "hod": hod,
            "lod": lod,
            "rango_abs": rango_abs,
            "close": last_close,
            "prev_hod": prev_hod,
            "prev_lod": prev_lod,
            "prev_rango_abs": prev_rango_abs,
            "expansion_pct": expansion_pct,
            "aceptacion": acept
        }
        guardar_estado(estado_path, st)

        return {
            "trigger": True,
            "msg": msg,
            "snapshot": st["last_snapshot"]
        }

    # No dispara: solo guardamos snapshot (sin tocar baseline)
    st["last_snapshot"] = {
        "hod": hod,
        "lod": lod,
        "rango_abs": rango_abs,
        "close": last_close,
        "prev_hod": prev_hod,
        "prev_lod": prev_lod,
        "prev_rango_abs": prev_rango_abs,
        "expansion_pct": expansion_pct,
        "aceptacion": acept
    }
    guardar_estado(estado_path, st)

    return {
        "trigger": False,
        "msg": "",
        "snapshot": st["last_snapshot"]
    }