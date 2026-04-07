# main.py
# Shirly Trade Intelligent — v3.2.0 modular (PC)
# Integración definitiva: RADAR multi-activo -> main
# Disciplina: pocas alertas, alta calidad, sin ruido.

from __future__ import annotations

import time
import traceback
from typing import List, Tuple

from config import (
    BOT_LOOP_SLEEP_SEC,
    RADAR_ENABLED,
    RADAR_INTERVAL_SEC,
    RADAR_LOOKBACK_MINUTES,
    RADAR_MIN_MOVE_PCT,
    RADAR_MAX_CANDIDATES,
    RADAR_PER_SYMBOL_COOLDOWN_SEC,
)

from utils import log_info, log_warn, log_error

from market_radar import MarketRadar, RadarConfig


# ------------------------------------------------------------
# >>> PUENTES (NO ROMPER TU SISTEMA)
# ------------------------------------------------------------

def build_binance_client():
    """
    Devuelve tu cliente real (ya funcionando en tu proyecto).
    Debe tener como mínimo:
      - get_all_tickers()
    Opcional:
      - get_24h_tickers()
    """
    # ✅ AQUÍ PEGAS TU CLIENTE REAL
    # Ejemplo típico:
    # from binance.client import Client
    # return Client(API_KEY, API_SECRET)

    raise NotImplementedError("Pega aquí tu build_binance_client() real.")


def analyze_and_maybe_alert(symbol: str) -> None:
    """
    TU pipeline actual:
      - descarga velas / indicadores
      - aplica disciplina 2%
      - decide si alerta
      - envía alerta
    """
    # ✅ AQUÍ PEGAS TU ANÁLISIS REAL
    # Ejemplo:
    # from analyzer import analyze_symbol
    # analyze_symbol(symbol)

    raise NotImplementedError("Pega aquí tu analyze_and_maybe_alert(symbol) real.")


# ------------------------------------------------------------
# Radar init
# ------------------------------------------------------------

def build_radar(client) -> MarketRadar:
    cfg = RadarConfig(
        symbols_file="binance_spot_symbols.txt",
        lookback_minutes=RADAR_LOOKBACK_MINUTES,
        min_move_pct=RADAR_MIN_MOVE_PCT,
        max_candidates=RADAR_MAX_CANDIDATES,
        per_symbol_cooldown_sec=RADAR_PER_SYMBOL_COOLDOWN_SEC,
        radar_interval_sec=RADAR_INTERVAL_SEC,
        require_volume_filter=False,   # OFF por defecto (disciplina simple)
        min_quote_volume=50_000.0,
    )
    return MarketRadar(client=client, cfg=cfg)


# ------------------------------------------------------------
# Main loop
# ------------------------------------------------------------

def main():
    log_info("Shirly Trade Intelligent v3.2.0 — MAIN iniciado")

    client = build_binance_client()
    radar = build_radar(client)

    last_candidates: List[Tuple[str, float]] = []

    while True:
        try:
            # 1) RADAR (cada X minutos)
            if RADAR_ENABLED and radar.should_run():
                log_info("RADAR: ejecutando escaneo multi-activo...")
                candidates = radar.run()  # [(symbol, move_abs_pct), ...]

                if not candidates:
                    last_candidates = []
                    log_info("RADAR: mercado sin intención clara -> Shirly observa (sin análisis/alertas).")
                else:
                    last_candidates = candidates
                    texto = ", ".join([f"{s} ({m:.2f}%)" for s, m in candidates])
                    log_info(f"RADAR: candidatos vivos -> {texto}")

            # 2) DISCIPLINA: si no hay candidatos, NO analizamos nada
            if not last_candidates:
                time.sleep(BOT_LOOP_SLEEP_SEC)
                continue

            # 3) Analizar SOLO candidatos vivos
            for symbol, move_abs in last_candidates:
                try:
                    log_info(f"ANÁLISIS: {symbol} (radar {move_abs:.2f}%)")
                    analyze_and_maybe_alert(symbol)
                except Exception as e:
                    log_warn(f"ANÁLISIS: error en {symbol}: {e}")

                # micro-pausa para no saturar API
                time.sleep(0.25)

            time.sleep(BOT_LOOP_SLEEP_SEC)

        except KeyboardInterrupt:
            log_warn("MAIN: parada manual (Ctrl+C).")
            break
        except Exception as e:
            log_error(f"MAIN: error inesperado: {e}")
            log_error(traceback.format_exc())
            time.sleep(3)


if __name__ == "__main__":
    main()