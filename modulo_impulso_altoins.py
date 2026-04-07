# -*- coding: utf-8 -*-
"""
modulo_impulso_altcoins.py — SHIRLY TRADING INTELLIGENCE
--------------------------------------------------------
Objetivo (modo seguro):
- Detectar impulsos rápidos en ALTCOINS (tipo +1.2% en ~5 minutos)
- SOLO cuando BTC está en RANGO/LATERAL (para evitar embotado)
- SOLO alerta (VIGILAR), no ejecuta nada.
- Anti-spam por memoria: no repite la misma señal si ya se avisó.

Integración pensada para el MOTOR:
- El motor le pasa:
  - lista de símbolos (USDT)
  - función get_klines(symbol, interval, limit)
  - memoria dict (mem)
  - estado BTC (sesgo suave): "RANGO" / "OSO" / "TORO"
"""

from datetime import datetime
import time

# Clave base memoria (no chocar con otras)
MEM_KEY_BASE = "impulso_altcoins_last"


def _ts():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _pct(a, b):
    try:
        if a is None or b is None:
            return None
        a = float(a)
        b = float(b)
        if a == 0:
            return None
        return (b - a) / a * 100.0
    except Exception:
        return None


class ImpulsoAltcoinsConfig:
    def __init__(
        self,
        umbral_pct_5m=1.20,          # % mínimo en ~5m para considerarlo “impulso”
        ventana_klines=6,            # 6 velas 1m ≈ 5 minutos de cambio
        cooldown_min=20,             # minutos sin repetir señal por símbolo si el pct no mejora
        max_alertas_por_ciclo=3,     # para no spamear
        debug=False
    ):
        self.umbral_pct_5m = float(umbral_pct_5m)
        self.ventana_klines = int(ventana_klines)
        self.cooldown_min = int(cooldown_min)
        self.max_alertas_por_ciclo = int(max_alertas_por_ciclo)
        self.debug = bool(debug)


def detectar_impulso_altcoins(
    symbols,
    sesgo_btc_suave,
    get_klines_func,
    mem,
    cfg=None
):
    """
    Devuelve lista de eventos:
      [("IMPULSO_ALTCOIN", {"symbol":..., "pct_5m":..., "precio_ini":..., "precio_fin":...}), ...]

    Reglas:
    - Solo trabaja si sesgo_btc_suave == "RANGO"
    - Usa klines 1m para medir % en ~5m
    - Anti-spam por símbolo con cooldown
    """
    if cfg is None:
        cfg = ImpulsoAltcoinsConfig()

    if not isinstance(mem, dict):
        mem = {}

    sesgo = str(sesgo_btc_suave).strip().upper()

    # Solo cuando BTC está lateral
    if sesgo != "RANGO":
        return []

    if not symbols:
        return []

    ahora = time.time()
    eventos = []
    ranking = []

    for sym in symbols:
        try:
            kl = get_klines_func(sym, "1m", cfg.ventana_klines)
            if not kl or len(kl) < 2:
                continue

            # klines del motor son [{"close": float}, ...]
            p0 = kl[0].get("close", None)
            p1 = kl[-1].get("close", None)
            pct = _pct(p0, p1)
            if pct is None:
                continue

            if pct >= cfg.umbral_pct_5m:
                ranking.append((pct, sym, p0, p1))
        except Exception:
            continue

    if not ranking:
        return []

    ranking.sort(reverse=True, key=lambda x: x[0])

    # Limitar alertas por ciclo
    ranking = ranking[: cfg.max_alertas_por_ciclo]

    for pct, sym, p0, p1 in ranking:
        key = f"{MEM_KEY_BASE}:{sym}"
        last = mem.get(key, {})

        last_ts = float(last.get("ts", 0.0)) if isinstance(last, dict) else 0.0
        last_pct = float(last.get("pct", 0.0)) if isinstance(last, dict) else 0.0

        # Cooldown: solo repetimos si:
        # - pasó el cooldown, o
        # - el impulso es claramente mayor que el último (mejora)
        cooldown_ok = (ahora - last_ts) >= (cfg.cooldown_min * 60)
        mejora_clara = pct >= (last_pct + 0.30)  # mejora mínima 0.30%

        if (not cooldown_ok) and (not mejora_clara):
            continue

        mem[key] = {"ts": ahora, "pct": pct}

        eventos.append((
            "IMPULSO_ALTCOIN",
            {
                "symbol": sym,
                "pct_5m": round(float(pct), 2),
                "precio_ini": float(p0) if p0 is not None else None,
                "precio_fin": float(p1) if p1 is not None else None,
                "nota": "BTC lateral (RANGO) → posible rotación a altcoins. VIGILAR consolidación, NO perseguir vela."
            }
        ))

    return eventos