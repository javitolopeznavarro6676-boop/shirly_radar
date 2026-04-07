# -*- coding: utf-8 -*-
"""
shirly_visual_halcon.py — SHIRLY (VISUAL HALCÓN 5M)

OBJETIVO:
- Mostrar en CMD lo que escribe el Halcón 5M (halcon_confirmaciones_5m.json)
- Visual CLARO: ESPERAR / OPERAR
- Detecta JSON viejo (si el Halcón está apagado)
- Pitidos SOLO cuando llega señal nueva (anti-spam)
- NO toca lógica del Halcón. SOLO VISUAL.

LEE:
- halcon_confirmaciones_5m.json
"""

import os
import time
import json
from datetime import datetime

# Zona horaria Madrid (si está disponible)
try:
    from zoneinfo import ZoneInfo  # Python 3.9+
    _TZ_MADRID = ZoneInfo("Europe/Madrid")
except Exception:
    _TZ_MADRID = None

# Sonido Windows
try:
    import winsound
except Exception:
    winsound = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HALCON_JSON = os.path.join(BASE_DIR, "halcon_confirmaciones_5m.json")

VISUAL_MEM = os.path.join(BASE_DIR, "shirly_visual_halcon_memoria.json")

POLL_SEC = 1.3
STALE_WARN_MIN = 3.0

# Sonidos
BEEP_FREQ = 880
BEEP_LONG_MS = 650
BEEP_SHORT_MS = 180
BEEP_GAP_MS = 140


def ahora_pc_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ahora_madrid_str():
    try:
        if _TZ_MADRID is not None:
            return datetime.now(_TZ_MADRID).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass
    return ahora_pc_str()


def _cargar_json(path: str):
    try:
        if not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _guardar_json(path: str, data: dict):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _edad_archivo_min(path: str):
    try:
        if not os.path.exists(path):
            return None
        return (time.time() - os.path.getmtime(path)) / 60.0
    except Exception:
        return None


def _clear():
    os.system("cls" if os.name == "nt" else "clear")


def _set_title(title: str):
    if os.name != "nt":
        return
    try:
        os.system(f"title {title}")
    except Exception:
        pass


def _linea(n=78, ch="="):
    return ch * n


def _safe_str(x):
    try:
        return "" if x is None else str(x)
    except Exception:
        return ""


def _beep_alarma():
    """3 pitidos largos + 3 cortos (solo 1 vez por señal nueva)."""
    if winsound is None:
        return
    try:
        for i in range(3):
            winsound.Beep(BEEP_FREQ, BEEP_LONG_MS)
            if i < 2:
                time.sleep(BEEP_GAP_MS / 1000.0)
        time.sleep(0.25)
        for i in range(3):
            winsound.Beep(BEEP_FREQ, BEEP_SHORT_MS)
            if i < 2:
                time.sleep(0.08)
    except Exception:
        pass


def _mem_load():
    m = _cargar_json(VISUAL_MEM)
    if isinstance(m, dict):
        m.setdefault("last_print_key", "")
        m.setdefault("last_beep_key", "")
        return m
    return {"last_print_key": "", "last_beep_key": ""}


def _pantalla_json_viejo(edad_min):
    n = 78
    return "\n".join([
        _linea(n, "="),
        " HALCÓN PARADO / JSON VIEJO ".center(n),
        _linea(n, "="),
        f"España (Madrid real): {ahora_madrid_str()}",
        f"Archivo: {HALCON_JSON}",
        f"Frescura JSON: {('NO DISPONIBLE' if edad_min is None else f'{edad_min:.1f} min')}",
        _linea(n, "-"),
        "Esto NO es el motor. Este visual SOLO muestra lo que escriba el Halcón 5M.",
        "Solución: arrancar 'python halcon_confirmador_5m.py'.",
        _linea(n, "="),
    ])


def _banner(titulo: str, ch="="):
    n = 78
    return "\n".join([
        _linea(n, ch),
        f" {titulo} ".center(n, ch),
        _linea(n, ch),
    ])


def _pantalla_esperar(simbolo, hora_senal, precio, mensaje, detalle, edad_min):
    n = 78
    lines = []
    lines.append(_banner("MODO INFORME — NO OPERAR", "="))
    lines.append(f"Hora PC: {ahora_pc_str()} | España: {ahora_madrid_str()}")
    lines.append(f"Activo/Precio: {simbolo or '-'}  {precio or ''}".strip())
    lines.append(f"Hora señal (JSON): {hora_senal or '-'}")
    lines.append(f"Frescura JSON: {('NO DISPONIBLE' if edad_min is None else f'{edad_min:.1f} min')}")
    lines.append(_linea(n, "-"))
    lines.append("Estado: ESPERAR (disciplina / sin confirmación)")
    lines.append(_linea(n, "-"))
    lines.append(f"Motivo:  {mensaje or '-'}")
    lines.append(f"Detalle: {detalle or '-'}")
    lines.append(_linea(n, "-"))
    lines.append("Regla: si NO hay OPERAR, se espera. No se fuerza nada.")
    lines.append(_linea(n, "="))
    return "\n".join(lines)


