# -*- coding: utf-8 -*-
"""
parchis_15m.py — SHIRLY TRADING INTELLIGENCE (MODO HALCÓN)
Objetivo: detectar SETUP en 15M tipo "techo → falla → caída"
y escribirlo en estructura_15m_estado.json para que el 5M lo confirme.

Reglas simples (modo niño):
- 1H manda (si 1H = OSO, solo buscamos venta).
- En 15M buscamos: techo reciente + caída suficiente.
- No hace falta teoría, solo estructura limpia.
"""

import time
import json
import os
import requests
from datetime import datetime

# -----------------------------
# CONFIG BÁSICA
# -----------------------------
SYMBOL = "BTCUSDC"        # Regla permanente de tu spot
INTERVAL = "15m"
LIMIT = 120              # velas 15M (unas 30 horas aprox)
POLL_SEC = 10

# Umbrales (modo halcón, sencillo)
CAIDA_MIN_USD = 900      # caída mínima desde techo para considerar "falla"
CONFIRM_MIN_USD = 500    # pérdida mínima desde techo para marcar "confirmable"

ESTADO_1H_PATH = "estructura_1h_estado.json"
ESTADO_15M_PATH = "estructura_15m_estado.json"


def ahora_madrid():
    # sin líos de zonas: guardamos texto simple; tu sistema ya trabaja Madrid
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def cargar_json(path, default):
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default


def guardar_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def leer_sesgo_1h():
    """
    Esperamos un JSON tipo:
    { "sesgo": "OSO" }  o similar.
    Si no existe, devolvemos "DESCONOCIDO".
    """
    data = cargar_json(ESTADO_1H_PATH, {})
    sesgo = data.get("sesgo") or data.get("estado") or data.get("bias")
    if not sesgo:
        return "DESCONOCIDO"
    sesgo = str(sesgo).upper()
    if "OSO" in sesgo:
        return "OSO"
    if "TORO" in sesgo:
        return "TORO"
    if "RANGO" in sesgo or "LATERAL" in sesgo:
        return "RANGO"
    return "DESCONOCIDO"


def pedir_velas_15m():
    url = "https://api.binance.com/api/v3/klines"
    params = {"symbol": SYMBOL, "interval": INTERVAL, "limit": LIMIT}
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    klines = r.json()

    velas = []
    for k in klines:
        # k: [open_time, open, high, low, close, volume, close_time, ...]
        velas.append({
            "t_open": int(k[0]),
            "open": float(k[1]),
            "high": float(k[2]),
            "low": float(k[3]),
            "close": float(k[4]),
            "volume": float(k[5]),
            "t_close": int(k[6]),
        })
    return velas


def detectar_techo_y_caida(velas):
    """
    Idea modo niño:
    - techo = el máximo (high) más alto de la ventana reciente
    - precio_actual = último close
    - caída = techo - precio_actual
    """
    if not velas or len(velas) < 20:
        return None

    # Ventana reciente para buscar techo (últimas 60 velas = 15 horas)
    ventana = velas[-60:]
    techo_v = max(ventana, key=lambda x: x["high"])
    techo = techo_v["high"]

    precio_actual = velas[-1]["close"]
    caida = techo - precio_actual

    # Niveles simples
    nivel_confirmacion = techo - CONFIRM_MIN_USD
    objetivo_1 = techo - CAIDA_MIN_USD
    objetivo_2 = techo - (CAIDA_MIN_USD + 600)

    return {
        "techo": round(techo, 2),
        "precio_actual": round(precio_actual, 2),
        "caida": round(caida, 2),
        "nivel_confirmacion": round(nivel_confirmacion, 2),
        "objetivo_1": round(objetivo_1, 2),
        "objetivo_2": round(objetivo_2, 2),
        "t_techo_open": techo_v["t_open"],
        "t_techo_close": techo_v["t_close"],
    }


def main():
    print("🦅 PARCHÍS 15M — arrancado")
    print(f"Símbolo: {SYMBOL} | Intervalo: {INTERVAL}")
    print("--------------------------------------------------")

    while True:
        try:
            sesgo_1h = leer_sesgo_1h()

            velas = pedir_velas_15m()
            info = detectar_techo_y_caida(velas)

            estado = {
                "fecha_madrid": ahora_madrid(),
                "symbol": SYMBOL,
                "sesgo_1h": sesgo_1h,
                "setup_listo": False,
                "motivo": "",
                "techo_15m": None,
                "precio_actual": None,
                "nivel_confirmacion": None,
                "objetivo_1": None,
                "objetivo_2": None,
                "caida": None,
            }

            if not info:
                estado["motivo"] = "No hay suficientes velas 15M."
                guardar_json(ESTADO_15M_PATH, estado)
                time.sleep(POLL_SEC)
                continue

            estado["techo_15m"] = info["techo"]
            estado["precio_actual"] = info["precio_actual"]
            estado["nivel_confirmacion"] = info["nivel_confirmacion"]
            estado["objetivo_1"] = info["objetivo_1"]
            estado["objetivo_2"] = info["objetivo_2"]
            estado["caida"] = info["caida"]

            # Regla: 1H manda (de momento solo implementamos OSO con el estilo que ya usas)
            if sesgo_1h != "OSO":
                estado["motivo"] = f"Sesgo 1H = {sesgo_1h}. 15M no activa jugada OSO."
                guardar_json(ESTADO_15M_PATH, estado)
                time.sleep(POLL_SEC)
                continue

            # Si hay caída suficiente desde techo => setup listo
            if info["caida"] >= CAIDA_MIN_USD:
                estado["setup_listo"] = True
                estado["motivo"] = "Techo detectado y caída suficiente. Listo para que 5M confirme."
            else:
                estado["motivo"] = "Aún no hay caída suficiente desde techo. Esperar."

            guardar_json(ESTADO_15M_PATH, estado)

            # Salida corta por pantalla
            txt = "LISTO" if estado["setup_listo"] else "ESPERA"
            print(f"[{estado['fecha_madrid']}] 15M {txt} | techo {estado['techo_15m']} | ahora {estado['precio_actual']} | caída {estado['caida']}")

        except Exception as e:
            print("ERROR parchís_15m:", str(e))

        time.sleep(POLL_SEC)


if __name__ == "__main__":
    main()