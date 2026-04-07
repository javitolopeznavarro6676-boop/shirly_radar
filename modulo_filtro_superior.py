# -*- coding: utf-8 -*-
"""
MÓDULO FILTRO SUPERIOR — SHIRLY TRADING INTELLIGENCE

Objetivo:
- Leer contexto_superior_estado.json
- Traducir el contexto superior a permiso general operativo
- Mantener coherencia entre:
    * FAVOR OSO
    * FAVOR TORO
    * RANGO
    * TRANSICIÓN
- Guardar salida oficial en:
    filtro_superior_estado.json
"""

import os
import json
import time
from datetime import datetime

ARCHIVO_ENTRADA = "contexto_superior_estado.json"
ARCHIVO_SALIDA = "filtro_superior_estado.json"
CADA_SEGUNDOS = 10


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


def traducir_permiso_general(estado_superior, permiso_superior):
    """
    Reglas del filtro:
    - FAVOR OSO + permiso SI  -> ACTIVO
    - FAVOR TORO + permiso SI -> ACTIVO
    - RANGO                   -> BLOQUEADO
    - TRANSICIÓN              -> BLOQUEADO
    - cualquier otro caso     -> BLOQUEADO
    """
    estado = limpiar_texto(estado_superior, "RANGO").upper()
    permiso = limpiar_texto(permiso_superior, "NO").upper()

    if estado == "FAVOR OSO" and permiso == "SI":
        return "ACTIVO", "Filtro autoriza operativa a favor OSO"

    if estado == "FAVOR TORO" and permiso == "SI":
        return "ACTIVO", "Filtro autoriza operativa a favor TORO"

    if estado == "RANGO":
        return "BLOQUEADO", "Filtro bloquea por mercado en rango"

    if estado == "TRANSICIÓN":
        return "BLOQUEADO", "Filtro bloquea por mercado en transición"

    return "BLOQUEADO", "Filtro bloquea por falta de permiso superior claro"


def construir_estado():
    entrada = leer_json_si_existe(ARCHIVO_ENTRADA)

    if not entrada:
        return {
            "hora_pc": ahora(),
            "archivo_entrada": ARCHIVO_ENTRADA,
            "direccion_1d": "RANGO",
            "direccion_4h": "RANGO",
            "alineacion_superior": "NO",
            "permiso_superior": "NO",
            "estado_superior": "RANGO",
            "permiso_general": "BLOQUEADO",
            "motivo": "No existe contexto_superior_estado.json"
        }

    direccion_1d = limpiar_texto(entrada.get("direccion_1d"), "RANGO")
    direccion_4h = limpiar_texto(entrada.get("direccion_4h"), "RANGO")
    alineacion_superior = limpiar_texto(entrada.get("alineacion_superior"), "NO")
    permiso_superior = limpiar_texto(entrada.get("permiso_superior"), "NO")
    estado_superior = limpiar_texto(entrada.get("estado_superior"), "RANGO")

    permiso_general, motivo_filtro = traducir_permiso_general(
        estado_superior,
        permiso_superior
    )

    motivo_contexto = limpiar_texto(entrada.get("motivo"), "Sin motivo de contexto")

    data = {
        "hora_pc": ahora(),
        "archivo_entrada": ARCHIVO_ENTRADA,
        "direccion_1d": direccion_1d,
        "direccion_4h": direccion_4h,
        "alineacion_superior": alineacion_superior,
        "permiso_superior": permiso_superior,
        "estado_superior": estado_superior,
        "permiso_general": permiso_general,
        "motivo": motivo_contexto,
        "motivo_filtro": motivo_filtro
    }

    return data


def imprimir_estado(data):
    os.system("cls")

    print("=" * 64)
    print(" MÓDULO FILTRO SUPERIOR — SHIRLY TRADING INTELLIGENCE ")
    print("=" * 64)
    print()
    print(f"Hora PC:              {limpiar_texto(data.get('hora_pc'))}")
    print(f"Archivo entrada:      {limpiar_texto(data.get('archivo_entrada'))}")
    print("-" * 64)
    print()
    print(f"Dirección 1D:         {limpiar_texto(data.get('direccion_1d'))}")
    print(f"Dirección 4H:         {limpiar_texto(data.get('direccion_4h'))}")
    print(f"Alineación superior:  {limpiar_texto(data.get('alineacion_superior'))}")
    print(f"Permiso superior:     {limpiar_texto(data.get('permiso_superior'))}")
    print(f"Estado superior:      {limpiar_texto(data.get('estado_superior'))}")
    print(f"Permiso general:      {limpiar_texto(data.get('permiso_general'))}")
    print(f"Motivo:               {limpiar_texto(data.get('motivo'))}")
    print(f"Motivo filtro:        {limpiar_texto(data.get('motivo_filtro'))}")
    print()
    print(f"Guardado en:          {ARCHIVO_SALIDA}")
    print(f"Actualiza cada {CADA_SEGUNDOS} segundos")
    print()


def main():
    while True:
        try:
            estado = construir_estado()
            guardar_json(ARCHIVO_SALIDA, estado)
            imprimir_estado(estado)
        except Exception as e:
            os.system("cls")
            print("=" * 64)
            print(" ERROR EN MÓDULO FILTRO SUPERIOR ")
            print("=" * 64)
            print()
            print(f"Hora PC: {ahora()}")
            print(f"Error:   {e}")
            print()
        time.sleep(CADA_SEGUNDOS)


if __name__ == "__main__":
    main()