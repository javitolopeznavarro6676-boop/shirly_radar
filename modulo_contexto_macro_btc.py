# -*- coding: utf-8 -*-
"""
modulo_contexto_macro_btc.py — SHIRLY TRADING INTELLIGENCE (MODO TEST)

Objetivo:
- Leer BTCUSDC (Binance Spot) en 1D y 4H
- Determinar contexto macro: TORO / OSO / RANGO
- Determinar semáforo macro: VERDE / AMARILLO / ROJO
- Activar bloqueo_macro si hay OSO FUERTE
- Guardar en shirly_memoria.json
- Anti-spam + latido visible para test

IMPORTANTE:
- Módulo independiente (CMD aparte)
- NO toca Matrix ni motor existente
"""

import json
import os
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import requests


# =========================
# CONFIGURACIÓN
# =========================
SYMBOL = "BTCUSDC"  # Binance Spot (según tu regla del proyecto)
BASE_URL = "https://api.binance.com"

MEMORIA_PATH = "shirly_memoria.json"

POLL_SEC = 20  # cada cuánto refresca
LATIDO_CADA_SEC = 300  # imprime un “sigo vivo” cada X segundos aunque no cambie nada

# Ventanas de datos
D1_LIMIT = 365   # 1 año aproximado
H4_LIMIT = 360   # ~60 días (360 velas de 4H = 1440h = 60 días)

# Medias
SMA_CORTA = 50
SMA_LARGA = 200

# Umbrales “modo niño”
DRAWDOWN_OSO = -0.20      # desde máximo anual: -20% ya es oso
DRAWDOWN_OSO_FUERTE = -0.35  # -35% o peor = oso fuerte (bloqueo)

# =========================
# UTILIDADES TIEMPO
# =========================
def ahora_str() -> str:
    # Usa la hora local del PC (España si tu Windows está en España)
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# =========================
# MEMORIA (JSON)
# =========================
def cargar_memoria(path: str) -> Dict[str, Any]:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            txt = f.read().strip()
            if not txt:
                return {}
            return json.loads(txt)
    except Exception:
        # Si está corrupto o a medias, no rompemos nada: arrancamos vacío
        return {}


def guardar_memoria(path: str, data: Dict[str, Any]) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def get_nested(d: Dict[str, Any], keys: List[str], default=None):
    cur = d
    for k in keys:
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


def set_nested(d: Dict[str, Any], keys: List[str], value: Any) -> None:
    cur = d
    for k in keys[:-1]:
        if k not in cur or not isinstance(cur[k], dict):
            cur[k] = {}
        cur = cur[k]
    cur[keys[-1]] = value


# =========================
# BINANCE (KLINES)
# =========================
def fetch_klines(symbol: str, interval: str, limit: int) -> Optional[List[List[Any]]]:
    """
    Devuelve klines como lista:
    [
      [ open_time, open, high, low, close, volume, close_time, ... ],
      ...
    ]
    """
    url = f"{BASE_URL}/api/v3/klines"
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    try:
        r = requests.get(url, params=params, timeout=10)
        if r.status_code != 200:
            return None
        return r.json()
    except Exception:
        return None


def parse_hlc(klines: List[List[Any]]) -> Tuple[List[float], List[float], List[float]]:
    highs, lows, closes = [], [], []
    for k in klines:
        # k[2]=high, k[3]=low, k[4]=close
        highs.append(float(k[2]))
        lows.append(float(k[3]))
        closes.append(float(k[4]))
    return highs, lows, closes


# =========================
# INDICADORES SIMPLES
# =========================
def sma(values: List[float], period: int) -> Optional[float]:
    if len(values) < period:
        return None
    return sum(values[-period:]) / float(period)


def drawdown_from_peak(current: float, peak: float) -> float:
    if peak <= 0:
        return 0.0
    return (current - peak) / peak


