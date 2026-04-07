import time
from datetime import datetime
from collections import deque

# ============================
# CONFIGURACIÓN GENERAL
# ============================

# Modo simulación (TRUE = usamos precios falsos, FALSE = Binance en el futuro)
MODO_SIMULACION = True

# Intervalo de actualización en segundos
INTERVALO_SEGUNDOS = 1

# Umbral de cambio brusco (para decir: "eh, esto se ha movido fuerte")
# A PARTIR de 500$ se considera CAMBIO BRUSCO (no scalping)
UMBRAL_CAMBIO_BRUSCO = 500.0  # dólares

# Umbral de micro-movimiento (scalping)
# ENTRE 300$ y 499$ → SCALPING
UMBRAL_MICRO_MOV = 300.0  # dólares

# Número de "mechas/velas" seguidas para confirmar tendencia
NUM_VELAS_TENDENCIA = 3

# Fichero donde guardamos precios para análisis macro/técnico
RUTA_FICHERO_LOG = "precios_btc_log.txt"

# ============================
# PRECIOS SIMULADOS (FALSOS)
# ============================
# Estos precios están inventados solo para ver en PowerShell
# cómo saltan las alertas de tendencia, cambios bruscos y scalping.

PRECIOS_SIMULADOS = [
    # Rango suave (ligera subida)
    95000, 95005, 95010, 95020, 95030,
    # Subida fuerte (cambio brusco alcista)
    95090, 95150, 95220,
    # Se frena y empieza a girar
    95210, 95190, 95160, 95120,
    # Bajada fuerte (cambio brusco bajista)
    95050, 94980, 94920,
    # Pequeños rebotes para scalping
    94925, 94935, 94928, 94940, 94933,
    # Otro giro alcista
    94980, 95030, 95090, 95110, 95140
]


# ============================
# FUNCIONES AUXILIARES
# ============================

def obtener_precio_simulado(indice):
    """
    Devuelve un precio falso de la lista PRECIOS_SIMULADOS.
    Cuando llega al final, vuelve a empezar desde el principio.
    """
    if not PRECIOS_SIMULADOS:
        return None
    indice_real = indice % len(PRECIOS_SIMULADOS)
    return PRECIOS_SIMULADOS[indice_real]


def guardar_precio_en_log(precio_actual):
    """
    Guarda el precio en un fichero de texto junto con fecha y hora.
    Esto será la base para el análisis macro/técnico.
    """
    marca_tiempo = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    linea = f"{marca_tiempo};{precio_actual}\n"
    try:
        with open(RUTA_FICHERO_LOG, "a", encoding="utf-8") as f:
            f.write(linea)
    except Exception as e:
        print(f"[Shirly LOG] Error al guardar precio en fichero: {e}")


def detectar_tendencia_por_mechas(historial_direcciones):
    """
    Recibe una lista con las últimas direcciones:
    +1 = subió, -1 = bajó, 0 = igual.
    Si las últimas NUM_VELAS_TENDENCIA son todas +1 -> TENDENCIA ALCISTA
    Si son todas -1 -> TENDENCIA BAJISTA
    En cualquier otro caso -> RANGO
    """
    if len(historial_direcciones) < NUM_VELAS_TENDENCIA:
        return "SIN_DATOS"

    ultimas = list(historial_direcciones)[-NUM_VELAS_TENDENCIA:]

    if all(d == 1 for d in ultimas):
        return "ALCISTA"
    elif all(d == -1 for d in ultimas):
        return "BAJISTA"
    else:
        return "RANGO"


# ============================
# BUCLE PRINCIPAL
# ============================

def main():
    print("===============================================")
    print("[Shirly Simulación] MODO SIMULACIÓN ACTIVADO")
    print("Precios FALSOS, sin conexión a Binance.")
    print("Probando: cambios bruscos, tendencia, scalping y log.")
    print("REGRA OFICIAL: 300–499$ = SCALPING | ≥500$ = CAMBIO BRUSCO")
    print("===============================================\n")

    indice_simulacion = 0
    ultimo_precio = None

    # Historial de direcciones de las velas (para las 3 mechas)
    # +1 = sube, -1 = baja, 0 = plano
    historial_direcciones = deque(maxlen=NUM_VELAS_TENDENCIA)

    tendencia_actual = "SIN_DATOS"

    while True:
        # 1) OBTENER PRECIO (ahora solo simulación)
        if MODO_SIMULACION:
            precio_actual = obtener_precio_simulado(indice_simulacion)
            indice_simulacion += 1
        else:
            # Aquí en el futuro conectaremos a Binance en tiempo real.
            precio_actual = None

        if precio_actual is None:
            print("[Shirly] No se ha podido obtener precio.")
            time.sleep(INTERVALO_SEGUNDOS)
            continue

        # 2) CÁLCULO DE CAMBIO Y DIRECCIÓN
        if ultimo_precio is None:
            cambio = 0.0
            direccion = 0
        else:
            cambio = precio_actual - ultimo_precio
            if cambio > 0:
                direccion = 1   # sube
            elif cambio < 0:
                direccion = -1  # baja
            else:
                direccion = 0   # plano

        historial_direcciones.append(direccion)

        # 3) DETECCIÓN DE TENDENCIA (3 mechas/velas seguidas)
        nueva_tendencia = detectar_tendencia_por_mechas(historial_direcciones)

        if nueva_tendencia != tendencia_actual and nueva_tendencia not in ["SIN_DATOS"]:
            # ALERTA de cambio de tendencia
            print(f"⚠️ [Shirly Tendencia] Cambio de tendencia: {tendencia_actual} -> {nueva_tendencia}")
            tendencia_actual = nueva_tendencia

        # 4) FILTRO DE CAMBIOS BRUSCOS (≥ 500$)
        if ultimo_precio is not None and abs(cambio) >= UMBRAL_CAMBIO_BRUSCO:
            tipo_mov = "ALCISTA" if cambio > 0 else "BAJISTA"
            print(f"🚨 [Shirly Cambio Brusco] Movimiento {tipo_mov} de {cambio:.2f} USD (umbral {UMBRAL_CAMBIO_BRUSCO} USD)")

        # 5) ALERTA SCALPING (300–499$)
        if ultimo_precio is not None and UMBRAL_MICRO_MOV <= abs(cambio) < UMBRAL_CAMBIO_BRUSCO:
            direccion_txt = "arriba" if cambio > 0 else "abajo"
            print(f"⚡ [Shirly Scalping] Micro movimiento {direccion_txt} de {cambio:.2f} USD")

        # 6) GUARDAR EN LOG (MEMORIA MACRO/TÉCNICA)
        guardar_precio_en_log(precio_actual)

        # 7) MENSAJE BASE DE ESTADO
        print(f"[Shirly Simulación] Precio actual BTCUSDC (falso): {precio_actual:.2f} | cambio: {cambio:.2f} | tendencia: {tendencia_actual}")

        # Actualizamos último precio
        ultimo_precio = precio_actual

        # Esperamos 1 segundo para siguiente "vela"
        time.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    main()
