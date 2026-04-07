# -*- coding: utf-8 -*-
import time
import os
import json
import requests
from datetime import datetime

# ============================================================
#   🛑 MÓDULO SALIDA DEL MERCADO (PARALELO)
#   - Español 100%
#   - No rompe Matrix
#   - Detecta REDEFINICIÓN DE RANGO DIARIO (HOD/LOD)
#   - Emite aviso claro: “⚠️ RANGO DIARIO REDEFINIDO”
#   - Anti-spam con memoria persistente
# ============================================================

BINANCE_TICKER_URL = "https://api.binance.com/api/v3/ticker/price"
BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"

SIMBOLO_BTC = "BTCUSDC"
RADAR_FILE = "radar_top.json"
ALTCOINS_FALLBACK_USDT = [
    "ETHUSDT","BNBUSDT","SOLUSDT","XRPUSDT","ADAUSDT",
    "AVAXUSDT","LINKUSDT","DOGEUSDT","MATICUSDT","LTCUSDT",
    "SHIBUSDT","PEPEUSDT","OPUSDT"
]

MEMORIA_PATH = "shirly_memoria.json"

# ---- Ajustes ----
INTERVALO_SEGUNDOS = 5.0
TIMEOUT_BINANCE = 7

# Umbrales de “redefinición” (ajustables en test)
UMBRAL_CAMBIO_HOD_LOD_PCT = 0.35   # 0.35% del precio
UMBRAL_CRECE_RANGO_PCT = 25.0      # +25% crecimiento del rango vs rango previo

COOLDOWN_AVISO_SEG = 900           # 15 min anti-spam por símbolo

# Claves memoria
MEM_KEY_RANGO_ESTADO = "rango_diario_estado"
MEM_KEY_SALIDAS = "avisos_salida_mercado"
MEM_KEY_ULTIMO_AVISO_TS = "salida_ultimo_ts_por_symbol"


def ahora_ts():
    return int(time.time())


def timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def pedir_binance(url, params=None):
    try:
        r = requests.get(url, params=params, timeout=TIMEOUT_BINANCE)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"[{timestamp()}] Error Binance: {e}")
        return None


def get_price(symbol):
    d = pedir_binance(BINANCE_TICKER_URL, {"symbol": symbol})
    if d and "price" in d:
        try:
            return float(d["price"])
        except Exception:
            return None
    return None


def get_klines_raw(symbol, interval, limit):
    return pedir_binance(BINANCE_KLINES_URL, {"symbol": symbol, "interval": interval, "limit": limit}) or []


def get_hod_lod_1d(symbol):
    k = get_klines_raw(symbol, "1d", 1)
    if not k:
        return None, None
    try:
        hod = float(k[0][2])
        lod = float(k[0][3])
        return hod, lod
    except Exception:
        return None, None


