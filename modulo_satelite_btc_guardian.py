import os
import json
import time
import requests
from datetime import datetime

# ==============================
#  MÓDULO SATÉLITE BTC — GUARDIÁN
#  - Observa "tormentas" (shock) en BTC
#  - Puede ordenar FUERA DEL MERCADO
#  - No depende de día/hora
#  - No usa $ fijos: usa intensidad (ATR + volumen)
# ==============================

# --- CONFIG ---
SIMBOLO = "BTCUSDC"
INTERVALO = "5m"
LIMITE_VELAS = 120
PAUSA_SEG = 15

# Intensidad (no $): umbral por ATR (volatilidad actual)
ATR_N = 14
K_SHOCK_ATR = 3.0          # choque si el movimiento reciente supera 3x ATR
VENTANA_MOV = 3           # velas para medir desplazamiento (ej. 3 velas de 5m = 15m)

# Volumen anormal (confirmación de “tormenta”)
VOL_PROM_N = 20
K_VOL_SPIKE = 1.8         # pico si volumen actual > 1.8x promedio

# Archivos de integración suave (sin tocar Matrix)
# 1) Si hay macro real, otro módulo pondrá aquí: {"nivel":"ROJO","motivo":"...","ts":"..."}
MACRO_ALERTA_JSON = "macro_alerta_btc.json"

# 2) Este módulo escribe aquí cuando ordena FUERA DEL MERCADO
#    Tu modulo_salida_del_mercado.py podrá leerlo si lo deseas
ORDEN_SALIDA_JSON = "orden_salida_btc.json"

# 3) Protección anti-ruido: no repetir salida cada 5 segundos
COOLDOWN_SALIDA_SEG = 900  # 15 min


# -----------------------------
# Hora Madrid (regla proyecto)
# -----------------------------
def ahora_madrid_str():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/Madrid")).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# -----------------------------
# Binance: velas
# -----------------------------
def obtener_velas():
    url = "https://api.binance.com/api/v3/klines"
    params = {"symbol": SIMBOLO, "interval": INTERVALO, "limit": LIMITE_VELAS}
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    return r.json()


# -----------------------------
# ATR simple
# -----------------------------
def calcular_atr(highs, lows, closes, n=14):
    # True Range
    trs = []
    for i in range(1, len(closes)):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1])
        )
        trs.append(tr)
    if len(trs) < n:
        return None
    # ATR = media móvil simple de TR
    atr = sum(trs[-n:]) / n
    return atr


# -----------------------------
# Volumen promedio
# -----------------------------
def promedio_vol(vols, n=20):
    if len(vols) < n:
        return None
    return sum(vols[-n:]) / n


