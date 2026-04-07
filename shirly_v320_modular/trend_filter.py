# trend_filter.py
# Shirly Trade Intelligence v3.2.0 (modular)
# Regla: Lunes y Viernes = observar con prudencia (NO bloquear)
# Días grandes: Martes/Miércoles/Jueves
# Movimiento institucional: 20% desde HIGH/LOW del día

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Dict, Tuple


# =========================
# Reglas por día
# =========================
# 0=Lunes, 1=Martes, 2=Miércoles, 3=Jueves, 4=Viernes, 5=Sábado, 6=Domingo
INSTITUTIONAL_BIG_DAYS = {1, 2, 3}
OBSERVE_DAYS = {0, 4}

BASE_BIG_MOVE_PCT = 20.0
OBSERVE_DAY_THRESHOLD_MULTIPLIER = 1.20


# =========================
# Modelo salida
# =========================
@dataclass
class TrendFilterResult:
    allowed: bool
    reason: str
    move_pct: float
    direction: str
    day_type: str


# =========================
# Utilidades
# =========================
def _safe_now(now: Optional[datetime] = None) -> datetime:
    return now or datetime.now()

def _day_name_es(wd: int) -> str:
    return ["Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo"][wd]

def _day_type(wd: int) -> str:
    if wd in INSTITUTIONAL_BIG_DAYS: return "BIG"
    if wd in OBSERVE_DAYS: return "OBSERVE"
    return "NORMAL"

def _pct(a: float, b: float) -> float:
    if a == 0: return 0.0
    return ((b - a) / a) * 100.0


# =========================
# Filtro principal
# =========================
def trend_filter(
    symbol: str,
    day_high: float,
    day_low: float,
    current_price: float,
    now: Optional[datetime] = None,
    per_asset_big_move_pct: Optional[Dict[str, float]] = None,
) -> TrendFilterResult:

    now_dt = _safe_now(now)
    wd = now_dt.weekday()
    dn = _day_name_es(wd)
    dtype = _day_type(wd)

    # Umbral 20% configurable por activo
    big_move_pct = BASE_BIG_MOVE_PCT
    if per_asset_big_move_pct and symbol in per_asset_big_move_pct:
        big_move_pct = float(per_asset_big_move_pct[symbol])

    # Lunes/Viernes prudencia
    if dtype == "OBSERVE":
        big_move_pct *= OBSERVE_DAY_THRESHOLD_MULTIPLIER

    # Movimiento real institucional
    up_move = _pct(day_low, current_price)
    down_move = _pct(day_high, current_price)

    if abs(up_move) > abs(down_move):
        move_pct = up_move
        direction = "UP"
    else:
        move_pct = down_move
        direction = "DOWN"

    # Decisión
    if abs(move_pct) >= big_move_pct:
        return TrendFilterResult(
            allowed=True,
            reason=f"{dn}: movimiento institucional {direction}",
            move_pct=move_pct,
            direction=direction,
            day_type=dtype
        )

    return TrendFilterResult(
        allowed=False,
        reason=f"{dn}: sin movimiento institucional suficiente",
        move_pct=move_pct,
        direction=direction,
        day_type=dtype
    )


# =========================
# Score del día
# =========================
def institutional_day_score(now: Optional[datetime] = None) -> Tuple[int, str]:

    now_dt = _safe_now(now)
    wd = now_dt.weekday()
    dn = _day_name_es(wd)
    dtype = _day_type(wd)

    if dtype == "BIG":
        return 2, f"{dn}: día grande institucional"
    if dtype == "OBSERVE":
        return 0, f"{dn}: observar con prudencia"
    return 1, f"{dn}: día normal"