# -*- coding: utf-8 -*-
"""
modulo_microrango_posicional.py — Shirly Trading Intelligence (PC)

MÓDULO EXTRA (PASIVO) — MICRORANGO POSICIONAL (scalping intradía)

- Usa HOD/LOD del día (vela 1D)
- Detecta zona ALTA / MEDIA / BAJA
- Filtra por macro_bias BTC (OSO/TORO)
- NO opera en zona media
- NO opera si bloqueo_macro o bloqueo_finde
- Objetivo conservador antes del 50%
- Anti-spam por símbolo (memoria)
"""

import time
import requests

BINANCE_URL = "https://api.binance.com"


# ===============================
# CONFIGURACIÓN SIMPLE
# ===============================

EXTREMO_PCT = 0.20              # 20% del rango es extremo
COOLDOWN_SEC = 900              # 15 minutos anti-spam
CONFIRM_INTERVAL = "5m"         # Confirmación mínima
TARGET_SHORT_FRAC = 0.60        # Antes del 50% (conservador)
TARGET_LONG_FRAC = 0.40


# ===============================
# UTILIDADES BINANCE
# ===============================

def get_precio(symbol):
    try:
        r = requests.get(f"{BINANCE_URL}/api/v3/ticker/price?symbol={symbol}", timeout=10)
        r.raise_for_status()
        return float(r.json()["price"])
    except:
        return None


def get_hod_lod(symbol):
    try:
        r = requests.get(
            f"{BINANCE_URL}/api/v3/klines?symbol={symbol}&interval=1d&limit=1",
            timeout=10
        )
        r.raise_for_status()
        k = r.json()[0]
        hod = float(k[2])
        lod = float(k[3])
        return hod, lod
    except:
        return None, None


def get_last_closed_candle(symbol):
    try:
        r = requests.get(
            f"{BINANCE_URL}/api/v3/klines?symbol={symbol}&interval={CONFIRM_INTERVAL}&limit=2",
            timeout=10
        )
        r.raise_for_status()
        k = r.json()[-2]
        return {
            "open": float(k[1]),
            "high": float(k[2]),
            "low": float(k[3]),
            "close": float(k[4])
        }
    except:
        return None


# ===============================
# LÓGICA
# ===============================

def calcular_zona(precio, hod, lod):
    rango = hod - lod
    if rango <= 0:
        return "MEDIA"

    zona_alta = hod - (rango * EXTREMO_PCT)
    zona_baja = lod + (rango * EXTREMO_PCT)

    if precio >= zona_alta:
        return "ALTA"
    if precio <= zona_baja:
        return "BAJA"
    return "MEDIA"


def confirmacion_short(vela):
    o = vela["open"]
    c = vela["close"]
    h = vela["high"]

    body = abs(c - o)
    if body == 0:
        body = 1e-9

    upper_wick = h - max(o, c)

    return (c < o) and (upper_wick >= 0.5 * body)


def confirmacion_long(vela):
    o = vela["open"]
    c = vela["close"]
    l = vela["low"]

    body = abs(c - o)
    if body == 0:
        body = 1e-9

    lower_wick = min(o, c) - l

    return (c > o) and (lower_wick >= 0.5 * body)


def calcular_target(hod, lod, side):
    rango = hod - lod
    if side == "SHORT":
        return lod + (rango * TARGET_SHORT_FRAC)
    return lod + (rango * TARGET_LONG_FRAC)


# ===============================
# ANTI-SPAM
# ===============================

def permitir_emitir(memoria, symbol, signal):
    if "microrango" not in memoria:
        memoria["microrango"] = {}

    key = f"{symbol}_{signal}"
    ahora = int(time.time())
    ultimo = memoria["microrango"].get(key, 0)

    if ahora - ultimo >= COOLDOWN_SEC:
        memoria["microrango"][key] = ahora
        return True

    return False


# ===============================
# FUNCIÓN PRINCIPAL PARA EL MOTOR
# ===============================

def evaluar_microrango(symbol, macro_bias_btc, bloqueo_macro, bloqueo_finde, memoria):
    """
    Devuelve:
        ("MICRO_POSICIONAL_SHORT", data)
        ("MICRO_POSICIONAL_LONG", data)
    o None
    """

    if bloqueo_macro or bloqueo_finde:
        return None

    if macro_bias_btc not in ["OSO", "TORO"]:
        return None

    precio = get_precio(symbol)
    if precio is None:
        return None

    hod, lod = get_hod_lod(symbol)
    if hod is None or lod is None:
        return None

    zona = calcular_zona(precio, hod, lod)

    if zona == "MEDIA":
        return None

    vela = get_last_closed_candle(symbol)
    if vela is None:
        return None

    # ==========================
    # SHORT (BTC macro OSO)
    # ==========================
    if macro_bias_btc == "OSO" and zona == "ALTA":
        if confirmacion_short(vela):
            if permitir_emitir(memoria, symbol, "SHORT"):
                target = calcular_target(hod, lod, "SHORT")
                return ("MICRO_POSICIONAL_SHORT", {
                    "symbol": symbol,
                    "precio": precio,
                    "hod": hod,
                    "lod": lod,
                    "target": target,
                    "zona": zona
                })

    # ==========================
    # LONG (BTC macro TORO)
    # ==========================
    if macro_bias_btc == "TORO" and zona == "BAJA":
        if confirmacion_long(vela):
            if permitir_emitir(memoria, symbol, "LONG"):
                target = calcular_target(hod, lod, "LONG")
                return ("MICRO_POSICIONAL_LONG", {
                    "symbol": symbol,
                    "precio": precio,
                    "hod": hod,
                    "lod": lod,
                    "target": target,
                    "zona": zona
                })

    return None