def _pantalla_operar(simbolo, hora_senal, precio, mensaje, detalle, edad_min):
    n = 78
    lines = []
    lines.append(_banner("¡¡¡  ALARMA ROJA  !!!", "#"))
    lines.append(_banner("OPERAR — OPORTUNIDAD CONFIRMADA", "#"))
    lines.append(f"Hora PC: {ahora_pc_str()} | España: {ahora_madrid_str()}")
    lines.append(f"Frescura JSON: {('NO DISPONIBLE' if edad_min is None else f'{edad_min:.1f} min')}")
    lines.append(_linea(n, "!"))
    lines.append(">>>  OPERAR AHORA  <<<".center(n))
    lines.append(_linea(n, "!"))
    if simbolo:
        lines.append(f"ACTIVO:  {simbolo}")
    if precio:
        lines.append(f"PRECIO:  {precio}")
    if hora_senal:
        lines.append(f"HORA SEÑAL (JSON): {hora_senal}")
    lines.append(_linea(n, "-"))
    lines.append(f"MOTIVO:  {mensaje or '-'}")
    lines.append(f"DETALLE: {detalle or '-'}")
    lines.append(_linea(n, "#"))
    lines.append("REGLA: SI DICE OPERAR, ES ALERTA REAL. SI NO, ESPERAR.".center(n))
    lines.append(_linea(n, "#"))
    return "\n".join(lines)


def _extraer_campos(data: dict):
    """
    Espera claves típicas:
      estado, simbolo, hora_espana, mensaje, detalle, precio
    Si faltan, no rompe.
    """
    if not isinstance(data, dict):
        return {"estado": "ESPERAR", "simbolo": "", "hora": "", "mensaje": "sin_datos", "detalle": "", "precio": ""}

    estado_raw = _safe_str(data.get("estado")).strip().upper()
    simbolo = _safe_str(data.get("simbolo")).strip()
    hora = _safe_str(data.get("hora_espana")).strip()
    mensaje = _safe_str(data.get("mensaje")).strip()
    detalle = _safe_str(data.get("detalle")).strip()

    precio_val = data.get("precio")
    precio = ""
    if precio_val is not None:
        try:
            precio = f"{float(precio_val):.2f}"
        except Exception:
            precio = _safe_str(precio_val)

    # Compatibilidad: si el halcón usa "OPORTUNIDAD_DE_DISPARO", cuenta como OPERAR
    if estado_raw in ("OPORTUNIDAD_DE_DISPARO", "OPERAR", "ALERTA", "OPORTUNIDAD"):
        estado = "OPERAR"
    else:
        estado = "ESPERAR"

    return {"estado": estado, "simbolo": simbolo, "hora": hora, "mensaje": mensaje, "detalle": detalle, "precio": precio}


def main():
    _set_title("SHIRLY — VISUAL HALCÓN 5M")

    mem = _mem_load()
    mem["last_print_key"] = ""
    mem["last_beep_key"] = ""
    _guardar_json(VISUAL_MEM, mem)

    while True:
        edad = _edad_archivo_min(HALCON_JSON)

        # Si está viejo, lo avisamos en grande
        if edad is None or edad >= STALE_WARN_MIN:
            key = f"STALE|{int((edad or 9999)*10)}"
            if mem.get("last_print_key") != key:
                _clear()
                print(_pantalla_json_viejo(edad))
                mem["last_print_key"] = key
                _guardar_json(VISUAL_MEM, mem)
            time.sleep(POLL_SEC)
            continue

        data = _cargar_json(HALCON_JSON)
        campos = _extraer_campos(data)

        estado = campos["estado"]
        simbolo = campos["simbolo"]
        hora_senal = campos["hora"]
        mensaje = campos["mensaje"]
        detalle = campos["detalle"]
        precio = campos["precio"]

        print_key = f"{estado}|{simbolo}|{hora_senal}|{precio}|{mensaje}|{detalle}"
        beep_key = f"{estado}|{simbolo}|{hora_senal}"

        if mem.get("last_print_key") != print_key:
            _clear()
            if estado == "OPERAR":
                _set_title("SHIRLY — HALCÓN (OPERAR)")
                print(_pantalla_operar(simbolo, hora_senal, precio, mensaje, detalle, edad))
            else:
                _set_title("SHIRLY — HALCÓN (ESPERAR)")
                print(_pantalla_esperar(simbolo, hora_senal, precio, mensaje, detalle, edad))

            mem["last_print_key"] = print_key
            _guardar_json(VISUAL_MEM, mem)

        # Beep SOLO en señal nueva de OPERAR
        if estado == "OPERAR" and mem.get("last_beep_key") != beep_key:
            _beep_alarma()
            mem["last_beep_key"] = beep_key
            _guardar_json(VISUAL_MEM, mem)

        time.sleep(POLL_SEC)


if __name__ == "__main__":
    main()