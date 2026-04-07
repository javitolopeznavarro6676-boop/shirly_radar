import time
import requests
from datetime import datetime

# ==============================
# CONFIGURACIÓN GENERAL SHIRLY
# ==============================

BINANCE_URL = "https://api.binance.com/api/v3/ticker/price"
SIMBOLO = "BTCUSDC"

# Parámetros de scalping y rango
RANGO_MIN_SCALPING = 500.0       # rango mínimo diario para considerar scalping
MECHA_MIN_MOV = 60.0             # movimiento mínimo (en $) para considerar una mecha
MECHA_RELACION_REBOTE = 0.6      # porcentaje de vuelta para considerar que ha sido rechazo fuerte

# Tiempo entre lecturas (segundos)
INTERVALO_SEGUNDOS = 1


def obtener_precio_actual():
    """
    Llama a la API pública de Binance y devuelve el precio actual de BTCUSDC como float.
    """
    try:
        respuesta = requests.get(BINANCE_URL, params={"symbol": SIMBOLO}, timeout=5)
        datos = respuesta.json()
        return float(datos["price"])
    except Exception as e:
        print(f"[Shirly] Error al obtener precio de Binance: {e}")
        return None


def es_fin_de_semana(ahora):
    """
    Devuelve True si hoy es sábado (5) o domingo (6).
    """
    return ahora.weekday() >= 5


def obtener_sesion(ahora):
    """
    Devuelve la sesión de mercado aproximada según la hora local.
    Horario aproximado para Javi (CET/CEST):
    - Asia:      01:00 - 09:00
    - Europa:    09:00 - 16:00
    - Wall St.:  16:00 - 23:00
    - Fuera de sesión: resto
    """
    hora = ahora.hour

    if 1 <= hora < 9:
        return "ASIA"
    elif 9 <= hora < 16:
        return "EUROPA"
    elif 16 <= hora < 23:
        return "WALL_STREET"
    else:
        return "FUERA_DE_SESION"


def descripcion_sesion(nombre_sesion):
    if nombre_sesion == "ASIA":
        return "Sesión Asia (cautela, calienta el día)"
    elif nombre_sesion == "EUROPA":
        return "Sesión Europa (acompaña, prepara a Wall Street)"
    elif nombre_sesion == "WALL_STREET":
        return "Sesión Wall Street (decisión del día)"
    else:
        return "Fuera de sesión principal (mejor observar que operar)"


def analizar_mechas(historial_precios, maximo_dia, minimo_dia, rango_dia, sesion):
    """
    Analiza las últimas lecturas de precio para detectar mechas alcistas o bajistas.
    Lógica simple basada en:
    - Pincho rápido en una dirección
    - Vuelta fuerte hacia el punto de partida
    - Solo se activa si el rango del día permite operar (rango_dia >= RANGO_MIN_SCALPING)
    """
    # Necesitamos al menos 3 precios para intentar ver un pincho (p-2, p-1, p)
    if len(historial_precios) < 3:
        return None

    if rango_dia is None or rango_dia < RANGO_MIN_SCALPING:
        # Rango del día demasiado pequeño, no queremos falsas mechas
        return None

    p_antepenultimo = historial_precios[-3]
    p_penultimo = historial_precios[-2]
    p_ultimo = historial_precios[-1]

    # Movimiento desde antes del pincho hasta el pincho
    mov_subida = p_penultimo - p_antepenultimo
    mov_bajada = p_antepenultimo - p_penultimo

    # Movimiento de vuelta desde el pincho hasta el precio actual
    vuelta_desde_maximo = p_penultimo - p_ultimo
    vuelta_desde_minimo = p_ultimo - p_penultimo

    mensaje = None

    # MECHA ALCISTA (pincho arriba y vuelta abajo)
    if mov_subida >= MECHA_MIN_MOV and vuelta_desde_maximo >= MECHA_MIN_MOV * MECHA_RELACION_REBOTE:
        mensaje = (
            "🟢 MECHA ALCISTA DETECTADA\n"
            f"   - Precio antes del pincho: {p_antepenultimo:.2f}\n"
            f"   - Máximo del pincho:      {p_penultimo:.2f}\n"
            f"   - Precio tras rechazo:    {p_ultimo:.2f}\n"
            f"   - Rango diario:           {rango_dia:.2f} $ (>= {RANGO_MIN_SCALPING})\n"
            f"   - Sesión:                 {sesion}\n"
            "   → Posible rechazo arriba, ojo a cortos en zona premium."
        )

    # MECHA BAJISTA (pincho abajo y vuelta arriba)
    elif mov_bajada >= MECHA_MIN_MOV and vuelta_desde_minimo >= MECHA_MIN_MOV * MECHA_RELACION_REBOTE:
        mensaje = (
            "🔴 MECHA BAJISTA DETECTADA\n"
            f"   - Precio antes del pincho: {p_antepenultimo:.2f}\n"
            f"   - Mínimo del pincho:       {p_penultimo:.2f}\n"
            f"   - Precio tras rechazo:     {p_ultimo:.2f}\n"
            f"   - Rango diario:            {rango_dia:.2f} $ (>= {RANGO_MIN_SCALPING})\n"
            f"   - Sesión:                  {sesion}\n"
            "   → Posible rechazo abajo, ojo a largos en zona de descuento."
        )

    return mensaje


