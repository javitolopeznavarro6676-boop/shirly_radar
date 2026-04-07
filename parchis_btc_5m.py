# -*- coding: utf-8 -*-
"""
PARCHÍS BTC — REGLA VETERANO (5M)
---------------------------------
Objetivo:
- En sesgo OSO: esperar extremo alto (HOD), entrar corto en premium,
  cerrar antes de Wall Street y bloquear la primera hora.
- No toca el motor existente. Módulo paralelo.

Entradas:
- estructura_1h_estado.json  -> {"sesgo_1h":"OSO"|"TORO"|"NEUTRAL"}

Salida:
- parchis_btc_5m_estado.json

Nota símbolo:
- Por defecto usa BTCUSDC (preferencia Spot).
- Si quieres BTCUSDT (Quantfury), define variable de entorno:
    set BTC_SYMBOL=BTCUSDT
"""

import os
import json
import time
import requests
from datetime import datetime, date

# -----------------------------
# CONFIG
# -----------------------------
BINANCE_BASE = "https://api.binance.com"
SYMBOL = os.getenv("BTC_SYMBOL", "BTCUSDC").upper()
INTERVAL = "5m"
KLINES_LIMIT = 288  # 24h en 5m

ESTRUCTURA_1H_PATH = "estructura_1h_estado.json"
SALIDA_PATH = "parchis_btc_5m_estado.json"

POLL_SEC = 10

# Zona premium: cerca del HOD para buscar OSO
PREMIUM_DELTA_USD = 120  # si estamos a <= 120$ del HOD, lo consideramos "zona alta"
STOP_BUFFER_USD = 90     # stop por encima del HOD (buffer)

# Gestión horario (Madrid, sin librerías extra)
# Tu regla operativa declarada:
# - 15:20 aprox cerrar / no abrir (pre-WS)
# - 15:30 abre WS
# - primera hora WS bloqueo total
EU_FLATTEN_HOUR = 15
EU_FLATTEN_MIN = 20

WS_OPEN_HOUR = 15
WS_OPEN_MIN = 30
WS_BLOCK_MINUTES = 60

# -----------------------------
# UTILIDADES
# -----------------------------
def ahora_madrid() -> datetime:
    # Aquí usamos hora local del sistema (tu PC en España).
    return datetime.now()

def leer_json(path: str):
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None

def guardar_json(path: str, data: dict):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def binance_klines(symbol: str, interval: str, limit: int):
    url = f"{BINANCE_BASE}/api/v3/klines"
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    try:
        r = requests.get(url, params=params, timeout=10)
        if r.status_code != 200:
            return None
        return r.json()
    except Exception:
        return None

def parse_klines(raw):
    # kline: 0 open_time(ms), 1 open, 2 high, 3 low, 4 close, 5 volume
    times, o, h, l, c, v = [], [], [], [], [], []
    for k in raw:
        times.append(int(k[0]))
        o.append(float(k[1]))
        h.append(float(k[2]))
        l.append(float(k[3]))
        c.append(float(k[4]))
        v.append(float(k[5]))
    return times, o, h, l, c, v

def sesgo_1h_desde_archivo() -> str:
    est = leer_json(ESTRUCTURA_1H_PATH)
    if not est:
        return "DESCONOCIDO"
    val = str(est.get("sesgo_1h", "")).upper()
    if "OSO" in val:
        return "OSO"
    if "TORO" in val:
        return "TORO"
    if "NEUT" in val:
        return "NEUTRAL"
    return "DESCONOCIDO"

def en_ventana_pre_ws(dt: datetime) -> bool:
    return (dt.hour == EU_FLATTEN_HOUR and dt.minute >= EU_FLATTEN_MIN) or (dt.hour > EU_FLATTEN_HOUR and (dt.hour, dt.minute) < (WS_OPEN_HOUR, WS_OPEN_MIN))

def en_bloqueo_ws(dt: datetime) -> bool:
    # desde 15:30 hasta 16:30
    start_min = WS_OPEN_HOUR * 60 + WS_OPEN_MIN
    now_min = dt.hour * 60 + dt.minute
    return start_min <= now_min < (start_min + WS_BLOCK_MINUTES)

def money(x: float) -> str:
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

