# -*- coding: utf-8 -*-
"""
MODULO CONTADOR TRAMPAS — SHIRLY TRADING INTELLIGENCE

OBJETIVO:
- Leer eventos detectados por LOBO
- Detectar movimientos contra el superior
- Registrar candidatas a trampa
- Confirmar trampas si el precio gira a favor del superior
- Contar trampas alcistas / bajistas
- Guardar estado en trampas_estado.json

DEFINICIÓN OPERATIVA INICIAL:
- FAVOR OSO + subida fuerte contra superior -> posible trampa alcista
- FAVOR TORO + caída fuerte contra superior -> posible trampa bajista

CONFIRMACIÓN:
- Trampa alcista confirmada: el precio cae un % mínimo desde el pico/evento
- Trampa bajista confirmada: el precio sube un % mínimo desde el suelo/evento

NOTA:
- Este módulo NO opera.
- Solo observa, clasifica y aprende.
"""

import os
import json
import time
import ctypes
import requests
from datetime import datetime

try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None

# ============================================================
# ACTIVAR ANSI EN WINDOWS CMD
# ============================================================
try:
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.GetStdHandle(-11)
    mode = ctypes.c_uint32()
    if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
        kernel32.SetConsoleMode(handle, mode.value | 0x0004)
except:
    pass

# ============================================================
# CONFIG
# ============================================================

ARCHIVO_LOBO = "lobo_eventos.json"
ARCHIVO_MATRIX = "matrix_superior_estado.json"
ARCHIVO_SALIDA = "trampas_estado.json"

BINANCE_TICKER_URL = "https://api.binance.com/api/v3/ticker/price"

CADA_SEGUNDOS = 10

# Confirmación mínima de giro desde el precio del evento
# Puedes afinarlo luego, pero para arrancar bien:
UMBRAL_CONFIRMACION_TRAMPA_ALT = 0.80   # %
UMBRAL_CONFIRMACION_TRAMPA_BTC = 0.35   # %

# Tiempo máximo para seguir vigilando una candidata
VENTANA_CONFIRMACION_SEGUNDOS = 45 * 60  # 45 minutos

# Máximo de trampas históricas guardadas
MAX_HISTORIAL = 50

# ============================================================
# COLORES
# ============================================================

RESET = "\033[0m"
NEGRITA = "\033[1m"

ROJO = "\033[91m"
VERDE = "\033[92m"
AMARILLO = "\033[93m"
AZUL = "\033[94m"
MAGENTA = "\033[95m"
CYAN = "\033[96m"
BLANCO = "\033[97m"
GRIS = "\033[90m"

# ============================================================
# UTILIDADES
# ============================================================

def ahora():
    try:
        if ZoneInfo is not None:
            return datetime.now(ZoneInfo("Europe/Madrid")).strftime("%Y-%m-%d %H:%M:%S")
    except:
        pass

    try:
        return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
    except:
        pass

    try:
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    except:
        return "0000-00-00 00:00:00"


def timestamp_actual():
    return time.time()


def cargar_json(path):
    try:
        if not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return None


def guardar_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except:
        pass


def pedir(url, params=None):
    try:
        r = requests.get(url, params=params, timeout=5)
        r.raise_for_status()
        return r.json()
    except:
        return None


def precio_actual(symbol):
    d = pedir(BINANCE_TICKER_URL, {"symbol": symbol})
    if d and "price" in d:
        try:
            return float(d["price"])
        except:
            return None
    return None


def colorizar(texto, color):
    return f"{color}{texto}{RESET}"


def redondear_precio(valor):
    try:
        v = float(valor)
    except:
        return valor

    if abs(v) >= 100:
        return round(v, 2)
    if abs(v) >= 1:
        return round(v, 4)
    if abs(v) >= 0.01:
        return round(v, 6)
    return round(v, 8)


def redondear_pct(valor):
    try:
        return round(float(valor), 2)
    except:
        return valor


def es_btc(symbol):
    return str(symbol).strip().upper().startswith("BTC")


def umbral_confirmacion(symbol):
    return UMBRAL_CONFIRMACION_TRAMPA_BTC if es_btc(symbol) else UMBRAL_CONFIRMACION_TRAMPA_ALT


def limpiar_texto(x):
    try:
        return str(x).strip().upper()
    except:
        return ""


def leer_superior():
    data = cargar_json(ARCHIVO_MATRIX)

    if not isinstance(data, dict):
        return {
            "estado_superior": "SIN DATO",
            "motivo": "Sin lectura superior"
        }

    return {
        "estado_superior": str(data.get("estado_superior", "SIN DATO")).strip().upper(),
        "motivo": str(data.get("motivo", "Sin motivo")).strip()
    }


