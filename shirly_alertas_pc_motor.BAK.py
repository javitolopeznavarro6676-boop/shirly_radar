# -*- coding: utf-8 -*-
import time, requests, json, os, ctypes
from datetime import datetime

try:
    kernel32 = ctypes.windll.kernel32
    h = kernel32.GetStdHandle(-11)
    m = ctypes.c_uint32()
    if kernel32.GetConsoleMode(h, ctypes.byref(m)):
        kernel32.SetConsoleMode(h, m.value | 0x0004)
except: pass

ALTCOINS = ["ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT", "AVAXUSDT", "LINKUSDT", "DOGEUSDT", "MATICUSDT", "LTCUSDT", "SHIBUSDT", "PEPEUSDT", "OPUSDT"]
F_SUP = "matrix_superior_estado.json"
F_SEC = "halcon_sectorial_estado.json"
F_RAN = "rango_activo_estado.json"

ROJO, VERDE, AMARILLO, CYAN, BLANCO, GRIS, RESET = "\033[91m", "\033[92m", "\033[93m", "\033[96m", "\033[97m", "\033[90m", "\033[0m"

def leer_json(p):
    if not os.path.exists(p): return {}
    try:
        with open(p, "r", encoding="utf-8") as f: return json.load(f)
    except: return {}

while True:
    os.system('cls' if os.name == 'nt' else 'clear')
    sup = leer_json(F_SUP)
    sec = leer_json(F_SEC)
    ran_data = leer_json(F_RAN)

    # BLINDAJE PARA RANGOS (Evita el error 'list' object has no attribute 'get')
    dicc_rangos = {}
    if isinstance(ran_data, dict):
        dicc_rangos = ran_data.get("activos", {}) if isinstance(ran_data.get("activos"), dict) else {}
    elif isinstance(ran_data, list):
        for item in ran_data:
            if isinstance(item, dict) and "symbol" in item:
                dicc_rangos[item["symbol"]] = item.get("estado", "S/D")

    print(f"{CYAN}=== SHIRLY MOTOR ALERTA V3 === [{datetime.now().strftime('%H:%M:%S')}]{RESET}")
    print(f"Estado: {AMARILLO}{sup.get('estado_superior','TRANSICIÓN')}{RESET} | Operar: {ROJO if sup.get('puede_operar')=='NO' else VERDE}{sup.get('puede_operar','NO')}{RESET}")
    print(f"Motivo: {sup.get('motivo','TODO QUIETO')}")
    print(GRIS + "-" * 75 + RESET)
    print(f"{'MONEDA':<12} | {'PRECIO':<10} | {'TENDENCIA':<10} | {'ESTADO RANGO'}")
    print(GRIS + "-" * 75 + RESET)

    sectorial_list = []
    for k in sec: 
        if isinstance(sec[k], list): sectorial_list.extend(sec[k])

    for i, sym in enumerate(ALTCOINS, 1):
        # Precio rápido
        try:
            p = float(requests.get(f"https://api.binance.com/api/v3/ticker/price?symbol={sym}", timeout=1).json()['price'])
        except: p = 0.0
        
        dato_sec = next((item for item in sectorial_list if item.get("symbol") == sym), {})
        ten = dato_sec.get("tendencia", "RANGO")
        est_ran = dicc_rangos.get(sym, "En análisis...")

        col = VERDE if ten == "TORO" else (ROJO if ten == "OSO" else AMARILLO)
        print(f"{col}{i:02d}. {sym:<8} | {p:<10.4f} | {ten:<10} | {est_ran}{RESET}")

    print(GRIS + "-" * 75 + RESET)
    print(f"{GRIS}Actualizando motor... (Ctrl+C para cerrar){RESET}")
    time.sleep(10)