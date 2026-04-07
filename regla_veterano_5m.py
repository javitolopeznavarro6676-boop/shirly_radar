# -*- coding: utf-8 -*-
"""
REGLA VETERANO BTC — 5M (MODO NIÑO, TODO EN CASTELLANO)
--------------------------------------------------------
Idea: jugar como jugador veterano.
- Si el sesgo grande (1H) es OSO:
  - Esperar zona alta (cerca del Máximo del día).
  - Permitir VENTA solo ahí (sin ansiedad).
  - Cerrar antes de Wall Street.
  - Bloquear la primera hora de Wall Street (no operar).

Este módulo NO toca el motor existente. Va en paralelo.

Entrada:
- estructura_1h_estado.json -> {"sesgo_1h": "OSO" | "TORO" | "NEUTRAL"}

Salida:
- regla_veterano_5m_estado.json

Símbolo:
- Por defecto BTCUSDC (preferencia Spot).
- Si quieres BTCUSDT, puedes usar:
    set BTC_SYMBOL=BTCUSDT
"""

import os
import json
import time
import requests
from datetime import datetime

# -----------------------------
# CONFIGURACIÓN
# -----------------------------
BINANCE_BASE = "https://api.binance.com"
SIMBOLO = os.getenv("BTC_SYMBOL", "BTCUSDC").upper()
INTERVALO = "5m"
VELAS_LIMITE = 288  # 24h en 5m

ARCHIVO_1H = "estructura_1h_estado.json"
ARCHIVO_SALIDA = "regla_veterano_5m_estado.json"

CADA_SEGUNDOS = 10

# Zona alta (cerca del Máximo del día) para permitir VENTA cuando hay OSO
# ✅ Ajuste Javi: zona alta amplia (más de 500 dólares)
ZONA_ALTA_DOLARES = 650       # si el precio está a <= 650$ del Máximo del día, es "zona alta"
MARGEN_STOP_DOLARES = 120     # stop por encima del Máximo del día (un poco más amplio)

# Reglas horarias (hora España del PC)
# - 15:20: cerrar y esperar
# - 15:30: abre Wall Street
# - 1ª hora (15:30 a 16:30): bloqueo total
HORA_CERRAR = 15
MINUTO_CERRAR = 20

HORA_WS = 15
MINUTO_WS = 30
BLOQUEO_MINUTOS = 60

# -----------------------------
# UTILIDADES
# -----------------------------
def hora_espana() -> datetime:
    return datetime.now()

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

def pedir_velas_binance(simbolo: str, intervalo: str, limite: int):
    url = f"{BINANCE_BASE}/api/v3/klines"
    params = {"symbol": simbolo, "interval": intervalo, "limit": limite}
    try:
        r = requests.get(url, params=params, timeout=10)
        if r.status_code != 200:
            return None
        return r.json()
    except Exception:
        return None

def partir_velas(raw):
    altos, bajos, cierres = [], [], []
    for k in raw:
        altos.append(float(k[2]))
        bajos.append(float(k[3]))
        cierres.append(float(k[4]))
    return altos, bajos, cierres

def leer_sesgo_1h() -> str:
    est = leer_json_si_existe(ARCHIVO_1H)
    if not est:
        return "DESCONOCIDO"
    val = str(est.get("sesgo_1h", "")).upper()
    if "OSO" in val:
        return "OSO"
    if "TORO" in val:
        return "TORO"
    if "NEUT" in val:
        return "NEUTRAL"
    return "DESCONOCIDO"

def esta_en_pre_ws(dt: datetime) -> bool:
    if dt.hour < HORA_CERRAR:
        return False
    if dt.hour == HORA_CERRAR and dt.minute >= MINUTO_CERRAR and (dt.hour, dt.minute) < (HORA_WS, MINUTO_WS):
        return True
    return False

def esta_en_bloqueo_ws(dt: datetime) -> bool:
    inicio = HORA_WS * 60 + MINUTO_WS
    ahora = dt.hour * 60 + dt.minute
    return inicio <= ahora < (inicio + BLOQUEO_MINUTOS)

def dinero(x: float) -> str:
    s = f"{x:,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

