# -*- coding: utf-8 -*-
import time
import os
import json
import requests
from datetime import datetime

# ============================================================
#   DISPARADOR DE DISPARO ESTRUCTURAL (PARALELO)
#   - Español 100%
#   - No rompe Matrix
#   - Detecta oportunidad REAL: extremos del día + confirmación 1M
#   - Contexto BTC "suave" (no absoluto)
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

# ---- Ajustes operativos ----
INTERVALO_SEGUNDOS = 2.0
TIMEOUT_BINANCE = 7

EXTREMO_PCT = 0.20              # 20% de arriba/abajo del rango diario
VELAS_1M_N = 5                  # velas para confirmación
CONF_WICK_MULT = 1.2            # mecha >= 1.2 * cuerpo

# Enfriamiento para no spamear por símbolo
COOLDOWN_POR_SIMBOLO_SEG = 900  # 15 min

# Guardado en memoria
MEMORIA_PATH = "shirly_memoria.json"
MEM_KEY_DISPAROS = "disparos_estructurales"
MEM_KEY_ULTIMO_DISPARO_TS = "disparo_ultimo_ts_por_symbol"
MEM_KEY_CONTEXTO_BTC = "btc_contexto_suave"

# ---- modo cognitivo (si existe) ----
try:
    from modo_cognitivo import evaluar_contexto as evaluar_contexto_btc
except Exception:
    evaluar_contexto_btc = None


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


def get_velas_1m(symbol, n=5):
    data = get_klines_raw(symbol, "1m", n)
    if not data:
        return []
    velas = []
    try:
        for k in data:
            velas.append({
                "open": float(k[1]),
                "high": float(k[2]),
                "low": float(k[3]),
                "close": float(k[4]),
            })
    except Exception:
        return []
    return velas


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


def _posicion_en_rango(precio, hod, lod):
    try:
        r = float(hod) - float(lod)
        if r <= 0:
            return None
        return (float(precio) - float(lod)) / r
    except Exception:
        return None


def _zona_extremo(pos):
    if pos is None:
        return "FUERA"
    if pos >= (1.0 - EXTREMO_PCT):
        return "TECHO"
    if pos <= EXTREMO_PCT:
        return "SUELO"
    return "MEDIA"


def _confirmacion_1m(zona, velas):
    """
    TECHO: mecha superior notable + cierre rojo
    SUELO: mecha inferior notable + cierre verde
    (últimas 2 velas para robustez)
    """
    try:
        if not velas or len(velas) < 2:
            return False
        ult = velas[-2:]

        def cuerpo(v):
            return abs(float(v["close"]) - float(v["open"]))

        def wick_sup(v):
            top = max(float(v["open"]), float(v["close"]))
            return max(0.0, float(v["high"]) - top)

        def wick_inf(v):
            bot = min(float(v["open"]), float(v["close"]))
            return max(0.0, bot - float(v["low"]))

        for v in ult:
            c = cuerpo(v)
            if c <= 0:
                continue
            if zona == "TECHO":
                if wick_sup(v) >= CONF_WICK_MULT * c and float(v["close"]) < float(v["open"]):
                    return True
            if zona == "SUELO":
                if wick_inf(v) >= CONF_WICK_MULT * c and float(v["close"]) > float(v["open"]):
                    return True

        return False
    except Exception:
        return False


def _contexto_btc_suave():
    """
    Si existe modo cognitivo, lo usa.
    Si no, devuelve RANGO.
    """
    if evaluar_contexto_btc is None:
        return "RANGO", ""

    try:
        # velas mínimas para evaluar contexto
        def get_klines_close(symbol, interval, limit):
            raw = get_klines_raw(symbol, interval, limit)
            out = []
            for k in raw:
                out.append({"close": float(k[4])})
            return out

        kl_4h = get_klines_close(SIMBOLO_BTC, "4h", 25)
        kl_1d = get_klines_close(SIMBOLO_BTC, "1d", 12)
        kl_1h = get_klines_close(SIMBOLO_BTC, "1h", 10)
        kl_15 = get_klines_close(SIMBOLO_BTC, "15m", 10)

        res = evaluar_contexto_btc(kl_4h, kl_1d, kl_1h, kl_15)
        decision = str(res.get("decision", "ESPERAR")).strip().upper() if isinstance(res, dict) else "ESPERAR"
        nota = str(res.get("nota", "")).strip() if isinstance(res, dict) else ""

        if decision == "OSO":
            return "OSO", nota
        if decision == "TORO":
            return "TORO", nota
        return "RANGO", nota
    except Exception:
        return "RANGO", ""


