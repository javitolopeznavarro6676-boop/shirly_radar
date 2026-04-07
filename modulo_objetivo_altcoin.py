# -*- coding: utf-8 -*-
"""
modulo_objetivo_altcoin.py — SHIRLY TRADING INTELLIGENCE
--------------------------------------------------------
Objetivo:
- Implementar la lógica Javi para altcoins en bear market / estructura BTC no confirmada:

  "Altcoin en rango (ej: 98↔92) puede estar semanas.
   NO buscamos el rango completo.
   Cobro corto y seguro:
   - Si estás arriba (zona alta) y haces short: no esperes 92, cobra antes (97/96).
   - Si estás abajo (zona baja) y haces long: no esperes 98, cobra antes (94).

Este módulo NO decide entrada.
Solo calcula OBJETIVOS PRUDENTES (take profit corto) para:
- short_desde_arriba
- long_desde_abajo

Fuente de rango:
- Binance klines (por defecto 1H, 48 velas ~ 2 días) para obtener high/low reciente.

Salida:
- dict con rango, targets y explicación
- formatear_bloque_objetivo_altcoin(...) para imprimir en CMD

Todo en castellano.
"""

import time
import requests
from dataclasses import dataclass
from typing import Optional, Tuple, Dict, Any


# -----------------------------
# Binance endpoints
# -----------------------------
BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"


# -----------------------------
# Config
# -----------------------------
@dataclass
class ObjetivoAltcoinConfig:
    # Rango reciente para calcular high/low
    intervalo_rango: str = "1h"
    velas_rango: int = 48  # 48 velas de 1H ≈ 2 días

    # Fracción del rango a capturar (cobro corto)
    # Ejemplo rango 98-92 = 6. Capturar 0.33 del rango = 2 → 98→96 / 92→94
    fraccion_rango_cobro: float = 0.33

    # Seguridad adicional:
    # evita poner target demasiado cerca del extremo opuesto si el rango se estrecha
    # (mínimo movimiento objetivo en porcentaje desde el precio actual)
    min_mov_pct: float = 0.60  # mínimo 0.60% de recorrido para que tenga sentido

    # evita targets absurdos si hay velas raras
    max_spread_pct: float = 30.0  # si el rango supera 30% del precio, se considera raro

    # Timeout API
    timeout_sec: int = 7


# -----------------------------
# Helpers
# -----------------------------
def pedir_binance_klines(symbol: str, interval: str, limit: int, timeout_sec: int) -> Optional[Any]:
    try:
        r = requests.get(
            BINANCE_KLINES_URL,
            params={"symbol": symbol, "interval": interval, "limit": int(limit)},
            timeout=timeout_sec
        )
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


def calcular_rango_reciente(symbol: str, cfg: ObjetivoAltcoinConfig) -> Tuple[Optional[float], Optional[float], str]:
    """
    Devuelve (low, high, motivo).
    """
    data = pedir_binance_klines(symbol, cfg.intervalo_rango, cfg.velas_rango, cfg.timeout_sec)
    if not data or not isinstance(data, list):
        return None, None, "No hay datos de velas para calcular rango."

    lows = []
    highs = []
    for k in data:
        # kline: [open_time, open, high, low, close, volume, ...]
        try:
            high = float(k[2])
            low = float(k[3])
            highs.append(high)
            lows.append(low)
        except Exception:
            continue

    if not highs or not lows:
        return None, None, "Velas inválidas: no se pudo calcular high/low."

    low_r = min(lows)
    high_r = max(highs)

    if low_r <= 0 or high_r <= 0 or high_r <= low_r:
        return None, None, "Rango inválido (high <= low)."

    return low_r, high_r, "OK"


def _pct(a: float, b: float) -> float:
    # % cambio de a -> b
    if a == 0:
        return 0.0
    return (b - a) / a * 100.0


