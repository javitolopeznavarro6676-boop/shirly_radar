# -*- coding: utf-8 -*-
"""
MÓDULO MATRIX SUPERIOR — SHIRLY TRADING INTELLIGENCE

Objetivo:
- Leer filtro_superior_estado.json
- Mostrar lectura completa como la vería Matrix
- Guardar salida oficial en matrix_superior_estado.json
- Pintar visualmente:
    * FAVOR OSO
    * FAVOR TORO
    * RANGO
    * TRANSICIÓN
"""

import os
import json
import time
import ctypes
from datetime import datetime

ARCHIVO_ENTRADA = "filtro_superior_estado.json"
ARCHIVO_SALIDA = "matrix_superior_estado.json"
CADA_SEGUNDOS = 10


def activar_ansi_windows():
    """
    Activa ANSI real en CMD de Windows para que funcionen los colores.
    """
    if os.name != "nt":
        return

    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        modo_actual = ctypes.c_uint32()
        kernel32.GetConsoleMode(handle, ctypes.byref(modo_actual))
        kernel32.SetConsoleMode(handle, modo_actual.value | 0x0004)
    except Exception:
        pass


def color_texto(texto, color):
    colores = {
        "rojo": "\033[91m",
        "verde": "\033[92m",
        "amarillo": "\033[93m",
        "gris": "\033[90m",
        "blanco": "\033[97m",
        "reset": "\033[0m",
    }
    return f"{colores.get(color, colores['blanco'])}{texto}{colores['reset']}"


def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def leer_json_si_existe(ruta):
    if not os.path.exists(ruta):
        return None
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def guardar_json(ruta, data):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def limpiar_texto(valor, por_defecto="-"):
    if valor is None:
        return por_defecto
    texto = str(valor).strip()
    return texto if texto else por_defecto


def calcular_vision_matrix(estado_superior, permiso_general):
    estado = limpiar_texto(estado_superior, "RANGO").upper()
    permiso = limpiar_texto(permiso_general, "BLOQUEADO").upper()

    if permiso != "ACTIVO":
        return "MATRIX VE BLOQUEO SUPERIOR", "rojo", "SI", "NO"

    if estado == "FAVOR OSO":
        return "MATRIX VE CAMINO ABIERTO", "blanco", "NO", "SI"

    if estado == "FAVOR TORO":
        return "MATRIX VE CAMINO ABIERTO", "blanco", "NO", "SI"

    if estado == "RANGO":
        return "MATRIX VE MERCADO EN RANGO", "amarillo", "NO", "NO"

    if estado in ("TRANSICIÓN", "TRANSICION"):
        return "MATRIX VE MERCADO EN TRANSICIÓN", "blanco", "NO", "NO"

    return "MATRIX VE SITUACIÓN INCIERTA", "blanco", "NO", "NO"


def color_estado_superior(estado_superior):
    estado = limpiar_texto(estado_superior, "RANGO").upper()

    if estado == "FAVOR OSO":
        return "rojo"

    if estado == "FAVOR TORO":
        return "verde"

    if estado == "RANGO":
        return "amarillo"

    if estado in ("TRANSICIÓN", "TRANSICION"):
        return "blanco"

    return "blanco"


