# ===============================================
# SHIRLY v320 — utils.py
# Funciones auxiliares globales del sistema
# ===============================================

from datetime import datetime
import urllib.request
import urllib.parse
import json
import time
from typing import Tuple, Optional


# ------------------------------
# TIEMPO
# ------------------------------
def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ------------------------------
# BINANCE — HELPERS HTTP
# ------------------------------
BINANCE_BASE_URL = "https://api.binance.com"


def _http_get_json(url: str, timeout: int = 8):
    """
    GET simple con urllib y respuesta JSON
    """
    with urllib.request.urlopen(url, timeout=timeout) as response:
        data = response.read().decode("utf-8")
    return json.loads(data)


def _build_url(path: str, params: dict) -> str:
    query = urllib.parse.urlencode(params)
    return f"{BINANCE_BASE_URL}{path}?{query}"


# ------------------------------
# NORMALIZAR SÍMBOLO (REGLA JAVI)
# TODO en USDT (incluido BTC)
# ------------------------------
def normalize_symbol(asset: str) -> str:
    a = asset.upper().strip()

    if a.endswith("USDT"):
        return a

    if a.endswith("USDC"):
        a = a.replace("USDC", "")

    if a.endswith("BUSD"):
        a = a.replace("BUSD", "")

    return f"{a}USDT"


# ------------------------------
# BINANCE — PRECIO SPOT
# ------------------------------
def obtener_precio_btc(simbolo: str = "BTCUSDT", timeout: int = 6) -> Optional[float]:
    """
    Obtiene el precio actual desde Binance Spot
    Devuelve float o None
    """
    try:
        simbolo = normalize_symbol(simbolo)  # asegura USDT
        url = _build_url("/api/v3/ticker/price", {"symbol": simbolo})
        obj = _http_get_json(url, timeout=timeout)
        precio_str = obj.get("price", None)
        if precio_str is None:
            return None
        return float(precio_str)
    except Exception:
        return None


# ------------------------------
# BINANCE — KLINES
# ------------------------------
def _get_klines(symbol: str, interval: str, limit: int = 1000, startTime: Optional[int] = None, timeout: int = 10):
    """
    Devuelve lista de klines. Cada kline:
    [
      openTime, open, high, low, close, volume,
      closeTime, quoteAssetVolume, trades, takerBuyBase, takerBuyQuote, ignore
    ]
    """
    symbol = normalize_symbol(symbol)
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    if startTime is not None:
        params["startTime"] = int(startTime)
    url = _build_url("/api/v3/klines", params)
    return _http_get_json(url, timeout=timeout)


def get_day_high_low_1d(symbol: str) -> Tuple[float, float]:
    """
    1 vela 1D (última). Devuelve (high, low).
    """
    k = _get_klines(symbol, "1d", limit=1)[0]
    high = float(k[2])
    low = float(k[3])
    return high, low


def get_intraday_high_low_1m(symbol: str) -> Tuple[float, float]:
    """
    Agrega velas 1m para obtener high/low intradía.
    1000 velas por llamada => hacemos 2 tandas para cubrir el día.
    """
    # Últimas 1000 velas 1m
    k1 = _get_klines(symbol, "1m", limit=1000)
    highs = [float(x[2]) for x in k1]
    lows = [float(x[3]) for x in k1]

    # Segunda tanda más atrás para cubrir el resto del día (si hace falta)
    first_open_time = int(k1[0][0])  # ms
    start_prev = first_open_time - (1000 * 60_000)  # 1000 minutos atrás
    k2 = _get_klines(symbol, "1m", limit=1000, startTime=start_prev)

    highs += [float(x[2]) for x in k2]
    lows += [float(x[3]) for x in k2]

    return max(highs), min(lows)


def get_day_high_low_combined(symbol: str) -> Tuple[float, float]:
    """
    Combina 1D + 1M:
    - Base institucional: 1D
    - Ajuste intradía: 1M agregando
    Devuelve (day_high, day_low)
    """
    d_high, d_low = get_day_high_low_1d(symbol)
    m_high, m_low = get_intraday_high_low_1m(symbol)
    day_high = max(d_high, m_high)
    day_low = min(d_low, m_low)
    return day_high, day_low