def bucle_principal():
    historial_precios = []
    maximo_dia = None
    minimo_dia = None
    sesion_actual = None

    print("========================================")
    print("   SHIRLY ALERTAS PC – MOTOR + MECHAS")
    print("========================================")

    while True:
        ahora = datetime.now()

        # Info básica de tiempo
        fecha_texto = ahora.strftime("%Y-%m-%d")
        hora_texto = ahora.strftime("%H:%M:%S")

        # Determinar sesión
        sesion = obtener_sesion(ahora)
        if sesion != sesion_actual:
            sesion_actual = sesion
            print("")
            print(f"[Shirly] Cambio de sesión detectado: {sesion_actual}")
            print(f"        {descripcion_sesion(sesion_actual)}")
            print("")

        # Comprobar fin de semana
        if es_fin_de_semana(ahora):
            print(f"[{fecha_texto} {hora_texto}] Fin de semana detectado. Solo observación, sin operar.")
            time.sleep(INTERVALO_SEGUNDOS)
            continue

        # Obtener precio
        precio = obtener_precio_actual()
        if precio is None:
            # Si hay error con la API, esperamos un poco más y seguimos
            time.sleep(5)
            continue

        # Mostrar precio básico (motor 1s)
        print(f"[Shirly Binance] Precio actual {SIMBOLO}: {precio:.2f}")
        print(f"Precio recibido correctamente: {precio:.2f}")

        # Actualizar máximos y mínimos del día
        if maximo_dia is None or minimo_dia is None:
            maximo_dia = precio
            minimo_dia = precio
        else:
            if precio > maximo_dia:
                maximo_dia = precio
            if precio < minimo_dia:
                minimo_dia = precio

        rango_dia = maximo_dia - minimo_dia if maximo_dia is not None and minimo_dia is not None else None

        # Guardar en historial de precios
        historial_precios.append(precio)
        if len(historial_precios) > 200:
            # Limitamos el tamaño del historial para que no crezca infinito
            historial_precios.pop(0)

        # Información corta del rango (solo de vez en cuando)
        if rango_dia is not None and len(historial_precios) % 30 == 0:
            if rango_dia >= RANGO_MIN_SCALPING:
                print(f"[Shirly] Rango diario actual: {rango_dia:.2f} $ → RANGO APTO PARA SCALPING.")
            else:
                print(f"[Shirly] Rango diario actual: {rango_dia:.2f} $ → RANGO PEQUEÑO, MEJOR ESPERAR.")

        # Analizar mechas (MÓDULO 2)
        mensaje_mecha = analizar_mechas(historial_precios, maximo_dia, minimo_dia, rango_dia, sesion_actual)
        if mensaje_mecha:
            print("")
            print("========== ALERTA MECHAS (MÓDULO 2) ==========")
            print(f"[{fecha_texto} {hora_texto}]")
            print(mensaje_mecha)
            print("==============================================")
            print("")

        # Pausa entre lecturas
        time.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    bucle_principal()
