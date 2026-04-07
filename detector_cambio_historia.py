# -*- coding: utf-8 -*-

# ============================================================
# SHIRLY — DETECTOR DE CAMBIO DE HISTORIA (v2 cognitivo)
# Ahora escucha eventos del modo cognitivo:
# INICIO_REBOTE / FIN_REBOTE / REANUDA_TENDENCIA
#
# ✅ CIRUGÍA (SEÑAL OPERATIVA REAL)
# - Cuando evento = REANUDA_TENDENCIA:
#     -> Emite ORDEN_FINAL = TORO/OSO (solo una vez)
# - Anti-repetición con memoria persistente: shirly_memoria.json
# - Sin romper arquitectura: sigue devolviendo (cambio, razones)
# ============================================================

import json
import os
from datetime import datetime


_MEMORIA_FILE = "shirly_memoria.json"
_MEMORIA_KEY_ORDEN_FINAL = "orden_final_ultima"


def _ruta_memoria() -> str:
    """
    Devuelve la ruta absoluta a shirly_memoria.json en la misma carpeta
    donde está este archivo.
    """
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(base_dir, _MEMORIA_FILE)
    except Exception:
        # Fallback: en carpeta actual (por si __file__ no existe)
        return _MEMORIA_FILE


def _cargar_memoria() -> dict:
    """
    Lee shirly_memoria.json. Si no existe o está roto, devuelve {}.
    """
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
    """
    Guarda shirly_memoria.json sin romper el sistema si falla.
    """
    ruta = _ruta_memoria()
    try:
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(mem, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _obtener_orden_estudiada(curr_state: dict) -> str:
    """
    Intenta localizar la ORDEN ESTUDIADA dentro del estado.
    Lo hacemos robusto para no depender de una sola clave.
    """
    posibles = [
        "orden_estudiada",
        "ORDEN_ESTUDIADA",
        "orden",
        "decision",
        "orden_cognitiva",
        "orden_btc",
        "decision_btc",
    ]
    for k in posibles:
        val = curr_state.get(k)
        if isinstance(val, str) and val.strip():
            return val.strip().upper()

    # Si viene anidado en "cognitivo"
    cogn = curr_state.get("cognitivo")
    if isinstance(cogn, dict):
        val = cogn.get("orden_estudiada") or cogn.get("ORDEN_ESTUDIADA") or cogn.get("orden")
        if isinstance(val, str) and val.strip():
            return val.strip().upper()

    return ""


def _fingerprint_orden_final(curr_state: dict, orden_final: str) -> str:
    """
    Genera una huella simple para evitar repetir la misma ORDEN FINAL
    tras reinicios o recomputaciones.
    """
    contexto = str(curr_state.get("contexto_macro", "")).strip().upper()
    en_rango = str(curr_state.get("en_rango", "")).strip().upper()
    pva = str(curr_state.get("price_vs_ancla", "")).strip().upper()
    evento = str(curr_state.get("evento_rebote", "")).strip().upper()

    return f"{evento}|{orden_final}|{contexto}|{en_rango}|{pva}"


def _ya_emitida_orden_final(curr_state: dict, orden_final: str) -> bool:
    mem = _cargar_memoria()
    ultimo = mem.get(_MEMORIA_KEY_ORDEN_FINAL)
    if not isinstance(ultimo, dict):
        return False

    fp_actual = _fingerprint_orden_final(curr_state, orden_final)
    fp_guardado = str(ultimo.get("fingerprint", "")).strip()

    return fp_actual == fp_guardado


def _marcar_emitida_orden_final(curr_state: dict, orden_final: str) -> None:
    mem = _cargar_memoria()
    mem[_MEMORIA_KEY_ORDEN_FINAL] = {
        "orden_final": orden_final,
        "fingerprint": _fingerprint_orden_final(curr_state, orden_final),
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }
    _guardar_memoria(mem)


def detectar_cambio_historia(prev_state: dict, curr_state: dict):
    """
    Devuelve:
        cambio: True/False
        razones: lista explicando por qué

    ✅ Extra (sin romper firma):
    - Si ocurre REANUDA_TENDENCIA y hay ORDEN_ESTUDIADA TORO/OSO,
      añadimos a razones:
         "ORDEN_FINAL=TORO"  o  "ORDEN_FINAL=OSO"
      pero SOLO una vez gracias a shirly_memoria.json
    """

    razones = []

    # Primera ejecución → siempre hay historia nueva
    if not prev_state:
        return True, ["PRIMER_ESTADO"]

    # --------------------------------------------------------
    # 1. CAMBIO MACRO (OSO / TORO / RANGO)
    # --------------------------------------------------------
    if prev_state.get("contexto_macro") != curr_state.get("contexto_macro"):
        razones.append("CAMBIO_MACRO")

    # --------------------------------------------------------
    # 2. ENTRADA O SALIDA DE RANGO
    # --------------------------------------------------------
    if prev_state.get("en_rango") != curr_state.get("en_rango"):
        razones.append("ENTRA_SALE_RANGO")

    # --------------------------------------------------------
    # 3. EVENTOS DEL CEREBRO (LO IMPORTANTE DE VERDAD)
    # --------------------------------------------------------
    evento_prev = prev_state.get("evento_rebote")
    evento_curr = curr_state.get("evento_rebote")

    if evento_curr and evento_curr != evento_prev:
        if evento_curr == "INICIO_REBOTE":
            razones.append("INICIO_REBOTE")

        elif evento_curr == "FIN_REBOTE":
            razones.append("FIN_REBOTE")

        elif evento_curr == "REANUDA_TENDENCIA":
            razones.append("REANUDA_TENDENCIA")

            # ✅ AQUÍ VA LA SEÑAL OPERATIVA REAL (solo tras confirmación)
            orden_estudiada = _obtener_orden_estudiada(curr_state)

            if orden_estudiada in ("TORO", "OSO"):
                # Anti-repetición persistente
                if not _ya_emitida_orden_final(curr_state, orden_estudiada):
                    razones.append(f"ORDEN_FINAL={orden_estudiada}")
                    _marcar_emitida_orden_final(curr_state, orden_estudiada)
                else:
                    # Ya emitida antes → silencio (no añadimos ORDEN_FINAL)
                    pass

    # --------------------------------------------------------
    # 4. CONFIRMACION DE ESTRUCTURA (compatibilidad antigua)
    # --------------------------------------------------------
    if prev_state.get("evento_cambio_historia") != curr_state.get("evento_cambio_historia"):
        razones.append("CAMBIO_ESTRUCTURA")

    # --------------------------------------------------------
    # 5. CRUCE DEL NIVEL ANCLA (compatibilidad antigua)
    # --------------------------------------------------------
    if prev_state.get("price_vs_ancla") != curr_state.get("price_vs_ancla"):
        razones.append("CRUCE_NIVEL_ANCLA")

    cambio = len(razones) > 0
    return cambio, razones