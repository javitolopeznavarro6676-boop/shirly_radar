# -*- coding: utf-8 -*-
import json, urllib.request, os

def obtener_extremos(simbolo, intervalo, limite):
    try:
        # Quitamos la 'C' si es BTCUSDC para que Binance lo entienda como BTCUSDT
        sym = simbolo.replace("USDC", "USDT")
        url = f"https://api.binance.com/api/v3/klines?symbol={sym}&interval={intervalo}&limit={limite}"
        with urllib.request.urlopen(url, timeout=5) as r:
            velas = json.loads(r.read().decode())
            bajos = [float(v[3]) for v in velas]
            altos = [float(v[2]) for v in velas]
            return min(bajos), max(altos)
    except:
        return None, None

# DATOS DE TU JSON (SIMULADO)
simbolo = "BTCUSDC"

print(f"--- INICIANDO MEMORIA PARA {simbolo} ---")

# 1. BUSCAMOS LOS RÉCORDS REALES EN EL MERCADO
min_1h, max_1h = obtener_extremos(simbolo, "1h", 2)
min_4d, max_4d = obtener_extremos(simbolo, "4h", 24)

# 2. CREAMOS EL ARCHIVO DE MEMORIA
memoria = {
    "activo": simbolo,
    "records_1h": {"min": min_1h, "max": max_1h},
    "records_4d": {"min": min_4d, "max": max_4d},
    "mensaje": "MEMORIA ACTUALIZADA CORRECTAMENTE"
}

# 3. GUARDAMOS EN LA CARPETA
with open("registro_memoria_btc.json", "w") as f:
    json.dump(memoria, f, indent=4)

print("¡OPERACIÓN EXITOSA!")
print(f"Mínimo 4D detectado: {min_4d}")
print("Busca el archivo 'registro_memoria_btc.json' en tu carpeta.")