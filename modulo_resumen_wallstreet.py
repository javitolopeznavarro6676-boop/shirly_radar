# -*- coding: utf-8 -*-
import requests
import time
from datetime import datetime

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"
SIMBOLO = "BTCUSDC"

INTERVALO = "15m"
VELAS = 20


def pedir_klines():
    try:
        r = requests.get(
            BINANCE_KLINES_URL,
            params={
                "symbol": SIMBOLO,
                "interval": INTERVALO,
                "limit": VELAS
            },
            timeout=5
        )
        r.raise_for_status()
        return r.json()
    except:
        return None


def analizar():
    datos = pedir_klines()

    if not datos:
        print("Sin datos.")
        return

    highs = [float(x[2]) for x in datos]
    lows = [float(x[3]) for x in datos]
    closes = [float(x[4]) for x in datos]

    maximo = max(highs)
    minimo = min(lows)
    precio = closes[-1]

    rango = maximo - minimo

    soporte = minimo
    resistencia = maximo

    centro = (maximo + minimo) / 2

    if precio > centro + (rango * 0.15):
        estado = "TORO"
    elif precio < centro - (rango * 0.15):
        estado = "OSO"
    else:
        estado = "RANGO"

    print("=" * 60)
    print("RESUMEN WALL STREET — SHIRLY")
    print("=" * 60)
    print("Hora España:", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print(f"BTC actual: {precio:,.2f}")
    print(f"Máximo reciente: {maximo:,.2f}")
    print(f"Mínimo reciente: {minimo:,.2f}")
    print(f"Soporte inmediato: {soporte:,.2f}")
    print(f"Resistencia inmediata: {resistencia:,.2f}")
    print(f"Estado actual: {estado}")
    print("=" * 60)


print("🧠 MÓDULO RESUMEN WALL STREET iniciado")

while True:
    analizar()
    time.sleep(30)