def cargar_radar():
    if not os.path.exists(RADAR_FILE):
        return list(ALTCOINS_FALLBACK_USDT)

    try:
        with open(RADAR_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        symbols = []
        if isinstance(data, list):
            for x in data:
                if isinstance(x, str):
                    symbols.append(x.upper())
                elif isinstance(x, dict) and "symbol" in x:
                    symbols.append(str(x["symbol"]).upper())

        symbols = [s for s in symbols if s.endswith("USDT")]
        if len(symbols) < 5:
            return list(ALTCOINS_FALLBACK_USDT)

        return symbols[:25]
    except Exception:
        return list(ALTCOINS_FALLBACK_USDT)


def _cargar_memoria():
    if not os.path.exists(MEMORIA_PATH):
        return {}
    try:
        with open(MEMORIA_PATH, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _guardar_memoria(mem):
    try:
        with open(MEMORIA_PATH, "w", encoding="utf-8") as f:
            json.dump(mem, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _pct_delta(a, b, base):
    try:
        if base is None or base == 0:
            return 0.0
        return abs(float(a) - float(b)) / float(base) * 100.0
    except Exception:
        return 0.0


def main():
    print("🛑 MÓDULO SALIDA DEL MERCADO — INICIADO\n")

    while True:
        mem = _cargar_memoria()

        estado = mem.get(MEM_KEY_RANGO_ESTADO, {})
        if not isinstance(estado, dict):
            estado = {}

        ult_aviso = mem.get(MEM_KEY_ULTIMO_AVISO_TS, {})
        if not isinstance(ult_aviso, dict):
            ult_aviso = {}

        avisos = mem.get(MEM_KEY_SALIDAS, [])
        if not isinstance(avisos, list):
            avisos = []

        radar = cargar_radar()
        simbolos = [SIMBOLO_BTC] + list(radar)

        for sym in simbolos:
            try:
                # cooldown
                last_ts = int(ult_aviso.get(sym, 0))
                if ahora_ts() - last_ts < COOLDOWN_AVISO_SEG:
                    continue

                precio = get_price(sym)
                hod, lod = get_hod_lod_1d(sym)
                if precio is None or hod is None or lod is None:
                    continue

                rango = float(hod) - float(lod)
                if rango <= 0:
                    continue

                prev = estado.get(sym, {})
                prev_hod = prev.get("hod")
                prev_lod = prev.get("lod")
                prev_rango = prev.get("rango")

                # Primera vez: guardar y seguir
                if prev_hod is None or prev_lod is None or prev_rango is None:
                    estado[sym] = {
                        "hod": hod,
                        "lod": lod,
                        "rango": rango,
                        "ts": ahora_ts(),
                        "hora": timestamp()
                    }
                    continue

                # 1) cambio significativo HOD/LOD
                delta_hod_pct = _pct_delta(hod, prev_hod, precio)
                delta_lod_pct = _pct_delta(lod, prev_lod, precio)

                # 2) crecimiento del rango
                try:
                    crece_pct = ((rango - float(prev_rango)) / float(prev_rango)) * 100.0 if float(prev_rango) != 0 else 0.0
                except Exception:
                    crece_pct = 0.0

                redefinido = False
                razones = []

                if delta_hod_pct >= UMBRAL_CAMBIO_HOD_LOD_PCT:
                    redefinido = True
                    razones.append(f"HOD cambió {delta_hod_pct:.2f}%")

                if delta_lod_pct >= UMBRAL_CAMBIO_HOD_LOD_PCT:
                    redefinido = True
                    razones.append(f"LOD cambió {delta_lod_pct:.2f}%")

                if crece_pct >= UMBRAL_CRECE_RANGO_PCT:
                    redefinido = True
                    razones.append(f"Rango creció {crece_pct:.1f}%")

                if redefinido:
                    print("--------------------------------------------------")
                    print(f"[{timestamp()}] ⚠️ RANGO DIARIO REDEFINIDO — AVISO DE SEGURIDAD")
                    print(f"[{timestamp()}] Activo: {sym}")
                    print(f"[{timestamp()}] Nuevo HOD: {hod:,.6f} | Nuevo LOD: {lod:,.6f} | Rango: {rango:,.6f}")
                    print(f"[{timestamp()}] Precio actual: {precio:,.6f}")
                    print(f"[{timestamp()}] Razones: {', '.join(razones)}")
                    print(f"[{timestamp()}] 🛑 SALIDA TOTAL RECOMENDADA si estabas en hipótesis antigua.")

                    ult_aviso[sym] = ahora_ts()
                    avisos.append({
                        "ts": ahora_ts(),
                        "hora": timestamp(),
                        "symbol": sym,
                        "precio": precio,
                        "nuevo_hod": hod,
                        "nuevo_lod": lod,
                        "rango": rango,
                        "razones": razones,
                        "mensaje": "RANGO DIARIO REDEFINIDO: hipótesis anterior invalidada. Considerar salida total."
                    })
                    if len(avisos) > 200:
                        avisos = avisos[-200:]

                # actualizar estado siempre
                estado[sym] = {
                    "hod": hod,
                    "lod": lod,
                    "rango": rango,
                    "ts": ahora_ts(),
                    "hora": timestamp()
                }

            except Exception:
                continue

        mem[MEM_KEY_RANGO_ESTADO] = estado
        mem[MEM_KEY_ULTIMO_AVISO_TS] = ult_aviso
        mem[MEM_KEY_SALIDAS] = avisos
        _guardar_memoria(mem)

        time.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    main()