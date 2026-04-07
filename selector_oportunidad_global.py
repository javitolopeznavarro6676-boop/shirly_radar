# -*- coding: utf-8 -*-
"""
selector_oportunidad_global.py — SHIRLY TRADING INTELLIGENCE

Lee la memoria del sistema y decide cuál activo está realmente vivo.
Emite UNA sola oportunidad global sin repetir señales.
+ SONIDO LOCAL (Windows) cuando hay OPORTUNIDAD DETECTADA.
NO modifica el motor existente.

EXTENSIONES (LAB, sin operar):
- modulo_accion       -> imprime PLAN OPERATIVO (modo niño) al detectar oportunidad
- modulo_chispas      -> imprime CHISPA DETECTADA (LAB) cuando hay cambio de estado
- modulo_dia_operable -> imprime DÍA NO OPERABLE (LAB) si el mercado está MUERTO o en RUIDO
- modulo_estado_mercado -> imprime ESTADO LAB (LAB) sin tocar decisiones
"""

import json
import time
import os
from datetime import datetime

# -----------------------------
# Sonido (Windows). Si falla, no rompe nada.
# -----------------------------
try:
    import winsound
except Exception:
    winsound = None

# -----------------------------
# Módulo nuevo (acción). Si falla, NO rompe nada.
# -----------------------------
try:
    import modulo_accion
except Exception:
    modulo_accion = None

# -----------------------------
# Módulo nuevo (chispas laboratorio). Si falla, NO rompe nada.
# -----------------------------
try:
    import modulo_chispas
except Exception:
    modulo_chispas = None

# -----------------------------
# Módulo nuevo (día operable laboratorio). Si falla, NO rompe nada.
# -----------------------------
try:
    import modulo_dia_operable
except Exception:
    modulo_dia_operable = None

# -----------------------------
# Módulo nuevo (estado mercado LAB). Si falla, NO rompe nada.
# -----------------------------
try:
    import modulo_estado_mercado
except Exception:
    modulo_estado_mercado = None

MEMORIA_PATH = "shirly_memoria.json"
CICLO_MACRO_PATH = "ciclo_macro.json"

POLL_SEC = 2
VENTANA_VIVO = 600
COOLDOWN_GLOBAL = 1800

# Cooldowns locales (RAM) para no spamear avisos LAB
_CHISPAS_COOLDOWN_SEC = 90
_ULTIMA_CHISPA_TS = 0

_DIA_COOLDOWN_SEC = 120
_ULTIMO_DIA_TS = 0
_ULTIMA_RAZON_DIA = None

# Estado mercado (LAB) — cooldown para no spamear
_ESTADO_MERCADO_COOLDOWN_SEC = 120
_ULTIMO_ESTADO_MERCADO_TS = 0


# -------------------------------------------------
# UTILIDADES
# -------------------------------------------------
def ahora():
    return int(time.time())


def fecha():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def sonar_alerta():
    """
    Alarma corta y clara.
    - En Windows: beep con winsound.
    - Si no hay winsound: beep ASCII (puede no sonar según terminal).
    """
    try:
        if winsound:
            winsound.Beep(950, 180)
            time.sleep(0.05)
            winsound.Beep(1150, 220)
            time.sleep(0.05)
            winsound.Beep(1350, 260)
        else:
            print("\a", end="", flush=True)
    except Exception:
        pass


def cargar_memoria():
    if not os.path.exists(MEMORIA_PATH):
        return {}

    for _ in range(5):
        try:
            with open(MEMORIA_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            time.sleep(0.2)
    return {}


def guardar_memoria(data):
    tmp = MEMORIA_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, MEMORIA_PATH)


def cargar_ciclo_macro():
    """
    Lee ciclo_macro.json (si existe) y devuelve (sesgo_base, fase_ciclo).
    SOLO lectura + visualización. Si falla, no rompe nada.
    """
    sesgo = "DESCONOCIDO"
    fase = "DESCONOCIDA"

    try:
        if not os.path.exists(CICLO_MACRO_PATH):
            return sesgo, fase

        for _ in range(5):
            try:
                with open(CICLO_MACRO_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)

                if isinstance(data, dict):
                    # Admitimos variantes de nombre por seguridad
                    sesgo = (
                        data.get("sesgo_base")
                        or data.get("sesgo")
                        or data.get("SESgo")
                        or sesgo
                    )
                    fase = (
                        data.get("fase_ciclo")
                        or data.get("fase")
                        or data.get("FASE")
                        or fase
                    )
                break
            except Exception:
                time.sleep(0.2)

    except Exception:
        pass

    # Normalizamos a texto simple
    try:
        sesgo = str(sesgo).strip()
    except Exception:
        sesgo = "DESCONOCIDO"

    try:
        fase = str(fase).strip()
    except Exception:
        fase = "DESCONOCIDA"

    return sesgo, fase


def es_simbolo(k):
    return not k.startswith("_")


