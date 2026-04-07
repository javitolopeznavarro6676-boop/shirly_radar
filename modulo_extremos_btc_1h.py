import os
import json
import time
import requests
from datetime import datetime

# -----------------------------
# CONFIG
# -----------------------------
SIMBOLO = "BTCUSDC"
INTERVALO = "1h"
LIMITE_VELAS = 80
PAUSA_SEG = 30

# Si quieres forzar manualmente el régimen mientras testeas:
# "OSO" o "TORO" o None (para que lo lea del archivo si existe)
REGIMEN_FORZADO = None

# Si existe este archivo, el módulo lo lee (misma carpeta)
REGIMEN_JSON = "estado_regimen_btc.json"

# Cuántas velas usamos para definir rango reciente (zona alta/baja)
VENTANA_RANGO = 24

# Zona extrema: porcentaje del rango (ej. 0.20 = 20% superior / inferior)
ZONA_EXTREMA_PCT = 0.20

# Para detectar pivotes (máximos/mínimos “claros”)
PIVOT_LOOKBACK = 2  # 2 velas a cada lado (fractal simple)


# -----------------------------
# HORA MADRID (regla del proyecto)
# -----------------------------
def ahora_madrid_str():
    try:
        from zoneinfo import ZoneInfo  # Python 3.9+
        return datetime.now(ZoneInfo("Europe/Madrid")).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        # Fallback: si no hay zoneinfo, usa hora local del sistema
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# -----------------------------
# LECTURA RÉGIMEN (OSO / TORO)
# -----------------------------
def leer_regimen():
    if REGIMEN_FORZADO in ("OSO", "TORO"):
        return REGIMEN_FORZADO

    if os.path.exists(REGIMEN_JSON):
        try:
            with open(REGIMEN_JSON, "r", encoding="utf-8") as f:
                data = json.load(f)
            reg = str(data.get("regimen", "")).strip().upper()
            if reg in ("OSO", "TORO"):
                return reg
        except Exception:
            pass

    # Por defecto, si no hay info, asumimos OSO (tu contexto actual)
    return "OSO"


# -----------------------------
# BINANCE: velas
# -----------------------------
def obtener_velas():
    url = "https://api.binance.com/api/v3/klines"
    params = {"symbol": SIMBOLO, "interval": INTERVALO, "limit": LIMITE_VELAS}
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    return r.json()


# -----------------------------
# PIVOTES (máximos/mínimos claros)
# -----------------------------
def detectar_pivotes(highs, lows, lookback=2):
    """
    Devuelve listas con pivotes:
      piv_h = [(idx, high), ...]
      piv_l = [(idx, low), ...]
    """
    piv_h = []
    piv_l = []
    n = len(highs)
    for i in range(lookback, n - lookback):
        h = highs[i]
        l = lows[i]

        es_max = True
        es_min = True

        for k in range(1, lookback + 1):
            if h <= highs[i - k] or h <= highs[i + k]:
                es_max = False
            if l >= lows[i - k] or l >= lows[i + k]:
                es_min = False

        if es_max:
            piv_h.append((i, h))
        if es_min:
            piv_l.append((i, l))

    return piv_h, piv_l


def ultimos_dos_valores(pivotes):
    """
    Devuelve (penultimo_valor, ultimo_valor) o (None, None)
    """
    if len(pivotes) < 2:
        return None, None
    return pivotes[-2][1], pivotes[-1][1]


# -----------------------------
# ZONAS DE RANGO
# -----------------------------
def calcular_zonas(precio, highs, lows, ventana=24, pct_extremo=0.20):
    hs = highs[-ventana:]
    ls = lows[-ventana:]
    max_r = max(hs)
    min_r = min(ls)
    rango = max_r - min_r

    if rango <= 0:
        return {
            "max_r": max_r,
            "min_r": min_r,
            "rango": rango,
            "zona": "DESCONOCIDA",
            "umbral_alto": max_r,
            "umbral_bajo": min_r,
        }

    umbral_alto = max_r - (rango * pct_extremo)
    umbral_bajo = min_r + (rango * pct_extremo)

    if precio >= umbral_alto:
        zona = "ZONA ALTA (TECHO)"
    elif precio <= umbral_bajo:
        zona = "ZONA BAJA (SUELO)"
    else:
        zona = "ZONA MEDIA"

    return {
        "max_r": max_r,
        "min_r": min_r,
        "rango": rango,
        "zona": zona,
        "umbral_alto": umbral_alto,
        "umbral_bajo": umbral_bajo,
    }


