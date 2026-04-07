# -*- coding: utf-8 -*-

# ============================================================
# SHIRLY — SELECTOR DE OPORTUNIDAD (v1)
#
# Objetivo:
# - Shirly no persigue BTC ni se casa con un activo
# - Shirly vigila TODO y elige la OPORTUNIDAD cuando es real
#
# Entrada esperada:
# - estados_por_activo: dict { "BTCUSDT": curr_state, "ETHUSDT": curr_state, ... }
#   donde curr_state puede contener:
#     - evento_rebote (INICIO_REBOTE / FIN_REBOTE / REANUDA_TENDENCIA)
#     - razones_historia (lista de razones del detector, incluyendo "ORDEN_FINAL=TORO/OSO" si aplica)
#     - contexto_macro, en_rango, etc.
#
# Salida:
# - (hay_oportunidad, payload_dict)
#
# Anti-spam:
# - usa shirly_memoria.json para no repetir la misma oportunidad
# ============================================================

import json
import os
from datetime import datetime


_MEMORIA_FILE = "shirly_memoria.json"
_MEMORIA_KEY_OPORTUNIDAD = "oportunidad_ultima"


def _ruta_memoria() -> str:
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(base_dir, _MEMORIA_FILE)
    except Exception:
        return _MEMORIA_FILE


def _cargar_memoria() -> dict:
    ruta = _ruta_memoria()
    try:
        if not os.path.exists(ruta):
            return {}
        with open(ruta, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _guardar_memoria(mem: dict) -> None:
    ruta = _ruta_memoria()
    try:
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(mem, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _extraer_orden_final(razones) -> str:
    if not isinstance(razones, list):
        return ""
    for r in razones:
        if isinstance(r, str) and r.startswith("ORDEN_FINAL="):
            val = r.split("=", 1)[-1].strip().upper()
            if val in ("TORO", "OSO"):
                return val
    return ""


def _score_simple(curr_state: dict, razones: list) -> int:
    """
    Score educativo y simple (0-100).
    No es magia negra: solo prioriza lo confirmadísimo.
    """
    score = 0

    evento = str(curr_state.get("evento_rebote", "")).strip().upper()
    en_rango = bool(curr_state.get("en_rango", False))

    orden_final = _extraer_orden_final(razones)

    # Solo nos interesa cuando ya hay confirmación (REANUDA_TENDENCIA + ORDEN_FINAL)
    if evento == "REANUDA_TENDENCIA" and orden_final in ("TORO", "OSO"):
        score = 80

        # Si además NO está en rango, sube un poco (mercado más “vivo”)
        if not en_rango:
            score += 10
        else:
            score -= 10

        # Si el contexto macro coincide con la orden, suma (si existe)
        contexto = str(curr_state.get("contexto_macro", "")).strip().upper()
        if contexto in ("TORO", "OSO") and contexto == orden_final:
            score += 5

    # Clamp 0-100
    if score < 0:
        score = 0
    if score > 100:
        score = 100

    return score


def _fingerprint_oportunidad(activo: str, orden_final: str, score: int, curr_state: dict) -> str:
    evento = str(curr_state.get("evento_rebote", "")).strip().upper()
    contexto = str(curr_state.get("contexto_macro", "")).strip().upper()
    en_rango = str(curr_state.get("en_rango", "")).strip().upper()
    return f"{activo}|{evento}|{orden_final}|{score}|{contexto}|{en_rango}"


def _ya_emitida(activo: str, orden_final: str, score: int, curr_state: dict) -> bool:
    mem = _cargar_memoria()
    ultimo = mem.get(_MEMORIA_KEY_OPORTUNIDAD)
    if not isinstance(ultimo, dict):
        return False

    fp_actual = _fingerprint_oportunidad(activo, orden_final, score, curr_state)
    fp_guardado = str(ultimo.get("fingerprint", "")).strip()

    return fp_actual == fp_guardado


def _marcar_emitida(activo: str, orden_final: str, score: int, curr_state: dict) -> None:
    mem = _cargar_memoria()
    mem[_MEMORIA_KEY_OPORTUNIDAD] = {
        "activo": activo,
        "orden_final": orden_final,
        "score": score,
        "fingerprint": _fingerprint_oportunidad(activo, orden_final, score, curr_state),
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }
    _guardar_memoria(mem)


def seleccionar_oportunidad(estados_por_activo: dict):
    """
    Devuelve:
      hay_oportunidad (bool),
      payload (dict) con activo/orden/score/nota

    Reglas:
    - Solo se considera oportunidad si hay ORDEN_FINAL=TORO/OSO
    - Elige el score más alto
    - Anti-repetición con memoria persistente
    """
    if not isinstance(estados_por_activo, dict) or not estados_por_activo:
        return False, {}

    mejor_activo = ""
    mejor_orden = ""
    mejor_score = 0
    mejor_state = None

    for activo, curr_state in estados_por_activo.items():
        if not isinstance(curr_state, dict):
            continue

        razones = curr_state.get("razones_historia", [])
        orden_final = _extraer_orden_final(razones)
        if orden_final not in ("TORO", "OSO"):
            continue

        score = _score_simple(curr_state, razones)
        if score > mejor_score:
            mejor_score = score
            mejor_activo = str(activo)
            mejor_orden = orden_final
            mejor_state = curr_state

    if not mejor_activo or not mejor_orden or mejor_score < 70:
        return False, {}

    # Anti-repetición persistente
    if _ya_emitida(mejor_activo, mejor_orden, mejor_score, mejor_state):
        return False, {}

    _marcar_emitida(mejor_activo, mejor_orden, mejor_score, mejor_state)

    payload = {
        "activo": mejor_activo,
        "orden_final": mejor_orden,
        "score": mejor_score,
        "mensaje": f"OPORTUNIDAD DETECTADA: {mejor_activo} — ORDEN FINAL = {mejor_orden} (confianza {mejor_score}%)"
    }
    return True, payload