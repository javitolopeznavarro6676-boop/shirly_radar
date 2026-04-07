# -*- coding: utf-8 -*-
"""
HALCÓN SECTORIAL — CLASIFICADOR AUTOMÁTICO
------------------------------------------
Objetivo:
- Crear automáticamente halcon_sectorial_estado.json
- Clasificar activos en:
    PRIMERA
    SEGUNDA
    TERCERA

Base de trabajo:
- Lee lobo_eventos.json si existe
- Intenta detectar símbolos y fuerza del movimiento
- Si no encuentra datos suficientes, deja BTCUSDC en PRIMERA como base segura

No opera.
No rompe Matrix.
Solo organiza la "línea" de los activos para que Halcón 5M sepa dónde está BTC
y, más adelante, el resto de activos.

Salida:
- halcon_sectorial_estado.json
"""

import os
import json
import time
from datetime import datetime

ARCHIVO_ENTRADA = "lobo_eventos.json"
ARCHIVO_SALIDA = "halcon_sectorial_estado.json"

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
    v = str(valor or "").upper().strip()
    if not v:
        return ""
    return v


def es_btc(simbolo: str) -> bool:
    s = normalizar_simbolo(simbolo)
    return s in ["BTC", "BTCUSDC", "BTCUSDT"] or s.startswith("BTC")


def sacar_simbolo(item: dict) -> str:
    if not isinstance(item, dict):
        return ""
    for clave in ["symbol", "simbolo", "activo", "ticker", "par"]:
        if clave in item:
            s = normalizar_simbolo(item.get(clave))
            if s:
                return s
    return ""


def sacar_pct(item: dict) -> float:
    """
    Intenta detectar el porcentaje de fuerza del activo.
    """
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
            return abs(a_float(item.get(clave), 0.0))

    return 0.0


def sacar_score(item: dict) -> float:
    """
    Si el evento trae score, lo usamos.
    Si no, usamos el porcentaje como score base.
    """
    if not isinstance(item, dict):
        return 0.0

    if "score" in item:
        return a_float(item.get("score"), 0.0)

    return sacar_pct(item)


def extraer_lista_activos(data):
    """
    Admite varios formatos de lobo_eventos.json:
    - lista directa
    - {"eventos": [...]}
    - {"activos": [...]}
    - {"ranking": [...]}
    """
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
# CLASIFICACIÓN
# ============================================================
def construir_base_segura():
    return {
        "lineas": {
            "PRIMERA": ["BTCUSDC"],
            "SEGUNDA": [],
            "TERCERA": []
        },
        "ranking": [
            {
                "symbol": "BTCUSDC",
                "linea": "PRIMERA",
                "score": 9999.0,
                "motivo": "activo maestro base"
            }
        ],
        "activos": [
            {
                "symbol": "BTCUSDC",
                "linea": "PRIMERA",
                "score": 9999.0,
                "motivo": "activo maestro base"
            }
        ],
        "actualizado": ahora_str(),
        "origen": "halcon_sectorial_auto"
    }


def clasificar_activos(lista):
    """
    Crea ranking por score.
    Reglas simples y seguras:
    - orden descendente por score
    - BTCUSDC siempre existe
    - BTCUSDC siempre se fuerza al menos a PRIMERA
    """

    mapa = {}

    # 1) Recorremos activos detectados
    for item in lista:
        if not isinstance(item, dict):
            continue

        simbolo = sacar_simbolo(item)
        if not simbolo:
            continue

        score = sacar_score(item)
        pct = sacar_pct(item)

        motivo = f"score={score:.2f} | fuerza={pct:.2f}%"

        # si ya existe, nos quedamos con el score más alto
        if simbolo not in mapa or score > mapa[simbolo]["score"]:
            mapa[simbolo] = {
                "symbol": simbolo,
                "score": score,
                "motivo": motivo
            }

    # 2) Si no vino BTC, lo añadimos
    btc_detectado = any(es_btc(s) for s in mapa.keys())
    if not btc_detectado:
        mapa["BTCUSDC"] = {
            "symbol": "BTCUSDC",
            "score": 9999.0,
            "motivo": "activo maestro base"
        }
    else:
        # Si BTC está con otro nombre, lo mantenemos y lo reforzamos
        for s in list(mapa.keys()):
            if es_btc(s):
                mapa[s]["score"] = max(mapa[s]["score"], 9999.0)
                if "activo maestro" not in mapa[s]["motivo"].lower():
                    mapa[s]["motivo"] += " | activo maestro"
                break

    # 3) Ordenar por score descendente
    ranking = sorted(
        mapa.values(),
        key=lambda x: (-x.get("score", 0.0), x.get("symbol", ""))
    )

    # 4) Reparto en líneas
    primera = []
    segunda = []
    tercera = []

    for i, item in enumerate(ranking):
        simbolo = item["symbol"]

        if i < 3:
            linea = "PRIMERA"
            primera.append(simbolo)
        elif i < 7:
            linea = "SEGUNDA"
            segunda.append(simbolo)
        else:
            linea = "TERCERA"
            tercera.append(simbolo)

        item["linea"] = linea

    # 5) Garantía extra: BTC siempre en PRIMERA
    btc_en_primera = any(es_btc(s) for s in primera)
    if not btc_en_primera:
        # buscar BTC en segunda o tercera y subirlo
        for grupo in [segunda, tercera]:
            for s in list(grupo):
                if es_btc(s):
                    grupo.remove(s)
                    if s not in primera:
                        primera.insert(0, s)
                    break

        # corregir línea dentro del ranking
        for item in ranking:
            if es_btc(item["symbol"]):
                item["linea"] = "PRIMERA"

    salida = {
        "lineas": {
            "PRIMERA": primera,
            "SEGUNDA": segunda,
            "TERCERA": tercera
        },
        "ranking": ranking,
        "activos": ranking,
        "actualizado": ahora_str(),
        "origen": "halcon_sectorial_auto"
    }

    return salida


def construir_sectorial():
    data = leer_json_si_existe(ARCHIVO_ENTRADA)
    lista = extraer_lista_activos(data)

    if not lista:
        return construir_base_segura()

    try:
        return clasificar_activos(lista)
    except Exception:
        return construir_base_segura()


# ============================================================
# VISUAL
# ============================================================
def imprimir_estado(res):
    lineas = res.get("lineas", {})
    primera = lineas.get("PRIMERA", [])
    segunda = lineas.get("SEGUNDA", [])
    tercera = lineas.get("TERCERA", [])

    print("===============================================")
    print("HALCÓN SECTORIAL — Clasificación automática")
    print("Hora España:", res.get("actualizado"))
    print("Origen:", res.get("origen"))
    print("PRIMERA:", ", ".join(primera) if primera else "vacía")
    print("SEGUNDA:", ", ".join(segunda) if segunda else "vacía")
    print("TERCERA:", ", ".join(tercera) if tercera else "vacía")
    print("Guarda:", ARCHIVO_SALIDA)
    print("===============================================")


# ============================================================
# MAIN
# ============================================================
def main():
    while True:
        res = construir_sectorial()
        guardar_json(ARCHIVO_SALIDA, res)
        imprimir_estado(res)
        time.sleep(CADA_SEGUNDOS)


if __name__ == "__main__":
    main()