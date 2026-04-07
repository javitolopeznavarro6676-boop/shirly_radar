# ============================================================
# MODULO DETECTOR DE IMPULSO — SHIRLY
# Detecta movimientos fuertes en 5 minutos
# BTC: 2%
# ALTCOINS: 4%
# ============================================================

import time
from datetime import datetime

# memoria de precios hace 5 minutos
memoria_precios = {}

# memoria anti-spam
ultima_alerta = {}

# segundos entre alertas del mismo activo
COOLDOWN = 900


def detectar_impulso(simbolo, precio_actual):

    ahora = time.time()

    if simbolo not in memoria_precios:
        memoria_precios[simbolo] = (precio_actual, ahora)
        return

    precio_antiguo, tiempo_antiguo = memoria_precios[simbolo]

    # esperar 5 minutos
    if ahora - tiempo_antiguo < 300:
        return

    cambio = ((precio_actual - precio_antiguo) / precio_antiguo) * 100

    # actualizar memoria
    memoria_precios[simbolo] = (precio_actual, ahora)

    # definir umbral
    if simbolo == "BTCUSDC":
        umbral = 2
    else:
        umbral = 4

    if abs(cambio) >= umbral:

        if simbolo in ultima_alerta:
            if ahora - ultima_alerta[simbolo] < COOLDOWN:
                return

        ultima_alerta[simbolo] = ahora

        mostrar_alerta(simbolo, cambio)


def mostrar_alerta(simbolo, cambio):

    direccion = "SUBIDA" if cambio > 0 else "BAJADA"

    print("")
    print("############################################")
    print("⚡⚡ IMPULSO DETECTADO ⚡⚡")
    print("")
    print(f"Activo: {simbolo}")
    print(f"Movimiento: {direccion}")
    print(f"Cambio: {round(cambio,2)} % en 5 minutos")
    print("############################################")
    print("")