# -----------------------------
# LÓGICA VETERANO
# -----------------------------
def evaluar_regla_veterano():
    dt = hora_espana()
    sesgo = leer_sesgo_1h()

    raw = pedir_velas_binance(SIMBOLO, INTERVALO, VELAS_LIMITE)
    if not raw:
        return {
            "ok": False,
            "estado": "ERROR",
            "mensaje": "No pude leer velas del mercado (Binance).",
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "simbolo": SIMBOLO,
            "sesgo_1h": sesgo
        }

    altos, bajos, cierres = partir_velas(raw)
    precio = cierres[-1]
    maximo_dia = max(altos)
    minimo_dia = min(bajos)

    # 1) Bloqueo Wall Street 1ª hora
    if esta_en_bloqueo_ws(dt):
        return {
            "ok": True,
            "estado": "BLOQUEO_OPERATIVO",
            "mensaje": "Bloqueo Wall Street (primera hora): no operar.",
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "simbolo": SIMBOLO,
            "sesgo_1h": sesgo,
            "precio": precio,
            "maximo_del_dia": maximo_dia,
            "minimo_del_dia": minimo_dia
        }

    # 2) Ventana de cierre antes de Wall Street
    if esta_en_pre_ws(dt):
        return {
            "ok": True,
            "estado": "CERRAR_Y_ESPERAR",
            "mensaje": "Antes de Wall Street: cerrar posición y esperar.",
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "simbolo": SIMBOLO,
            "sesgo_1h": sesgo,
            "precio": precio,
            "maximo_del_dia": maximo_dia,
            "minimo_del_dia": minimo_dia
        }

    # 3) Si no hay sesgo grande claro, esperar
    if sesgo not in ["OSO", "TORO"]:
        return {
            "ok": True,
            "estado": "ESPERAR",
            "mensaje": "Sin dirección grande clara (1H): esperar.",
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "simbolo": SIMBOLO,
            "sesgo_1h": sesgo,
            "precio": precio,
            "maximo_del_dia": maximo_dia,
            "minimo_del_dia": minimo_dia
        }

    # 4) Regla OSO (la tuya)
    if sesgo == "OSO":
        distancia_al_maximo = abs(maximo_dia - precio)

        if distancia_al_maximo <= ZONA_ALTA_DOLARES:
            entrada = precio
            stop = maximo_dia + MARGEN_STOP_DOLARES
            objetivo_1 = (maximo_dia + minimo_dia) / 2.0
            objetivo_2 = minimo_dia

            return {
                "ok": True,
                "estado": "VENTA_PERMITIDA",
                "mensaje": "OSO: estás en zona alta (cerca del Máximo del día). Venta permitida.",
                "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "simbolo": SIMBOLO,
                "sesgo_1h": sesgo,
                "precio": precio,
                "maximo_del_dia": maximo_dia,
                "minimo_del_dia": minimo_dia,
                "propuesta": {
                    "tipo": "VENTA",
                    "entrada": entrada,
                    "stop": stop,
                    "objetivo_1": objetivo_1,
                    "objetivo_2": objetivo_2,
                    "nota": "Entrar arriba (zona alta) y buscar salida hacia abajo (zona baja)."
                }
            }

        return {
            "ok": True,
            "estado": "ESPERAR",
            "mensaje": "OSO: pero no estás en zona alta (no estás cerca del Máximo del día). Esperar.",
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "simbolo": SIMBOLO,
            "sesgo_1h": sesgo,
            "precio": precio,
            "maximo_del_dia": maximo_dia,
            "minimo_del_dia": minimo_dia,
            "distancia_al_maximo": distancia_al_maximo,
            "zona_alta_dolares": ZONA_ALTA_DOLARES
        }

    # 5) Regla TORO (simétrica, por si luego la quieres)
    if sesgo == "TORO":
        distancia_al_minimo = abs(precio - minimo_dia)

        if distancia_al_minimo <= ZONA_ALTA_DOLARES:
            entrada = precio
            stop = minimo_dia - MARGEN_STOP_DOLARES
            objetivo_1 = (maximo_dia + minimo_dia) / 2.0
            objetivo_2 = maximo_dia

            return {
                "ok": True,
                "estado": "COMPRA_PERMITIDA",
                "mensaje": "TORO: estás en zona baja (cerca del Mínimo del día). Compra permitida.",
                "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "simbolo": SIMBOLO,
                "sesgo_1h": sesgo,
                "precio": precio,
                "maximo_del_dia": maximo_dia,
                "minimo_del_dia": minimo_dia,
                "propuesta": {
                    "tipo": "COMPRA",
                    "entrada": entrada,
                    "stop": stop,
                    "objetivo_1": objetivo_1,
                    "objetivo_2": objetivo_2,
                    "nota": "Entrar abajo (zona baja) y buscar salida hacia arriba (zona alta)."
                }
            }

        return {
            "ok": True,
            "estado": "ESPERAR",
            "mensaje": "TORO: pero no estás en zona baja (no estás cerca del Mínimo del día). Esperar.",
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "simbolo": SIMBOLO,
            "sesgo_1h": sesgo,
            "precio": precio,
            "maximo_del_dia": maximo_dia,
            "minimo_del_dia": minimo_dia,
            "distancia_al_minimo": distancia_al_minimo,
            "zona_alta_dolares": ZONA_ALTA_DOLARES
        }

    return {
        "ok": True,
        "estado": "ESPERAR",
        "mensaje": "Estado no contemplado: esperar.",
        "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
        "simbolo": SIMBOLO,
        "sesgo_1h": sesgo,
        "precio": precio,
        "maximo_del_dia": maximo_dia,
        "minimo_del_dia": minimo_dia
    }

def imprimir(res: dict):
    print("===============================================")
    print("REGLA VETERANO BTC — 5M (Modo niño)")
    print("Hora España:", res.get("hora_espana"))
    print("Símbolo:", res.get("simbolo"), "| Sesgo 1H:", res.get("sesgo_1h"))
    print("Estado:", res.get("estado"))
    print("Mensaje:", res.get("mensaje"))

    if "precio" in res:
        print("Precio:", dinero(float(res["precio"])))
    if "maximo_del_dia" in res and "minimo_del_dia" in res:
        print("Máximo del día:", dinero(float(res["maximo_del_dia"])))
        print("Mínimo del día:", dinero(float(res["minimo_del_dia"])))

    propuesta = res.get("propuesta")
    if propuesta:
        print("--- PROPUESTA ---")
        print("Tipo:", propuesta.get("tipo"))
        print("Entrada:", dinero(float(propuesta.get("entrada"))))
        print("Stop:", dinero(float(propuesta.get("stop"))))
        print("Objetivo 1:", dinero(float(propuesta.get("objetivo_1"))))
        print("Objetivo 2:", dinero(float(propuesta.get("objetivo_2"))))
        print("Nota:", propuesta.get("nota"))

    print("===============================================")

def main():
    while True:
        res = evaluar_regla_veterano()
        guardar_json(ARCHIVO_SALIDA, res)
        imprimir(res)
        time.sleep(CADA_SEGUNDOS)

if __name__ == "__main__":
    main()