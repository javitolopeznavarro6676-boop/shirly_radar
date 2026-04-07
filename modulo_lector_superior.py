# -*- coding: utf-8 -*-
"""
MÓDULO LECTOR SUPERIOR — SHIRLY TRADING INTELLIGENCE

Objetivo:
- Leer contexto_superior_estado.json
- Mostrar estado superior de forma clara
- Confirmar que otro módulo ya puede consumir este archivo
"""

import os
import json
import time
from datetime import datetime

ARCHIVO_ENTRADA = "contexto_superior_estado.json"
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


def construir_estado():
    data = leer_json_si_existe(ARCHIVO_ENTRADA)

    if not data or not isinstance(data, dict):
        return {
            "hora_espana": ahora(),
            "archivo": ARCHIVO_ENTRADA,
            "leido_ok": "NO",
            "direccion_1d": "SIN DATO",
            "direccion_4h": "SIN DATO",
            "alineacion_superior": "SIN DATO",
            "estado_superior": "SIN DATO",
            "permiso_superior": "SIN DATO",
            "motivo": "No se pudo leer contexto superior"
        }

    return {
        "hora_espana": ahora(),
        "archivo": ARCHIVO_ENTRADA,
        "leido_ok": "SÍ",
        "direccion_1d": str(data.get("direccion_1d", "SIN DATO")),
        "direccion_4h": str(data.get("direccion_4h", "SIN DATO")),
        "alineacion_superior": str(data.get("alineacion_superior", "SIN DATO")),
        "estado_superior": str(data.get("estado_superior", "SIN DATO")),
        "permiso_superior": str(data.get("permiso_superior", "SIN DATO")),
        "motivo": str(data.get("motivo", "Sin motivo"))
    }


def imprimir(res):
    print("===============================================")
    print("MÓDULO LECTOR SUPERIOR")
    print("Hora España:", res.get("hora_espana"))
    print("Archivo leído:", res.get("archivo"))
    print("Lectura correcta:", res.get("leido_ok"))
    print("Dirección 1D:", res.get("direccion_1d"))
    print("Dirección 4H:", res.get("direccion_4h"))
    print("Alineación superior:", res.get("alineacion_superior"))
    print("Estado superior:", res.get("estado_superior"))
    print("Permiso superior:", res.get("permiso_superior"))
    print("Motivo:", res.get("motivo"))
    print("===============================================")


def main():
    while True:
        res = construir_estado()
        imprimir(res)
        time.sleep(CADA_SEGUNDOS)


if __name__ == "__main__":
    main()