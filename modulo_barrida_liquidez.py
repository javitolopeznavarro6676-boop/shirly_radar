# -*- coding: utf-8 -*-
"""
modulo_barrida_liquidez.py — SHIRLY TRADING INTELLIGENCE
--------------------------------------------------------
OBJETIVO (TIEMPO REAL):
Detectar BARRIDA de liquidez (sweep) + RECHAZO + CONFIRMACIÓN,
sin forzar señales, en modo "zona premium / disciplina".

Qué es una BARRIDA (modo niño):
- El precio pincha por debajo del MÍNIMO del día (LOD) o por encima del MÁXIMO (HOD),
  pero vuelve a cerrar DENTRO del rango.
- Luego aparece una vela en sentido contrario (confirmación).

NO toca lógica del Halcón.
Solo devuelve eventos para que el MOTOR decida imprimir/avisar.

ENTRADA:
- hod, lod (del día)
- velas_1m: lista de velas 1m recientes (open/high/low/close)
- precio_actual
- mem: dict de memoria anti-repetición (el del motor)

SALIDA:
- None si no hay evento nuevo
- ("BARRIDA_...", data_dict) si hay evento nuevo
"""

from datetime import datetime


# ---------------- utilidades ----------------

def _ts():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _cuerpo(v):
    try:
        return abs(float(v["close"]) - float(v["open"]))
    except Exception:
        return 0.0


def _mecha_superior(v):
    try:
        cuerpo_top = max(float(v["open"]), float(v["close"]))
        return max(0.0, float(v["high"]) - cuerpo_top)
    except Exception:
        return 0.0


def _mecha_inferior(v):
    try:
        cuerpo_bot = min(float(v["open"]), float(v["close"]))
        return max(0.0, cuerpo_bot - float(v["low"]))
    except Exception:
        return 0.0


def _es_verde(v):
    try:
        return float(v["close"]) > float(v["open"])
    except Exception:
        return False


def _es_roja(v):
    try:
        return float(v["close"]) < float(v["open"])
    except Exception:
        return False


def _promedio_cuerpo(velas):
    vals = []
    for x in velas:
        c = _cuerpo(x)
        if c > 0:
            vals.append(c)
    if not vals:
        return 0.0
    return sum(vals) / float(len(vals))


# ---------------- configuración simple ----------------

class BarridaConfig:
    def __init__(
        self,
        sweep_pct=0.0006,          # 0.06% por debajo/encima para considerar "pinchazo" real
        wick_ratio=1.2,            # mecha >= 1.2 * cuerpo para rechazo
        confirm_body_mult=1.2,     # cuerpo confirmación >= 1.2 * cuerpo medio reciente
        lookback_bodies=8,         # cuántas velas para promedio de cuerpos
    ):
        self.sweep_pct = float(sweep_pct)
        self.wick_ratio = float(wick_ratio)
        self.confirm_body_mult = float(confirm_body_mult)
        self.lookback_bodies = int(lookback_bodies)


# ---------------- detector principal ----------------

def evaluar_barrida_liquidez(
    symbol: str,
    precio_actual: float,
    hod: float,
    lod: float,
    velas_1m: list,
    mem: dict,
    cfg: BarridaConfig = None
):
    """
    Devuelve evento SOLO si está CONFIRMADO.
    - Barrida abajo (LOD): pinchazo abajo + cierre dentro + confirmación verde fuerte.
    - Barrida arriba (HOD): pinchazo arriba + cierre dentro + confirmación roja fuerte.
    """
    if cfg is None:
        cfg = BarridaConfig()

    if not isinstance(mem, dict):
        mem = {}

    if not velas_1m or len(velas_1m) < 3:
        return None

    # Usamos las 2 últimas velas para: (1) rechazo, (2) confirmación
    rechazo = velas_1m[-2]
    confirm = velas_1m[-1]

    try:
        hod = float(hod)
        lod = float(lod)
        precio_actual = float(precio_actual) if precio_actual is not None else None
    except Exception:
        return None

    if hod <= 0 or lod <= 0 or hod <= lod:
        return None

    # Promedio de cuerpos para medir "vela sólida"
    base = velas_1m[-(cfg.lookback_bodies + 2):-2]  # antes de rechazo/confirm
    prom_cuerpo = _promedio_cuerpo(base)
    if prom_cuerpo <= 0:
        prom_cuerpo = _promedio_cuerpo(velas_1m[:-2])

    cuerpo_confirm = _cuerpo(confirm)

    # ---------- BARRIDA ABAJO (LOD) ----------
    sweep_level_down = lod * (1.0 - cfg.sweep_pct)
    pincha_abajo = float(rechazo["low"]) <= sweep_level_down
    cierra_dentro = float(rechazo["close"]) >= lod  # vuelve dentro
    mecha_ok = _mecha_inferior(rechazo) >= (cfg.wick_ratio * max(_cuerpo(rechazo), 1e-9))

    confirm_verde = _es_verde(confirm)
    confirm_solida = (cuerpo_confirm >= (cfg.confirm_body_mult * max(prom_cuerpo, 1e-9)))

    if pincha_abajo and cierra_dentro and mecha_ok and confirm_verde and confirm_solida:
        # anti-repetición
        key = f"{symbol}|BARRIDA_ABAJO|{lod:.2f}|{_ts()[:16]}"  # minuto
        last = mem.get("last_barrida_key", None)
        if last != key:
            mem["last_barrida_key"] = key

            data = {
                "symbol": symbol,
                "tipo": "BARRIDA_ABAJO_REBOTE",
                "hora_pc": _ts(),
                "nivel_barrido": float(rechazo["low"]),
                "nivel_referencia": lod,
                "precio_actual": precio_actual,
                "detalle": "Pincha LOD y vuelve dentro + confirmación verde sólida (1M).",
                "recomendacion": "VIGILAR_LONG (solo si 5M confirma estructura).",
            }
            return ("BARRIDA_LIQUIDEZ_CONFIRMADA", data)

        return None

    # ---------- BARRIDA ARRIBA (HOD) ----------
    sweep_level_up = hod * (1.0 + cfg.sweep_pct)
    pincha_arriba = float(rechazo["high"]) >= sweep_level_up
    cierra_dentro2 = float(rechazo["close"]) <= hod  # vuelve dentro
    mecha_ok2 = _mecha_superior(rechazo) >= (cfg.wick_ratio * max(_cuerpo(rechazo), 1e-9))

    confirm_roja = _es_roja(confirm)
    confirm_solida2 = (cuerpo_confirm >= (cfg.confirm_body_mult * max(prom_cuerpo, 1e-9)))

    if pincha_arriba and cierra_dentro2 and mecha_ok2 and confirm_roja and confirm_solida2:
        # anti-repetición
        key = f"{symbol}|BARRIDA_ARRIBA|{hod:.2f}|{_ts()[:16]}"  # minuto
        last = mem.get("last_barrida_key", None)
        if last != key:
            mem["last_barrida_key"] = key

            data = {
                "symbol": symbol,
                "tipo": "BARRIDA_ARRIBA_RECHAZO",
                "hora_pc": _ts(),
                "nivel_barrido": float(rechazo["high"]),
                "nivel_referencia": hod,
                "precio_actual": precio_actual,
                "detalle": "Pincha HOD y vuelve dentro + confirmación roja sólida (1M).",
                "recomendacion": "VIGILAR_SHORT (solo si 5M confirma estructura).",
            }
            return ("BARRIDA_LIQUIDEZ_CONFIRMADA", data)

    return None