def construir_estado():
    entrada = leer_json_si_existe(ARCHIVO_ENTRADA)

    if not entrada:
        data = {
            "hora_pc": ahora(),
            "archivo_entrada": ARCHIVO_ENTRADA,
            "direccion_1d": "RANGO",
            "direccion_4h": "RANGO",
            "alineacion_superior": "NO",
            "permiso_superior": "NO",
            "permiso_general": "BLOQUEADO",
            "estado_superior": "RANGO",
            "vision_matrix": "MATRIX SIN DATOS SUPERIORES",
            "color_vision": "amarillo",
            "bloqueo_superior_activo": "SI",
            "puede_operar": "NO",
            "motivo": "No existe filtro_superior_estado.json"
        }
        return data

    estado_superior = limpiar_texto(entrada.get("estado_superior"), "RANGO")
    permiso_general = limpiar_texto(entrada.get("permiso_general"), "BLOQUEADO")

    vision_matrix, color_vision, bloqueo_superior_activo, puede_operar = calcular_vision_matrix(
        estado_superior,
        permiso_general
    )

    data = {
        "hora_pc": ahora(),
        "archivo_entrada": ARCHIVO_ENTRADA,
        "direccion_1d": limpiar_texto(entrada.get("direccion_1d"), "RANGO"),
        "direccion_4h": limpiar_texto(entrada.get("direccion_4h"), "RANGO"),
        "alineacion_superior": limpiar_texto(entrada.get("alineacion_superior"), "NO"),
        "permiso_superior": limpiar_texto(entrada.get("permiso_superior"), "NO"),
        "permiso_general": permiso_general,
        "estado_superior": estado_superior,
        "vision_matrix": vision_matrix,
        "color_vision": color_vision,
        "bloqueo_superior_activo": bloqueo_superior_activo,
        "puede_operar": puede_operar,
        "motivo": limpiar_texto(entrada.get("motivo"), "Sin motivo")
    }

    return data


def imprimir_estado(data):
    os.system("cls")

    estado_superior = limpiar_texto(data.get("estado_superior"), "RANGO")
    color_estado = color_estado_superior(estado_superior)

    vision_matrix = limpiar_texto(data.get("vision_matrix"), "-")
    color_vision = limpiar_texto(data.get("color_vision"), "blanco")

    permiso_general = limpiar_texto(data.get("permiso_general"), "BLOQUEADO")
    puede_operar = limpiar_texto(data.get("puede_operar"), "NO")

    permiso_general_color = "blanco" if permiso_general == "ACTIVO" else "rojo"
    puede_operar_color = "blanco" if puede_operar == "SI" else "rojo"

    print("=" * 64)
    print(" MÓDULO MATRIX SUPERIOR — SHIRLY TRADING INTELLIGENCE ")
    print("=" * 64)
    print()
    print(f"Hora PC:               {limpiar_texto(data.get('hora_pc'))}")
    print(f"Archivo entrada:       {limpiar_texto(data.get('archivo_entrada'))}")
    print("-" * 64)
    print()
    print(f"Dirección 1D:          {limpiar_texto(data.get('direccion_1d'))}")
    print(f"Dirección 4H:          {limpiar_texto(data.get('direccion_4h'))}")
    print(f"Alineación superior:   {limpiar_texto(data.get('alineacion_superior'))}")
    print(f"Permiso superior:      {limpiar_texto(data.get('permiso_superior'))}")
    print(f"Permiso general:       {color_texto(permiso_general, permiso_general_color)}")
    print(f"Estado superior:       {color_texto(estado_superior, color_estado)}")
    print()
    print(f"VISIÓN MATRIX:         {color_texto(vision_matrix, color_vision)}")
    print(f"Bloqueo superior act.: {limpiar_texto(data.get('bloqueo_superior_activo'))}")
    print(f"Puede operar:          {color_texto(puede_operar, puede_operar_color)}")
    print(f"Motivo:                {limpiar_texto(data.get('motivo'))}")
    print()
    print("=" * 64)
    print(f"Guardado en:           {ARCHIVO_SALIDA}")
    print(f"Actualiza cada {CADA_SEGUNDOS} segundos")
    print("=" * 64)
    print()


def main():
    activar_ansi_windows()

    while True:
        try:
            estado = construir_estado()
            guardar_json(ARCHIVO_SALIDA, estado)
            imprimir_estado(estado)
        except Exception as e:
            os.system("cls")
            print("=" * 64)
            print(" ERROR EN MÓDULO MATRIX SUPERIOR ")
            print("=" * 64)
            print()
            print(f"Hora PC: {ahora()}")
            print(f"Error:   {e}")
            print()
        time.sleep(CADA_SEGUNDOS)


if __name__ == "__main__":
    main()