def _extraer_contexto(memoria, simbolo):
    """
    Saca contexto opcional desde la memoria del símbolo, SIN asumir que exista.
    Si no hay claves, devuelve {}.
    """
    try:
        estado = memoria.get(simbolo, {})
        if not isinstance(estado, dict):
            return {}

        ctx = {}

        if "sesion" in estado:
            ctx["sesion"] = estado.get("sesion")
        if "rango" in estado:
            ctx["rango"] = estado.get("rango")
        if "hod" in estado:
            ctx["hod"] = estado.get("hod")
        if "lod" in estado:
            ctx["lod"] = estado.get("lod")
        if "zona_rango" in estado:
            ctx["zona_rango"] = estado.get("zona_rango")

        if "nota" in estado:
            ctx["nota"] = estado.get("nota")

        return ctx
    except Exception:
        return {}


def _extraer_precio_actual(memoria, simbolo):
    """
    Intenta sacar el precio actual del símbolo desde la memoria.
    No asume nombres fijos. Si no existe, devuelve None.
    """
    try:
        estado = memoria.get(simbolo, {})
        if not isinstance(estado, dict):
            return None

        for k in ("precio_actual", "precio", "price", "last_price", "ultimo_precio", "close"):
            if k in estado:
                try:
                    return float(estado.get(k))
                except Exception:
                    pass

        return None
    except Exception:
        return None


def _extraer_historial(memoria, simbolo):
    """
    Si el cerebro guarda historial (opcional), lo extraemos.
    Si no existe, devolvemos listas vacías.
    """
    try:
        estado = memoria.get(simbolo, {})
        if not isinstance(estado, dict):
            return [], []

        precios = estado.get("historial_precios") or estado.get("hist_precios") or []
        tiempos = estado.get("historial_ts") or estado.get("hist_ts") or []

        if not isinstance(precios, list) or not isinstance(tiempos, list):
            return [], []

        p_ok = []
        t_ok = []
        for i in range(min(len(precios), len(tiempos))):
            try:
                p_ok.append(float(precios[i]))
                t_ok.append(float(tiempos[i]))
            except Exception:
                continue

        return p_ok, t_ok
    except Exception:
        return [], []


def _imprimir_chispa(simbolo, info):
    try:
        print("")
        print("~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")
        print("CHISPA DETECTADA (LAB)")
        print("ACTIVO :", simbolo)
        print("NIVEL  :", info.get("nivel", ""))
        print("TIPO   :", info.get("etiqueta", ""))
        print("MENSAJE:", info.get("mensaje", ""))
        print("HORA   :", fecha())
        print("~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")
        print("")
    except Exception:
        pass


def _imprimir_dia_no_operable(simbolo, res):
    try:
        print("")
        print("#####################################")
        print("DÍA NO OPERABLE (LAB)")
        print("ACTIVO :", simbolo)
        print("TIPO   :", res.get("razon", ""))
        print("MENSAJE:", res.get("mensaje", ""))
        print("HORA   :", fecha())
        print("#####################################")
        print("")
    except Exception:
        pass


def _encontrar_simbolo_btc(memoria):
    for candidato in ("BTCUSDT", "BTCUSDC"):
        if isinstance(memoria.get(candidato), dict):
            return candidato
    return None


# -------------------------------------------------
# DETECTAR ACTIVO VIVO
# -------------------------------------------------
def evaluar_simbolo(nombre, estado):
    ts = estado.get("ts_evento", 0)
    if not isinstance(ts, int):
        try:
            ts = int(ts)
        except Exception:
            ts = 0

    if ts <= 0:
        return None

    if ahora() - ts > VENTANA_VIVO:
        return None

    evento = estado.get("evento", "")
    orden = estado.get("orden_final", "")

    if evento == "REANUDA_TENDENCIA" and orden in ("TORO", "OSO"):
        return (100, nombre, orden, evento)

    if evento == "INICIO_REBOTE" and orden in ("TORO", "OSO"):
        return (60, nombre, orden, evento)

    if orden in ("TORO", "OSO"):
        return (20, nombre, orden, evento)

    return None


def elegir_oportunidad(memoria):
    mejor = None

    for k, v in memoria.items():
        if not es_simbolo(k):
            continue
        if not isinstance(v, dict):
            continue

        res = evaluar_simbolo(k, v)
        if not res:
            continue

        if mejor is None or res[0] > mejor[0]:
            mejor = res

    return mejor


# -------------------------------------------------
# EMISIÓN
# -------------------------------------------------
def emitir(memoria, oportunidad):
    _, simbolo, orden, evento = oportunidad

    gid = f"{simbolo}_{orden}_{ahora()}"

    sonar_alerta()

    print("")
    print("=====================================")
    print("OPORTUNIDAD DETECTADA")
    print("ACTIVO :", simbolo)
    print("ORDEN  :", orden)
    print("EVENTO :", evento)
    print("HORA   :", fecha())
    print("=====================================")
    print("")

    # PLAN OPERATIVO (si existe modulo_accion)
    try:
        if modulo_accion is not None:
            contexto = _extraer_contexto(memoria, simbolo)
            plan = modulo_accion.generar_plan_operativo(simbolo, orden, evento, contexto)
            print(plan)
            print("")
    except Exception:
        pass

    if "_global" not in memoria:
        memoria["_global"] = {}

    memoria["_global"]["ultima_id"] = gid
    memoria["_global"]["ultima_ts"] = ahora()

    if simbolo not in memoria or not isinstance(memoria[simbolo], dict):
        memoria[simbolo] = {}

    memoria[simbolo]["global_consumido"] = gid
    memoria[simbolo]["global_ts"] = ahora()

    guardar_memoria(memoria)


