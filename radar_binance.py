# radar_binance.py - VERSIÓN FLASH (SIN RETRASOS)
import json, time, requests
from datetime import datetime

# Configuración Agresiva
URL_24H = "https://api.binance.com/api/v3/ticker/24hr"
TOP_N = 30               # Pedimos 30 para asegurar 25 limpios
MIN_USDT_VOL = 5000000   # 5 Millones mínimo
EXCLUIR = {"USDT", "BUSD", "USDC", "FDUSD", "TUSD", "DAI", "USDP"}

def obtener_datos():
    try:
        r = requests.get(URL_24H, timeout=5)
        return r.json()
    except: return []

def filtrar_y_guardar():
    data = obtener_datos()
    if not data: return
    
    filas = []
    for x in data:
        sym = x.get("symbol", "")
        if not sym.endswith("USDT") or sym[:-4] in EXCLUIR: continue
        
        last = float(x.get("lastPrice", 0))
        pct = float(x.get("priceChangePercent", 0))
        qvol = float(x.get("quoteVolume", 0))

        if qvol >= MIN_USDT_VOL:
            filas.append({"symbol": sym, "last": last, "pct_24h": pct, "quote_vol": qvol})

    # Ordenar por movimiento real
    filas.sort(key=lambda r: abs(r["pct_24h"]), reverse=True)
    radar_final = filas[:25]

    payload = {
        "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "radar": radar_final
    }
    
    with open("radar_top.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Radar Actualizado ✅")

if __name__ == "__main__":
    while True:
        filtrar_y_guardar()
        time.sleep(1) # ACTUALIZA CADA 1 SEGUNDO