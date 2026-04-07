import requests
import time
from datetime import datetime

SIMBOLO = "BTCUSDC"
INTERVALO = "1h"
LIMITE = 50
PAUSA = 30  # segundos

def obtener_velas():
    url = "https://api.binance.com/api/v3/klines"
    params = {
        "symbol": SIMBOLO,
        "interval": INTERVALO,
        "limit": LIMITE
    }
    respuesta = requests.get(url, params=params)
    return respuesta.json()

def analizar():
    velas = obtener_velas()

    cierres = [float(v[4]) for v in velas]
    maximos = [float(v[2]) for v in velas]
    minimos = [float(v[3]) for v in velas]
    volumen = [float(v[5]) for v in velas]

    precio_actual = cierres[-1]
    maximo_reciente = max(maximos[-20:])
    minimo_reciente = min(minimos[-20:])
    rango = maximo_reciente - minimo_reciente

    # Detectar impulso
    ultimos_cierres = cierres[-3:]
    impulso_alcista = ultimos_cierres[2] > ultimos_cierres[1] > ultimos_cierres[0]
    impulso_bajista = ultimos_cierres[2] < ultimos_cierres[1] < ultimos_cierres[0]

    # Zona
    zona_alta = precio_actual > (maximo_reciente - rango * 0.25)
    zona_baja = precio_actual < (minimo_reciente + rango * 0.25)

    print("\n==============================")
    print("MODULO OPERATIVO BTC 1H")
    print("Hora:", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("==============================")
    print("Precio actual:", round(precio_actual, 2))
    print("Máximo reciente:", round(maximo_reciente, 2))
    print("Mínimo reciente:", round(minimo_reciente, 2))
    print("Rango actual:", round(rango, 2))

    if impulso_alcista:
        print("Estado actual: IMPULSO ALCISTA")
    elif impulso_bajista:
        print("Estado actual: IMPULSO BAJISTA")
    else:
        print("Estado actual: RANGO / TRANSICIÓN")

    if zona_alta:
        print("Zona actual: ZONA ALTA DEL RANGO")
    elif zona_baja:
        print("Zona actual: ZONA BAJA DEL RANGO")
    else:
        print("Zona actual: ZONA MEDIA")

    print("==============================")

while True:
    try:
        analizar()
        time.sleep(PAUSA)
    except Exception as e:
        print("Error:", e)
        time.sleep(10)