# -----------------------------
# Leer alerta macro (si existe)
# -----------------------------
def leer_macro_alerta():
    if not os.path.exists(MACRO_ALERTA_JSON):
        return None
    try:
        with open(MACRO_ALERTA_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
        nivel = str(data.get("nivel", "")).strip().upper()
        motivo = str(data.get("motivo", "")).strip()
        ts = str(data.get("ts", "")).strip()
        if nivel in ("ROJO", "AMARILLO", "VERDE"):
            return {"nivel": nivel, "motivo": motivo, "ts": ts}
    except Exception:
        return None
    return None


# -----------------------------
# Anti-spam / cooldown
# -----------------------------
def cargar_ultima_salida_ts():
    if not os.path.exists(ORDEN_SALIDA_JSON):
        return 0
    try:
        with open(ORDEN_SALIDA_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
        return int(data.get("epoch", 0))
    except Exception:
        return 0


def escribir_orden_salida(motivo, intensidad=None):
    payload = {
        "orden": "FUERA_DEL_MERCADO",
        "simbolo": SIMBOLO,
        "motivo": motivo,
        "intensidad": intensidad,
        "hora_madrid": ahora_madrid_str(),
        "epoch": int(time.time())
    }
    try:
        with open(ORDEN_SALIDA_JSON, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# -----------------------------
# Detector de “tormenta” (shock)
# -----------------------------
def detectar_shock(closes, atr, vols):
    """
    Shock si:
      - desplazamiento reciente > K * ATR
      - y volumen actual > K_VOL_SPIKE * vol_prom
    Esto evita números fijos (se adapta a la volatilidad actual).
    """
    if atr is None:
        return (False, None, None)

    if len(closes) < (VENTANA_MOV + 1):
        return (False, None, None)

    mov = abs(closes[-1] - closes[-(VENTANA_MOV + 1)])
    intensidad = mov / atr if atr > 0 else 0

    vol_prom = promedio_vol(vols, VOL_PROM_N)
    vol_ok = False
    if vol_prom and vol_prom > 0:
        vol_ok = vols[-1] > (K_VOL_SPIKE * vol_prom)

    shock = (intensidad >= K_SHOCK_ATR) and vol_ok
    return (shock, round(intensidad, 2), round(vols[-1] / vol_prom, 2) if vol_prom else None)


# -----------------------------
# MAIN LOOP
# -----------------------------
def main():
    while True:
        try:
            velas = obtener_velas()

            closes = [float(v[4]) for v in velas]
            highs  = [float(v[2]) for v in velas]
            lows   = [float(v[3]) for v in velas]
            vols   = [float(v[5]) for v in velas]

            precio = closes[-1]
            atr = calcular_atr(highs, lows, closes, ATR_N)

            macro = leer_macro_alerta()
            ultima_salida = cargar_ultima_salida_ts()
            en_cooldown = (int(time.time()) - ultima_salida) < COOLDOWN_SALIDA_SEG

            shock, intensidad_atr, ratio_vol = detectar_shock(closes, atr, vols)

            # ---- decisión satélite ----
            motivo_salida = None
            intensidad = None

            # 1) Macro manda (si está ROJO)
            if macro and macro["nivel"] == "ROJO":
                motivo_salida = f"MACRO ROJO: {macro.get('motivo','(sin motivo)')}"
                intensidad = {"macro": macro}

            # 2) Si no hay macro ROJO, miramos tormenta (shock)
            elif shock:
                motivo_salida = "TORNADO: movimiento anormal + volumen anormal (posible noticia/limpieza)"
                intensidad = {"intensidad_ATR": intensidad_atr, "ratio_vol": ratio_vol}

            # ---- imprimir estado ----
            print("\n" + "=" * 62)
            print("SATÉLITE BTC — GUARDIÁN (MODO TEST)")
            print("Hora Madrid:", ahora_madrid_str())
            print("=" * 62)
            print("Símbolo:", SIMBOLO, "| Marco:", INTERVALO)
            print("Precio:", round(precio, 2))
            print("-" * 62)
            if atr is None:
                print("ATR:", "calculando (faltan velas)")
            else:
                print("ATR(14):", round(atr, 2))
                if intensidad_atr is not None:
                    print("Intensidad (mov/ATR):", intensidad_atr, "| Umbral:", K_SHOCK_ATR)

            if ratio_vol is not None:
                print("Volumen ratio (actual/prom):", ratio_vol, "| Umbral:", K_VOL_SPIKE)

            if macro:
                print("-" * 62)
                print("Macro alerta:", macro["nivel"], "|", macro.get("motivo", ""), "| ts:", macro.get("ts", ""))

            print("-" * 62)

            if motivo_salida:
                if en_cooldown:
                    print("DECISIÓN: FUERA DEL MERCADO (pero en COOLDOWN, no repito orden)")
                    print("Motivo:", motivo_salida)
                else:
                    print("DECISIÓN: FUERA DEL MERCADO ✅")
                    print("Motivo:", motivo_salida)
                    escribir_orden_salida(motivo_salida, intensidad=intensidad)
            else:
                print("DECISIÓN: ESPERAR / OBSERVAR ✅ (sin tormenta detectada)")
                if en_cooldown:
                    print("Nota: hubo salida reciente, seguimos vigilando (cooldown activo).")

            print("=" * 62)

            time.sleep(PAUSA_SEG)

        except KeyboardInterrupt:
            print("\nParado por el usuario.")
            break
        except Exception as e:
            print("\nERROR SATÉLITE:", e)
            time.sleep(10)


if __name__ == "__main__":
    main()