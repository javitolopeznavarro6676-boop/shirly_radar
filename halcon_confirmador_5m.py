# -*- coding: utf-8 -*-
# ============================================================
#    🦅 HALCÓN 5M CONFIRMADOR – VERSIÓN JOYA OBEDIENTE
#    Reforma: Obediencia total al 15M y Detección de Rango
# ============================================================
import os
import json
import time
from datetime import datetime

try:
    import winsound
except Exception:
    winsound = None

# --- CONFIGURACIÓN DE RUTAS ---
ARCHIVO_1H = "estructura_1h_estado.json"
ARCHIVO_15M = "estructura_15m_estado.json"
ARCHIVO_REGLA_VETERANO = "regla_veterano_5m_estado.json"
ARCHIVO_SECTORIAL = "halcon_sectorial_estado.json"
ARCHIVO_SALIDA = "halcon_confirmaciones_5m.json"

CADA_SEGUNDOS = 2 

def hora_espana():
    return datetime.now()

def leer_json_si_existe(ruta):
    if not os.path.exists(ruta): return None
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception: return None

def guardar_json(ruta, data):
    try:
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception: pass

def leer_direccion_1h():
    est = leer_json_si_existe(ARCHIVO_1H)
    if not est: return "RANGO"
    val = str(est.get("direccion_1h", est.get("sesgo_1h", "RANGO"))).upper()
    if "OSO" in val: return "OSO"
    if "TORO" in val: return "TORO"
    return "RANGO"

def obtener_linea_sectorial():
    est = leer_json_si_existe(ARCHIVO_SECTORIAL)
    if not est: return "NO_DISPONIBLE"
    try:
        for item in est.get("ranking", []):
            if str(item.get("symbol", "")).upper().startswith("BTC"):
                return str(item.get("linea", "NO_DISPONIBLE")).upper()
    except: pass
    return "NO_DISPONIBLE"

def construir_confirmacion():
    dt = hora_espana()
    dir_1h = leer_direccion_1h()
    linea_btc = obtener_linea_sectorial()
    
    est15m = leer_json_si_existe(ARCHIVO_15M)
    escenario_15m = bool(est15m.get("escenario_listo", False)) if est15m else False
    motivo_15m = str(est15m.get("motivo", "")) if est15m else "Sin datos 15M"

    regla = leer_json_si_existe(ARCHIVO_REGLA_VETERANO)
    if not regla:
        return {"estado": "ESPERAR", "mensaje": "Esperando regla 5M...", "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"), "direccion_1h": dir_1h}

    simbolo = str(regla.get("simbolo", "BTC")).upper()
    precio = regla.get("precio")

    # --- LÓGICA DE LA JOYA: NORTE, SUR Y RANGO ---
    confirmado = False
    mensaje = "Esperando alineación..."

    if dir_1h == "RANGO":
        # Bloqueo total por Rango (Dientes de sierra)
        mensaje = "PRECAUCIÓN: 1H en RANGO. Dientes de sierra detectados."
        confirmado = False
    elif escenario_15m:
        # OBEDIENCIA: Solo confirma si el 15M dice TRUE (Oso o Toro)
        confirmado = True
        mensaje = f"CONFIRMADO: 1H ({dir_1h}) y 15M alineados correctamente."
    else:
        # ESPERA: Hay tendencia en 1H pero el 15M no está listo
        mensaje = f"TENDENCIA {dir_1h} EN 1H. Esperando confirmación de 15M."
        confirmado = False

    return {
        "estado": "CONFIRMADO" if confirmado else "ESPERAR",
        "mensaje": mensaje,
        "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
        "direccion_1h": dir_1h,
        "linea_btc": linea_btc,
        "simbolo": simbolo,
        "precio": precio,
        "filtro_15m": {"escenario_listo": escenario_15m, "motivo": motivo_15m}
    }

def main():
    print(f"🚀 MOTOR HALCÓN 5M JOYA - Ciclo: {CADA_SEGUNDOS}s")
    while True:
        res = construir_confirmacion()
        guardar_json(ARCHIVO_SALIDA, res)
        print(f"[{res['hora_espana']}] {res.get('simbolo','---')} | 1H: {res['direccion_1h']} | 15M: {res['filtro_15m']['escenario_listo']} | ESTADO: {res['estado']}")
        if res["estado"] == "CONFIRMADO" and winsound:
            winsound.Beep(1000, 250)
        time.sleep(CADA_SEGUNDOS)

if __name__ == "__main__":
    main()