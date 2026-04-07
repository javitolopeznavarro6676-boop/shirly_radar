# config.py
# Shirly Trade Intelligent v3.2.0 — configuración central

# ------------------------------------------------------------
# LOOP PRINCIPAL DEL BOT
# ------------------------------------------------------------

# Tiempo de espera entre ciclos del bot (segundos)
BOT_LOOP_SLEEP_SEC = 10


# ------------------------------------------------------------
# RADAR MULTI-ACTIVO (disciplina Shirly)
# ------------------------------------------------------------

# Activar / desactivar radar
RADAR_ENABLED = True

# Cada cuánto se ejecuta el radar (segundos)
RADAR_INTERVAL_SEC = 5 * 60   # 5 minutos

# Ventana de comparación de precios (minutos)
RADAR_LOOKBACK_MINUTES = 10

# Movimiento mínimo considerado institucional (%)
RADAR_MIN_MOVE_PCT = 2.0

# Máximo de activos que analizará Shirly
RADAR_MAX_CANDIDATES = 12

# Cooldown por símbolo para evitar repetir alertas
RADAR_PER_SYMBOL_COOLDOWN_SEC = 20 * 60  # 20 minutos


# ------------------------------------------------------------
# FILTROS GENERALES DEL SISTEMA
# ------------------------------------------------------------

# Si no hay movimiento suficiente, Shirly observa (no analiza)
MIN_MARKET_ACTIVITY_PCT = 2.0

# Pausa entre análisis de símbolos (protección API)
SYMBOL_ANALYSIS_DELAY_SEC = 0.25