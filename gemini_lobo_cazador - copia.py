# -*- coding: utf-8 -*-
import requests
import json
import time
from datetime import datetime

# Configuración para que el Motor Pi lo reconozca
ARCHIVO_LOBO = "lobo_eventos.json"
SIMBOLOS = ["BTCUSDC", "ETHUSDT", "SOLUSDT", "PEPEUSDT", "SHIBUSDT", "DOGEUSDT"]

def obtener_precios():
    eventos = []
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Lobo Gemini rastreando Binance...")
    for sym in SIMBOLOS:
        try:
            r = requests.get(f"https://api.binance.com/api/v3/ticker/24hr?symbol={sym}", timeout=5)
            data = r.json()
            pct = float(data['priceChangePercent'])
            
            eventos.append({
                "symbol": sym,
                "pct": pct,
                "precio": float(data['lastPrice']),
                "direccion": "SUBIDA" if pct > 0 else "BAJADA",
                "hora_pc": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
        except:
            continue
    return eventos

if __name__ == "__main__":
    while True:
        lista_eventos = obtener_precios()
        payload = {
            "hora_pc": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "motivo": "EVENTOS_GEMINI",
            "eventos": lista_eventos
        }
        with open(ARCHIVO_LOBO, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        print(f"✅ {len(lista_eventos)} presas entregadas al Motor Pi. Esperando 10s...")
        time.sleep(10)