def estructura_simple_4h(closes_4h: List[float]) -> str:
    """
    Estructura “modo niño”:
    - Si en las últimas 60 velas (10 días) la pendiente es negativa y además
      el cierre actual está por debajo del cierre de hace 60 velas → “BAJISTA”
    - Si al revés → “ALCISTA”
    - Si no está claro → “LATERAL”

    Esto no es “perfecto institucional”, pero para el CLIMA sirve y es estable.
    """
    n = 60
    if len(closes_4h) < n + 1:
        return "LATERAL"

    inicio = closes_4h[-(n + 1)]
    fin = closes_4h[-1]

    # “pendiente” simple
    if fin < inicio * 0.985:  # -1.5% o más en 10 días
        return "BAJISTA"
    if fin > inicio * 1.015:  # +1.5% o más
        return "ALCISTA"
    return "LATERAL"


def decidir_contexto(
    precio_actual: float,
    peak_1d: float,
    dd_1d: float,
    sma50_1d: Optional[float],
    sma200_1d: Optional[float],
    estructura_4h: str
) -> Tuple[str, str, bool, str]:
    """
    Devuelve:
    - contexto: TORO/OSO/RANGO
    - semaforo: VERDE/AMARILLO/ROJO
    - bloqueo_macro: bool
    - motivo_corto: str
    """

    # Si no hay SMA200, nos apoyamos más en drawdown + estructura 4H
    tiene_smas = (sma50_1d is not None and sma200_1d is not None)

    # Base por drawdown (muy robusto)
    oso_por_dd = dd_1d <= DRAWDOWN_OSO
    oso_fuerte_por_dd = dd_1d <= DRAWDOWN_OSO_FUERTE

    # Base por medias (si existen)
    oso_por_smas = False
    toro_por_smas = False
    if tiene_smas:
        oso_por_smas = (precio_actual < sma200_1d and sma50_1d < sma200_1d)
        toro_por_smas = (precio_actual > sma200_1d and sma50_1d > sma200_1d)

    # Base por estructura 4H
    oso_por_estructura = (estructura_4h == "BAJISTA")
    toro_por_estructura = (estructura_4h == "ALCISTA")

    # Decisión final “clima”
    if (oso_por_dd and oso_por_estructura) or (oso_por_smas and oso_por_dd):
        contexto = "OSO"
    elif (toro_por_smas and toro_por_estructura and dd_1d > -0.15):
        contexto = "TORO"
    else:
        contexto = "RANGO"

    # Semáforo + bloqueo
    if contexto == "OSO":
        if oso_fuerte_por_dd:
            semaforo = "ROJO"
            bloqueo = True
            motivo = f"OSO fuerte: caída {dd_1d*100:.1f}% desde máximo 1D"
        else:
            semaforo = "AMARILLO"
            bloqueo = False
            motivo = f"OSO: caída {dd_1d*100:.1f}% + estructura 4H bajista"
    elif contexto == "TORO":
        semaforo = "VERDE"
        bloqueo = False
        motivo = "TORO: precio y medias apuntan arriba + estructura 4H alcista"
    else:
        semaforo = "AMARILLO"
        bloqueo = False
        motivo = "RANGO: sin dirección clara (mejor prudencia)"

    # Extra: si falta SMA200, explica eso
    if not tiene_smas:
        motivo += " | (SMA200 no disponible, decisión basada en drawdown + 4H)"

    return contexto, semaforo, bloqueo, motivo


