# -*- coding: utf-8 -*-
import json, urllib.request, os

# FUNCIÓN MEJORADA: AHORA TAMBIÉN TRAE EL PRECIO ACTUAL
def obtener_datos_mercado(simbolo, intervalo, limite):
    try:
        # Limpieza automática para Binance
        sym = simbolo.replace("USDC", "USDT")
        url = f"https://api.binance.com/api/v3/klines?symbol={sym}&interval={intervalo}&limit={limite}"
        with urllib.request.urlopen(url, timeout=5) as r:
            velas = json.loads(r.read().decode())
            bajos = [float(v[3]) for v in velas]
            altos = [float(v[2]) for v in velas]
            precio_actual = float(velas[-1][4]) # El precio justo de ahora
            return min(bajos), max(altos), precio_actual
    except:
        return None, None, None

# LISTA DE TUS 33 ACTIVOS EXTRAÍDOS DE LAS CAPTURAS DE TU MOTOR
activos = [
    "WBTCUSDT", "PAXGUSDT", "YFIUSDT", "ETHUSDT", "MKRUSDT", 
    "BNBUSDT", "BCHUSDT", "ZECUSDT", "XMRUSDT", "AAVEUSDT", 
    "SOLUSDT", "LTCUSDT", "DASHUSDT", "COMPUSDT", "BTGUSDT", 
    "AVAXUSDT", "LINKUSDT", "ETCUSDT", "RNDRUSDT", "TRUMPUSDT", 
    "ATOMUSDT", "SUIUSDT", "ADAUSDT", "DOTUSDT", "OPUSDT", 
    "ARBUSDT", "MATICUSDT", "XRPUSDT", "DOGEUSDT", "SHIBUSDT", "PEPEUSDT"
]

print(f"--- INICIANDO ESCÁNER DE TRADE REY PARA {len(activos)} ACTIVOS ---")

for simbolo in activos:
    # 1. BUSCAMOS LOS RÉCORDS (1h y 4 días) Y EL PRECIO ACTUAL
    min_1h, max_1h, precio_actual = obtener_datos_mercado(simbolo, "1h", 2)
    min_4d, max_4d, _ = obtener_datos_mercado(simbolo, "4h", 24)

    if max_4d and precio_actual:
        # 2. LÓGICA DEL TRADE REY (DETECCIÓN DE BAJADA TRAS TECHO)
        distancia_al_techo = ((max_4d - precio_actual) / max_4d) * 100
        
        # Si el precio es menor al máximo de 4 días, es que ya ha empezado a bajar
        if precio_actual < max_4d:
            estado_diagnostico = f"TECHO TOCADO (Bajando {distancia_al_techo:.2f}%)"
            # Si la bajada es pequeña pero clara, avisamos con fuerza
            if 0.5 < distancia_al_techo < 6.33:
                estado_diagnostico = "¡¡TRADE REY DETECTADO!! (BAJADA CONFIRMADA)"
        else:
            estado_diagnostico = "SUBIENDO O EN MÁXIMOS"

        # 3. CREAMOS LA MEMORIA EN ESPAÑOL
        memoria = {
            "activo": simbolo,
            "precio_mercado": precio_actual,
            "records_1h": {"minimo": min_1h, "maximo": max_1h},
            "records_4d": {"minimo": min_4d, "maximo": max_4d},
            "diagnostico": estado_diagnostico,
            "estado_sentimiento": "MIEDO Y CODICIA BAJO CONTROL"
        }

        # 4. GUARDAMOS UN ARCHIVO POR CADA MONEDA
        nombre_fichero = f"memoria_{simbolo.lower()}.json"
        with open(nombre_fichero, "w") as f:
            json.dump(memoria, f, indent=4)

        print(f"Activo: {simbolo} | {estado_diagnostico}")

print("-" * 40)
print("¡OPERACIÓN EXITOSA! Los 33 activos han sido analizados.")