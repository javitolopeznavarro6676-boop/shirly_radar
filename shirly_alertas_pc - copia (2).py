# -*- coding: utf-8 -*-
"""
shirly_alertas_pc.py — SHIRLY TRADING INTELLIGENCE (VISUAL HALCÓN 5M)

REGLAS:
- NO reiniciar arquitectura.
- NO reescribir lógica/condiciones del Halcón.
- SOLO presentación en CMD + control de pitidos anti-repetición.
- ✅ NUEVO: obedecer bloqueo superior de matrix_superior_estado.json

LEE:
- halcon_confirmaciones_5m.json
- matrix_superior_estado.json
"""

import os
import time
import json
from datetime import datetime

# ------------------------------------------------------------
# Zona horaria España (Madrid) — DST automático
# ------------------------------------------------------------
try:
    from zoneinfo import ZoneInfo  # Python 3.9+
    _TZ_MADRID = ZoneInfo("Europe/Madrid")
except Exception:
    ZoneInfo = None
    _TZ_MADRID = None

# ------------------------------------------------------------
# Sonido (Windows). Si no existe, se desactiva.
# ------------------------------------------------------------
try:
    import winsound
except Exception:
    winsound = None

# ============================================================
# CONFIG
# ============================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

HALCON_JSON = os.path.join(BASE_DIR, "halcon_confirmaciones_5m.json")
MATRIX_SUPERIOR_JSON = os.path.join(BASE_DIR, "matrix_superior_estado.json")

# Memoria SOLO para: no repetir pitidos, no spamear impresión, y congelado visual anti-repetición
VISUAL_MEMORIA_JSON = os.path.join(BASE_DIR, "shirly_visual_memoria.json")

POLL_SEC = 1.5

# Sonidos
BEEP_FREQ = 880
BEEP_LONG_MS = 700
BEEP_SHORT_MS = 180
BEEP_GAP_MS = 150

# Congelado visual (solo cuando entra señal NUEVA)
FREEZE_ON_NEW_SIGNAL_SEC = 2.6

# Detector de “JSON viejo”
STALE_WARN_MIN = 5
STALE_ALARM_MIN = 30


# ============================================================
# UTILIDADES
# ============================================================
def ahora_pc_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ahora_madrid_str():
    try:
        if _TZ_MADRID is not None:
            return datetime.now(_TZ_MADRID).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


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


def _cargar_memoria_visual():
    mem = _cargar_json(VISUAL_MEMORIA_JSON)
    if isinstance(mem, dict):
        mem.setdefault("last_print_key", None)
        mem.setdefault("last_beep_key", None)
        mem.setdefault("last_color_mode", None)
        mem.setdefault("last_freeze_key", None)
        return mem
    return {
        "last_print_key": None,
        "last_beep_key": None,
        "last_color_mode": None,
        "last_freeze_key": None,
    }


def _clear():
    os.system("cls" if os.name == "nt" else "clear")


def _safe_str(x):
    try:
        if x is None:
            return ""
        return str(x)
    except Exception:
        return ""


def _set_console_title(title: str):
    if os.name != "nt":
        return
    try:
        os.system(f"title {title}")
    except Exception:
        pass


def _set_console_color(modo: str, memoria: dict):
    if os.name != "nt":
        return

    if memoria.get("last_color_mode") == modo:
        return

    try:
        if modo == "ALARMA":
            os.system("color 4F")
            memoria["last_color_mode"] = "ALARMA"
        elif modo == "AMARILLO":
            os.system("color 0E")
            memoria["last_color_mode"] = "AMARILLO"
        else:
            os.system("color 0F")
            memoria["last_color_mode"] = "NORMAL"
    except Exception:
        pass


def _beep_alarma():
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


def _linea(ancho: int = 78, char: str = "=") -> str:
    return char * ancho


def _banner(titulo: str, char: str = "=") -> str:
    ancho = 78
    linea = _linea(ancho, char)
    centro = f" {titulo} ".center(ancho, char)
    return f"{linea}\n{centro}\n{linea}"


def _edad_archivo_min(path: str):
    try:
        if not os.path.exists(path):
            return None
        mtime = os.path.getmtime(path)
        return (time.time() - mtime) / 60.0
    except Exception:
        return None


