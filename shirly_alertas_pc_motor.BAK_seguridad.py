# -*- coding: utf-8 -*-
"""
MODULO SCALPING INTELIGENTE — SHIRLY TRADING INTELLIGENCE
VERSIÓN CON RATÓN INTEGRADO
"""

import os
import json
import time
from datetime import datetime

ARCHIVO_LOBO = "lobo_eventos.json"
ARCHIVO_MATRIX = "matrix_superior_estado.json"
ARCHIVO_SALIDA = "scalping_estado.json"

CADA_SEGUNDOS = 10


# ============================================================
# UTILIDADES
# ============================================================

def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def limpiar():
    os.system("cls" if os.name == "nt" else "clear")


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


# ============================================================
# MATRIX
# ============================================================

def extraer_favor_matrix(data_matrix):
    if not data_matrix:
        return "SIN DATOS"

    textos = []

    for v in data_matrix.values():
        if isinstance(v, str):
            textos.append(v.upper())

    texto_total = " | ".join(textos)

    if "FAVOR OSO" in texto_total:
        return "FAVOR OSO"
    if "FAVOR TORO" in texto_total:
        return "FAVOR TORO"
    if "OSO" in texto_total and "TORO" not in texto_total:
        return "FAVOR OSO"
    if "TORO" in texto_total and "OSO" not in texto_total:
        return "FAVOR TORO"

    return "RANGO"


# ============================================================
# LOBO
# ============================================================

def normalizar_evento(evento):
    return {
        "symbol": str(evento.get("symbol", "")).upper(),
        "tipo": str(evento.get("tipo", "")).upper(),
        "direccion": str(evento.get("direccion", "")).upper(),
        "tendencia": str(evento.get("tendencia", "DESCONOCIDO")).upper(),
        "precio": evento.get("precio"),
        "pct": float(evento.get("pct", 0)),
        "hora_pc": evento.get("hora_pc", ahora())
    }


def es_evento_valido(evento):
    tipo = evento["tipo"]
    pct = abs(evento["pct"])

    if tipo == "BTC":
        return pct >= 2.0
    if tipo == "ALT":
        return pct >= 4.0
    return pct >= 4.0


def cargar_eventos_lobo():
    data = leer_json_si_existe(ARCHIVO_LOBO)
    if not data:
        return [], []

    eventos = [normalizar_evento(e) for e in data.get("eventos", [])]
    validos = [e for e in eventos if es_evento_valido(e)]

    return eventos, validos


# ============================================================
# RATÓN
# ============================================================

def detectar_raton(evento, favor_matrix):
    tipo = evento["tipo"]
    direccion = evento["direccion"]
    pct = abs(evento["pct"])

    if tipo != "ALT":
        return False

    if favor_matrix == "FAVOR OSO":
        if direccion == "SUBIDA" and pct >= 8.0:
            return True

    if favor_matrix == "FAVOR TORO":
        if direccion == "BAJADA" and pct >= 8.0:
            return True

    return False


# ============================================================
# SCORE
# ============================================================

def score_evento_espejo(evento, favor_matrix):
    score = 0.0

    direccion = evento["direccion"]
    tipo = evento["tipo"]
    pct = abs(evento["pct"])

    if favor_matrix == "FAVOR OSO":
        if direccion == "SUBIDA":
            score += 100
        else:
            score -= 50

    elif favor_matrix == "FAVOR TORO":
        if direccion == "BAJADA":
            score += 100
        else:
            score -= 50

    if tipo == "ALT":
        score += 20
    elif tipo == "BTC":
        score += 10

    score += pct * 5

    return round(score, 2)


def elegir_mejor_evento(eventos_validos, favor_matrix):
    if not eventos_validos:
        return None

    mejores = []

    for e in eventos_validos:
        item = dict(e)
        item["score"] = score_evento_espejo(e, favor_matrix)
        item["raton"] = detectar_raton(e, favor_matrix)
        mejores.append(item)

    mejores.sort(key=lambda x: x["score"], reverse=True)
    return mejores[0]


# ============================================================
# CLASIFICACIÓN
# ============================================================