# =========================
# MAIN LOOP
# =========================
def main() -> None:
    print("🧠 MÓDULO CONTEXTO MACRO BTC — INICIADO")
    print(f"⏱️ Hora local: {ahora_str()}")
    print(f"📌 Símbolo: {SYMBOL} | 1D+4H | TEST activo (con semáforo y bloqueo)")
    print("-" * 60)

    ultimo_hash_cambio = None
    ultimo_latido = 0

    while True:
        t0 = time.time()

        # 1) Traer datos
        k1d = fetch_klines(SYMBOL, "1d", D1_LIMIT)
        k4h = fetch_klines(SYMBOL, "4h", H4_LIMIT)

        if not k1d or not k4h:
            print(f"⚠️ [{ahora_str()}] No pude leer Binance (reintento en {POLL_SEC}s).")
            time.sleep(POLL_SEC)
            continue

        highs_1d, lows_1d, closes_1d = parse_hlc(k1d)
        highs_4h, lows_4h, closes_4h = parse_hlc(k4h)

        precio_actual = closes_4h[-1]
        peak_1d = max(highs_1d) if highs_1d else precio_actual
        min_1d = min(lows_1d) if lows_1d else precio_actual

        max_4h = max(highs_4h) if highs_4h else precio_actual
        min_4h = min(lows_4h) if lows_4h else precio_actual

        dd_1d = drawdown_from_peak(precio_actual, peak_1d)

        sma50_1d = sma(closes_1d, SMA_CORTA)
        sma200_1d = sma(closes_1d, SMA_LARGA)

        estr_4h = estructura_simple_4h(closes_4h)

        # 2) Decidir clima
        contexto, semaforo, bloqueo, motivo = decidir_contexto(
            precio_actual=precio_actual,
            peak_1d=peak_1d,
            dd_1d=dd_1d,
            sma50_1d=sma50_1d,
            sma200_1d=sma200_1d,
            estructura_4h=estr_4h
        )

        payload = {
            "ts": ahora_str(),
            "symbol": SYMBOL,
            "precio_actual": round(precio_actual, 2),
            "contexto_macro": contexto,             # TORO/OSO/RANGO
            "semaforo_macro": semaforo,             # VERDE/AMARILLO/ROJO
            "bloqueo_macro": bool(bloqueo),         # True/False
            "motivo": motivo,
            "drawdown_1d_pct": round(dd_1d * 100.0, 2),
            "max_1d": round(peak_1d, 2),
            "min_1d": round(min_1d, 2),
            "max_4h": round(max_4h, 2),
            "min_4h": round(min_4h, 2),
            "sma50_1d": round(sma50_1d, 2) if sma50_1d is not None else None,
            "sma200_1d": round(sma200_1d, 2) if sma200_1d is not None else None,
            "estructura_4h": estr_4h
        }

        # 3) Guardar en memoria
        mem = cargar_memoria(MEMORIA_PATH)

        # guardamos en un bloque claro
        set_nested(mem, ["macro", "btc"], payload)

        # 4) Anti-spam: imprimimos solo si cambia lo importante
        clave_cambio = (
            payload["contexto_macro"],
            payload["semaforo_macro"],
            payload["bloqueo_macro"],
            payload["estructura_4h"]
        )
        hash_cambio = str(clave_cambio)

        if ultimo_hash_cambio is None or hash_cambio != ultimo_hash_cambio:
            print(f"📌 [{payload['ts']}] CONTEXTO MACRO BTC: {payload['contexto_macro']} | "
                  f"Semáforo: {payload['semaforo_macro']} | Bloqueo: {payload['bloqueo_macro']}")
            print(f"    Precio: {payload['precio_actual']} | DD(1D): {payload['drawdown_1d_pct']}% | "
                  f"Estructura 4H: {payload['estructura_4h']}")
            print(f"    Motivo: {payload['motivo']}")
            print("-" * 60)
            ultimo_hash_cambio = hash_cambio

        # 5) Latido visible en test (para que no sea “fantasma”)
        now = int(time.time())
        if now - ultimo_latido >= LATIDO_CADA_SEC:
            print(f"💓 [{ahora_str()}] MACRO vivo | {contexto} {semaforo} | Precio {round(precio_actual,2)}")
            ultimo_latido = now

        # Guardamos siempre (pero sin romper)
        try:
            guardar_memoria(MEMORIA_PATH, mem)
        except Exception:
            print(f"⚠️ [{ahora_str()}] No pude guardar memoria (archivo ocupado). Reintento en ciclo.")

        # Dormir
        dt = time.time() - t0
        sleep_left = max(1, int(POLL_SEC - dt))
        time.sleep(sleep_left)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n🛑 MÓDULO CONTEXTO MACRO BTC — DETENIDO (Ctrl+C)")