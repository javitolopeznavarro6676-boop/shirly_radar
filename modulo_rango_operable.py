# -*- coding: utf-8 -*-
"""
modulo_rango_operable.py — SHIRLY TRADING INTELLIGENCE

MODO PASIVO
Detecta rangos amplios operables sin ejecutar órdenes.

VERSIÓN MÁS FÁCIL (pero con disciplina):
- Más extremo real
- Menos velas necesarias
- Mecha mínima más pequeña
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple, Union

Candle = Union[Dict[str, float], Tuple[float, float, float, float], List[float]]

@dataclass
class RangoOperableConfig:
    rango_min_usd: float = 1500.0          # ✅ TEST: antes 2000.0
    extremo_pct: float = 0.20              # MÁS extremo (20%)
    zona_media_pct: float = 0.35
    usar_confirmacion_velas: bool = True
    velas_confirmacion_n: int = 2          # SOLO 2 velas ahora
    mecha_min_pct_rango: float = 0.01      # Mecha mínima 1%
    extremo_pct_sin_velas: float = 0.12
    debug: bool = True


def _parse_candle(c: Candle) -> Tuple[float, float, float, float]:
    if isinstance(c, dict):
        return float(c["open"]), float(c["high"]), float(c["low"]), float(c["close"])
    if isinstance(c, (list, tuple)) and len(c) >= 4:
        return float(c[0]), float(c[1]), float(c[2]), float(c[3])
    raise ValueError("Formato de vela inválido.")


def evaluar_rango_operable(
    hod: float,
    lod: float,
    precio_actual: float,
    macro_bias: str,
    velas_1m: Optional[List[Candle]] = None,
    cfg: Optional[RangoOperableConfig] = None
) -> Tuple[Optional[Tuple[str, str]], Dict[str, Any]]:

    cfg = cfg or RangoOperableConfig()
    info: Dict[str, Any] = {}

    macro_bias = (macro_bias or "").upper()

    if hod <= lod:
        return None, {"motivo": "Rango inválido."}

    rango = hod - lod

    if rango < cfg.rango_min_usd:
        return None, {"motivo": "Rango pequeño."}

    extremo_pct = cfg.extremo_pct

    techo_inicio = hod - (rango * extremo_pct)
    suelo_fin = lod + (rango * extremo_pct)

    centro = (hod + lod) / 2
    medio_half = (rango * cfg.zona_media_pct) / 2
    zona_media_min = centro - medio_half
    zona_media_max = centro + medio_half

    if zona_media_min <= precio_actual <= zona_media_max:
        return None, {"motivo": "Zona media."}

    en_techo = precio_actual >= techo_inicio
    en_suelo = precio_actual <= suelo_fin

    if not en_techo and not en_suelo:
        return None, {"motivo": "No está en extremos."}

    # CONFIRMACIÓN MÁS SIMPLE
    if cfg.usar_confirmacion_velas and velas_1m and len(velas_1m) >= cfg.velas_confirmacion_n:

        ultimas = velas_1m[-cfg.velas_confirmacion_n:]
        parsed = [_parse_candle(c) for c in ultimas]

        o_last, h_last, l_last, c_last = parsed[-1]
        mecha_min = rango * cfg.mecha_min_pct_rango

        mecha_sup = h_last - max(o_last, c_last)
        mecha_inf = min(o_last, c_last) - l_last

        if en_techo:
            if mecha_sup >= mecha_min and c_last < techo_inicio:
                if macro_bias in ("OSO", "RANGO"):
                    return ("RANGO_TECHO", "OSO"), {"ok": True}

        if en_suelo:
            if mecha_inf >= mecha_min and c_last > suelo_fin:
                if macro_bias in ("TORO", "RANGO"):
                    return ("RANGO_SUELO", "TORO"), {"ok": True}

        return None, {"motivo": "Sin confirmación."}

    else:
        # Sin velas → solo extremo fuerte
        if en_techo and macro_bias in ("OSO", "RANGO"):
            return ("RANGO_TECHO", "OSO"), {"ok": True}
        if en_suelo and macro_bias in ("TORO", "RANGO"):
            return ("RANGO_SUELO", "TORO"), {"ok": True}

    return None, {"motivo": "Sin señal."}


if __name__ == "__main__":
    cfg = RangoOperableConfig()
    hod = 100000
    lod = 97000
    precio = 99800
    macro = "OSO"
    velas = [
        {"open": 99700, "high": 99950, "low": 99650, "close": 99850},
        {"open": 99860, "high": 100000, "low": 99600, "close": 99500}
    ]

    senal, info = evaluar_rango_operable(hod, lod, precio, macro, velas, cfg)

    if senal:
        print("RANGO OPERABLE:", senal)
    else:
        print("SIN SEÑAL:", info.get("motivo"))