def cargar_estado_anterior():
    data = cargar_json(ARCHIVO_SALIDA)

    if not isinstance(data, dict):
        return {
            "hora_pc": ahora(),
            "estado_superior": "SIN DATO",
            "contador_trampas_alcistas": 0,
            "contador_trampas_bajistas": 0,
            "contador_total_trampas": 0,
            "candidatas_activas": [],
            "historial_trampas": [],
            "ultima_trampa_confirmada": None,
            "motivo": "Estado inicial"
        }

    if "candidatas_activas" not in data or not isinstance(data["candidatas_activas"], list):
        data["candidatas_activas"] = []

    if "historial_trampas" not in data or not isinstance(data["historial_trampas"], list):
        data["historial_trampas"] = []

    return data


def clave_candidata(symbol, tipo_trampa):
    return f"{str(symbol).strip().upper()}__{tipo_trampa}"


def existe_candidata(candidatas, symbol, tipo_trampa):
    key = clave_candidata(symbol, tipo_trampa)
    for c in candidatas:
        if clave_candidata(c.get("symbol", ""), c.get("tipo_trampa", "")) == key:
            if c.get("estado") in ("PENDIENTE", "VIGILANDO"):
                return True
    return False


def tipo_trampa_desde_evento(evento, estado_superior):
    """
    FAVOR OSO + SUBIDA fuerte contra superior -> TRAMPA_ALCISTA
    FAVOR TORO + CAIDA fuerte contra superior -> TRAMPA_BAJISTA
    """
    estado = limpiar_texto(estado_superior)
    direccion = limpiar_texto(evento.get("direccion", ""))
    clasificacion = limpiar_texto(evento.get("clasificacion", ""))

    if clasificacion != "CONTRA_EL_SUPERIOR":
        return None

    if estado == "FAVOR OSO" and direccion == "SUBIDA":
        return "TRAMPA_ALCISTA"

    if estado == "FAVOR TORO" and direccion == "CAIDA":
        return "TRAMPA_BAJISTA"

    return None


def construir_candidatas_desde_lobo(lobo, estado_superior, candidatas_activas):
    nuevas = []

    if not isinstance(lobo, dict):
        return nuevas

    eventos = lobo.get("eventos", [])
    if not isinstance(eventos, list):
        return nuevas

    for evento in eventos:
        symbol = str(evento.get("symbol", "")).strip().upper()
        if not symbol:
            continue

        tipo_trampa = tipo_trampa_desde_evento(evento, estado_superior)
        if not tipo_trampa:
            continue

        if existe_candidata(candidatas_activas, symbol, tipo_trampa):
            continue

        precio_evento = evento.get("precio", None)
        pct_evento = evento.get("pct", None)

        try:
            precio_evento = float(precio_evento)
        except:
            continue

        nueva = {
            "symbol": symbol,
            "tipo_trampa": tipo_trampa,
            "estado": "PENDIENTE",
            "precio_evento": redondear_precio(precio_evento),
            "precio_actual": redondear_precio(precio_evento),
            "pct_evento": redondear_pct(pct_evento),
            "hora_evento": evento.get("hora_pc", ahora()),
            "timestamp_evento": timestamp_actual(),
            "estado_superior": estado_superior,
            "umbral_confirmacion_pct": umbral_confirmacion(symbol),
            "movimiento_confirmacion_pct": 0.0,
            "motivo": evento.get("lectura", evento.get("clasificacion", "Contra superior"))
        }
        nuevas.append(nueva)

    return nuevas