def clasificar_operativa(mejor_evento, favor_matrix):
    if not mejor_evento:
        return "NO APLICA", "ESPERAR", "LOBO sin eventos válidos"

    symbol = mejor_evento["symbol"]
    tipo = mejor_evento["tipo"]
    direccion = mejor_evento["direccion"]
    pct = abs(mejor_evento["pct"])
    raton = mejor_evento.get("raton", False)

    if raton:
        return (
            "RATÓN DETECTADO",
            "VIGILAR ANOMALÍA",
            f"{symbol} se sale demasiado del rango normal. Posible trampa o exceso."
        )

    if favor_matrix == "FAVOR OSO":
        if direccion == "SUBIDA":
            if tipo == "ALT" and pct >= 8:
                return (
                    "CORTO CLARO",
                    "VIGILAR DISPARO",
                    f"{symbol} sube demasiado contra contexto OSO."
                )
            elif tipo == "ALT" and pct >= 4:
                return (
                    "CORTO PRUDENTE",
                    "VIGILAR RECHAZO",
                    f"{symbol} sube contra contexto OSO."
                )
        else:
            return (
                "NO APLICA",
                "ESPERAR",
                f"{symbol} ya cae a favor del contexto OSO. No conviene perseguir."
            )

    if favor_matrix == "FAVOR TORO":
        if direccion == "BAJADA":
            if tipo == "ALT" and pct >= 8:
                return (
                    "LARGO CLARO",
                    "VIGILAR DISPARO",
                    f"{symbol} cae demasiado contra contexto TORO."
                )
            elif tipo == "ALT" and pct >= 4:
                return (
                    "LARGO PRUDENTE",
                    "VIGILAR REBOTE",
                    f"{symbol} cae contra contexto TORO."
                )
        else:
            return (
                "NO APLICA",
                "ESPERAR",
                f"{symbol} ya sube a favor del contexto TORO. No conviene perseguir."
            )

    return (
        "NO APLICA",
        "ESPERAR",
        "Contexto superior no claro."
    )


# ============================================================
# ESTADO FINAL
# ============================================================

def construir_estado():
    matrix = leer_json_si_existe(ARCHIVO_MATRIX)
    favor = extraer_favor_matrix(matrix)

    eventos_detectados, eventos_validos = cargar_eventos_lobo()

    mejor = elegir_mejor_evento(eventos_validos, favor)

    clasificacion, accion, motivo = clasificar_operativa(mejor, favor)

    estado = {
        "hora_pc": ahora(),
        "favor_matrix": favor,
        "eventos_lobo_detectados": len(eventos_detectados),
        "eventos_validos": len(eventos_validos),
        "clasificacion": clasificacion,
        "accion": accion,
        "motivo": motivo,
        "mejor_evento": mejor
    }

    guardar_json(ARCHIVO_SALIDA, estado)
    return estado


# ============================================================
# PANTALLA
# ============================================================

def imprimir_estado(estado):
    limpiar()

    print("=" * 62)
    print("MODULO SCALPING INTELIGENTE — SHIRLY TRADING INTELLIGENCE")
    print("=" * 62)

    print(f"Hora PC:                {estado['hora_pc']}")
    print(f"Favor Matrix:           {estado['favor_matrix']}")
    print(f"Eventos LOBO detectados:{estado['eventos_lobo_detectados']:4}")
    print(f"Eventos válidos:        {estado['eventos_validos']:4}")

    print("-" * 62)

    mejor = estado["mejor_evento"]

    if mejor:
        print("MEJOR EVENTO:")
        print(f"   Symbol:              {mejor['symbol']}")
        print(f"   Tipo:                {mejor['tipo']}")
        print(f"   Dirección:           {mejor['direccion']}")
        print(f"   % Movimiento:        {mejor['pct']}")
        print(f"   Precio:              {mejor['precio']}")
        print(f"   Score espejo:        {mejor['score']}")
        print(f"   Ratón:               {mejor.get('raton')}")

    print("-" * 62)
    print(f"Clasificación:          {estado['clasificacion']}")
    print(f"Acción:                 {estado['accion']}")
    print(f"Motivo:                 {estado['motivo']}")

    print("=" * 62)


# ============================================================
# MAIN
# ============================================================

def main():
    while True:
        try:
            estado = construir_estado()
            imprimir_estado(estado)
            time.sleep(CADA_SEGUNDOS)

        except KeyboardInterrupt:
            print("\nScalping detenido.")
            break

        except Exception as e:
            print("ERROR:", e)
            time.sleep(CADA_SEGUNDOS)


if __name__ == "__main__":
    main()