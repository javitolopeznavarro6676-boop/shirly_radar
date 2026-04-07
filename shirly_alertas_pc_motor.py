# -*- coding: utf-8 -*-
import time, json, os, ctypes, urllib.request
from datetime import datetime

# CONFIGURACIÓN DE CONSOLA PARA WINDOWS
try:
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.GetStdHandle(-11)
    kernel32.SetConsoleMode(handle, 0x0004 | 0x0001)
except: pass

# TUS ACTIVOS DE QUANTFURY Y BINANCE
MIS_ACTIVOS = [
    "WBTCUSDT", "XAURUSDT", "PAXGUSDT", "YFIUSDT", "ETHUSDT", 
    "MKRUSDT", "BNBUSDT", "BCHUSDT", "ZECUSDT", "XMRUSDT", 
    "AAVEUSDT", "SOLUSDT", "LTCUSDT", "DASHUSDT", "COMPUSDT", 
    "BTGUSDT", "AVAXUSDT", "LINKUSDT", "ETCUSDT", "RNDRUSDT", 
    "TRUMPUSDT", "ATOMUSDT", "SUIUSDT", "ADAUSDT", "DOTUSDT", 
    "MAGAUSDT", "OPUSDT", "ARBUSDT", "MATICUSDT", "XRPUSDT", 
    "DOGEUSDT", "SHIBUSDT", "PEPEUSDT"
]

# MEMORIA DE 5 AÑOS
MEMORIA_HISTORICA = {
    "BTCUSDT": 15500, "ETHUSDT": 880, "SOLUSDT": 12.50, "BNBUSDT": 210,
    "BCHUSDT": 95, "ZECUSDT": 22.0, "LTCUSDT": 40.5, "ADAUSDT": 0.24,
    "DOTUSDT": 3.60, "XRPUSDT": 0.30, "AVAXUSDT": 8.75, "LINKUSDT": 5.20
}

YA_PITADO = {}; HISTORIAL = []

def obtener_sentimiento():
    try:
        url = "https://api.alternative.me/fng/"
        with urllib.request.urlopen(url, timeout=3) as r:
            data = json.loads(r.read().decode())
            return data['data'][0]['value'], data['data'][0]['value_classification']
    except: return "50", "Neutral"

def obtener_datos_mercado():
    try:
        url_24h = "https://api.binance.com/api/v3/ticker/24hr"
        with urllib.request.urlopen(url_24h, timeout=5) as r:
            data = json.loads(r.read().decode())
            objs = MIS_ACTIVOS + ["BTCUSDT"]
            return {i['symbol']: i for i in data if i['symbol'] in objs}
    except: return {}

def obtener_velas(simbolo, intervalo, limite):
    try:
        url = f"https://api.binance.com/api/v3/klines?symbol={simbolo}&interval={intervalo}&limit={limite}"
        with urllib.request.urlopen(url, timeout=3) as r:
            velas = json.loads(r.read().decode())
            bajos = [float(v[3]) for v in velas]
            altos = [float(v[2]) for v in velas]
            return min(bajos), max(altos)
    except: return None, None

