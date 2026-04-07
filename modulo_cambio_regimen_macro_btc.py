# -*- coding: utf-8 -*-
"""
modulo_cambio_regimen_macro_btc.py — SHIRLY TRADING INTELLIGENCE (MODO TEST)

Objetivo:
- Detectar CAMBIO DE RÉGIMEN REAL: OSO ↔ TORO (y opcionalmente entrada/salida de RANGO).
- NO bloquea trading. NO decide entradas/salidas intradía.
- Solo AVISA cuando el mercado cambia de estructura de verdad.
- Guarda eventos en shirly_memoria.json para que otros módulos lo lean.

Cómo funciona:
1) Lee el macro ya calculado desde shirly_memoria.json (macro/btc) si está fresco.
2) Si no existe o está viejo, recalcula desde Binance (BTCUSDC 1D+4H).
3) Calcula un "régimen candidato" (TORO/OSO/RANGO) usando:
   - SMA50 y SMA200 en 1D
   - estructura simple en 4H
   - drawdown 1D
4) Confirma el cambio por persistencia (N confirmaciones seguidas) para evitar ruido.
5) Imprime 🚨 solo cuando se confirma un cambio nuevo.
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
SYMBOL = "BTCUSDC"
BASE_URL = "https://api.binance.com"

MEMORIA_PATH = "shirly_memoria.json"

POLL_SEC = 30                # frecuencia de revisión
LATIDO_CADA_SEC = 300        # latido visible
MAX_EDAD_MACRO_SEC = 600     # si macro en memoria > 10 min, recalculamos

# Ventanas si hay que recalcular
D1_LIMIT = 365
H4_LIMIT = 360

SMA_CORTA = 50
SMA_LARGA = 200

# Umbrales “modo niño”
DRAWDOWN_OSO = -0.20         # -20% desde máximo anual ≈ contexto oso

# Confirmación anti-ruido
CONFIRMACIONES_REQUERIDAS = 3


# =========================
# TIEMPO
# =========================
def ahora_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ahora_epoch() -> int:
    return int(time.time())


def try_parse_ts_to_epoch(ts: Optional[str]) -> Optional[int]:
    if not ts:
        return None
    try:
        dt = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
        return int(dt.timestamp())
    except Exception:
        return None


# =========================
# MEMORIA JSON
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
# BINANCE KLINES
# =========================
def fetch_klines(symbol: str, interval: str, limit: int) -> Optional[List[List[Any]]]:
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
        highs.append(float(k[2]))
        lows.append(float(k[3]))
        closes.append(float(k[4]))
    return highs, lows, closes


# =========================
# INDICADORES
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
    Estructura simple en 4H (estable, modo test):
    - BAJISTA si cae >= ~1.5% en ~10 días (60 velas) de forma neta
    - ALCISTA si sube >= ~1.5%
    - LATERAL si no está claro
    """
    n = 60
    if len(closes_4h) < n + 1:
        return "LATERAL"

    inicio = closes_4h[-(n + 1)]
    fin = closes_4h[-1]

    if fin < inicio * 0.985:
        return "BAJISTA"
    if fin > inicio * 1.015:
        return "ALCISTA"
    return "LATERAL"


def calcular_macro_desde_binance() -> Optional[Dict[str, Any]]:
    k1d = fetch_klines(SYMBOL, "1d", D1_LIMIT)
    k4h = fetch_klines(SYMBOL, "4h", H4_LIMIT)
    if not k1d or not k4h:
        return None

    highs_1d, lows_1d, closes_1d = parse_hlc(k1d)
    highs_4h, lows_4h, closes_4h = parse_hlc(k4h)

    precio_actual = closes_4h[-1]
    peak_1d = max(highs_1d) if highs_1d else precio_actual
    min_1d = min(lows_1d) if lows_1d else precio_actual

    dd_1d = drawdown_from_peak(precio_actual, peak_1d)
    sma50_1d = sma(closes_1d, SMA_CORTA)
    sma200_1d = sma(closes_1d, SMA_LARGA)
    estr_4h = estructura_simple_4h(closes_4h)

    # Contexto base (TORO/OSO/RANGO) — solo informativo
    contexto = "RANGO"
    tiene_smas = (sma50_1d is not None and sma200_1d is not None)

    if tiene_smas:
        # TORO: precio > SMA200 y SMA50 > SMA200 y 4H alcista
        if (precio_actual > sma200_1d and sma50_1d > sma200_1d and estr_4h == "ALCISTA" and dd_1d > -0.15):
            contexto = "TORO"
        # OSO: drawdown -20% o peor + 4H bajista + precio y SMA50 por debajo de SMA200
        elif (dd_1d <= DRAWDOWN_OSO and estr_4h == "BAJISTA" and precio_actual < sma200_1d and sma50_1d < sma200_1d):
            contexto = "OSO"
        else:
            contexto = "RANGO"
    else:
        # Si faltan SMAs, usamos drawdown + estructura como aproximación
        if dd_1d <= DRAWDOWN_OSO and estr_4h == "BAJISTA":
            contexto = "OSO"
        elif estr_4h == "ALCISTA" and dd_1d > -0.15:
            contexto = "TORO"
        else:
            contexto = "RANGO"

    payload = {
        "ts": ahora_str(),
        "symbol": SYMBOL,
        "precio_actual": round(precio_actual, 2),
        "contexto_macro": contexto,
        "drawdown_1d_pct": round(dd_1d * 100.0, 2),
        "max_1d": round(peak_1d, 2),
        "min_1d": round(min_1d, 2),
        "sma50_1d": round(sma50_1d, 2) if sma50_1d is not None else None,
        "sma200_1d": round(sma200_1d, 2) if sma200_1d is not None else None,
        "estructura_4h": estr_4h
    }
    return payload