def calcular_objetivos_prudentes(
    symbol: str,
    precio_actual: float,
    low_r: float,
    high_r: float,
    cfg: ObjetivoAltcoinConfig
) -> Dict[str, Any]:
    """
    Calcula:
    - objetivo_short_desde_arriba  (cobro prudente)
    - objetivo_long_desde_abajo    (cobro prudente)

    Nota: No decide entrada. Solo da targets recomendados para cobro corto.
    """
    rango = high_r - low_r
    mid = low_r + (rango / 2.0)

    # Validaciones de sanidad
    spread_pct = abs(_pct(precio_actual, high_r) - _pct(precio_actual, low_r))
    if spread_pct > cfg.max_spread_pct:
        return {
            "ok": False,
            "symbol": symbol,
            "precio": precio_actual,
            "low": low_r,
            "high": high_r,
            "motivo": f"Rango demasiado grande ({spread_pct:.1f}%). Evito targets raros.",
        }

    # Movimiento objetivo "corto" basado en fracción de rango
    mov_obj = rango * float(cfg.fraccion_rango_cobro)

    # Targets base (idea Javi):
    # - Si estás arriba (zona alta) y haces short: cobra antes del fondo → target = high - mov_obj
    # - Si estás abajo (zona baja) y haces long: cobra antes del techo → target = low + mov_obj
    target_short = high_r - mov_obj
    target_long = low_r + mov_obj

    # Asegurar que los targets estén dentro del rango
    target_short = max(low_r, min(high_r, target_short))
    target_long = max(low_r, min(high_r, target_long))

    # Validar que el movimiento sea mínimo
    mov_short_pct = abs(_pct(precio_actual, target_short))
    mov_long_pct = abs(_pct(precio_actual, target_long))

    # Si el target queda demasiado cerca del precio (rango estrecho), ajustamos a mínimo
    # Nota: ajustamos SIN salirse del rango.
    if mov_short_pct < cfg.min_mov_pct:
        # para short: necesitamos target más alejado hacia abajo
        target_short_min = precio_actual * (1.0 - cfg.min_mov_pct / 100.0)
        target_short = max(low_r, min(high_r, target_short_min))
        mov_short_pct = abs(_pct(precio_actual, target_short))

    if mov_long_pct < cfg.min_mov_pct:
        # para long: necesitamos target más alejado hacia arriba
        target_long_min = precio_actual * (1.0 + cfg.min_mov_pct / 100.0)
        target_long = max(low_r, min(high_r, target_long_min))
        mov_long_pct = abs(_pct(precio_actual, target_long))

    # Zona actual (solo informativo)
    zona = "MEDIA"
    if precio_actual >= mid + (rango * 0.15):
        zona = "ALTA"
    elif precio_actual <= mid - (rango * 0.15):
        zona = "BAJA"

    return {
        "ok": True,
        "symbol": symbol,
        "precio": float(precio_actual),
        "low": float(low_r),
        "high": float(high_r),
        "mid": float(mid),
        "rango": float(rango),
        "zona": zona,

        "objetivo_short_desde_arriba": float(target_short),
        "mov_short_pct_estimado": float(mov_short_pct),

        "objetivo_long_desde_abajo": float(target_long),
        "mov_long_pct_estimado": float(mov_long_pct),

        "fraccion_rango_cobro": float(cfg.fraccion_rango_cobro),
        "nota": "Targets prudentes: NO buscar rango completo en altcoins. Cobro corto y seguro.",
    }


def obtener_objetivos_altcoin(symbol: str, precio_actual: float, cfg: Optional[ObjetivoAltcoinConfig] = None) -> Dict[str, Any]:
    """
    Función principal:
    - calcula rango reciente con Binance
    - devuelve objetivos prudentes
    """
    if cfg is None:
        cfg = ObjetivoAltcoinConfig()

    low_r, high_r, motivo = calcular_rango_reciente(symbol, cfg)
    if low_r is None or high_r is None:
        return {
            "ok": False,
            "symbol": symbol,
            "precio": precio_actual,
            "motivo": motivo
        }

    return calcular_objetivos_prudentes(symbol, precio_actual, low_r, high_r, cfg)


# -----------------------------
# Bloque visual para CMD
# -----------------------------
def formatear_bloque_objetivo_altcoin(info: Dict[str, Any]) -> str:
    """
    Devuelve un bloque muy claro para imprimir en el motor / lobo.
    """
    if not isinstance(info, dict) or not info.get("ok"):
        sym = (info or {}).get("symbol", "?")
        motivo = (info or {}).get("motivo", "Sin datos.")
        return (
            "--------------------------------------------------\n"
            "🐺 OBJETIVO ALTCOIN (PRUDENTE)\n"
            f"ACTIVO: {sym}\n"
            f"Estado: SIN OBJETIVO (motivo: {motivo})\n"
            "--------------------------------------------------"
        )

    sym = info.get("symbol", "")
    precio = float(info.get("precio", 0.0))
    low_r = float(info.get("low", 0.0))
    high_r = float(info.get("high", 0.0))
    zona = info.get("zona", "MEDIA")

    t_short = float(info.get("objetivo_short_desde_arriba", precio))
    p_short = float(info.get("mov_short_pct_estimado", 0.0))

    t_long = float(info.get("objetivo_long_desde_abajo", precio))
    p_long = float(info.get("mov_long_pct_estimado", 0.0))

    return (
        "--------------------------------------------------\n"
        "🐺🎯 OBJETIVO ALTCOIN — COBRO CORTO (ESTILO JAVI)\n"
        f"ACTIVO: {sym}\n"
        f"PRECIO: {precio:.6f}\n"
        f"RANGO  : {low_r:.6f} ↔ {high_r:.6f}   (zona actual: {zona})\n"
        "--------------------------------------------------\n"
        "SI ESTÁS ARRIBA (zona alta) y haces SHORT:\n"
        f"➡️  COBRO PRUDENTE: {t_short:.6f}   (~{p_short:.2f}%)\n"
        "--------------------------------------------------\n"
        "SI ESTÁS ABAJO (zona baja) y haces LONG:\n"
        f"➡️  COBRO PRUDENTE: {t_long:.6f}   (~{p_long:.2f}%)\n"
        "--------------------------------------------------\n"
        "Regla: en ALTCOINS no buscar el rango completo. Cobro corto y seguro.\n"
        "--------------------------------------------------"
    )


# -----------------------------
# Test local opcional (solo para comprobar)
# -----------------------------
if __name__ == "__main__":
    # Ejemplo rápido manual:
    # Cambia symbol/precio si quieres probar sin integrarlo al motor.
    symbol = "SOLUSDT"
    precio = 89.10
    cfg = ObjetivoAltcoinConfig()
    info = obtener_objetivos_altcoin(symbol, precio, cfg)
    print(formatear_bloque_objetivo_altcoin(info))
    time.sleep(1)