def _cabecera_informativa(hora_pc: str, hora_madrid: str, hora_senal_json: str, activo: str, precio: str, edad_min):
    ancho = 78
    izq = f"Hora PC: {hora_pc}"
    mid = f"España: {hora_madrid}"
    linea1 = (izq + " | " + mid)[:ancho]

    der = f"{activo or '-'}  {precio or ''}".strip()
    linea2 = (f"Activo/Precio: {der}")[:ancho]

    linea3 = (f"Hora señal (JSON): {hora_senal_json or '-'}")[:ancho]

    if edad_min is None:
        linea4 = "Frescura JSON: NO DISPONIBLE"
    else:
        linea4 = f"Frescura JSON: hace {edad_min:.1f} min"

    return "\n".join([
        _linea(ancho, "-"),
        linea1,
        linea2,
        linea3,
        linea4,
        _linea(ancho, "-"),
    ])


def pantalla_json_viejo(edad_min):
    ancho = 78
    lineas = []
    lineas.append(_banner("HALCÓN 5M — NO ESTÁ EMITIENDO", "="))
    lineas.append(f"España (Madrid real): {ahora_madrid_str()}")
    if edad_min is None:
        lineas.append("El archivo halcon_confirmaciones_5m.json NO existe o no se puede leer.")
    else:
        lineas.append(f"El JSON lleva sin actualizarse: {edad_min:.1f} minutos.")
    lineas.append(_linea(ancho, "-"))
    lineas.append("Esto NO es el motor. Este visual SOLO muestra lo que escriba el Halcón 5M.")
    lineas.append("Solución: arrancar el proceso del Halcón 5M o revisar qué módulo escribe ese JSON.")
    lineas.append(_linea(ancho, "="))
    return "\n".join(lineas)


def pantalla_no_operar(simbolo, hora_senal_json, precio, mensaje, detalle, edad_min):
    lineas = []
    lineas.append(_banner("MODO INFORME — NO OPERAR", "="))
    lineas.append(_cabecera_informativa(ahora_pc_str(), ahora_madrid_str(), hora_senal_json, simbolo, precio, edad_min))
    lineas.append("Estado: ESPERAR (disciplina / zona premium / sin impulsos)")
    lineas.append(_linea(78, "-"))
    lineas.append(f"Motivo:  {mensaje or '-'}")
    lineas.append(f"Detalle: {detalle or '-'}")
    lineas.append(_linea(78, "-"))
    lineas.append("Regla: si NO hay OPERAR, se espera. No se fuerza nada.")
    lineas.append(_linea(78, "="))
    return "\n".join(lineas)


def pantalla_alarma_operar(simbolo, hora_senal_json, precio, mensaje, detalle, edad_min):
    ancho = 78
    lineas = []
    lineas.append(_banner("¡¡¡  ALARMA ROJA  !!!", "#"))
    lineas.append(_banner("OPERAR — OPORTUNIDAD CONFIRMADA", "#"))
    lineas.append(_cabecera_informativa(ahora_pc_str(), ahora_madrid_str(), hora_senal_json, simbolo, precio, edad_min))
    lineas.append(_linea(ancho, "!"))
    lineas.append(">>>  OPERAR AHORA  <<<".center(ancho))
    lineas.append(_linea(ancho, "!"))
    lineas.append(f"MOTIVO:  {mensaje or '-'}")
    lineas.append(f"DETALLE: {detalle or '-'}")
    lineas.append(_linea(ancho, "#"))
    lineas.append("REGLA: SI DICE OPERAR, ES ALERTA REAL. SI NO, ESPERAR.".center(ancho))
    lineas.append(_linea(ancho, "#"))
    return "\n".join(lineas)


