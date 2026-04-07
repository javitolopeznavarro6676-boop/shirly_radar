# -*- coding: utf-8 -*-
# ============================================================
#   🦅 GEMINI HALCÓN TEST – CIRUGÍA DE COMUNICACIÓN v1.0
#   OBJETIVO: Eliminar el "DESCONOCIDO" y alinear la jerarquía.
# ============================================================
import os
import json
import time
from datetime import datetime

# Rutas a tus archivos originales (Solo lectura)
ARCHIVO_1H = "estructura_1h_estado.json"
ARCHIVO_15M = "estructura_15m_estado.json"
ARCHIVO_SECTORIAL = "halcon_sectorial_estado.json"

def limpiar_sesgo(valor):
    """Convierte cualquier variante en OSO, TORO o RANGO."""
    v = str(valor).upper()
    if any(x in v for x in ["OSO", "BEAR", "DOWN", "VENTA"]): return "OSO"
    if any(x in v for x in ["TORO", "BULL", "UP", "COMPRA"]): return "TORO"
    return "RANGO"

def auditar_jerarquia():
    print(f"\n[ {datetime.now().strftime('%H:%M:%S')} ] --- AUDITORÍA GEMINI ---")
    
    # 1. ¿Qué dice el General (1H)?
    data_1h = None
    if os.path.exists(ARCHIVO_1H):
        with open(ARCHIVO_1H, "r", encoding="utf-8") as f:
            data_1h = json.load(f)
    
    sesgo_1h = limpiar_sesgo(data_1h.get("direccion_1h", data_1h.get("sesgo_1h", "RANGO"))) if data_1h else "DESCONOCIDO"
    print(f"   > Mando 1H (General): {sesgo_1h}")

    # 2. ¿Qué dice el Coronel (15M)?
    data_15m = None
    if os.path.exists(ARCHIVO_15M):
        with open(ARCHIVO_15M, "r", encoding="utf-8") as f:
            data_15m = json.load(f)
    
    listo_15m = data_15m.get("escenario_listo", False) if data_15m else False
    motivo_15m = data_15m.get("motivo", "Sin datos") if data_15m else "Archivo no encontrado"
    print(f"   > Estado 15M (Coronel): {'LISTO' if listo_15m else 'ESPERANDO'}")
    print(f"   > Motivo 15M: {motivo_15m}")

    # 3. LA CIRUGÍA: Toma de decisión Gemini
    if sesgo_1h != "RANGO" and sesgo_1h != "DESCONOCIDO":
        print(f"   [!] RESULTADO: LUZ VERDE POR TENDENCIA 1H ({sesgo_1h})")
    else:
        print(f"   [!] RESULTADO: MANTENER DISCIPLINA (Rango o ceguera)")
    print("-" * 45)

if __name__ == "__main__":
    print("🚀 INICIANDO TEST DE CIRUGÍA GEMINI...")
    print("Pulsa Ctrl+C para parar.")
    while True:
        try:
            auditar_jerarquia()
            time.sleep(5) # Probamos cada 5 segundos
        except Exception as e:
            print(f"Error en test: {e}")
            time.sleep(2)