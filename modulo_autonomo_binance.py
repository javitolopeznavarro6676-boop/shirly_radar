# -*- coding: utf-8 -*-
"""
modulo_autonomo_binance.py — SHIRLY AUTÓNOMO (FASE 1: DRY RUN)

Este módulo NO envía órdenes reales.
Solo imprime lo que haría.

Objetivo:
- Recibir señales del motor
- Verificar condiciones de seguridad
- Simular orden
- Registrar acción en memoria
"""

import time
from datetime import datetime

# ================================
# CONFIGURACIÓN SEGURA
# ================================

MODO = "DRY_RUN"   # DRY_RUN | LIVE (más adelante)
COOLDOWN_SEGUNDOS = 300  # 5 minutos entre operaciones por símbolo
CAPITAL_SIMULADO = 1.50  # Capital de prueba


# ================================
# UTILIDADES
# ================================

def timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def permitir_operar(memoria, symbol):
    if "autonomo" not in memoria:
        memoria["autonomo"] = {}

    ahora = int(time.time())
    ultimo = memoria["autonomo"].get(symbol, 0)

    if ahora - ultimo >= COOLDOWN_SEGUNDOS:
        memoria["autonomo"][symbol] = ahora
        return True

    return False


# ================================
# FUNCIÓN PRINCIPAL
# ================================

def ejecutar_autonomo(evento, memoria):
    """
    evento = ("TIPO_SEÑAL", data)
    """

    if evento is None:
        return

    nombre, data = evento

    symbol = data.get("symbol")
    precio = data.get("precio")

    if not symbol or not precio:
        return

    if not permitir_operar(memoria, symbol):
        return

    print("--------------------------------------------------")
    print(f"[{timestamp()}] 🤖 AUTÓNOMO (DRY RUN)")
    print(f"[{timestamp()}] Señal recibida: {nombre}")
    print(f"[{timestamp()}] Símbolo: {symbol}")
    print(f"[{timestamp()}] Precio actual: {precio}")
    print(f"[{timestamp()}] Capital simulado: {CAPITAL_SIMULADO} €")
    print(f"[{timestamp()}] → Simularía operación aquí (NO REAL)")