def actualizar_candidata(c):
    symbol = c.get("symbol", "")
    tipo_trampa = c.get("tipo_trampa", "")
    precio_evento = c.get("precio_evento", None)
    ts_evento = c.get("timestamp_evento", 0)
    umbral = c.get("umbral_confirmacion_pct", umbral_confirmacion(symbol))

    try:
        precio_evento = float(precio_evento)
    except:
        c["estado"] = "ERROR"
        c["motivo_final"] = "Precio evento inválido"
        return c, False, False

    precio_vivo = precio_actual(symbol)
    if precio_vivo is None:
        c["estado"] = "VIGILANDO"
        c["precio_actual"] = None
        c["movimiento_confirmacion_pct"] = 0.0
        return c, False, False

    c["precio_actual"] = redondear_precio(precio_vivo)

    tiempo_vivo = timestamp_actual() - float(ts_evento)

    # TRAMPA ALCISTA: evento subió contra sesgo oso y luego cae
    if tipo_trampa == "TRAMPA_ALCISTA":
        movimiento = ((precio_evento - precio_vivo) / precio_evento) * 100.0
        c["movimiento_confirmacion_pct"] = redondear_pct(movimiento)

        if movimiento >= umbral:
            c["estado"] = "CONFIRMADA"
            c["hora_confirmacion"] = ahora()
            c["motivo_final"] = "Subida contra superior falló y cayó a favor del sesgo oso"
            return c, True, False

    # TRAMPA BAJISTA: evento cayó contra sesgo toro y luego rebota
    elif tipo_trampa == "TRAMPA_BAJISTA":
        movimiento = ((precio_vivo - precio_evento) / precio_evento) * 100.0
        c["movimiento_confirmacion_pct"] = redondear_pct(movimiento)

        if movimiento >= umbral:
            c["estado"] = "CONFIRMADA"
            c["hora_confirmacion"] = ahora()
            c["motivo_final"] = "Caída contra superior falló y rebotó a favor del sesgo toro"
            return c, True, False

    # Si no confirmó aún
    if tiempo_vivo > VENTANA_CONFIRMACION_SEGUNDOS:
        c["estado"] = "EXPIRADA"
        c["hora_expiracion"] = ahora()
        c["motivo_final"] = "Ventana de confirmación agotada"
        return c, False, True

    c["estado"] = "VIGILANDO"
    return c, False, False


def procesar_candidatas(candidatas):
    activas = []
    confirmadas = []
    expiradas = []

    for c in candidatas:
        estado = limpiar_texto(c.get("estado", ""))
        if estado in ("CONFIRMADA", "EXPIRADA", "ERROR"):
            continue

        actualizada, confirmada, expirada = actualizar_candidata(c)

        if confirmada:
            confirmadas.append(actualizada)
        elif expirada:
            expiradas.append(actualizada)
        else:
            activas.append(actualizada)

    return activas, confirmadas, expiradas


def agregar_historial(historial, nuevas_confirmadas):
    if not isinstance(historial, list):
        historial = []

    for c in nuevas_confirmadas:
        historial.insert(0, c)

    return historial[:MAX_HISTORIAL]


def contar_trampas(historial):
    alcistas = 0
    bajistas = 0

    for h in historial:
        tipo = limpiar_texto(h.get("tipo_trampa", ""))
        if tipo == "TRAMPA_ALCISTA":
            alcistas += 1
        elif tipo == "TRAMPA_BAJISTA":
            bajistas += 1

    return alcistas, bajistas, alcistas + bajistas


def construir_estado_final(superior, candidatas_activas, historial, ultima_trampa, motivo):
    alcistas, bajistas, total = contar_trampas(historial)

    return {
        "hora_pc": ahora(),
        "estado_superior": superior.get("estado_superior", "SIN DATO"),
        "contador_trampas_alcistas": alcistas,
        "contador_trampas_bajistas": bajistas,
        "contador_total_trampas": total,
        "candidatas_activas": candidatas_activas,
        "historial_trampas": historial,
        "ultima_trampa_confirmada": ultima_trampa,
        "motivo": motivo
    }


def color_tipo_trampa(tipo):
    t = limpiar_texto(tipo)
    if t == "TRAMPA_ALCISTA":
        return AMARILLO
    if t == "TRAMPA_BAJISTA":
        return CYAN
    return GRIS


def imprimir_linea():
    print(colorizar("=" * 72, CYAN))


