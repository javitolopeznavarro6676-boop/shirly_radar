# ------------------------------------------------------------
# main.py — Shirly Alertas PC v3.2.0 (laboratorio)
# Núcleo: lectura BTC desde Binance + filtros + alertas
# ------------------------------------------------------------

import time
from datetime import datetime
from zoneinfo import ZoneInfo

from utils import obtener_precio_btc, get_day_high_low_combined
from config import INTERVALO_SEGUNDOS
from session_filter import get_day_policy
from trend_filter import trend_filter


TZ = ZoneInfo("Europe/Madrid")

# Regla base alerta
BASE_ALERT_PCT = 2.0

# Anti-spam
ALERT_COOLDOWN_SECONDS = 120

# Símbolo fijo
SYMBOL = "BTCUSDT"


# ------------------------------------------------------------
def pct_change(base, current):
    if base == 0:
        return 0.0
    return ((current - base) / base) * 100.0


# ------------------------------------------------------------
def main():

    precio_base_alerta = None
    last_alert_ts = 0

    print("=== SHIRLY ALERTAS v3.2.0 LAB INICIADO ===")

    while True:

        now_dt = datetime.now(TZ)
        ts = now_dt.strftime("%Y-%m-%d %H:%M:%S")

        # ----------------------------
        # Filtro semanal (sesiones)
        # ----------------------------
        policy = get_day_policy(now_dt)

        blocked = False
        blocked_name = ""
        effective_threshold = BASE_ALERT_PCT

        if isinstance(policy, tuple):
            blocked, blocked_name, effective_threshold = policy

        # ----------------------------
        # Precio BTC
        # ----------------------------
        precio = obtener_precio_btc(SYMBOL)

        if precio is None:
            print(f"[{ts}] ERROR precio BTC")
            time.sleep(INTERVALO_SEGUNDOS)
            continue

        # ----------------------------
        # Filtro institucional (20%)
        # ----------------------------
        try:
            day_high, day_low = get_day_high_low_combined(SYMBOL)

            tf = trend_filter(
                symbol=SYMBOL,
                day_high=day_high,
                day_low=day_low,
                current_price=precio
            )

            if not tf.allowed:
                print(f"[{ts}] OBSERVAR {tf.reason} | BTC={precio:.2f}")
                time.sleep(INTERVALO_SEGUNDOS)
                continue

        except Exception as e:
            print(f"[{ts}] aviso filtro institucional: {e}")

        # ----------------------------
        # Filtro semanal bloqueo
        # ----------------------------
        if blocked:
            print(f"[{ts}] BLOQUEO {blocked_name} -> BTC={precio:.2f}")
            time.sleep(INTERVALO_SEGUNDOS)
            continue

        # ----------------------------
        # Base referencia
        # ----------------------------
        if precio_base_alerta is None:
            precio_base_alerta = precio
            print(f"[{ts}] Base fijada {precio_base_alerta:.2f}")
            time.sleep(INTERVALO_SEGUNDOS)
            continue

        # ----------------------------
        # Movimiento %
        # ----------------------------
        move = pct_change(precio_base_alerta, precio)
        abs_move = abs(move)

        # Cooldown
        if time.time() - last_alert_ts < ALERT_COOLDOWN_SECONDS:
            time.sleep(INTERVALO_SEGUNDOS)
            continue

        # ----------------------------
        # ALERTA
        # ----------------------------
        if abs_move >= effective_threshold:

            print(
                f"[{ts}] 🚨 ALERTA {abs_move:.2f}% "
                f"(base {precio_base_alerta:.2f} -> {precio:.2f})"
            )

            precio_base_alerta = precio
            last_alert_ts = time.time()

        time.sleep(INTERVALO_SEGUNDOS)


# ------------------------------------------------------------
if __name__ == "__main__":
    main()