import time
import requests
import os
from datetime import datetime
import csv

# ============================================================
#   🟥 SHIRLY BOT DE ALERTAS – VERSIÓN 3.1.0 (SOLO PC)
#   - Precio en tiempo real desde Binance (BTCUSDC)
#   - Escáner de 13 ALTCOINS USDT en paralelo
#   - Ranking de fuerza (% de subida en el día) BTC + ALTCOINS
#   - Semáforo operativo (verde / blanco / amarillo / rojo / azul)
#   - RANGO GRIS automático entre zona barata y zona peligro
#   - Lectura de velas 1D y 1H desde Binance (open/high/low/close)
#   - Cálculo de HOD / LOD diarios vía vela 1D
#   - Detección de sesión (ASIA / EUROPA / USA / FUERA)
#   - MÓDULO 4: Volumen institucional 1M (picos de volumen + dirección)
#   - ALERTA BTCUSDC ±2% (día en subida o caída fuerte)
#   - ALERTA ALTCOINS ±2% (todas las de la lista)
#   - Tendencia TORO / OSO / RANGO por activo (1D + 1H)
#   - ACTIVO Nº1 DEL MERCADO (fuerza diaria + velocidad 1M/5M)
#   - Velocidad 1M y 5M para el activo Nº1
#   - MÓDULO 5 – Señales operativas (entrada/salida tipo broker)
#       · MODO BEBÉ:
#         "Usuario, COMPRA ahora mismo."
#         "Usuario, VENDE ya."
#         "Usuario, CIERRA posición ahora."
#   - MÓDULO 6 – Historial de operaciones (autoaprendizaje)
#   - MÓDULO 7 – Gestión de Capital Inteligente (porcentaje del poder operativo)
#   - Alertas en castellano, sin spam
#   - Pensado para trabajar JUNTO al MATRIX en el PC
# ============================================================

# ------------------------------------------------------------
#   IMPORT winsound (Windows). Si no existe, se desactiva sonido.
# ------------------------------------------------------------
try:
    import winsound
except ImportError:
    winsound = None

# ------------------------------------------------------------
#   CONFIGURACIÓN GENERAL
# ------------------------------------------------------------

BINANCE_TICKER_URL = "https://api.binance.com/api/v3/ticker/price"
BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"

# BTC maestro (en USDC)
SIMBOLO_BTC = "BTCUSDC"

# 🔹 Lista de ALTCOINS (13) contra USDT
ALTCOINS_USDT = [
    "ETHUSDT",
    "BNBUSDT",
    "SOLUSDT",
    "XRPUSDT",
    "ADAUSDT",
    "AVAXUSDT",
    "LINKUSDT",
    "DOGEUSDT",
    "MATICUSDT",
    "LTCUSDT",
    "SHIBUSDT",
    "PEPEUSDT",
    "OPUSDT"
]

# Intervalo de actualización principal (en segundos)
INTERVALO_SEGUNDOS = 1.0

# Módulo 4 – Volumen Institucional 1M
VOLUME_INTERVAL = "1m"
VOLUME_CANDLES = 20             # nº de velas 1m para calcular media
VOLUME_SPIKE_MULTIPLIER = 2.5   # cuántas veces la media para considerar institución
VOLUME_MIN_ABSOLUTO = 50.0      # volumen mínimo para considerar relevante
VOLUME_MIN_MOVIMIENTO = 80.0    # movimiento mínimo de precio en la vela (USD aprox.)

# Control de spam: cada cuántos segundos re-imprimir ranking
RANKING_REFRESH_SEGUNDOS = 60

# Control de spam: cada cuántos segundos volver a chequear volumen fuerte
VOLUME_REFRESH_SEGUNDOS = 30

# Umbrales de tendencia TORO / OSO (porcentaje diario)
TENDENCIA_UMBRAL_TORO = 1.0    # ≥ +1% y 1H verde → TORO
TENDENCIA_UMBRAL_OSO = -1.0    # ≤ -1% y 1H roja → OSO

# ------------------------------------------------------------
#   CONFIG BTC – ZONAS (SE PUEDEN AJUSTAR A TU MAPA ACTUAL)
# ------------------------------------------------------------
ZONA_BARATA_BTC = 93000.0    # zona barata (parte baja)
ZONA_PELIGRO_BTC = 98000.0   # zona peligrosa (parte alta)

# ------------------------------------------------------------
#   MÓDULO 7 – GESTIÓN DE CAPITAL INTELIGENTE (CONFIG SIMPLE)
# ------------------------------------------------------------
# Capital real que aporta el usuario (ejemplo, se puede cambiar)
CAPITAL_REAL_EUR = 50.0

# Poder operativo que le da la plataforma (ejemplo)
PODER_OPERATIVO_USD = 1000.0

