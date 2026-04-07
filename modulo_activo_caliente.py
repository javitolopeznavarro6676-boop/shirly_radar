# -*- coding: utf-8 -*-
"""
MODULO ACTIVO CALIENTE — SHIRLY TRADING INTELLIGENCE
----------------------------------------------------
Regla Operador Maestro:
- BTC (maestro): |% diario| >= 2.0  -> alerta
- Altcoins:      |% diario| >= 4.0  -> alerta

Detecta SUBIDAS y BAJADAS (usa abs(pct)).
Mira TOP y también BOTTOM (para detectar dumps fuertes).
Anti-spam por activo con cooldown.

NOTA:
- Este módulo NO opera. Solo genera EVENTOS.
"""

import time
from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Any, Optional, Set


@dataclass
class ActivoCalienteConfig:
    # Umbrales por tipo
    umbral_pct_btc: float = 2.0
    umbral_pct_alt: float = 4.0

    # Qué símbolos se consideran BTC/maestro
    btc_symbols: Set[str] = field(default_factory=lambda: {"BTCUSDC", "BTCUSDT"})

    # Control de spam
    max_alertas_por_ciclo: int = 3
    cooldown_min: int = 30

    # Para no perder BAJADAS: mirar TOP y BOTTOM
    solo_top_n: int = 10
    solo_bottom_n: int = 10

    debug: bool = False


MEM_KEY_BASE = "activo_caliente_last_emit_ts"


def _now_ts() -> float:
    return time.time()


def _mem_key(symbol: str) -> str:
    return f"{MEM_KEY_BASE}:{str(symbol).upper()}"


def _es_btc(symbol: str, cfg: ActivoCalienteConfig) -> bool:
    sym = str(symbol).upper()
    return sym in set(s.upper() for s in cfg.btc_symbols)


def _umbral_para_symbol(symbol: str, cfg: ActivoCalienteConfig) -> float:
    return float(cfg.umbral_pct_btc) if _es_btc(symbol, cfg) else float(cfg.umbral_pct_alt)


def detectar_activos_calientes(
    ranking_pct: List[Tuple[str, Optional[float], Optional[float]]],
    mem: Dict[str, Any],
    cfg: ActivoCalienteConfig
) -> List[Tuple[str, Dict[str, Any]]]:
    """
    ranking_pct: [(symbol, precio, pct_diario)]  pct puede ser negativo

    Devuelve:
      [("ACTIVO_CALIENTE", {"symbol":..., "pct":..., "precio":..., "umbral":..., "direccion":...}), ...]
    """
    if not isinstance(mem, dict):
        mem = {}

    if not ranking_pct:
        return []

    cooldown_sec = int(cfg.cooldown_min) * 60

    top_n = max(1, int(cfg.solo_top_n))
    bottom_n = max(1, int(cfg.solo_bottom_n))

    top_slice = ranking_pct[:top_n]
    bottom_slice = ranking_pct[-bottom_n:] if len(ranking_pct) > 0 else []

    # unir sin duplicar símbolo
    vistos = set()
    candidatos: List[Tuple[str, Optional[float], float]] = []
    for sym, precio, pct in (top_slice + bottom_slice):
        try:
            if sym is None or pct is None:
                continue
            sym_u = str(sym).upper()
            if sym_u in vistos:
                continue
            vistos.add(sym_u)
            candidatos.append((sym_u, precio, float(pct)))
        except Exception:
            continue

    if not candidatos:
        return []

    eventos: List[Tuple[str, Dict[str, Any]]] = []
    ahora = _now_ts()

    for sym, precio, pct in candidatos:
        umbral = _umbral_para_symbol(sym, cfg)

        # regla: movimiento absoluto
        if abs(float(pct)) < float(umbral):
            continue

        k = _mem_key(sym)
        last_ts = mem.get(k, 0)

        # anti-spam
        try:
            if last_ts and (ahora - float(last_ts) < cooldown_sec):
                if cfg.debug:
                    eventos.append(("DEBUG_SKIP", {"symbol": sym, "reason": "COOLDOWN"}))
                continue
        except Exception:
            pass

        direccion = "SUBIDA" if float(pct) >= 0 else "BAJADA"

        data = {
            "symbol": sym,
            "pct": float(pct),
            "precio": precio,
            "umbral": float(umbral),
            "direccion": direccion
        }

        eventos.append(("ACTIVO_CALIENTE", data))
        mem[k] = ahora

        if len([e for e in eventos if e[0] == "ACTIVO_CALIENTE"]) >= int(cfg.max_alertas_por_ciclo):
            break

    return eventos


def formatear_bloque_activo_caliente(
    symbol: str,
    pct: float,
    umbral: Optional[float] = None,
    direccion: Optional[str] = None
) -> str:
    """
    COMPATIBLE con tu motor actual:
    - Antes: formatear_bloque_activo_caliente(sym, pct)
    - Ahora: permite también umbral y direccion si se los pasas.
    """
    sym = str(symbol).upper()
    pct_f = float(pct)
    pct_txt = f"{pct_f:+.2f}%"

    if direccion is None:
        direccion = "SUBIDA" if pct_f >= 0 else "BAJADA"
    direc = str(direccion).upper()

    if umbral is None:
        umbral_txt = "BTC=2% / ALT=4%"
    else:
        umbral_txt = f"|%| ≥ {abs(float(umbral)):.2f}% (BTC=2% / ALT=4%)"

    cab = "🐺🔥🐺🔥🐺🔥🐺🔥🐺🔥🐺🔥🐺🔥🐺🔥🐺🔥🐺🔥"
    pie = "🔥🐺🔥🐺🔥🐺🔥🐺🔥🐺🔥🐺🔥🐺🔥🐺🔥🐺🔥🐺"

    lineas = [
        cab,
        "🐺🔥        OPORTUNIDAD DETECTADA (OREJITAS DE LOBO)        🔥🐺",
        f"🐺🔥  ACTIVO: {sym:<12}  MOVIMIENTO: {pct_txt:<9}  ({direc:<6})  🔥🐺",
        f"🐺🔥  REGLA:  {umbral_txt:<45} 🔥🐺",
        pie,
    ]
    return "\n".join(lineas)