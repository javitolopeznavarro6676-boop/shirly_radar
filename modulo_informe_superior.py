# -*- coding: utf-8 -*-
"""
MÓDULO INFORME SUPERIOR — SHIRLY TRADING INTELLIGENCE

Objetivo:
- Leer el estado oficial del sistema desde:
    * contexto_superior_estado.json
    * filtro_superior_estado.json
    * matrix_superior_estado.json
    * lobo_eventos.json
- Mostrar un resumen ejecutivo limpio
- Guardar salida oficial en:
    informe_superior_estado.json
"""

import os
import json
import time
import ctypes
from datetime import datetime

ARCHIVO_CONTEXTO = "contexto_superior_estado.json"
ARCHIVO_FILTRO = "filtro_superior_estado.json"
ARCHIVO_MATRIX = "matrix_superior_estado.json"
ARCHIVO_LOBO = "lobo_eventos.json"
ARCHIVO_SALIDA = "informe_superior_estado.json"


# ===============================
# COLORES
# ===============================
ROJO = 12
VERDE = 10
AMARILLO = 14
BLANCO = 15


def colorizar(texto, color):
    ctypes.windll.kernel32.SetConsoleTextAttribute(ctypes.windll.kernel32.GetStdHandle(-11), color)
    print(texto)
    ctypes.windll.kernel32.SetConsoleTextAttribute(ctypes.windll.kernel32.GetStdHandle(-11), BLANCO)


# ===============================
# UTILIDADES
# ===============================
def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def limpiar():
    os.system("cls" if os.name == "nt" else "clear")


def leer_json(ruta):
    if not os.path.exists(ruta):
        return {}
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}


def limpiar_texto(valor):
    if valor is None:
        return "N/A"
    return str(valor)


# ===============================
# INFORME
# ===============================
def imprimir_informe(data):

    print("========================================")
    print("   INFORME SUPERIOR — SHIRLY")
    print("========================================")
    print()

    print(f"Hora:                  {limpiar_texto(data.get('hora_pc'))}")
    print(f"Dirección 1D:          {limpiar_texto(data.get('direccion_1d'))}")
    print(f"Dirección 4H:          {limpiar_texto(data.get('direccion_4h'))}")
    print(f"Alineación superior:   {limpiar_texto(data.get('alineacion_superior'))}")
    print(f"Permiso superior:      {limpiar_texto(data.get('permiso_superior'))}")
    print(f"Permiso general:       {limpiar_texto(data.get('permiso_general'))}")
    print(f"Puede operar:          {limpiar_texto(data.get('puede_operar'))}")
    print(f"Estado superior:       {limpiar_texto(data.get('estado_superior'))}")
    print(f"Motivo superior:       {limpiar_texto(data.get('motivo_superior'))}")
    print()

    # ===============================
    # BLOQUE COGNITIVO — NO OPERABLE
    # ===============================
    permiso_general = limpiar_texto(data.get("permiso_general")).upper()
    puede_operar = limpiar_texto(data.get("puede_operar")).upper()

    if permiso_general == "BLOQUEADO" and puede_operar == "NO":
        colorizar("🔴 MERCADO NO OPERABLE — ESPERAR", ROJO)
        print()

    print("========================================")
    print()


# ===============================
# MAIN LOOP
# ===============================
while True:
    limpiar()

    contexto = leer_json(ARCHIVO_CONTEXTO)
    filtro = leer_json(ARCHIVO_FILTRO)
    matrix = leer_json(ARCHIVO_MATRIX)
    lobo = leer_json(ARCHIVO_LOBO)

    data = {}

    data.update(contexto)
    data.update(filtro)
    data.update(matrix)

    data["hora_pc"] = ahora()

    imprimir_informe(data)

    # Guardar informe
    try:
        with open(ARCHIVO_SALIDA, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
    except:
        pass

    time.sleep(10)