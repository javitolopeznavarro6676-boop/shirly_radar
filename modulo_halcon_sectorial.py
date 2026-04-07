import os
import time
import math
import requests
from datetime import datetime

# ============================================================
#  MODO HALCÓN — MÓDULO SECTORIAL (MODO TEST)
#  1) Detecta EVENTO GLOBAL (techo/suelo sectorial)
#  2) Calcula FUERZA RELATIVA por activo
#  3) ORDENA TODOS los activos y marca:
#     - PRIMERA LÍNEA (TOP 1–2)
#     - SEGUNDA LÍNEA (TOP 3–5)
#     - TERCERA LÍNEA (TOP 6–10)
#
#  No toca Matrix. Solo observa y ordena.
#  Todo en español. Hora Madrid.
# ============================================================

# -----------------------------
# CONFIG
# -----------------------------
INTERVALO = "15m"
LIMITE_VELAS = 40
PAUSA_SEG = 30

VENTANA_RETORNO = 8        # 8x15m = 2h
UMBRAL_MOV_PCT = 1.2       # “campo abierto”: movimiento en 2h
UMBRAL_EVENTO_ACTIVOS = 4  # mínimo de activos moviéndose para decir “evento global”
MAX_ACTIVOS = 13           # tu radar actual

SYMBOLS_FILE = "binance_spot_symbols.txt"
SYMBOLS_FALLBACK = [
    "BTCUSDC", "ETHUSDC", "BNBUSDC", "SOLUSDC", "XRPUSDC",
    "ADAUSDC", "DOGEUSDC", "LTCUSDC", "AVAXUSDC", "LINKUSDC"
]

# -----------------------------
# Hora Madrid
# -----------------------------
def ahora_madrid_str():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/Madrid")).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# -----------------------------
# Utilidades
# -----------------------------
def redondear(x, n=2):
    try:
        return round(float(x), n)
    except Exception:
        return x


def cargar_simbolos():
    if os.path.exists(SYMBOLS_FILE):
        try:
            out = []
            with open(SYMBOLS_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    s = line.strip().upper()
                    if s and not s.startswith("#"):
                        out.append(s)
            out = out[:MAX_ACTIVOS] if MAX_ACTIVOS else out
            if out:
                return out
        except Exception:
            pass
    return SYMBOLS_FALLBACK[:MAX_ACTIVOS]


def obtener_velas(symbol, interval, limit):
    url = "https://api.binance.com/api/v3/klines"
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    return r.json()


def retorno_pct(closes, n_velas):
    if len(closes) < (n_velas + 1):
        return None
    a = closes[-(n_velas + 1)]
    b = closes[-1]
    if a <= 0:
        return None
    return ((b - a) / a) * 100.0


def volatilidad_pct(closes, n_velas):
    if len(closes) < (n_velas + 2):
        return None
    rets = []
    for i in range(-(n_velas + 1), -1):
        p0 = closes[i]
        p1 = closes[i + 1]
        if p0 <= 0:
            continue
        rets.append(((p1 - p0) / p0) * 100.0)

    if len(rets) < 5:
        return None

    mu = sum(rets) / len(rets)
    var = sum((x - mu) ** 2 for x in rets) / (len(rets) - 1)
    return math.sqrt(var)


def score_fuerza(pct, vol):
    # más movimiento con volatilidad controlada = más “limpio”
    if pct is None or vol is None:
        return None
    return abs(pct) / (1.0 + vol)


def clasificar_evento(pcts):
    pos = sum(1 for x in pcts if x is not None and x >= UMBRAL_MOV_PCT)
    neg = sum(1 for x in pcts if x is not None and x <= -UMBRAL_MOV_PCT)

    if (pos >= UMBRAL_EVENTO_ACTIVOS) and (pos > neg):
        return True, "EVENTO GLOBAL: EMPUJE ALCISTA SECTORIAL (posible SUELO / TORO)"
    if (neg >= UMBRAL_EVENTO_ACTIVOS) and (neg > pos):
        return True, "EVENTO GLOBAL: RECHAZO BAJISTA SECTORIAL (posible TECHO / OSO)"
    return False, "SIN EVENTO GLOBAL (mercado sin campo abierto)"


def etiqueta_linea(rank):
    if rank <= 2:
        return "PRIMERA LÍNEA"
    if rank <= 5:
        return "SEGUNDA LÍNEA"
    if rank <= 10:
        return "TERCERA LÍNEA"
    return "FUERA DE TOP 10"


def main():
    while True:
        try:
            simbolos = cargar_simbolos()

            resultados = []
            pcts_mov = []

            for sym in simbolos:
                try:
                    velas = obtener_velas(sym, INTERVALO, LIMITE_VELAS)
                    closes = [float(v[4]) for v in velas]

                    pct = retorno_pct(closes, VENTANA_RETORNO)
                    vol = volatilidad_pct(closes, VENTANA_RETORNO)
                    sc = score_fuerza(pct, vol) if (pct is not None and vol is not None) else None

                    resultados.append({"sym": sym, "pct": pct, "vol": vol, "score": sc})
                    pcts_mov.append(pct)
                except Exception:
                    resultados.append({"sym": sym, "pct": None, "vol": None, "score": None})
                    pcts_mov.append(None)

            hay_evento, texto_evento = clasificar_evento(pcts_mov)

            # Orden completo por “limpieza”
            limpios = [r for r in resultados if r["score"] is not None]
            limpios.sort(key=lambda x: x["score"], reverse=True)

            print("\n" + "=" * 84)
            print("MODO HALCÓN — SECTORIAL (MODO TEST)")
            print("Hora Madrid:", ahora_madrid_str())
            print("=" * 84)
            print("Marco:", INTERVALO, "| Ventana:", f"{VENTANA_RETORNO} velas", "| Umbral mov:", f"{UMBRAL_MOV_PCT}%")
            print("-" * 84)
            print(texto_evento)
            print("Radar activos:", ", ".join(simbolos))
            print("-" * 84)

            if not hay_evento:
                print("DECISIÓN HALCÓN: ESPERAR ✅ (no hay presa a campo abierto)")
                print("Ranking (solo informativo):")
            else:
                print("DECISIÓN HALCÓN: ORDENAR Y PRIORIZAR ✅ (tú decides cuántos tomas)")
                print("TOP marcados por líneas: 1–2 / 3–5 / 6–10")
                print("-" * 84)

            if len(limpios) == 0:
                print("(sin ranking: faltan datos suficientes)")
            else:
                for i, r in enumerate(limpios, start=1):
                    tag = etiqueta_linea(i)
                    print(f"{i:02d}. [{tag}] {r['sym']} | mov={redondear(r['pct'],2)}% | vol={redondear(r['vol'],2)} | limpieza={redondear(r['score'],3)}")

            print("=" * 84)
            time.sleep(PAUSA_SEG)

        except KeyboardInterrupt:
            print("\nParado por el usuario.")
            break
        except Exception as e:
            print("\nERROR HALCÓN:", e)
            time.sleep(10)


if __name__ == "__main__":
    main()