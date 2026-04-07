# -*- coding: utf-8 -*-
"""
MÓDULO RANGO ACTIVO — SHIRLY TRADING INTELLIGENCE
-------------------------------------------------
Objetivo:
- Detectar si un activo está realmente en rango
- Decir claramente:
    EN RANGO
    FUERA DE RANGO

Base:
- Lee lobo_eventos.json
- Usa porcentaje diario del activo

Regla inicial simple:
- |movimiento| < 1.5%  → EN RANGO
- |movimiento| >= 1.5% → FUERA DE RANGO

Salida:
- rango_activo_estado.json

No opera.
No rompe nada.
Solo clasifica para no perder tiempo mirando activos muertos.
"""

import os
import json
import time
from datetime import datetime

ARCHIVO_ENTRADA = "lobo_eventos.json"
ARCHIVO_SALIDA = "rango_activo_estado.json"

CADA_SEGUNDOS = 10


# ============================================================
# UTILIDADES
# ============================================================
def leer_json_si_existe(ruta: str):
    if not os.path.exists(ruta):
        return None
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def guardar_json(ruta: str, data: dict):
    try:
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def ahora_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def a_float(valor, default=0.0):
    try:
        if valor is None:
            return default
        if isinstance(valor, str):
            valor = valor.replace("%", "").replace(",", ".").strip()
        return float(valor)
    except Exception:
        return default


def normalizar_simbolo(valor):
    return str(valor or "").upper().strip()


def sacar_simbolo(item):
    if not isinstance(item, dict):
        return ""

    for clave in ["symbol", "simbolo", "activo", "ticker", "par"]:
        if clave in item:
            s = normalizar_simbolo(item.get(clave))
            if s:
                return s

    return ""


def sacar_pct(item):
    if not isinstance(item, dict):
        return 0.0

    for clave in [
        "pct_24h",
        "porcentaje",
        "cambio_pct",
        "pct",
        "variacion_pct",
        "cambio",
        "subida_pct",
        "caida_pct",
        "score_pct"
    ]:
        if clave in item:
            return a_float(item.get(clave), 0.0)

    return 0.0


def extraer_lista(data):
    if data is None:
        return []

    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for clave in ["eventos", "activos", "ranking", "data", "items"]:
            lista = data.get(clave)
            if isinstance(lista, list):
                return lista

    return []


# ============================================================
# LÓGICA RANGO
# ============================================================
def clasificar_activo(simbolo, pct):
    fuerza = abs(pct)

    if fuerza < 1.5:
        estado = "EN RANGO"
        motivo = "movimiento débil"
    else:
        estado = "FUERA DE RANGO"
        motivo = "movimiento suficiente"

    return {
        "symbol": simbolo,
        "pct": pct,
        "estado": estado,
        "motivo": motivo
    }


def construir_estado():
    data = leer_json_si_existe(ARCHIVO_ENTRADA)
    lista = extraer_lista(data)

    if not lista:
        return {
            "actualizado": ahora_str(),
            "estado_general": "SIN DATOS",
            "activos": [],
            "origen": "modulo_rango_activo"
        }

    activos = []

    for item in lista:
        simbolo = sacar_simbolo(item)
        if not simbolo:
            continue

        pct = sacar_pct(item)

        activos.append(clasificar_activo(simbolo, pct))

    # BTC siempre visible arriba
    activos.sort(key=lambda x: (x["symbol"] != "BTCUSDC", x["symbol"]))

    return {
        "actualizado": ahora_str(),
        "estado_general": "OK",
        "activos": activos,
        "origen": "modulo_rango_activo"
    }


# ============================================================
# VISUAL
# ============================================================
def imprimir(res):
    print("===============================================")
    print("MÓDULO RANGO ACTIVO")
    print("Hora España:", res.get("actualizado"))
    print("Estado:", res.get("estado_general"))

    activos = res.get("activos", [])

    if not activos:
        print("Sin activos todavía.")
    else:
        for a in activos[:10]:
            print(
                f'{a["symbol"]} → {a["estado"]} | '
                f'{a["pct"]:.2f}% | {a["motivo"]}'
            )

    print("Guarda:", ARCHIVO_SALIDA)
    print("===============================================")


# ============================================================
# MAIN
# ============================================================
def main():
    while True:
        res = construir_estado()
        guardar_json(ARCHIVO_SALIDA, res)
        imprimir(res)
        time.sleep(CADA_SEGUNDOS)


if __name__ == "__main__":
    main()