def pantalla_bloqueo_superior(simbolo, hora_senal_json, precio, mensaje, detalle, edad_min, superior):
    ancho = 78
    motivo_superior = superior.get("motivo", "-")
    vision_matrix = superior.get("vision_matrix", "-")
    permiso_general = superior.get("permiso_general", "-")
    bloqueo_superior = superior.get("bloqueo_superior_activo", "-")
    puede_operar = superior.get("puede_operar", "-")
    direccion_1d = superior.get("direccion_1d", "-")
    direccion_4h = superior.get("direccion_4h", "-")

    lineas = []
    lineas.append(_banner("BLOQUEO SUPERIOR ACTIVO", "="))
    lineas.append(_banner("NO OPERAR — MANDA EL FILTRO SUPERIOR", "="))
    lineas.append(_cabecera_informativa(ahora_pc_str(), ahora_madrid_str(), hora_senal_json, simbolo, precio, edad_min))
    lineas.append(f"Dirección 1D superior: {direccion_1d}")
    lineas.append(f"Dirección 4H superior: {direccion_4h}")
    lineas.append(f"Permiso general: {permiso_general}")
    lineas.append(f"Bloqueo superior activo: {bloqueo_superior}")
    lineas.append(f"Puede operar: {puede_operar}")
    lineas.append(f"Visión Matrix: {vision_matrix}")
    lineas.append(_linea(ancho, "-"))
    lineas.append(f"Motivo superior: {motivo_superior}")
    lineas.append(_linea(ancho, "-"))
    lineas.append("Lectura inferior (solo referencia):")
    lineas.append(f"Estado Halcón: {mensaje or '-'}")
    lineas.append(f"Detalle Halcón: {detalle or '-'}")
    lineas.append(_linea(ancho, "-"))
    lineas.append("Regla: aunque abajo haya señal, si arriba bloquea, NO se opera.")
    lineas.append(_linea(ancho, "="))
    return "\n".join(lineas)


def extraer_campos(data: dict):
    if not isinstance(data, dict):
        return {
            "estado": "ESPERAR",
            "simbolo": "",
            "hora_espana": "",
            "mensaje": "sin_datos",
            "detalle": "",
            "precio": ""
        }

    estado = _safe_str(data.get("estado")).strip().upper()
    simbolo = _safe_str(data.get("simbolo")).strip()
    hora_espana = _safe_str(data.get("hora_espana")).strip()
    mensaje = _safe_str(data.get("mensaje")).strip()
    detalle = _safe_str(data.get("detalle")).strip()

    precio_val = data.get("precio")
    precio = ""
    if precio_val is not None:
        try:
            precio = f"{float(precio_val):.2f}"
        except Exception:
            precio = _safe_str(precio_val)

    if estado == "OPORTUNIDAD_DE_DISPARO":
        estado_visual = "OPORTUNIDAD_DE_DISPARO"
    else:
        estado_visual = "ESPERAR"

    return {
        "estado": estado_visual,
        "simbolo": simbolo,
        "hora_espana": hora_espana,
        "mensaje": mensaje,
        "detalle": detalle,
        "precio": precio
    }


def extraer_superior(data: dict):
    if not isinstance(data, dict):
        return {
            "lectura_correcta": "NO",
            "permiso_general": "SIN DATO",
            "bloqueo_superior_activo": "NO",
            "puede_operar": "SÍ",
            "vision_matrix": "SIN LECTURA SUPERIOR",
            "motivo": "Sin lectura de matrix superior",
            "direccion_1d": "SIN DATO",
            "direccion_4h": "SIN DATO",
        }

    return {
        "lectura_correcta": _safe_str(data.get("lectura_correcta")).strip().upper() or "NO",
        "permiso_general": _safe_str(data.get("permiso_general")).strip().upper() or "SIN DATO",
        "bloqueo_superior_activo": _safe_str(data.get("bloqueo_superior_activo")).strip().upper() or "NO",
        "puede_operar": _safe_str(data.get("puede_operar")).strip().upper() or "SÍ",
        "vision_matrix": _safe_str(data.get("vision_matrix")).strip() or "SIN LECTURA SUPERIOR",
        "motivo": _safe_str(data.get("motivo")).strip() or "Sin motivo superior",
        "direccion_1d": _safe_str(data.get("direccion_1d")).strip().upper() or "SIN DATO",
        "direccion_4h": _safe_str(data.get("direccion_4h")).strip().upper() or "SIN DATO",
    }


def hay_bloqueo_superior(superior: dict) -> bool:
    if not isinstance(superior, dict):
        return False

    permiso_general = _safe_str(superior.get("permiso_general")).strip().upper()
    bloqueo_superior = _safe_str(superior.get("bloqueo_superior_activo")).strip().upper()
    puede_operar = _safe_str(superior.get("puede_operar")).strip().upper()

    if permiso_general == "BLOQUEADO":
        return True
    if bloqueo_superior in ("SI", "SÍ", "TRUE", "1"):
        return True
    if puede_operar == "NO":
        return True

    return False