# -----------------------------
# LÓGICA PARCHÍS (OSO)
# -----------------------------
def evaluar_parchis_btc():
    dt = ahora_madrid()
    sesgo = sesgo_1h_desde_archivo()

    raw = binance_klines(SYMBOL, INTERVAL, KLINES_LIMIT)
    if not raw:
        return {
            "ok": False,
            "estado": "ERROR",
            "mensaje": "No pude leer velas de Binance.",
            "timestamp_madrid": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "symbol": SYMBOL,
            "sesgo_1h": sesgo
        }

    times, o, h, l, c, v = parse_klines(raw)
    last = c[-1]

    hod = max(h)
    lod = min(l)
    idx_hod = h.index(hod)
    idx_lod = l.index(lod)

    # distancia al HOD (zona premium para shorts)
    dist_hod = abs(hod - last)

    # Reglas de tiempo (disciplina)
    if en_bloqueo_ws(dt):
        return {
            "ok": True,
            "estado": "BLOQUEO",
            "mensaje": "BLOQUEO Wall Street 1ª hora: no operar.",
            "timestamp_madrid": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "symbol": SYMBOL,
            "sesgo_1h": sesgo,
            "precio": last,
            "hod": hod,
            "lod": lod
        }

    if en_ventana_pre_ws(dt):
        return {
            "ok": True,
            "estado": "CERRAR",
            "mensaje": "Ventana pre-Wall Street: cerrar y esperar.",
            "timestamp_madrid": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "symbol": SYMBOL,
            "sesgo_1h": sesgo,
            "precio": last,
            "hod": hod,
            "lod": lod
        }

    # Si no hay sesgo claro -> no jugar
    if sesgo not in ["OSO", "TORO"]:
        return {
            "ok": True,
            "estado": "ESPERAR",
            "mensaje": "Sin sesgo 1H claro: esperar.",
            "timestamp_madrid": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "symbol": SYMBOL,
            "sesgo_1h": sesgo,
            "precio": last,
            "hod": hod,
            "lod": lod
        }

    # Reglas OSO veterano
    if sesgo == "OSO":
        if dist_hod <= PREMIUM_DELTA_USD:
            entry = last
            stop = hod + STOP_BUFFER_USD
            tp1 = (hod + lod) / 2.0
            tp2 = lod

            return {
                "ok": True,
                "estado": "OSO",
                "mensaje": "OSO veterano: estás en zona premium cerca del HOD. Short permitido.",
                "timestamp_madrid": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "symbol": SYMBOL,
                "sesgo_1h": sesgo,
                "precio": last,
                "hod": hod,
                "lod": lod,
                "setup": {
                    "tipo": "SHORT",
                    "entrada": entry,
                    "stop": stop,
                    "tp1": tp1,
                    "tp2": tp2,
                    "nota": "Entrada cerca del máximo del día, objetivo hacia el mínimo del día."
                }
            }

        return {
            "ok": True,
            "estado": "ESPERAR",
            "mensaje": "OSO: pero NO estás en zona premium (no estás cerca del HOD). Esperar.",
            "timestamp_madrid": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "symbol": SYMBOL,
            "sesgo_1h": sesgo,
            "precio": last,
            "hod": hod,
            "lod": lod,
            "distancia_a_hod": dist_hod
        }

    # Reglas TORO (simétrico, por si luego lo quieres)
    if sesgo == "TORO":
        dist_lod = abs(last - lod)
        if dist_lod <= PREMIUM_DELTA_USD:
            entry = last
            stop = lod - STOP_BUFFER_USD
            tp1 = (hod + lod) / 2.0
            tp2 = hod

            return {
                "ok": True,
                "estado": "TORO",
                "mensaje": "TORO veterano: estás en zona baja cerca del LOD. Long permitido.",
                "timestamp_madrid": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "symbol": SYMBOL,
                "sesgo_1h": sesgo,
                "precio": last,
                "hod": hod,
                "lod": lod,
                "setup": {
                    "tipo": "LONG",
                    "entrada": entry,
                    "stop": stop,
                    "tp1": tp1,
                    "tp2": tp2,
                    "nota": "Entrada cerca del mínimo del día, objetivo hacia el máximo del día."
                }
            }

        return {
            "ok": True,
            "estado": "ESPERAR",
            "mensaje": "TORO: pero NO estás en zona baja (no estás cerca del LOD). Esperar.",
            "timestamp_madrid": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "symbol": SYMBOL,
            "sesgo_1h": sesgo,
            "precio": last,
            "hod": hod,
            "lod": lod
        }

    # fallback
    return {
        "ok": True,
        "estado": "ESPERAR",
        "mensaje": "Estado no contemplado: esperar.",
        "timestamp_madrid": dt.strftime("%Y-%m-%d %H:%M:%S"),
        "symbol": SYMBOL,
        "sesgo_1h": sesgo,
        "precio": last,
        "hod": hod,
        "lod": lod
    }

def imprimir(res: dict):
    print("===============================================")
    print("PARCHÍS BTC — 5M (Veterano)")
    print("Hora Madrid:", res.get("timestamp_madrid"))
    print("Símbolo:", res.get("symbol"), "| Sesgo 1H:", res.get("sesgo_1h"))
    print("Estado:", res.get("estado"))
    print("Mensaje:", res.get("mensaje"))
    if "precio" in res:
        print("Precio:", money(float(res["precio"])))
    if "hod" in res and "lod" in res:
        print("HOD:", money(float(res["hod"])), "| LOD:", money(float(res["lod"])))
    setup = res.get("setup")
    if setup:
        print("--- SETUP ---")
        print("Tipo:", setup.get("tipo"))
        print("Entrada:", money(float(setup.get("entrada"))))
        print("Stop:", money(float(setup.get("stop"))))
        print("TP1:", money(float(setup.get("tp1"))))
        print("TP2:", money(float(setup.get("tp2"))))
        print("Nota:", setup.get("nota"))
    print("===============================================")

def main():
    while True:
        res = evaluar_parchis_btc()
        guardar_json(SALIDA_PATH, res)
        imprimir(res)
        time.sleep(POLL_SEC)

if __name__ == "__main__":
    main()