def imprimir_estado(data):
    os.system("cls" if os.name == "nt" else "clear")

    imprimir_linea()
    print(colorizar("  MODULO CONTADOR TRAMPAS — SHIRLY TRADING INTELLIGENCE", CYAN))
    imprimir_linea()

    print(f"{BLANCO}Hora:{RESET} {data.get('hora_pc', '-')}")
    print(f"{BLANCO}Estado superior:{RESET} {data.get('estado_superior', '-')}")
    print(f"{BLANCO}Trampas alcistas:{RESET} {colorizar(str(data.get('contador_trampas_alcistas', 0)), AMARILLO)}")
    print(f"{BLANCO}Trampas bajistas:{RESET} {colorizar(str(data.get('contador_trampas_bajistas', 0)), CYAN)}")
    print(f"{BLANCO}Total trampas:{RESET} {colorizar(str(data.get('contador_total_trampas', 0)), MAGENTA)}")
    print(f"{BLANCO}Motivo:{RESET} {data.get('motivo', '-')}")
    print()

    ultima = data.get("ultima_trampa_confirmada")
    print(colorizar("ÚLTIMA TRAMPA CONFIRMADA", MAGENTA))
    if isinstance(ultima, dict):
        print(f"Tipo: {colorizar(ultima.get('tipo_trampa', '-'), color_tipo_trampa(ultima.get('tipo_trampa', '-')))}")
        print(f"Activo: {ultima.get('symbol', '-')}")
        print(f"Precio evento: {ultima.get('precio_evento', '-')}")
        print(f"Precio actual: {ultima.get('precio_actual', '-')}")
        print(f"Giro confirmado: {ultima.get('movimiento_confirmacion_pct', '-')}%")
        print(f"Hora confirmación: {ultima.get('hora_confirmacion', '-')}")
        print(f"Lectura: {ultima.get('motivo_final', '-')}")
    else:
        print(colorizar("Todavía no hay trampas confirmadas", GRIS))
    print()

    print(colorizar("CANDIDATAS ACTIVAS", AZUL))
    candidatas = data.get("candidatas_activas", [])
    if not candidatas:
        print(colorizar("Sin candidatas activas", GRIS))
    else:
        for c in candidatas[:10]:
            print(colorizar("-" * 72, GRIS))
            print(f"Tipo: {colorizar(c.get('tipo_trampa', '-'), color_tipo_trampa(c.get('tipo_trampa', '-')))}")
            print(f"Activo: {c.get('symbol', '-')}")
            print(f"Estado: {c.get('estado', '-')}")
            print(f"Precio evento: {c.get('precio_evento', '-')}")
            print(f"Precio actual: {c.get('precio_actual', '-')}")
            print(f"Giro actual: {c.get('movimiento_confirmacion_pct', '-')}%")
            print(f"Umbral confirmación: {c.get('umbral_confirmacion_pct', '-')}%")
            print(f"Hora evento: {c.get('hora_evento', '-')}")
            print(f"Motivo: {c.get('motivo', '-')}")
    print()

    print(colorizar("JSON SALIDA", CYAN))
    print(f"{ARCHIVO_SALIDA}")
    imprimir_linea()


def ciclo():
    superior = leer_superior()
    lobo = cargar_json(ARCHIVO_LOBO)
    estado_anterior = cargar_estado_anterior()

    candidatas_previas = estado_anterior.get("candidatas_activas", [])
    historial_previo = estado_anterior.get("historial_trampas", [])
    ultima_previa = estado_anterior.get("ultima_trampa_confirmada", None)

    nuevas_candidatas = construir_candidatas_desde_lobo(
        lobo,
        superior.get("estado_superior", "SIN DATO"),
        candidatas_previas
    )

    candidatas_combinadas = candidatas_previas + nuevas_candidatas

    activas, confirmadas, expiradas = procesar_candidatas(candidatas_combinadas)

    historial = agregar_historial(historial_previo, confirmadas)

    ultima_confirmada = ultima_previa
    if confirmadas:
        ultima_confirmada = confirmadas[0]
        motivo = f"{len(confirmadas)} trampa(s) confirmada(s) en este ciclo"
    elif nuevas_candidatas:
        motivo = f"{len(nuevas_candidatas)} candidata(s) nueva(s) detectada(s)"
    elif expiradas:
        motivo = f"{len(expiradas)} candidata(s) expiró/expiraron sin confirmación"
    else:
        motivo = "Sin cambios en trampas"

    estado = construir_estado_final(
        superior=superior,
        candidatas_activas=activas,
        historial=historial,
        ultima_trampa=ultima_confirmada,
        motivo=motivo
    )

    guardar_json(ARCHIVO_SALIDA, estado)
    imprimir_estado(estado)


def main():
    while True:
        try:
            ciclo()
        except KeyboardInterrupt:
            print("\nCerrado por usuario.")
            break
        except Exception as e:
            estado_error = {
                "hora_pc": ahora(),
                "estado_superior": "ERROR",
                "contador_trampas_alcistas": 0,
                "contador_trampas_bajistas": 0,
                "contador_total_trampas": 0,
                "candidatas_activas": [],
                "historial_trampas": [],
                "ultima_trampa_confirmada": None,
                "motivo": f"Error interno: {str(e)}"
            }
            guardar_json(ARCHIVO_SALIDA, estado_error)
            imprimir_estado(estado_error)

        time.sleep(CADA_SEGUNDOS)


if __name__ == "__main__":
    main()