def main():
    _set_console_title("SHIRLY — VISUAL HALCÓN 5M (MODO INFORME)")
    print("SHIRLY TRADING INTELLIGENCE — VISUAL HALCÓN 5M")
    print(f"Hora PC: {ahora_pc_str()}")
    print(f"España (Madrid real): {ahora_madrid_str()}")
    print(f"Leyendo: {HALCON_JSON}")
    print(f"Leyendo superior: {MATRIX_SUPERIOR_JSON}")
    print("------------------------------------------------------------")
    time.sleep(0.6)

    memoria = _cargar_memoria_visual()
    memoria["last_print_key"] = None

    while True:
        edad_min = _edad_archivo_min(HALCON_JSON)

        if edad_min is None or edad_min >= STALE_ALARM_MIN:
            _set_console_color("AMARILLO", memoria)
            _set_console_title("SHIRLY — HALCÓN PARADO / JSON VIEJO")

            print_key = f"STALE|{int(edad_min*10) if edad_min is not None else 'NONE'}"
            if memoria.get("last_print_key") != print_key:
                _clear()
                print(pantalla_json_viejo(edad_min))
                memoria["last_print_key"] = print_key
                _guardar_json(VISUAL_MEMORIA_JSON, memoria)

            time.sleep(POLL_SEC)
            continue

        data = _cargar_json(HALCON_JSON)
        campos = extraer_campos(data)

        data_superior = _cargar_json(MATRIX_SUPERIOR_JSON)
        superior = extraer_superior(data_superior)
        bloqueo_superior = hay_bloqueo_superior(superior)

        estado = campos["estado"]
        simbolo = campos["simbolo"]
        hora_espana = campos["hora_espana"]
        mensaje = campos["mensaje"]
        detalle = campos["detalle"]
        precio = campos["precio"]

        print_key = (
            f"{estado}|{simbolo}|{hora_espana}|{precio}|{mensaje}|{detalle}|"
            f"{superior.get('permiso_general')}|{superior.get('bloqueo_superior_activo')}|"
            f"{superior.get('puede_operar')}|{superior.get('motivo')}|"
            f"{int((edad_min or 0)*10)}"
        )
        beep_key = f"{estado}|{simbolo}|{hora_espana}"

        if bloqueo_superior:
            _set_console_color("AMARILLO", memoria)
            _set_console_title("SHIRLY — BLOQUEO SUPERIOR ACTIVO")
        elif estado == "OPORTUNIDAD_DE_DISPARO":
            _set_console_color("ALARMA", memoria)
            _set_console_title("SHIRLY — ALARMA ROJA (OPERAR)")
        else:
            _set_console_color("NORMAL", memoria)
            _set_console_title("SHIRLY — MODO INFORME (NO OPERAR)")

        if memoria.get("last_print_key") != print_key:
            _clear()

            if bloqueo_superior:
                print(pantalla_bloqueo_superior(
                    simbolo=simbolo,
                    hora_senal_json=hora_espana,
                    precio=precio,
                    mensaje=mensaje,
                    detalle=detalle,
                    edad_min=edad_min,
                    superior=superior
                ))
            elif estado == "OPORTUNIDAD_DE_DISPARO":
                print(pantalla_alarma_operar(simbolo, hora_espana, precio, mensaje, detalle, edad_min))
            else:
                print(pantalla_no_operar(simbolo, hora_espana, precio, mensaje, detalle, edad_min))

            memoria["last_print_key"] = print_key
            _guardar_json(VISUAL_MEMORIA_JSON, memoria)

        if not bloqueo_superior and estado == "OPORTUNIDAD_DE_DISPARO":
            if memoria.get("last_beep_key") != beep_key:
                _beep_alarma()
                memoria["last_beep_key"] = beep_key
                _guardar_json(VISUAL_MEMORIA_JSON, memoria)

            if memoria.get("last_freeze_key") != beep_key:
                memoria["last_freeze_key"] = beep_key
                _guardar_json(VISUAL_MEMORIA_JSON, memoria)
                time.sleep(FREEZE_ON_NEW_SIGNAL_SEC)

        time.sleep(POLL_SEC)


if __name__ == "__main__":
    main()