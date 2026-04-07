# -*- coding: utf-8 -*-
"""
shirly_alertas_pc.py — SHIRLY TRADING INTELLIGENCE (VISUAL HALCÓN 5M)
REFORMADO: Ahora guarda memoria de la cifra de inicio y calcula la subida real.
"""

import os
import time
import json
from datetime import datetime

# ------------------------------------------------------------
# Zona horaria España (Madrid)
# ------------------------------------------------------------
try:
    from zoneinfo import ZoneInfo
    _TZ_MADRID = ZoneInfo("Europe/Madrid")
except Exception:
    _TZ_MADRID = None

try:
    import winsound
except Exception:
    winsound = None

# ============================================================
# CONFIG
# ============================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HALCON_JSON = os.path.join(BASE_DIR, "halcon_confirmaciones_5m.json")
MATRIX_SUPERIOR_JSON = os.path.join(BASE_DIR, "matrix_superior_estado.json")
VISUAL_MEMORIA_JSON = os.path.join(BASE_DIR, "shirly_visual_memoria.json")

POLL_SEC = 1.5
STALE_ALARM_MIN = 30
FREEZE_ON_NEW_SIGNAL_SEC = 2.6

# --- MEMORIA VOLÁTIL DE SESIÓN (Para el recordatorio de cifras) ---
PRECIOS_ARRANQUE_SESION = {} 

# ============================================================
# UTILIDADES
# ============================================================
def ahora_pc_str():
    return datetime.now().strftime("%H:%M:%S")

def ahora_madrid_str():
    if _TZ_MADRID:
        return datetime.now(_TZ_MADRID).strftime("%H:%M:%S")
    return datetime.now().strftime("%H:%M:%S")

def _cargar_json(path):
    try:
        if not os.path.exists(path): return None
        with open(path, "r", encoding="utf-8") as f: return json.load(f)
    except: return None

def _guardar_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f: json.dump(data, f, indent=2)
    except: pass

def _clear():
    os.system("cls" if os.name == "nt" else "clear")

def _linea(ancho=78, char="="): return char * ancho

def _banner(titulo, char="="):
    ancho = 78
    return f"{_linea(ancho, char)}\n{f' {titulo} '.center(ancho, char)}\n{_linea(ancho, char)}"

# ============================================================
# LÓGICA DE MEMORIA DE PRECIO (LA MEJORA)
# ============================================================
def gestionar_memoria_precio(simbolo, precio_actual):
    """Guarda el primer precio que ve y calcula la diferencia"""
    if not simbolo or not precio_actual: return None, 0.0
    
    try:
        val_actual = float(precio_actual)
        if simbolo not in PRECIOS_ARRANQUE_SESION:
            PRECIOS_ARRANQUE_SESION[simbolo] = val_actual
        
        val_inicio = PRECIOS_ARRANQUE_SESION[simbolo]
        variacion = ((val_actual - val_inicio) / val_inicio) * 100
        return val_inicio, variacion
    except:
        return None, 0.0

# ============================================================
# PANTALLAS REFORMADAS
# ============================================================
def pantalla_no_operar(simbolo, hora_json, precio, mensaje, detalle, edad_min):
    p_inicio, var = gestionar_memoria_precio(simbolo, precio)
    lineas = []
    lineas.append(_banner("MODO INFORME — SHIRLY VIGILANDO", "="))
    lineas.append(f" PC: {ahora_pc_str()} | ESPAÑA: {ahora_madrid_str()} | JSON: {hora_json or '-'}")
    lineas.append(_linea(78, "-"))
    lineas.append(f" ACTIVO: {simbolo or '-'} | PRECIO: {precio or '-'}")
    
    # EL RECORDATORIO QUE PEDÍAS:
    if p_inicio:
        lineas.append(f" [MEMORIA] -> Inicio Sesión: {p_inicio:.2f} | Cambio: {var:+.2f}%")
    
    lineas.append(_linea(78, "-"))
    lineas.append(f" ESTADO: {mensaje or 'ESPERANDO'}")
    lineas.append(f" DETALLE: {detalle or '-'}")
    lineas.append(_linea(78, "="))
    return "\n".join(lineas)

def pantalla_alarma_operar(simbolo, hora_json, precio, mensaje, detalle, edad_min):
    p_inicio, var = gestionar_memoria_precio(simbolo, precio)
    lineas = []
    lineas.append(_banner("¡¡¡ ALERTA ROJA - DISPARO !!!", "#"))
    lineas.append(f" ESPAÑA: {ahora_madrid_str()} | ACTIVO: {simbolo} | PRECIO: {precio}")
    
    # EL RECORDATORIO EN ALARMA:
    if p_inicio:
        lineas.append(f" !!! SUBIÓ DESDE: {p_inicio:.2f} (Variación: {var:+.2f}%) !!!")
        
    lineas.append(_linea(78, "!"))
    lineas.append(">>> OPERAR AHORA <<<".center(78))
    lineas.append(_linea(78, "!"))
    lineas.append(f" MOTIVO: {mensaje}")
    lineas.append(_linea(78, "#"))
    return "\n".join(lineas)

# --- (Resto de funciones de apoyo se mantienen para no romper arquitectura) ---

def extraer_campos(data):
    if not isinstance(data, dict): return {"estado": "ESPERAR", "simbolo": "", "hora_espana": "", "mensaje": "sin_datos", "detalle": "", "precio": ""}
    p_val = data.get("precio")
    try: precio = f"{float(p_val):.2f}" if p_val else ""
    except: precio = str(p_val) if p_val else ""
    return {
        "estado": "OPORTUNIDAD_DE_DISPARO" if str(data.get("estado")).upper() == "OPORTUNIDAD_DE_DISPARO" else "ESPERAR",
        "simbolo": str(data.get("simbolo", "")),
        "hora_espana": str(data.get("hora_espana", "")),
        "mensaje": str(data.get("mensaje", "")),
        "detalle": str(data.get("detalle", "")),
        "precio": precio
    }

def main():
    os.system("title SHIRLY — MONITOR GLOBAL")
    memoria = {"last_print_key": None, "last_beep_key": None}
    
    while True:
        data = _cargar_json(HALCON_JSON)
        campos = extraer_campos(data)
        
        # Lógica de color y visualización
        print_key = f"{campos['simbolo']}|{campos['precio']}|{campos['mensaje']}"
        
        if memoria.get("last_print_key") != print_key:
            _clear()
            if campos['estado'] == "OPORTUNIDAD_DE_DISPARO":
                os.system("color 4F")
                print(pantalla_alarma_operar(campos['simbolo'], campos['hora_espana'], campos['precio'], campos['mensaje'], campos['detalle'], 0))
                if memoria.get("last_beep_key") != campos['simbolo']:
                    if winsound: winsound.Beep(880, 500)
                    memoria["last_beep_key"] = campos['simbolo']
            else:
                os.system("color 0F")
                print(pantalla_no_operar(campos['simbolo'], campos['hora_espana'], campos['precio'], campos['mensaje'], campos['detalle'], 0))
            
            memoria["last_print_key"] = print_key
            
        time.sleep(POLL_SEC)

if __name__ == "__main__":
    main()