def dibujar():
    global YA_PITADO, HISTORIAL
    p = obtener_datos_mercado()
    fng_val, fng_txt = obtener_sentimiento()
    if not p:
        print("\033[91m RECONECTANDO CON BINANCE... \033[0m", end="\r")
        return

    btc = p.get("BTCUSDT", {})
    pct_btc = float(btc.get("priceChangePercent", 0))
    pre_btc = float(btc.get("lastPrice", 0))
    
    total = 0; osos = 0
    for s in MIS_ACTIVOS:
        if s in p:
            total += 1
            if float(p[s].get("priceChangePercent", 0)) < 0: osos += 1
    pct_osos = (osos / total * 100) if total > 0 else 0

    out = []
    out.append("\033[H\033[96m==========================================================================\033[0m")
    s_col = "\033[91m" if pct_osos > 70 else "\033[92m"
    fng_col = "\033[91m" if int(fng_val) < 40 else "\033[92m"
    # ACTUALIZACIÓN VISUAL A V7.2
    out.append(f" SHIRLY V7.2 | F&G: {fng_col}{fng_val} ({fng_txt})\033[0m | MERCADO: {s_col}{pct_osos:.0f}% OSO\033[0m")
    out.append("\033[96m==========================================================================\033[0m")
    
    c_btc = "\033[92m" if pct_btc > 0 else "\033[91m"
    av_btc = " \033[43m\033[30m ¡AVISO 2%! \033[0m" if abs(pct_btc) >= 2.0 else ""
    sig_btc = "+" if pct_btc > 0 else ""

    if av_btc and "BTCUSDT" not in YA_PITADO:
        kernel32.Beep(800, 500); YA_PITADO["BTCUSDT"] = True
        HISTORIAL.insert(0, f"[{datetime.now().strftime('%H:%M')}] BTC SALTO FUERTE: {sig_btc}{pct_btc:.2f}%")
    elif not av_btc: YA_PITADO.pop("BTCUSDT", None)

    out.append(f" BITCOIN: \033[97m{pre_btc:,.2f}\033[0m ({c_btc}{sig_btc}{pct_btc:.2f}%\033[0m){av_btc}")
    out.append("\033[90m--------------------------------------------------------------------------\033[0m")
    out.append(f" {'MONEDA':<10} | {'PRECIO':>10} | {'VOL 24H':>9} | {'MÍN 4D':>9} | {'ESTADO'}")
    out.append("\033[90m--------------------------------------------------------------------------\033[0m")

    for sym in MIS_ACTIVOS:
        if sym in p:
            a = p[sym]
            pre = float(a.get("lastPrice", 0))
            pct = float(a.get("priceChangePercent", 0))
            vol = float(a.get("quoteVolume", 0)) / 1000000 
            min_1h, _ = obtener_velas(sym, "1h", 2) 
            min_4d, _ = obtener_velas(sym, "4h", 24) 

            sig_alt = "+" if pct > 0 else ""
            pct_entero = int(abs(pct))

            est = ""
            if sym in MEMORIA_HISTORICA and pre <= MEMORIA_HISTORICA[sym] * 1.02:
                if int(fng_val) < 35 or (vol < 5 and pct < 0):
                    est = "\033[45m\033[97m TRAMPA?    \033[0m"
                else:
                    est = "\033[44m\033[97m HISTÓRICO \033[0m"
            elif min_4d and pre <= (min_4d * 1.002):
                est = "\033[44m\033[97m SUELO 4D   \033[0m"
            elif min_1h and pre <= (min_1h * 1.001):
                est = "\033[104m\033[30m SUELO 1H   \033[0m"
            
            # --- LA CIRUGÍA ACORDADA: CAPTURA DE PRECIO ---
            elif abs(pct) >= 6.0:
                if sym not in YA_PITADO or pct_entero > YA_PITADO.get(sym, 0):
                    kernel32.Beep(600, 400)
                    YA_PITADO[sym] = pct_entero
                    
                    # Punto 1 y 2: Captura del precio 'pre' y formato inteligente
                    p_txt = f"{pre:.4f}" if pre < 10 else f"{pre:.2f}"
                    HISTORIAL.insert(0, f"[{datetime.now().strftime('%H:%M')}] {sym} {sig_alt}{pct:.2f}% (Precio: {p_txt})")
                
                est = "\033[41m\033[97m ¡ALERTA!   \033[0m"
            # ----------------------------------------------
            else:
                YA_PITADO.pop(sym, None)
                est = "\033[92mSUBIENDO\033[0m" if pct > 0 else "\033[91mBAJANDO \033[0m"

            f_p = ">10.4f" if pre < 10 else ">10.2f"
            vol_txt = f"{vol:>8.1f}M"
            m4d_txt = f"{min_4d:{f_p}}" if min_4d else "calculando"
            
            out.append(f" {sym:<10} | {pre:{f_p}} | {vol_txt} | {m4d_txt} | {est}")

    out.append("\033[90m--------------------------------------------------------------------------\033[0m")
    out.append("\033[93m ÚLTIMOS AVISOS DEL MOTOR:\033[0m")
    for ev in HISTORIAL[:4]: out.append(f"    > {ev}")
    
    print("\n".join(out), end="")

os.system("cls")
while True:
    dibujar()
    time.sleep(12)