# Máximo múltiplo del capital real permitido en un solo trade
# Ejemplo: 10 → máximo 10x el capital real en un disparo
LIMITE_MULTIPLO_CAPITAL_REAL = 10

# ------------------------------------------------------------
#   FUNCIONES DE UTILIDAD
# ------------------------------------------------------------

def beep(frecuencia=1000, duracion=300):
    """Beep en Windows, silencioso en otros sistemas."""
    if winsound is not None:
        try:
            winsound.Beep(frecuencia, duracion)
        except Exception:
            pass


def timestamp():
    """Devuelve timestamp bonito en hora Madrid (local del PC)."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def pedir_binance(url, params=None):
    """Wrapper sencillo para peticiones a Binance con control de errores."""
    try:
        resp = requests.get(url, params=params, timeout=5)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"[{timestamp()}] ⚠️ Error al llamar a Binance: {e}")
        return None


def get_price(symbol):
    """Precio actual de un símbolo concreto (float) o None si falla."""
    data = pedir_binance(BINANCE_TICKER_URL, params={"symbol": symbol})
    if not data or "price" not in data:
        return None
    try:
        return float(data["price"])
    except Exception:
        return None


def get_last_kline(symbol, interval):
    """
    Devuelve la última vela de un intervalo:
    open, high, low, close (floats) o (None, None, None, None) si falla.
    """
    params = {
        "symbol": symbol,
        "interval": interval,
        "limit": 1
    }
    data = pedir_binance(BINANCE_KLINES_URL, params=params)
    if not data or not isinstance(data, list):
        return None, None, None, None
    k = data[0]
    try:
        o = float(k[1])
        h = float(k[2])
        l = float(k[3])
        c = float(k[4])
        return o, h, l, c
    except Exception:
        return None, None, None, None


def get_last_daily_kline(symbol):
    return get_last_kline(symbol, "1d")


def get_last_hour_kline(symbol):
    return get_last_kline(symbol, "1h")


def detectar_sesion():
    """
    ASIA (23:00–7:59), EUROPA (8:00–14:59), USA (15:00–21:59), FUERA resto.
    """
    hora = datetime.now().hour

    if 23 <= hora or hora < 8:
        return "ASIA"
    elif 8 <= hora < 15:
        return "EUROPA"
    elif 15 <= hora < 22:
        return "USA"
    else:
        return "FUERA"


def calcular_semaforo_btc(precio_actual, zona_barata, zona_peligro):
    """
    Devuelve:
      - color: "VERDE", "BLANCO", "AMARILLO", "ROJO", "AZUL"
      - descripción
    """
    if precio_actual is None:
        return "BLANCO", "Sin precio BTC (error Binance)"

    rango_total = zona_peligro - zona_barata
    if rango_total <= 0:
        return "BLANCO", "Config de zonas incorrecta"

    rango_gris_low = zona_barata + rango_total * (1.0 / 3.0)
    rango_gris_high = zona_barata + rango_total * (2.0 / 3.0)

    if precio_actual <= zona_barata:
        return "VERDE", "Zona barata – Oportunidades de compra"
    elif zona_barata < precio_actual <= rango_gris_low:
        return "VERDE", "Cerca de zona barata – Ventaja toro moderada"
    elif rango_gris_low < precio_actual < rango_gris_high:
        return "BLANCO", "RANGO GRIS – Zona media, paciencia"
    elif rango_gris_high <= precio_actual < zona_peligro:
        return "AMARILLO", "Zona de cuidado – Precio acercándose a zona cara"
    else:
        return "ROJO", "Zona peligro – Precio caro, cuidado con largos, mejor cortos o fuera"


# ------------------------------------------------------------
#   MÓDULO 4 – VOLUMEN INSTITUCIONAL 1M (AFINADO)
# ------------------------------------------------------------

def analizar_volumen_institucional(symbol):
    """
    Módulo 4 – Volumen institucional 1M.
    Devuelve:
        detectado (bool),
        volumen_ultima (float),
        ratio (float o None),
        tipo_vela ("TORO" / "OSO" / "NEUTRO"),
        movimiento_precio (float)
    """
    params = {
        "symbol": symbol,
        "interval": VOLUME_INTERVAL,
        "limit": VOLUME_CANDLES
    }
    data = pedir_binance(BINANCE_KLINES_URL, params=params)
    if not data or len(data) < 2:
        return False, None, None, "NEUTRO", 0.0

    try:
        vol_list = [float(k[5]) for k in data]
        vol_ultima = vol_list[-1]

        if len(vol_list) <= 1:
            return False, vol_ultima, None, "NEUTRO", 0.0

        media_anterior = sum(vol_list[:-1]) / (len(vol_list) - 1)

        ultima = data[-1]
        o_last = float(ultima[1])
        c_last = float(ultima[4])

        movimiento_precio = abs(c_last - o_last)

        if c_last > o_last:
            tipo_vela = "TORO"
        elif c_last < o_last:
            tipo_vela = "OSO"
        else:
            tipo_vela = "NEUTRO"

        if media_anterior <= 0:
            return False, vol_ultima, None, tipo_vela, movimiento_precio

        ratio = vol_ultima / media_anterior

        if (
            vol_ultima >= VOLUME_MIN_ABSOLUTO
            and ratio >= VOLUME_SPIKE_MULTIPLIER
            and movimiento_precio >= VOLUME_MIN_MOVIMIENTO
        ):
            return True, vol_ultima, ratio, tipo_vela, movimiento_precio

        return False, vol_ultima, ratio, tipo_vela, movimiento_precio

    except Exception:
        return False, None, None, "NEUTRO", 0.0


def calcular_velocidad(symbol):
    """
    Velocidad 1M y 5M:
    - % cambio entre las dos últimas velas 1m
    - % cambio entre las dos últimas velas 5m
    Devuelve (vel_1m, vel_5m) en %, o None si no hay datos.
    """
    vel_1m = None
    vel_5m = None

    # 1m
    params_1m = {
        "symbol": symbol,
        "interval": "1m",
        "limit": 2
    }
    data_1m = pedir_binance(BINANCE_KLINES_URL, params=params_1m)
    if data_1m and len(data_1m) == 2:
        try:
            c_prev = float(data_1m[0][4])
            c_last = float(data_1m[1][4])
            if c_prev > 0:
                vel_1m = (c_last - c_prev) / c_prev * 100.0
        except Exception:
            vel_1m = None

    # 5m
    params_5m = {
        "symbol": symbol,
        "interval": "5m",
        "limit": 2
    }
    data_5m = pedir_binance(BINANCE_KLINES_URL, params=params_5m)
    if data_5m and len(data_5m) == 2:
        try:
            c_prev = float(data_5m[0][4])
            c_last = float(data_5m[1][4])
            if c_prev > 0:
                vel_5m = (c_last - c_prev) / c_prev * 100.0
        except Exception:
            vel_5m = None

    return vel_1m, vel_5m


# ------------------------------------------------------------
#   MÓDULO 7 – GESTIÓN DE CAPITAL INTELIGENTE (FUNCIONES)
# ------------------------------------------------------------

def obtener_porcentaje_por_semaforo(estado_semaforo: str) -> float:
    """
    Devuelve el porcentaje de poder operativo a usar según el semáforo BTC.
    VERDE / BLANCO / AMARILLO / ROJO / AZUL.
    """
    estado = (estado_semaforo or "").upper()

    if estado == "VERDE":
        return 0.20   # 20%
    elif estado == "AMARILLO":
        return 0.10   # 10%
    elif estado == "BLANCO":
        return 0.05   # 5%
    elif estado in ("ROJO", "AZUL"):
        return 0.0    # no usar capital
    else:
        return 0.05   # prudente por defecto


def calcular_capital_recomendado(capital_real_eur: float,
                                 poder_operativo_usd: float,
                                 estado_semaforo: str) -> tuple:
    """
    Calcula cuánto capital usar en el siguiente trade.
    Devuelve: (capital_a_usar, porcentaje_utilizado)
    """
    porcentaje = obtener_porcentaje_por_semaforo(estado_semaforo)
    capital_por_poder = poder_operativo_usd * porcentaje
    limite_maximo = capital_real_eur * LIMITE_MULTIPLO_CAPITAL_REAL

    capital_recomendado = min(capital_por_poder, limite_maximo)

    if capital_recomendado < 0:
        capital_recomendado = 0.0

    return round(capital_recomendado, 2), porcentaje


def generar_mensaje_capital(capital_real_eur: float,
                            poder_operativo_usd: float,
                            estado_semaforo: str,
                            activo_top: str) -> str:
    """
    Mensaje para explicar cuánto capital usar según el ACTIVO Nº1.
    """
    capital_recomendado, porcentaje = calcular_capital_recomendado(
        capital_real_eur,
        poder_operativo_usd,
        estado_semaforo
    )

    porcentaje_100 = round(porcentaje * 100, 1)

    if porcentaje == 0:
        return (
            f"💰 Gestión de Capital Inteligente (Módulo 7)\n"
            f"- Activo nº1 actual: {activo_top}\n"
            f"- Semáforo BTC: {estado_semaforo}\n"
            f"- Capital real: {capital_real_eur} €\n"
            f"- Poder operativo: {poder_operativo_usd} $\n"
            f"➡ Recomendación: NO usar capital en este momento.\n"
            f"   El sistema protege tu capital real porque el contexto es de alto riesgo."
        )

    return (
        f"💰 Gestión de Capital Inteligente (Módulo 7)\n"
        f"- Activo nº1 actual: {activo_top}\n"
        f"- Semáforo BTC: {estado_semaforo}\n"
        f"- Capital real aportado: {capital_real_eur} €\n"
        f"- Poder operativo disponible: {poder_operativo_usd} $\n"
        f"- Porcentaje sugerido: {porcentaje_100}% del poder operativo\n"
        f"➡ Capital recomendado para este trade: {capital_recomendado} $\n\n"
        f"🧠 Nota: Límite de seguridad de máximo "
        f"{LIMITE_MULTIPLO_CAPITAL_REAL}× tu capital real en un solo disparo."
    )


# ------------------------------------------------------------
#   CACHÉS Y ESTADOS PARA ALERTAS
# ------------------------------------------------------------

cache_diaria = {}   # symbol -> {"fecha": "YYYY-MM-DD", "open":..., "high":..., "low":..., "close":...}
ultimo_ranking_print = 0.0
ultimo_volumen_check = 0.0
ultimo_color_semaforo = None

# Zonas de % por símbolo para alertas ±2%
#   "ABAJO_-2"   → día va -2% o peor
#   "ENTRE_-2_+2"→ dentro del rango tranquilo
#   "ARRIBA_+2"  → día va +2% o mejor
ultima_zona_pct = {}   # symbol -> zona

# Estado operativo por símbolo para señales de entrada/salida
estado_operativo = {}  # symbol -> {"entrada_activa": bool, "modo": "TORO"/"OSO", "vel1_prev": float, "vel5_prev": float}

# ------------------------------------------------------------
#   MÓDULO 6 – HISTORIAL / AUTOAPRENDIZAJE
# ------------------------------------------------------------

HISTORIAL_FILE = "historial_operaciones.csv"


def inicializar_historial_operaciones():
    """
    Crea el archivo historial_operaciones.csv con cabecera si no existe.
    """
    if not os.path.exists(HISTORIAL_FILE):
        with open(HISTORIAL_FILE, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "timestamp",          # Fecha y hora exacta
                "tipo",               # ENTRADA / SALIDA
                "activo",             # BTCUSDC, ETHUSDT, etc.
                "precio",             # Precio en la operación
                "direccion",          # LARGO / CORTO
                "tendencia",          # TORO / OSO / RANGO
                "velocidad_1m",       # Velocidad 1M
                "velocidad_5m",       # Velocidad 5M
                "volumen_1m",         # Volumen 1M
                "sesion",             # ASIA / EUROPA / USA / FUERA
                "semaforo",           # VERDE / BLANCO / AMARILLO / ROJO / AZUL
                "ruta",               # RUTA 1 / RUTA 2 / AUTO
                "motivo"              # Motivo de la operación
            ])


def guardar_operacion_en_historial(
    tipo,
    activo,
    precio,
    direccion,
    tendencia,
    velocidad_1m,
    velocidad_5m,
    volumen_1m,
    sesion,
    semaforo,
    ruta,
    motivo
):
    """
    Registra una operación (ENTRADA o SALIDA) en el CSV de historial.
    """
    inicializar_historial_operaciones()
    timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        with open(HISTORIAL_FILE, mode="a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                timestamp_str,
                tipo,
                activo,
                precio if precio is not None else "",
                direccion,
                tendencia,
                velocidad_1m if velocidad_1m is not None else "",
                velocidad_5m if velocidad_5m is not None else "",
                volumen_1m if volumen_1m is not None else "",
                sesion,
                semaforo,
                ruta,
                motivo
            ])
    except Exception as e:
        print(f"[MÓDULO 6] Error al guardar en historial: {e}")


def actualizar_cache_diaria(symbol):
    """Actualiza cache_diaria[symbol] con la vela 1D actual si ha cambiado el día."""
    hoy = datetime.now().strftime("%Y-%m-%d")
    info = cache_diaria.get(symbol)

    if info and info.get("fecha") == hoy:
        return info

    o, h, l, c = get_last_daily_kline(symbol)
    if o is None:
        return None

    info = {
        "fecha": hoy,
        "open": o,
        "high": h,
        "low": l,
        "close": c
    }
    cache_diaria[symbol] = info
    return info


def porcentaje_desde_open(precio_actual, info_diaria):
    """Calcula el % de cambio desde el open diario."""
    if not info_diaria:
        return None
    o = info_diaria.get("open")
    if not o or o <= 0:
        return None
    return (precio_actual - o) / o * 100.0


def clasificar_zona_pct(pct):
    """
    Clasifica el % diario:
    - "ABAJO_-2"
    - "ENTRE_-2_+2"
    - "ARRIBA_+2"
    """
    if pct is None:
        return None
    if pct <= -2.0:
        return "ABAJO_-2"
    elif pct >= 2.0:
        return "ARRIBA_+2"
    else:
        return "ENTRE_-2_+2"


def chequear_alerta_pct(symbol, pct, precio_actual, info_1d):
    """
    Alerta automática cuando un símbolo cruza ±2% diario.
    """
    global ultima_zona_pct

    zona_actual = clasificar_zona_pct(pct)
    if zona_actual is None:
        return

    zona_anterior = ultima_zona_pct.get(symbol)
    if zona_actual == zona_anterior:
        return

    o = info_1d.get("open") if info_1d else None

    if zona_actual == "ABAJO_-2":
        print("------------------------------------------------------------")
        if symbol == SIMBOLO_BTC:
            print(f"[{timestamp()}] 🚨 ALERTA BTCUSDC – DÍA EN CAÍDA ≥ -2%")
        else:
            print(f"[{timestamp()}] 🚨 ALERTA {symbol} – DÍA EN CAÍDA ≥ -2%")

        if o is not None and precio_actual is not None:
            print(f"   Open 1D: {o:,.6f}  |  Precio actual: {precio_actual:,.6f}")
        if pct is not None:
            print(f"   Variación diaria: {pct:.2f} %")

        if symbol == SIMBOLO_BTC:
            print("   Dirección OSO BTC – revisar cortos / proteger largos.")
            beep(700, 500)
        else:
            print("   Dirección OSO en altcoin – revisar posición o esperar.")
            beep(750, 350)

    elif zona_actual == "ARRIBA_+2":
        print("------------------------------------------------------------")
        if symbol == SIMBOLO_BTC:
            print(f"[{timestamp()}] 🚀 ALERTA BTCUSDC – DÍA EN SUBIDA ≥ +2%")
        else:
            print(f"[{timestamp()}] 🚀 ALERTA {symbol} – DÍA EN SUBIDA ≥ +2%")

        if o is not None and precio_actual is not None:
            print(f"   Open 1D: {o:,.6f}  |  Precio actual: {precio_actual:,.6f}")
        if pct is not None:
            print(f"   Variación diaria: {pct:.2f} %")

        if symbol == SIMBOLO_BTC:
            print("   Ventaja TORO BTC – revisar largos / cierres parciales de cortos.")
            beep(1400, 500)
        else:
            print("   Altcoin fuerte – candidata a oportunidad (con gestión de riesgo).")
            beep(1300, 350)

    ultima_zona_pct[symbol] = zona_actual


def clasificar_tendencia(pct_dia, o1h, c1h):
    """
    TORO / OSO / RANGO:
    - TORO: pct_dia ≥ umbral y 1H verde
    - OSO:  pct_dia ≤ umbral y 1H roja
    - RANGO: resto
    """
    if pct_dia is None or o1h is None or c1h is None:
        return "DESCONOCIDO"

    if pct_dia >= TENDENCIA_UMBRAL_TORO and c1h > o1h:
        return "TORO"
    elif pct_dia <= TENDENCIA_UMBRAL_OSO and c1h < o1h:
        return "OSO"
    else:
        return "RANGO"


# ------------------------------------------------------------
#   MÓDULO 5 – SEÑALES OPERATIVAS (ENTRADA / SALIDA)
# ------------------------------------------------------------

def obtener_zona_precio(symbol, precio_actual):
    """
    Clasifica el precio actual en BARATA / RANGO / CARA.
    - BTC: usa ZONA_BARATA_BTC / ZONA_PELIGRO_BTC.
    - ALTCOINS: usa low/high diario.
    """
    if precio_actual is None:
        return None

    if symbol == SIMBOLO_BTC:
        rango_total = ZONA_PELIGRO_BTC - ZONA_BARATA_BTC
        if rango_total <= 0:
            return None
        rango_gris_low = ZONA_BARATA_BTC + rango_total * (1.0 / 3.0)
        rango_gris_high = ZONA_BARATA_BTC + rango_total * (2.0 / 3.0)

        if precio_actual <= rango_gris_low:
            return "BARATA"
        elif precio_actual >= rango_gris_high:
            return "CARA"
        else:
            return "RANGO"

    info = cache_diaria.get(symbol)
    if not info:
        return None

    low = info.get("low")
    high = info.get("high")
    if low is None or high is None or high <= low:
        return None

    try:
        ratio = (precio_actual - low) / (high - low)
    except Exception:
        return None

    if ratio <= 0.3:
        return "BARATA"
    elif ratio >= 0.7:
        return "CARA"
    else:
        return "RANGO"


def procesar_senales_operativas(sym_top, p_top, pct_top, tend_top, vel_1m, vel_5m, color_semaforo_btc, sesion):
    """
    MÓDULO 5 – Señales de ENTRADA / SALIDA tipo broker + MODO BEBÉ.
    """
    global estado_operativo

    if sym_top is None or p_top is None or pct_top is None or tend_top is None:
        return

    # Dirección de la operación según tendencia
    if tend_top == "TORO":
        dir_sign = 1
    elif tend_top == "OSO":
        dir_sign = -1
    else:
        dir_sign = None

    zona_precio = obtener_zona_precio(sym_top, p_top)

    estado = estado_operativo.get(sym_top, {
        "entrada_activa": False,
        "modo": None,
        "vel1_prev": None,
        "vel5_prev": None
    })

    entrada_activa = estado.get("entrada_activa", False)
    modo_prev = estado.get("modo")

    # ------------------- ENTRADA -------------------
    if not entrada_activa:
        if dir_sign is None:
            return

        # Velocidad a favor
        velocidad_ok = False
        if vel_1m is not None and vel_5m is not None:
            if dir_sign > 0 and vel_1m > 0 and vel_5m >= 0:
                velocidad_ok = True
            elif dir_sign < 0 and vel_1m < 0 and vel_5m <= 0:
                velocidad_ok = True
        elif vel_1m is not None:
            if dir_sign > 0 and vel_1m > 0:
                velocidad_ok = True
            elif dir_sign < 0 and vel_1m < 0:
                velocidad_ok = True

        # Zona de precio adecuada según dirección
        zona_ok = False
        if dir_sign > 0 and zona_precio == "BARATA":
            zona_ok = True
        elif dir_sign < 0 and zona_precio == "CARA":
            zona_ok = True

        # Semáforo BTC (contexto global)
        semaforo_ok = True
        if dir_sign > 0 and color_semaforo_btc == "ROJO":
            semaforo_ok = False
        if dir_sign < 0 and color_semaforo_btc == "VERDE":
            semaforo_ok = False

        # Volumen institucional en el activo top (Módulo 4)
        detectado, vol_ult, ratio, tipo_vela, mov_precio = analizar_volumen_institucional(sym_top)

        # 🔴 AQUÍ ESTABA EL FALLO → zona _ok (con espacio). YA ARREGLADO.
        if velocidad_ok and zona_ok and semaforo_ok and detectado:
            direccion_txt = "LARGO" if dir_sign > 0 else "CORTO"
            zona_txt = zona_precio if zona_precio else "-"
            vel1_txt = f"{vel_1m:+.2f}%" if vel_1m is not None else "n/d"
            vel5_txt = f"{vel_5m:+.2f}%" if vel_5m is not None else "n/d"
            vol_txt = f"VolInst x{ratio:.2f}" if ratio is not None else "VolInst"

            print("------------------------------------------------------------")
            print(f"[{timestamp()}] 🔵 ENTRADA → {sym_top} | {direccion_txt}")
            print(
                f"   Día {pct_top:+.2f}% | Tendencia {tend_top} | "
                f"Vel 1M {vel1_txt} | Vel 5M {vel5_txt}"
            )
            print(
                f"   Zona {zona_txt} | {vol_txt} | Sesión {sesion} | "
                f"Semáforo BTC {color_semaforo_btc}"
            )

            if dir_sign > 0:
                print("   🔔 Usuario, COMPRA ahora mismo.")
                beep(1700, 600)
            else:
                print("   🔔 Usuario, VENDE ya.")
                beep(900, 600)

            guardar_operacion_en_historial(
                tipo="ENTRADA",
                activo=sym_top,
                precio=p_top,
                direccion=direccion_txt,
                tendencia=tend_top,
                velocidad_1m=vel_1m,
                velocidad_5m=vel_5m,
                volumen_1m=vol_ult,
                sesion=sesion,
                semaforo=color_semaforo_btc,
                ruta="RUTA AUTO",
                motivo="Entrada automática por alineación de filtros (Módulo 5)"
            )

            estado["entrada_activa"] = True
            estado["modo"] = tend_top
            estado["vel1_prev"] = vel_1m
            estado["vel5_prev"] = vel_5m
            estado_operativo[sym_top] = estado
            return

    # ------------------- SALIDA -------------------
    else:
        if modo_prev not in ("TORO", "OSO"):
            return

        dir_sign_prev = 1 if modo_prev == "TORO" else -1
        salida = False
        motivos = []

        if tend_top != modo_prev and tend_top in ("TORO", "OSO", "RANGO"):
            salida = True
            motivos.append("Cambio de tendencia")

        if vel_1m is not None:
            if dir_sign_prev > 0 and vel_1m < 0:
                salida = True
                motivos.append("Vel 1M contra")
            if dir_sign_prev < 0 and vel_1m > 0:
                salida = True
                motivos.append("Vel 1M contra")

        if vel_5m is not None:
            if dir_sign_prev > 0 and vel_5m < 0:
                salida = True
                motivos.append("Vel 5M contra")
            if dir_sign_prev < 0 and vel_5m > 0:
                salida = True
                motivos.append("Vel 5M contra")

        if dir_sign_prev > 0 and color_semaforo_btc in ("AMARILLO", "ROJO"):
            salida = True
            motivos.append("Semáforo BTC riesgo para largos")
        if dir_sign_prev < 0 and color_semaforo_btc in ("VERDE", "BLANCO"):
            salida = True
            motivos.append("Semáforo BTC riesgo para cortos")

        if salida:
            vel1_txt = f"{vel_1m:+.2f}%" if vel_1m is not None else "n/d"
            vel5_txt = f"{vel_5m:+.2f}%" if vel_5m is not None else "n/d"
            motivos_txt = ", ".join(motivos) if motivos else "Gestión de riesgo"

            print("------------------------------------------------------------")
            print(f"[{timestamp()}] 🔵 SALIDA → {sym_top}")
            print(
                f"   Modo previo {modo_prev} | Día {pct_top:+.2f}% | "
                f"Vel 1M {vel1_txt} | Vel 5M {vel5_txt}"
            )
            print(
                f"   Motivo: {motivos_txt} | Sesión {sesion} | "
                f"Semáforo BTC {color_semaforo_btc}"
            )
            print("   🔔 Usuario, CIERRA posición ahora.")
            beep(1200, 600)

            detectado_salida, vol_ult_salida, _, _, _ = analizar_volumen_institucional(sym_top)
            guardar_operacion_en_historial(
                tipo="SALIDA",
                activo=sym_top,
                precio=p_top,
                direccion="LARGO" if dir_sign_prev > 0 else "CORTO",
                tendencia=modo_prev,
                velocidad_1m=vel_1m,
                velocidad_5m=vel_5m,
                volumen_1m=vol_ult_salida,
                sesion=sesion,
                semaforo=color_semaforo_btc,
                ruta="RUTA AUTO",
                motivo=f"Salida automática: {motivos_txt}"
            )

            estado["entrada_activa"] = False
            estado["modo"] = None
            estado["vel1_prev"] = vel_1m
            estado["vel5_prev"] = vel_5m
            estado_operativo[sym_top] = estado


# ------------------------------------------------------------
#   FUNCIÓN PRINCIPAL DE BUCLE
# ------------------------------------------------------------

def main():
    global ultimo_ranking_print, ultimo_volumen_check, ultimo_color_semaforo

    print("============================================================")
    print("  🟥 SHIRLY ALERTAS PC V3.1.0")
    print("  BTC maestro + 13 ALTCOINS USDT")
    print("  Semáforo, rango gris, sesiones, volumen 1M afinado,")
    print("  alertas ±2% y tendencia TORO/OSO/RANGO por activo")
    print("  + Módulo 5: señales de entrada/salida tipo broker + MODO BEBÉ")
    print("  + Módulo 6: historial de operaciones (autoaprendizaje)")
    print("  + Módulo 7: gestión de capital inteligente (poder operativo)")
    print("============================================================\n")

    while True:
        inicio_vuelta = time.time()
        ahora_txt = timestamp()
        sesion = detectar_sesion()

        # ---------------- BTC ----------------
        precio_btc = get_price(SIMBOLO_BTC)
        info_1d_btc = actualizar_cache_diaria(SIMBOLO_BTC)
        o1d, h1d, l1d, c1d = (None, None, None, None)
        if info_1d_btc:
            o1d = info_1d_btc.get("open")
            h1d = info_1d_btc.get("high")
            l1d = info_1d_btc.get("low")
            c1d = info_1d_btc.get("close")

        o1h_btc, h1h_btc, l1h_btc, c1h_btc = get_last_hour_kline(SIMBOLO_BTC)

        color, texto_semaforo = calcular_semaforo_btc(
            precio_btc,
            ZONA_BARATA_BTC,
            ZONA_PELIGRO_BTC
        )

        if color != ultimo_color_semaforo:
            print("------------------------------------------------------------")
            print(f"[{ahora_txt}] 🟢 Sesión: {sesion}")
            if precio_btc is not None:
                print(f"   BTC ({SIMBOLO_BTC}) → {precio_btc:,.2f}")
            else:
                print(f"   BTC ({SIMBOLO_BTC}) → sin datos")

            if h1d is not None and l1d is not None:
                print(f"   HOD/LOD 1D → H: {h1d:,.2f}  |  L: {l1d:,.2f}")

            if h1h_btc is not None and l1h_btc is not None:
                print(f"   Última 1H BTC → H: {h1h_btc:,.2f}  |  L: {l1h_btc:,.2f}")

            print(f"   SEMÁFORO: {color} → {texto_semaforo}")
            ultimo_color_semaforo = color

            beep(900, 250)

        # ---------------- ESCÁNER / RANKING ----------------
        activos_para_rank = []

        pct_btc = None
        tendencia_btc = "DESCONOCIDO"
        if precio_btc is not None and info_1d_btc:
            pct_btc = porcentaje_desde_open(precio_btc, info_1d_btc)
            tendencia_btc = clasificar_tendencia(pct_btc, o1h_btc, c1h_btc)

            activos_para_rank.append({
                "symbol": SIMBOLO_BTC,
                "precio": precio_btc,
                "pct": pct_btc,
                "tendencia": tendencia_btc
            })

            chequear_alerta_pct(SIMBOLO_BTC, pct_btc, precio_btc, info_1d_btc)

        # ALTCOINS
        for symbol in ALTCOINS_USDT:
            precio = get_price(symbol)
            info_d = actualizar_cache_diaria(symbol)
            pct = None
            tendencia = "DESCONOCIDO"

            if precio is not None and info_d:
                pct = porcentaje_desde_open(precio, info_d)
                o1h, h1h, l1h, c1h = get_last_hour_kline(symbol)
                tendencia = clasificar_tendencia(pct, o1h, c1h)

                chequear_alerta_pct(symbol, pct, precio, info_d)

            activos_para_rank.append({
                "symbol": symbol,
                "precio": precio,
                "pct": pct,
                "tendencia": tendencia
            })

        activos_validos = [a for a in activos_para_rank if a["pct"] is not None]
        activos_ordenados = sorted(
            activos_validos,
            key=lambda x: x["pct"],
            reverse=True
        )

        ahora = time.time()
        if ahora - ultimo_ranking_print >= RANKING_REFRESH_SEGUNDOS:
            print("------------------------------------------------------------")
            print(f"[{ahora_txt}] 📊 Ranking diario por % (open 1D → precio actual)")
            for idx, a in enumerate(activos_ordenados[:10], start=1):
                sym = a["symbol"]
                p = a["precio"]
                pct = a["pct"]
                tend = a.get("tendencia", "DESCONOCIDO")
                if p is None or pct is None:
                    continue
                print(f"   {idx:02d}. {sym:10s}  {p:,.6f}  ({pct:+.2f} %)  [{tend}]")
            ultimo_ranking_print = ahora

            if activos_ordenados:
                top = activos_ordenados[0]
                sym_top = top["symbol"]
                p_top = top["precio"]
                pct_top = top["pct"]
                tend_top = top.get("tendencia", "DESCONOCIDO")

                vel_1m, vel_5m = calcular_velocidad(sym_top)

                print("------------------------------------------------------------")
                print(f"[{ahora_txt}] ⚡ ACTIVO Nº1 DEL MERCADO → {sym_top}")
                if p_top is not None and pct_top is not None:
                    print(f"   Precio: {p_top:,.6f}  |  Día: {pct_top:+.2f} %")
                print(f"   Tendencia: {tend_top}")
                if vel_1m is not None or vel_5m is not None:
                    txt_vel = "   Velocidad:"
                    if vel_1m is not None:
                        txt_vel += f" 1M={vel_1m:+.2f}%"
                    if vel_5m is not None:
                        txt_vel += f"  | 5M={vel_5m:+.2f}%"
                    print(txt_vel)
                else:
                    print("   Velocidad: sin datos suficientes (1M/5M).")

                mensaje_capital = generar_mensaje_capital(
                    CAPITAL_REAL_EUR,
                    PODER_OPERATIVO_USD,
                    color,
                    sym_top
                )
                print("------------------------------------------------------------")
                print(mensaje_capital)

                procesar_senales_operativas(
                    sym_top,
                    p_top,
                    pct_top,
                    tend_top,
                    vel_1m,
                    vel_5m,
                    color,
                    sesion
                )

        # ---------------- MÓDULO 4: Volumen 1M ----------------
        if ahora - ultimo_volumen_check >= VOLUME_REFRESH_SEGUNDOS:
            print("------------------------------------------------------------")
            print(f"[{ahora_txt}] 🔎 Escaneando volumen institucional 1M...")

            simbolos_vol = [SIMBOLO_BTC] + ALTCOINS_USDT

            for sym in simbolos_vol:
                detectado, vol_ult, ratio, tipo_vela, mov_precio = analizar_volumen_institucional(sym)
                if detectado and vol_ult is not None and ratio is not None:
                    direccion_txt = "TORO" if tipo_vela == "TORO" else "OSO" if tipo_vela == "OSO" else "MIXTO"
                    print(
                        f"   🚨 VOL INSTITUCIONAL {direccion_txt} en {sym}: "
                        f"V={vol_ult:.2f}  (x{ratio:.2f} media)  "
                        f"Δprecio ≈ {mov_precio:.2f}"
                    )
                    beep(1200, 400)

            ultimo_volumen_check = ahora

        # ---------------- Control de bucle / sleep ----------------
        fin_vuelta = time.time()
        duracion = fin_vuelta - inicio_vuelta
        tiempo_sleep = INTERVALO_SEGUNDOS - duracion
        if tiempo_sleep > 0:
            time.sleep(tiempo_sleep)


# ------------------------------------------------------------
#   ENTRY POINT
# ------------------------------------------------------------
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[Shirly] 🧠 Bot V3.1.0 detenido por el usuario. Cerrando con cariño...")
        time.sleep(0.5)