def _alineado(contexto, zona):
    # Contexto suave:
    # OSO favorece TECHO, TORO favorece SUELO, RANGO permite ambos
    if contexto == "RANGO":
        return True
    if contexto == "OSO" and zona == "TECHO":
        return True
    if contexto == "TORO" and zona == "SUELO":
        return True
    return False


def _decision_disparo(contexto, zona):
    # Disparo final (no absoluto):
    # TECHO -> OSO / SUELO -> TORO
    if zona == "TECHO":
        return "OSO"
    if zona == "SUELO":
        return "TORO"
    return "ESPERAR"


def main():
    print("🚀 DISPARADOR DE DISPARO ESTRUCTURAL — INICIADO\n")

    while True:
        mem = _cargar_memoria()
        ultimos = mem.get(MEM_KEY_ULTIMO_DISPARO_TS, {})
        if not isinstance(ultimos, dict):
            ultimos = {}

        radar = cargar_radar()
        simbolos = [SIMBOLO_BTC] + list(radar)

        contexto, nota_ctx = _contexto_btc_suave()
        mem[MEM_KEY_CONTEXTO_BTC] = {"contexto": contexto, "nota": nota_ctx, "ts": ahora_ts()}

        # Guardaremos aquí lo último “bueno” para Matrix
        disparos = mem.get(MEM_KEY_DISPAROS, [])
        if not isinstance(disparos, list):
            disparos = []

        for sym in simbolos:
            try:
                # cooldown
                last_ts = int(ultimos.get(sym, 0))
                if ahora_ts() - last_ts < COOLDOWN_POR_SIMBOLO_SEG:
                    continue

                precio = get_price(sym)
                if precio is None:
                    continue

                hod, lod = get_hod_lod_1d(sym)
                if hod is None or lod is None:
                    continue

                pos = _posicion_en_rango(precio, hod, lod)
                zona = _zona_extremo(pos)

                if zona not in ("TECHO", "SUELO"):
                    continue

                velas = get_velas_1m(sym, VELAS_1M_N)
                confirmado = _confirmacion_1m(zona, velas)

                if not confirmado:
                    continue  # Disparo solo con confirmación

                decision = _decision_disparo(contexto, zona)
                alineado = _alineado(contexto, zona)

                # imprimir señal
                print("--------------------------------------------------")
                print(f"[{timestamp()}] 🎯 DISPARO ESTRUCTURAL DETECTADO")
                print(f"[{timestamp()}] Activo: {sym} | Decisión: {decision}")
                print(f"[{timestamp()}] Zona del día: {zona} | Confirmación 1M: SÍ")
                print(f"[{timestamp()}] Contexto BTC (suave): {contexto} {('| ' + nota_ctx) if nota_ctx else ''}")
                print(f"[{timestamp()}] Alineado con contexto: {'SÍ' if alineado else 'NO (dinámico)'}")
                print(f"[{timestamp()}] Precio: {precio:,.6f} | HOD: {hod:,.6f} | LOD: {lod:,.6f}")

                # guardar en memoria
                ultimos[sym] = ahora_ts()
                disparos.append({
                    "ts": ahora_ts(),
                    "hora": timestamp(),
                    "symbol": sym,
                    "decision": decision,
                    "zona": zona,
                    "precio": precio,
                    "hod": hod,
                    "lod": lod,
                    "contexto_btc": contexto,
                    "nota_btc": nota_ctx,
                    "alineado": bool(alineado),
                    "confirmacion_1m": True
                })

                # recortar lista para que no crezca infinito
                if len(disparos) > 200:
                    disparos = disparos[-200:]

            except Exception:
                continue

        mem[MEM_KEY_DISPAROS] = disparos
        mem[MEM_KEY_ULTIMO_DISPARO_TS] = ultimos
        _guardar_memoria(mem)

        time.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    main()