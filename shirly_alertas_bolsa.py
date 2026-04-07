import yfinance as yf
import json
import time

# --- LOS 4 PECES GORDOS ---
ACTIVOS_BOLSA = ['REP.MC', 'IBE.MC', 'ACX.MC', 'MP']
ARCHIVO_JSON = 'memoria_bolsa.json'

def ejecutar_halcon_bolsa():
    print("--- SHIRLY BOLSA: RASTREO EN TIEMPO REAL ---")
    
    while True:
        try:
            # Cargamos la memoria actual
            with open(ARCHIVO_JSON, 'r') as f:
                memoria = json.load(f)
        except:
            memoria = {}

        for ticker in ACTIVOS_BOLSA:
            # Pillamos los datos (Acceso directo al mercado)
            accion = yf.Ticker(ticker)
            # Usamos period 5d para tener los 4 días completos de margen
            hist = accion.history(period="5d", interval="1h")
            
            if not hist.empty:
                precio_ahora = round(hist['Close'].iloc[-1], 3)
                suelo_4d = round(hist['Low'].min(), 3)
                techo_4d = round(hist['High'].max(), 3)

                print(f"[{ticker}] Actual: {precio_ahora} | SUELO 4D: {suelo_4d}")

                # SI TOCA EL SUELO, SALTA EL HALCÓN
                if precio_ahora <= suelo_4d:
                    print(f"!!! ATENCIÓN JAVI: {ticker} EN MÍNIMOS DE 4 DÍAS !!!")
                
                # Actualizamos la memoria JSON igual que en las criptos
                memoria[ticker] = {
                    "p_actual": precio_ahora,
                    "min_4d": suelo_4d,
                    "max_4d": techo_4d,
                    "update": time.strftime("%H:%M:%S")
                }

        # Guardamos el progreso
        with open(ARCHIVO_JSON, 'w') as f:
            json.dump(memoria, f, indent=4)

        print("-" * 40)
        time.sleep(60) # Chequeo cada minuto, sin descanso

ejecutar_halcon_bolsa()