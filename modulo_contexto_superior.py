# -*- coding: utf-8 -*-
"""
MÓDULO CONTEXTO SUPERIOR — SHIRLY TRADING INTELLIGENCE

Objetivo:
- Leer contexto superior real desde:
    1) lobo_eventos.json (prioridad BTC)
    2) ciclo_macro.json
    3) estructura_1h_estado.json
- Construir una visión superior coherente
- Detectar:
    * FAVOR OSO
    * FAVOR TORO
    * RANGO
    * TRANSICIÓN
- Detectar también:
    * TODO QUIETO
- Guardar salida oficial en:
    contexto_superior_estado.json
"""

import os
import json
import time
from datetime import datetime

ARCHIVO_SALIDA = "contexto_superior_estado.json"
ARCHIVO_MEMORIA = "contexto_superior_memoria.json"
ARCHIVO_LOBO = "lobo_eventos.json"
ARCHIVO_CICLO = "ciclo_macro.json"
ARCHIVO_ESTRUCTURA_1H = "estructura_1h_estado.json"

CADA_SEGUNDOS = 10
CICLOS_TODO_QUIETO = 3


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


def normalizar_direccion(valor):
    if not valor:
        return "RANGO"

    texto = str(valor).strip().upper()

    equivalencias = {
        "BAJISTA": "OSO",
        "ALCISTA": "TORO",
        "SHORT": "OSO",
        "LONG": "TORO",
        "SELL": "OSO",
        "BUY": "TORO",
        "NEUTRO": "RANGO",
        "LATERAL": "RANGO",
    }

    texto = equivalencias.get(texto, texto)

    if texto in ("OSO", "TORO", "RANGO"):
        return texto

    return "RANGO"


def leer_btc_desde_lobo():
    """
    Busca BTC dentro de lobo_eventos.json.
    Acepta varios formatos de símbolo por seguridad.
    """
    data = leer_json_si_existe(ARCHIVO_LOBO)
    if not data:
        return None

    eventos = data.get("eventos", [])
    if not isinstance(eventos, list):
        return None

    simbolos_btc_validos = {"BTCUSDT", "BTCUSDC", "BTC"}

    for evento in eventos:
        if not isinstance(evento, dict):
            continue

        symbol = str(evento.get("symbol", "")).upper().strip()
        if symbol not in simbolos_btc_validos:
            continue

        direccion = str(evento.get("direccion", "")).upper().strip()

        if direccion == "SUBIDA":
            return {
                "direccion_btc_lobo": "TORO",
                "motivo_btc_lobo": "BTC detectado en LOBO con subida fuerte"
            }

        if direccion == "CAIDA":
            return {
                "direccion_btc_lobo": "OSO",
                "motivo_btc_lobo": "BTC detectado en LOBO con caída fuerte"
            }

    return None


def leer_direccion_1d():
    """
    Prioridad:
    1) BTC desde LOBO
    2) dirección_base desde ciclo_macro.json
    """
    btc_lobo = leer_btc_desde_lobo()
    if btc_lobo:
        return btc_lobo["direccion_btc_lobo"], btc_lobo["motivo_btc_lobo"]

    ciclo = leer_json_si_existe(ARCHIVO_CICLO)
    if ciclo and isinstance(ciclo, dict):
        direccion_base = normalizar_direccion(
            ciclo.get("direccion_base", ciclo.get("sesgo_base"))
        )
        return direccion_base, "BTC no aparece en LOBO; 1D tomada desde ciclo_macro.json"

    return "RANGO", "Sin datos de LOBO ni de ciclo_macro.json"


def leer_direccion_4h():
    """
    4H se apoya en la estructura 1H ya calculada por otro módulo.
    """
    estructura = leer_json_si_existe(ARCHIVO_ESTRUCTURA_1H)
    if estructura and isinstance(estructura, dict):
        direccion_1h = normalizar_direccion(
            estructura.get("direccion_1h", estructura.get("sesgo_1h"))
        )
        return direccion_1h, "4H tomada desde estructura_1h_estado.json"

    return "RANGO", "Sin datos de estructura_1h_estado.json"


def decidir_estado_superior(direccion_1d, direccion_4h):
    """
    Reglas:
    - OSO + OSO   -> FAVOR OSO
    - TORO + TORO -> FAVOR TORO
    - RANGO + RANGO -> RANGO
    - cualquier contradicción fuerte -> TRANSICIÓN
    - mezclas con RANGO:
        OSO + RANGO / RANGO + OSO -> FAVOR OSO
        TORO + RANGO / RANGO + TORO -> FAVOR TORO
    """
    d1 = normalizar_direccion(direccion_1d)
    d4 = normalizar_direccion(direccion_4h)

    if d1 == "OSO" and d4 == "OSO":
        return "FAVOR OSO", "SI", "SI", "BTC en dirección OSO"

    if d1 == "TORO" and d4 == "TORO":
        return "FAVOR TORO", "SI", "SI", "BTC en dirección TORO"

    if d1 == "RANGO" and d4 == "RANGO":
        return "RANGO", "NO", "NO", "Sin dirección superior clara"

    if (d1 == "OSO" and d4 == "TORO") or (d1 == "TORO" and d4 == "OSO"):
        return "TRANSICIÓN", "NO", "NO", "Contradicción fina entre 1D y 4H"

    if d1 == "OSO" and d4 == "RANGO":
        return "FAVOR OSO", "NO", "SI", "1D manda OSO; 4H aún sin confirmar"

    if d1 == "RANGO" and d4 == "OSO":
        return "FAVOR OSO", "NO", "SI", "4H cae a OSO dentro de contexto neutro"

    if d1 == "TORO" and d4 == "RANGO":
        return "FAVOR TORO", "NO", "SI", "1D manda TORO; 4H aún sin confirmar"

    if d1 == "RANGO" and d4 == "TORO":
        return "FAVOR TORO", "NO", "SI", "4H sube a TORO dentro de contexto neutro"

    return "RANGO", "NO", "NO", "Contexto superior no concluyente"