# =========================
# RÉGIMEN CANDIDATO + CONFIRMACIÓN
# =========================
def regimen_candidato(macro: Dict[str, Any]) -> Tuple[str, str]:
    """
    Devuelve:
    - candidato: "TORO" / "OSO" / "RANGO"
    - detalle: explicación corta (para log)
    """
    candidato = macro.get("contexto_macro", "RANGO")
    precio = macro.get("precio_actual")
    dd = macro.get("drawdown_1d_pct")
    estr = macro.get("estructura_4h")
    sma50 = macro.get("sma50_1d")
    sma200 = macro.get("sma200_1d")

    detalle = f"Estructura4H={estr} | Precio={precio} | DD={dd}% | SMA50={sma50} | SMA200={sma200}"
    if candidato not in ("TORO", "OSO", "RANGO"):
        candidato = "RANGO"
    return candidato, detalle


def main() -> None:
    print("🚨 MÓDULO CAMBIO DE RÉGIMEN (MACRO BTC) — INICIADO")
    print(f"⏱️ Hora local: {ahora_str()}")
    print(f"📌 Símbolo: {SYMBOL} | Detecta cambios OSO/TORO/RANGO (NO bloquea trading)")
    print("-" * 72)

    ultimo_latido = 0

    # Contadores por persistencia
    cont_toro = 0
    cont_oso = 0
    cont_rango = 0

    # Último régimen confirmado
    ultimo_regimen_confirmado: Optional[str] = None  # "TORO" / "OSO" / "RANGO"

    while True:
        t0 = time.time()
        mem = cargar_memoria(MEMORIA_PATH)

        # 1) Leer macro de memoria si está fresco
        macro = get_nested(mem, ["macro", "btc"], default=None)

        recalcular = False
        if not isinstance(macro, dict):
            recalcular = True
        else:
            ts_epoch = try_parse_ts_to_epoch(macro.get("ts"))
            if ts_epoch is None or (ahora_epoch() - ts_epoch) > MAX_EDAD_MACRO_SEC:
                recalcular = True

        if recalcular:
            macro_calc = calcular_macro_desde_binance()
            if macro_calc is None:
                print(f"⚠️ [{ahora_str()}] No pude leer Binance. Reintento en {POLL_SEC}s.")
                time.sleep(POLL_SEC)
                continue
            macro = macro_calc
            set_nested(mem, ["macro", "btc"], macro)

        # 2) Candidato de régimen
        candidato, detalle = regimen_candidato(macro)

        # 3) Actualizar contadores (persistencia)
        if candidato == "TORO":
            cont_toro += 1
            cont_oso = 0
            cont_rango = 0
        elif candidato == "OSO":
            cont_oso += 1
            cont_toro = 0
            cont_rango = 0
        else:
            cont_rango += 1
            cont_toro = 0
            cont_oso = 0

        # 4) Confirmación
        nuevo_confirmado = None
        if cont_toro >= CONFIRMACIONES_REQUERIDAS:
            nuevo_confirmado = "TORO"
        elif cont_oso >= CONFIRMACIONES_REQUERIDAS:
            nuevo_confirmado = "OSO"
        elif cont_rango >= CONFIRMACIONES_REQUERIDAS:
            nuevo_confirmado = "RANGO"

        # 5) Evento si hay cambio confirmado
        if nuevo_confirmado and nuevo_confirmado != ultimo_regimen_confirmado:
            evento = {
                "ts": ahora_str(),
                "symbol": SYMBOL,
                "evento": "CAMBIO_DE_REGIMEN",
                "de": ultimo_regimen_confirmado,
                "a": nuevo_confirmado,
                "confirmaciones": CONFIRMACIONES_REQUERIDAS,
                "detalle": detalle
            }

            set_nested(mem, ["macro", "regimen_btc", "estado"], nuevo_confirmado)
            set_nested(mem, ["macro", "regimen_btc", "ultimo_evento"], evento)

            log = get_nested(mem, ["macro", "regimen_btc", "log"], default=[])
            if not isinstance(log, list):
                log = []
            log.append(evento)
            if len(log) > 50:
                log = log[-50:]
            set_nested(mem, ["macro", "regimen_btc", "log"], log)

            print("🚨🚨🚨 CAMBIO DE RÉGIMEN CONFIRMADO 🚨🚨🚨")
            print(f"📌 [{evento['ts']}] {SYMBOL} | {evento['de']}  →  {evento['a']}")
            print(f"🧾 Detalle: {evento['detalle']}")
            print("-" * 72)

            ultimo_regimen_confirmado = nuevo_confirmado
            cont_toro = 0
            cont_oso = 0
            cont_rango = 0

        # 6) Latido
        now = int(time.time())
        if now - ultimo_latido >= LATIDO_CADA_SEC:
            estado = ultimo_regimen_confirmado if ultimo_regimen_confirmado else "SIN_CONFIRMAR"
            print(f"💓 [{ahora_str()}] RÉGIMEN vivo | Último confirmado: {estado} | "
                  f"toro={cont_toro}/{CONFIRMACIONES_REQUERIDAS} | oso={cont_oso}/{CONFIRMACIONES_REQUERIDAS} | rango={cont_rango}/{CONFIRMACIONES_REQUERIDAS}")
            ultimo_latido = now

        # 7) Guardar memoria
        try:
            guardar_memoria(MEMORIA_PATH, mem)
        except Exception:
            print(f"⚠️ [{ahora_str()}] No pude guardar memoria (archivo ocupado). Reintento en ciclo.")

        dt = time.time() - t0
        time.sleep(max(1, int(POLL_SEC - dt)))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n🛑 MÓDULO CAMBIO DE RÉGIMEN (MACRO BTC) — DETENIDO (Ctrl+C)")