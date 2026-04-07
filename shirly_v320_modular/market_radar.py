# market_radar.py
# Shirly Trade Intelligent v3.2.0 modular — RADAR Multi-Activo
# Objetivo: detectar "candidatos vivos" del mercado y devolver una lista corta para análisis de calidad.

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

# ------------------------------------------------------------
# Config radar (ajustable)
# ------------------------------------------------------------

@dataclass
class RadarConfig:
    symbols_file: str = "binance_spot_symbols.txt"

    # Ventana de medición (minutos): compara precio actual vs precio hace X minutos
    lookback_minutes: int = 10

    # Umbral mínimo de movimiento % (disciplina Shirly: no ruido)
    min_move_pct: float = 2.0

    # Límite de candidatos que devolvemos (para no saturar main)
    max_candidates: int = 12

    # Cooldown por símbolo (segundos): si ya fue candidato/alertado, no repetir
    per_symbol_cooldown_sec: int = 20 * 60  # 20 min

    # Frecuencia mínima de ejecución del radar (segundos)
    radar_interval_sec: int = 5 * 60  # 5 min

    # Filtro de volumen (opcional): si tu cliente no trae quoteVolume, se ignora
    require_volume_filter: bool = False
    min_quote_volume: float = 50_000.0  # volumen mínimo en moneda de cotización (USDT/USDC)


# ------------------------------------------------------------
# Estado en memoria (para lookback y cooldown)
# ------------------------------------------------------------

@dataclass
class SymbolState:
    last_price: float
    ts: float


class MarketRadar:
    """
    Radar multi-activo: calcula movimiento % vs lookback y devuelve símbolos con intención real.
    """

    def __init__(self, client, cfg: Optional[RadarConfig] = None):
        """
        client: tu cliente Binance (o wrapper) con funciones:
            - get_all_tickers() -> lista[{symbol:str, price:str/float, ...}]
              (ideal) y opcionalmente get_24h_tickers() -> lista con quoteVolume
        """
        self.client = client
        self.cfg = cfg or RadarConfig()

        self._universe: List[str] = []
        self._price_memory: Dict[str, List[SymbolState]] = {}  # historial corto por símbolo
        self._cooldown: Dict[str, float] = {}  # símbolo -> timestamp fin cooldown
        self._last_run_ts: float = 0.0

        self._load_universe()

    # -----------------------------
    # Universe
    # -----------------------------

    def _load_universe(self) -> None:
        try:
            with open(self.cfg.symbols_file, "r", encoding="utf-8") as f:
                symbols = [line.strip() for line in f if line.strip()]
            self._universe = symbols
        except FileNotFoundError:
            self._universe = []
        except Exception:
            self._universe = []

    def reload_universe_if_needed(self) -> None:
        # Por si el fichero se regenera (tu sistema ya lo descarga)
        self._load_universe()

    # -----------------------------
    # Helpers
    # -----------------------------

    def _now(self) -> float:
        return time.time()

    def _in_cooldown(self, symbol: str) -> bool:
        until = self._cooldown.get(symbol)
        return bool(until and until > self._now())

    def _set_cooldown(self, symbol: str) -> None:
        self._cooldown[symbol] = self._now() + self.cfg.per_symbol_cooldown_sec

    def _push_price(self, symbol: str, price: float) -> None:
        arr = self._price_memory.setdefault(symbol, [])
        arr.append(SymbolState(last_price=price, ts=self._now()))

        # Limpiar historial viejo (mantener un poco más que lookback)
        cutoff = self._now() - (self.cfg.lookback_minutes * 60 * 2)
        while arr and arr[0].ts < cutoff:
            arr.pop(0)

    def _get_lookback_price(self, symbol: str) -> Optional[float]:
        """
        Devuelve el precio más cercano a (ahora - lookback_minutes).
        """
        arr = self._price_memory.get(symbol)
        if not arr:
            return None
        target_ts = self._now() - (self.cfg.lookback_minutes * 60)

        # Encontrar el punto más cercano por tiempo
        closest = min(arr, key=lambda x: abs(x.ts - target_ts))
        return closest.last_price if closest else None

    @staticmethod
    def _pct_change(now_price: float, then_price: float) -> float:
        if then_price <= 0:
            return 0.0
        return ((now_price - then_price) / then_price) * 100.0

    # -----------------------------
    # Data fetch
    # -----------------------------

    def _fetch_prices(self) -> Dict[str, float]:
        """
        Intenta obtener todos los tickers (rápido).
        Debe devolver dict symbol -> price (float).
        """
        out: Dict[str, float] = {}
        tickers = self.client.get_all_tickers()  # wrapper tuyo o binance client
        for t in tickers:
            sym = t.get("symbol")
            if not sym:
                continue
            if self._universe and sym not in self._universe:
                continue
            try:
                price = float(t.get("price"))
                out[sym] = price
            except Exception:
                continue
        return out

    def _fetch_quote_volumes_optional(self) -> Dict[str, float]:
        """
        Si existe método 24h tickers con quoteVolume, lo usamos.
        Si no, devolvemos dict vacío y el filtro de volumen se ignora.
        """
        out: Dict[str, float] = {}
        if not getattr(self.client, "get_24h_tickers", None):
            return out
        try:
            tickers = self.client.get_24h_tickers()
            for t in tickers:
                sym = t.get("symbol")
                if not sym:
                    continue
                if self._universe and sym not in self._universe:
                    continue
                qv = t.get("quoteVolume")
                if qv is None:
                    continue
                try:
                    out[sym] = float(qv)
                except Exception:
                    continue
        except Exception:
            return {}
        return out

    # -----------------------------
    # Public API
    # -----------------------------

    def should_run(self) -> bool:
        return (self._now() - self._last_run_ts) >= self.cfg.radar_interval_sec

    def run(self) -> List[Tuple[str, float]]:
        """
        Devuelve lista de (symbol, move_pct_abs) ordenada desc.
        """
        self._last_run_ts = self._now()

        self.reload_universe_if_needed()
        if not self._universe:
            return []

        prices = self._fetch_prices()
        if not prices:
            return []

        volumes = self._fetch_quote_volumes_optional() if self.cfg.require_volume_filter else {}

        candidates: List[Tuple[str, float]] = []

        for sym, now_price in prices.items():
            # Guardar precio actual
            self._push_price(sym, now_price)

            # Cooldown: no repetir
            if self._in_cooldown(sym):
                continue

            then_price = self._get_lookback_price(sym)
            if then_price is None:
                # Aún no hay historial suficiente
                continue

            move_pct = self._pct_change(now_price, then_price)
            move_abs = abs(move_pct)

            # Filtro principal: movimiento mínimo 2% (o el que tengas)
            if move_abs < self.cfg.min_move_pct:
                continue

            # Filtro opcional de volumen
            if self.cfg.require_volume_filter and volumes:
                qv = volumes.get(sym, 0.0)
                if qv < self.cfg.min_quote_volume:
                    continue

            candidates.append((sym, move_abs))

        # Ordenar por "intención" (mayor movimiento)
        candidates.sort(key=lambda x: x[1], reverse=True)

        # Recortar a top N
        candidates = candidates[: self.cfg.max_candidates]

        # Aplicar cooldown para que no vuelva a salir enseguida
        for sym, _ in candidates:
            self._set_cooldown(sym)

        return candidates