# -----------------------------
# LÓGICA MAESTRA (tu filosofía)
# -----------------------------
def decidir(regimen, zona, maximos_crecientes, minimos_decrecientes):
    """
    Regla simple:
      - En OSO: si hay máximos crecientes y estamos en ZONA ALTA -> ZONA DE ATAQUE OSO
      - En TORO: si hay mínimos decrecientes y estamos en ZONA BAJA -> ZONA DE ATAQUE TORO
      - Si no -> ESPERAR
    """
    if regimen == "OSO":
        if (zona == "ZONA ALTA (TECHO)") and maximos_crecientes:
            return "ZONA DE ATAQUE OSO (preparar corto en techo)"
        return "ESPERAR (OSO): aún no hay techo + máximos crecientes claros"

    if regimen == "TORO":
        if (zona == "ZONA BAJA (SUELO)") and minimos_decrecientes:
            return "ZONA DE ATAQUE TORO (preparar largo en suelo)"
        return "ESPERAR (TORO): aún no hay suelo + mínimos decrecientes claros"

    return "ESPERAR"


# -----------------------------
# MAIN
# -----------------------------
def ejecutar():
    velas = obtener_velas()

    closes = [float(v[4]) for v in velas]
    highs = [float(v[2]) for v in velas]
    lows = [float(v[3]) for v in velas]

    precio = closes[-1]
    regimen = leer_regimen()

    # Zonas
    zonas = calcular_zonas(
        precio=precio,
        highs=highs,
        lows=lows,
        ventana=VENTANA_RANGO,
        pct_extremo=ZONA_EXTREMA_PCT
    )

    # Pivotes
    piv_h, piv_l = detectar_pivotes(highs, lows, lookback=PIVOT_LOOKBACK)

    h_prev, h_last = ultimos_dos_valores(piv_h)
    l_prev, l_last = ultimos_dos_valores(piv_l)

    maximos_crecientes = (h_prev is not None and h_last is not None and h_last > h_prev)
    minimos_decrecientes = (l_prev is not None and l_last is not None and l_last < l_prev)

    decision = decidir(
        regimen=regimen,
        zona=zonas["zona"],
        maximos_crecientes=maximos_crecientes,
        minimos_decrecientes=minimos_decrecientes
    )

    # Salida limpia (modo test)
    print("\n" + "=" * 55)
    print("MÓDULO EXTREMOS BTC 1H (MODO TEST)")
    print("Hora Madrid:", ahora_madrid_str())
    print("=" * 55)
    print("Símbolo:", SIMBOLO, "| Temporalidad:", INTERVALO)
    print("Régimen (vigilante 1D/4H):", regimen)
    print("-" * 55)
    print("Precio actual:", round(precio, 2))
    print("Rango reciente ({} velas):".format(VENTANA_RANGO))
    print("  Máximo:", round(zonas["max_r"], 2))
    print("  Mínimo:", round(zonas["min_r"], 2))
    print("  Rango:", round(zonas["rango"], 2))
    print("Zona actual:", zonas["zona"])
    print("-" * 55)

    # Estructura simple
    if h_prev is None or h_last is None:
        print("Máximos (pivotes): insuficientes para comparar (aún)")
    else:
        print("Máximos (pivotes):", round(h_prev, 2), "→", round(h_last, 2),
              "| Máximos crecientes:", "SÍ" if maximos_crecientes else "NO")

    if l_prev is None or l_last is None:
        print("Mínimos (pivotes): insuficientes para comparar (aún)")
    else:
        print("Mínimos (pivotes):", round(l_prev, 2), "→", round(l_last, 2),
              "| Mínimos decrecientes:", "SÍ" if minimos_decrecientes else "NO")

    print("-" * 55)
    print("DECISIÓN:", decision)
    print("=" * 55)


if __name__ == "__main__":
    while True:
        try:
            ejecutar()
            time.sleep(PAUSA_SEG)
        except KeyboardInterrupt:
            print("\nParado por el usuario.")
            break
        except Exception as e:
            print("\nERROR:", e)
            time.sleep(10)