# -------------------------------------------------
# LOOP PRINCIPAL
# -------------------------------------------------
def main():
    global _ULTIMA_CHISPA_TS, _ULTIMO_DIA_TS, _ULTIMA_RAZON_DIA
    global _ULTIMO_ESTADO_MERCADO_TS

    print("Selector global iniciado...")

    # -------------------------------------------------
    # 0) CONTEXTO MACRO (SOLO LECTURA + VISUALIZACIÓN)
    # -------------------------------------------------
    sesgo_macro, fase_macro = cargar_ciclo_macro()
    print(f"SESgo MACRO ACTIVO: {sesgo_macro}")
    print(f"FASE: {fase_macro}")
    print("")

    print("Esperando oportunidad real del mercado...\n")

    while True:
        memoria = cargar_memoria()
        if not memoria:
            time.sleep(POLL_SEC)
            continue

        # -------------------------------------------------
        # 0.5) ESTADO MERCADO (LAB) — SOLO IMPRIME, NO TOCA DECISIONES
        # -------------------------------------------------
        try:
            if modulo_estado_mercado is not None:
                if (ahora() - _ULTIMO_ESTADO_MERCADO_TS) >= _ESTADO_MERCADO_COOLDOWN_SEC:
                    _ULTIMO_ESTADO_MERCADO_TS = ahora()
                    # El módulo ya imprime por sí mismo. Aquí solo lo llamamos.
                    modulo_estado_mercado.evaluar_estado_mercado()
                    print("")
        except Exception:
            pass

        # -------------------------------------------------
        # 1) DÍA OPERABLE (LAB) — solo imprime si NO operable
        # -------------------------------------------------
        try:
            if modulo_dia_operable is not None:
                simbolo_btc = _encontrar_simbolo_btc(memoria)
                if simbolo_btc:
                    if (ahora() - _ULTIMO_DIA_TS) >= _DIA_COOLDOWN_SEC:
                        precio = _extraer_precio_actual(memoria, simbolo_btc)
                        hist_p, hist_t = _extraer_historial(memoria, simbolo_btc)

                        if precio is not None:
                            res = modulo_dia_operable.evaluar_dia_operable(
                                simbolo_btc,
                                precio,
                                historial_precios=hist_p,
                                historial_segundos=hist_t,
                            )
                            if isinstance(res, dict):
                                razon = res.get("razon")
                                operable = res.get("operable", True)

                                # Solo imprimimos si NO operable, y si cambió la razón o pasó cooldown
                                if operable is False:
                                    if (_ULTIMA_RAZON_DIA != razon) or ((ahora() - _ULTIMO_DIA_TS) >= _DIA_COOLDOWN_SEC):
                                        _ULTIMO_DIA_TS = ahora()
                                        _ULTIMA_RAZON_DIA = razon
                                        _imprimir_dia_no_operable(simbolo_btc, res)
                                else:
                                    # Si vuelve a OK, reseteamos (sin imprimir)
                                    _ULTIMA_RAZON_DIA = "OK"
                                    _ULTIMO_DIA_TS = ahora()
        except Exception:
            pass

        # -------------------------------------------------
        # 2) CHISPAS (LAB) — sin tocar decisiones del selector
        # -------------------------------------------------
        try:
            if modulo_chispas is not None:
                simbolo_btc = _encontrar_simbolo_btc(memoria)
                if simbolo_btc:
                    if (ahora() - _ULTIMA_CHISPA_TS) >= _CHISPAS_COOLDOWN_SEC:
                        precio = _extraer_precio_actual(memoria, simbolo_btc)
                        if precio is not None:
                            ctx = _extraer_contexto(memoria, simbolo_btc)
                            hist_p, hist_t = _extraer_historial(memoria, simbolo_btc)

                            info = modulo_chispas.detectar_chispas(
                                simbolo_btc,
                                precio,
                                contexto=ctx,
                                historial_precios=hist_p,
                                historial_segundos=hist_t,
                            )
                            if isinstance(info, dict) and info.get("chispa") is True:
                                _ULTIMA_CHISPA_TS = ahora()
                                _imprimir_chispa(simbolo_btc, info)
        except Exception:
            pass

        # -------------------------------------------------
        # 3) Lógica original del selector (NO TOCAR)
        # -------------------------------------------------
        ultima_ts = memoria.get("_global", {}).get("ultima_ts", 0)
        try:
            ultima_ts = int(ultima_ts)
        except Exception:
            ultima_ts = 0

        if ultima_ts and (ahora() - ultima_ts) < COOLDOWN_GLOBAL:
            time.sleep(POLL_SEC)
            continue

        oportunidad = elegir_oportunidad(memoria)
        if oportunidad:
            emitir(memoria, oportunidad)

        time.sleep(POLL_SEC)


if __name__ == "__main__":
    main()