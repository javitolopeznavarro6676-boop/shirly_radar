# -*- coding: utf-8 -*-

"""
CLASIFICADOR DE TIPO DE DÍA — SHIRLY (BTC)
Todo en castellano.
Solo avisa cuando cambia:
- Tipo de día
- Zona actual (cerca del suelo / centro / cerca del techo)

No genera señales de entrada.
No modifica el motor.
Lee el estado del rango desde: estado_rango_dinamico.json
"""

import json
import os
import time

ARCHIVO_ESTADO = "estado_rango_dinamico.json"
INTERVALO = 20  # segundos

ultimo_mensaje = None


def leer_estado():
    if not os.path.exists(ARCHIVO_ESTADO):
        return None
    try:
        with open(ARCHIVO_ESTADO, "r", encoding="utf-8") as f:
            return json.load(f) or None
    except Exception:
        return None


def calcular_zona(precio: float, max_dia: float, min_dia: float):
    rango = max(0.0, max_dia - min_dia)
    if rango <= 0:
        return None, None

    # Posición normalizada 0..1 dentro del rango
    posicion = (precio - min_dia) / rango

    # Zonas simples y claras
    if posicion <= 0.20:
        return "CERCA DEL SUELO", posicion
    if posicion >= 0.80:
        return "CERCA DEL TECHO", posicion
    return "ZONA CENTRAL", posicion


def clasificar_tipo_dia(precio: float, max_dia: float, min_dia: float):
    rango = max(0.0, max_dia - min_dia)
    if rango <= 0:
        return None

    zona, pos = calcular_zona(precio, max_dia, min_dia)
    if zona is None:
        return None

    # Clasificación simple (sin jerga)
    if rango < 1500:
        return "DÍA LATERAL (RANGO)"
    if zona == "CERCA DEL SUELO":
        return "DÍA DE PRESIÓN BAJISTA (AMPLITUD ACTIVA)"
    if zona == "CERCA DEL TECHO":
        return "DÍA DE PRESIÓN ALCISTA (AMPLITUD ACTIVA)"
    return "DÍA DE AMPLITUD MEDIA"


def extraer_datos(estado):
    """
    Usa:
    - prev_rango (baseline vigente)
    - last_snapshot (precio actual)
    """
    prev = (estado or {}).get("prev_rango", {}) or {}
    snap = (estado or {}).get("last_snapshot", {}) or {}

    max_dia = float(prev.get("hod", 0.0) or 0.0)
    min_dia = float(prev.get("lod", 0.0) or 0.0)
    rango = float(prev.get("rango_abs", 0.0) or (max_dia - min_dia))

    precio = float(snap.get("close", 0.0) or 0.0)

    if max_dia <= 0 or min_dia <= 0 or precio <= 0:
        return None

    return {
        "precio": precio,
        "max_dia": max_dia,
        "min_dia": min_dia,
        "rango": max(0.0, rango)
    }


def main():
    global ultimo_mensaje

    print("=======================================================")
    print("🧠 CLASIFICADOR DE TIPO DE DÍA — BTC")
    print("Solo avisará cuando cambie (tipo de día o zona).")
    print("=======================================================")

    while True:
        estado = leer_estado()
        datos = extraer_datos(estado)

        if datos:
            precio = datos["precio"]
            max_dia = datos["max_dia"]
            min_dia = datos["min_dia"]
            rango = datos["rango"]

            tipo = clasificar_tipo_dia(precio, max_dia, min_dia)
            zona, posicion = calcular_zona(precio, max_dia, min_dia)

            if tipo and zona and posicion is not None:
                mensaje = (
                    f"🧠 TIPO DE DÍA: {tipo}\n"
                    f"📍 ZONA ACTUAL: {zona} (posición {posicion*100:.0f}% del rango)\n"
                    f"Precio: {precio:.2f} | Máx Día: {max_dia:.2f} | Mín Día: {min_dia:.2f} | Rango: {rango:.2f}"
                )

                if mensaje != ultimo_mensaje:
                    print("\n" + mensaje)
                    print("-------------------------------------------------------")
                    ultimo_mensaje = mensaje

        time.sleep(INTERVALO)


if __name__ == "__main__":
    main()