def cargar_memoria_contexto():
    data = leer_json_si_existe(ARCHIVO_MEMORIA)
    if isinstance(data, dict):
        return data
    return {
        "ultima_clave": "",
        "repeticiones": 0
    }


def construir_clave_contexto(direccion_1d, direccion_4h, estado_superior):
    return f"{direccion_1d}|{direccion_4h}|{estado_superior}"


def actualizar_memoria_contexto(clave_actual):
    memoria = cargar_memoria_contexto()

    ultima_clave = str(memoria.get("ultima_clave", "")).strip()
    repeticiones = int(memoria.get("repeticiones", 0))

    if clave_actual == ultima_clave:
        repeticiones += 1
    else:
        repeticiones = 1

    nueva_memoria = {
        "ultima_clave": clave_actual,
        "repeticiones": repeticiones,
        "hora_pc": ahora()
    }

    guardar_json(ARCHIVO_MEMORIA, nueva_memoria)
    return repeticiones


def aplicar_detector_todo_quieto(direccion_1d, direccion_4h, estado_superior, alineacion_superior, permiso_superior, motivo):
    """
    Si el contexto se repite varios ciclos seguidos sin cambiar,
    el sistema entiende que BTC está quieto y bloquea permiso superior.
    """
    clave_actual = construir_clave_contexto(direccion_1d, direccion_4h, estado_superior)
    repeticiones = actualizar_memoria_contexto(clave_actual)

    todo_quieto = "NO"
    detalle_quieto = f"Contexto repetido {repeticiones} ciclo(s)."

    if repeticiones >= CICLOS_TODO_QUIETO:
        todo_quieto = "SI"
        permiso_superior = "NO"
        motivo = "TODO QUIETO"
        detalle_quieto = f"BTC lleva {repeticiones} ciclos sin cambio real en contexto superior."

    return permiso_superior, motivo, todo_quieto, repeticiones, detalle_quieto


def construir_estado():
    direccion_1d, motivo_1d = leer_direccion_1d()
    direccion_4h, motivo_4h = leer_direccion_4h()

    estado_superior, alineacion_superior, permiso_superior, motivo = decidir_estado_superior(
        direccion_1d,
        direccion_4h
    )

    permiso_superior, motivo, todo_quieto, repeticiones_contexto, detalle_quieto = aplicar_detector_todo_quieto(
        direccion_1d,
        direccion_4h,
        estado_superior,
        alineacion_superior,
        permiso_superior,
        motivo
    )

    data = {
        "hora_pc": ahora(),
        "direccion_1d": direccion_1d,
        "direccion_4h": direccion_4h,
        "alineacion_superior": alineacion_superior,
        "permiso_superior": permiso_superior,
        "estado_superior": estado_superior,
        "motivo": motivo,
        "detalle_1d": motivo_1d,
        "detalle_4h": motivo_4h,
        "todo_quieto": todo_quieto,
        "repeticiones_contexto": repeticiones_contexto,
        "detalle_quieto": detalle_quieto
    }

    return data


def imprimir_estado(data):
    os.system("cls")

    print("=" * 64)
    print(" MÓDULO CONTEXTO SUPERIOR — SHIRLY TRADING INTELLIGENCE ")
    print("=" * 64)
    print()
    print(f"Hora PC:              {data.get('hora_pc', '-')}")
    print(f"Dirección 1D:         {data.get('direccion_1d', '-')}")
    print(f"Dirección 4H:         {data.get('direccion_4h', '-')}")
    print(f"Alineación superior:  {data.get('alineacion_superior', '-')}")
    print(f"Permiso superior:     {data.get('permiso_superior', '-')}")
    print(f"Estado superior:      {data.get('estado_superior', '-')}")
    print(f"Motivo:               {data.get('motivo', '-')}")
    print()
    print(f"Detalle 1D:           {data.get('detalle_1d', '-')}")
    print(f"Detalle 4H:           {data.get('detalle_4h', '-')}")
    print(f"Todo quieto:          {data.get('todo_quieto', '-')}")
    print(f"Repeticiones:         {data.get('repeticiones_contexto', '-')}")
    print(f"Detalle quieto:       {data.get('detalle_quieto', '-')}")
    print()
    print(f"Guardando en:         {ARCHIVO_SALIDA}")
    print(f"Memoria en:           {ARCHIVO_MEMORIA}")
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
            print(" ERROR EN MÓDULO CONTEXTO SUPERIOR ")
            print("=" * 64)
            print()
            print(f"Hora PC: {ahora()}")
            print(f"Error:   {e}")
            print()
        time.sleep(CADA_SEGUNDOS)


if __name__ == "__main__":
    main()
