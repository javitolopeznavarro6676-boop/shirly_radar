# -*- coding: utf-8 -*-
"""
modo_cognitivo.py — Modo Cognitivo Real (mínimo y estable)
Shirly Trading Intelligence

Este módulo NO da entradas.
Interpreta el mercado y entrega decisión simple:
TORO / OSO / ESPERAR

Seguridad total:
- Si faltan datos mínimos o el formato es inválido, NO rompe.
- Devuelve ESPERAR en modo seguro.

NOVEDAD (Memoria Operativa v1):
- Anti-repetición: si el contexto no cambia, no repetimos señal/decisión.

CIRUGÍA (REBOTE v1 — sin romper arquitectura):
- Detecta INICIO de rebote (impulso contra tendencia)
- Detecta FINAL de rebote (rebote se muere)
- Detecta REANUDACIÓN de tendencia (primera señal operativa real)
- NO predice: durante rebote => ESPERAR
- Solo permite TORO/OSO cuando vuelve el impulso a favor de la tendencia
"""

# =======================================================
# Memoria Operativa (anti-repetición)
# =======================================================
try:
    from memoria_operativa import MemoriaOperativa
    _MEM = MemoriaOperativa()  # crea/usa shirly_memoria.json
except Exception:
    _MEM = None


# =======================================================
# Helpers de seguridad
# =======================================================

def _es_lista(x):
    return isinstance(x, list)

def _safe_close_list(klines_slice):
    """
    Convierte klines a lista de cierres de forma segura.
    Espera elementos tipo dict con clave "close".
    Si algo viene mal -> devuelve [].
    """
    cierres = []
    for k in klines_slice:
        try:
            cierres.append(float(k["close"]))
        except Exception:
            return []
    return cierres

def _tiene_datos_minimos(klines_4h, klines_1d, klines_1h, klines_15m):
    if not (_es_lista(klines_4h) and _es_lista(klines_1d) and _es_lista(klines_1h) and _es_lista(klines_15m)):
        return False
    if len(klines_4h) < 20:
        return False
    if len(klines_1d) < 10:
        return False
    if len(klines_1h) < 6:
        return False
    if len(klines_15m) < 6:
        return False
    return True


# =======================================================
# REBOTE — Máquina de estados (mínima, sin romper)
# =======================================================

ESTADO_REBOTE_NEUTRO = "NEUTRO"
ESTADO_REBOTE_ACTIVO = "REBOTE_ACTIVO"
ESTADO_REBOTE_DEBILITANDO = "REBOTE_DEBILITANDO"
ESTADO_REBOTE_REANUDACION = "REANUDACION_CONFIRMADA"

EVENTO_INICIO_REBOTE = "INICIO_REBOTE"
EVENTO_FIN_REBOTE = "FIN_REBOTE"
EVENTO_REANUDA_TENDENCIA = "REANUDA_TENDENCIA"

# Estado en RAM (si no existe memoria extendida, al menos no rompe)
_REBOTE_STATE_RAM = {
    "estado_rebote": ESTADO_REBOTE_NEUTRO,
    "rebote_id": 0
}

def _mem_get_estado_rebote():
    """
    Intento suave:
    - Si MemoriaOperativa tiene métodos extra (futuro), los usa.
    - Si no, usa RAM.
    """
    if _MEM is not None:
        try:
            # Si en el futuro MemoriaOperativa añade getters genéricos, aprovechamos sin romper
            if hasattr(_MEM, "get_valor"):
                estado = _MEM.get_valor("estado_rebote", ESTADO_REBOTE_NEUTRO)
                rid = _MEM.get_valor("rebote_id", 0)
                return str(estado), int(rid)
        except Exception:
            pass
    return _REBOTE_STATE_RAM["estado_rebote"], _REBOTE_STATE_RAM["rebote_id"]

def _mem_set_estado_rebote(estado, rebote_id):
    if _MEM is not None:
        try:
            if hasattr(_MEM, "set_valor"):
                _MEM.set_valor("estado_rebote", str(estado))
                _MEM.set_valor("rebote_id", int(rebote_id))
                return
        except Exception:
            pass
    _REBOTE_STATE_RAM["estado_rebote"] = str(estado)
    _REBOTE_STATE_RAM["rebote_id"] = int(rebote_id)

def _rebote_logic(fase, intencion):
    """
    Entrada:
      - fase: TENDENCIA_ALCISTA / TENDENCIA_BAJISTA / RANGO / NO_OPERABLE
      - intencion: IMPULSO_ALCISTA / IMPULSO_BAJISTA / RUIDO

    Salida:
      - estado_rebote
      - evento_rebote (o "")
      - rebote_id
    """
    estado_prev, rebote_id = _mem_get_estado_rebote()
    evento = ""

    # En rango o no operable: rebote no manda => reset suave
    if fase in ("RANGO", "NO_OPERABLE"):
        if estado_prev != ESTADO_REBOTE_NEUTRO:
            _mem_set_estado_rebote(ESTADO_REBOTE_NEUTRO, rebote_id)
        return ESTADO_REBOTE_NEUTRO, "", rebote_id

    # Detectar rebote contra tendencia
    rebote_contra_oso = (fase == "TENDENCIA_BAJISTA" and intencion == "IMPULSO_ALCISTA")
    rebote_contra_toro = (fase == "TENDENCIA_ALCISTA" and intencion == "IMPULSO_BAJISTA")
    hay_rebote = rebote_contra_oso or rebote_contra_toro

    # Detectar reanudación (impulso vuelve a favor de tendencia)
    reanuda_oso = (fase == "TENDENCIA_BAJISTA" and intencion == "IMPULSO_BAJISTA")
    reanuda_toro = (fase == "TENDENCIA_ALCISTA" and intencion == "IMPULSO_ALCISTA")
    reanuda = reanuda_oso or reanuda_toro

    # 1) Si aparece rebote y antes estábamos neutro => inicio rebote
    if hay_rebote and estado_prev == ESTADO_REBOTE_NEUTRO:
        rebote_id += 1
        estado = ESTADO_REBOTE_ACTIVO
        evento = EVENTO_INICIO_REBOTE
        _mem_set_estado_rebote(estado, rebote_id)
        return estado, evento, rebote_id

    # 2) Si estamos en rebote activo y se convierte en ruido => debilitando
    if estado_prev == ESTADO_REBOTE_ACTIVO and intencion == "RUIDO":
        estado = ESTADO_REBOTE_DEBILITANDO
        _mem_set_estado_rebote(estado, rebote_id)
        return estado, "", rebote_id

    # 3) Si estamos en rebote (activo o debilitando) y vuelve el impulso a favor => reanudación confirmada
    if estado_prev in (ESTADO_REBOTE_ACTIVO, ESTADO_REBOTE_DEBILITANDO) and reanuda:
        estado = ESTADO_REBOTE_REANUDACION
        evento = EVENTO_REANUDA_TENDENCIA
        _mem_set_estado_rebote(estado, rebote_id)
        return estado, evento, rebote_id

    # 4) Si estamos debilitando y deja de haber rebote (ya no es contra tendencia) => fin rebote (sin reanuda todavía)
    if estado_prev == ESTADO_REBOTE_DEBILITANDO and (not hay_rebote) and (not reanuda):
        estado = ESTADO_REBOTE_NEUTRO
        evento = EVENTO_FIN_REBOTE
        _mem_set_estado_rebote(estado, rebote_id)
        return estado, evento, rebote_id

    # 5) Si está en reanudación confirmada, al siguiente ciclo volvemos a neutro (ya “corre” la tendencia)
    if estado_prev == ESTADO_REBOTE_REANUDACION:
        # Si el impulso sigue a favor, ya no hace falta mantener el estado especial
        if reanuda:
            estado = ESTADO_REBOTE_NEUTRO
            _mem_set_estado_rebote(estado, rebote_id)
            return estado, "", rebote_id
        # Si vuelve ruido, también resetea
        if intencion == "RUIDO":
            estado = ESTADO_REBOTE_NEUTRO
            _mem_set_estado_rebote(estado, rebote_id)
            return estado, "", rebote_id

    # 6) Si sigue rebote, mantenemos estado
    if hay_rebote and estado_prev in (ESTADO_REBOTE_ACTIVO, ESTADO_REBOTE_DEBILITANDO):
        # Si vuelve impulso contra tendencia, si estaba debilitando vuelve a activo
        if estado_prev == ESTADO_REBOTE_DEBILITANDO and intencion != "RUIDO":
            estado = ESTADO_REBOTE_ACTIVO
            _mem_set_estado_rebote(estado, rebote_id)
            return estado, "", rebote_id
        return estado_prev, "", rebote_id

    # Por defecto: no cambia nada
    return estado_prev, "", rebote_id


# =======================================================
# 1) Contexto global (fase principal)
# =======================================================

def clasificar_fase_global(klines_4h, klines_1d):
    """
    Determina la fase principal del mercado en base a pendiente de cierres.
    """
    if len(klines_4h) < 20 or len(klines_1d) < 10:
        return "NO_OPERABLE"

    cierres_4h = _safe_close_list(klines_4h[-20:])
    cierres_1d = _safe_close_list(klines_1d[-10:])

    if len(cierres_4h) < 20 or len(cierres_1d) < 10:
        return "NO_OPERABLE"

    pendiente_4h = cierres_4h[-1] - cierres_4h[0]
    pendiente_1d = cierres_1d[-1] - cierres_1d[0]

    if pendiente_4h > 0 and pendiente_1d > 0:
        return "TENDENCIA_ALCISTA"

    if pendiente_4h < 0 and pendiente_1d < 0:
        return "TENDENCIA_BAJISTA"

    return "RANGO"


# =======================================================
# 2) Clima inmediato (intención)
# =======================================================

def clasificar_intencion(klines_1h, klines_15m):
    """
    Impulso vs ruido. Nunca debe romper.
    """
    if len(klines_1h) < 6 or len(klines_15m) < 6:
        return "RUIDO"

    cierres_1h = _safe_close_list(klines_1h[-6:])
    cierres_15 = _safe_close_list(klines_15m[-6:])

    # Seguridad extra: si algo vino mal
    if len(cierres_1h) < 2 or len(cierres_15) < 2:
        return "RUIDO"

    velas_1h = cierres_1h[-1] - cierres_1h[0]
    velas_15 = cierres_15[-1] - cierres_15[0]

    # Si 15m es muy pequeño comparado con 1h -> ruido
    if abs(velas_15) < abs(velas_1h) * 0.25:
        return "RUIDO"

    if velas_15 > 0:
        return "IMPULSO_ALCISTA"

    if velas_15 < 0:
        return "IMPULSO_BAJISTA"

    return "RUIDO"


# =======================================================
# 3) Operabilidad base
# =======================================================

def decision_operativa(fase, intencion):
    """
    Devuelve operabilidad (lógica base).
    """
    if fase == "RANGO":
        return "NO_OPERABLE"

    if fase == "TENDENCIA_ALCISTA" and intencion == "IMPULSO_ALCISTA":
        return "OPERABLE_FAVOR_TENDENCIA"

    if fase == "TENDENCIA_BAJISTA" and intencion == "IMPULSO_BAJISTA":
        return "OPERABLE_FAVOR_TENDENCIA"

    if isinstance(intencion, str) and intencion.startswith("IMPULSO"):
        return "ESPERAR_CONFIRMACION"

    return "NO_OPERABLE"


# =======================================================
# 4) Decisión simple final (con regla rebote)
# =======================================================

def decision_cognitiva(fase, intencion, operabilidad, estado_rebote):
    """
    Entrega TORO / OSO / ESPERAR (simple y estable).
    Regla nueva:
      - Si hay rebote activo o debilitando -> ESPERAR
      - Solo permitimos TORO/OSO cuando reanuda tendencia (o rebote neutro)
    """
    # Si rebote está activo, NO damos señal operativa
    if estado_rebote in (ESTADO_REBOTE_ACTIVO, ESTADO_REBOTE_DEBILITANDO):
        return "ESPERAR"

    if operabilidad == "NO_OPERABLE":
        return "ESPERAR"

    if fase == "TENDENCIA_BAJISTA":
        if intencion == "IMPULSO_BAJISTA":
            return "OSO"
        return "ESPERAR"

    if fase == "TENDENCIA_ALCISTA":
        if intencion == "IMPULSO_ALCISTA":
            return "TORO"
        return "ESPERAR"

    return "ESPERAR"


# =======================================================
# API final para el motor
# =======================================================

def evaluar_contexto(klines_4h, klines_1d, klines_1h, klines_15m):
    """
    Devuelve dict estable:
    fase, intencion, operabilidad, decision
    + flags de memoria para evitar repetición
    + rebote: estado_rebote, evento_rebote, rebote_id
    """
    if not _tiene_datos_minimos(klines_4h, klines_1d, klines_1h, klines_15m):
        salida = {
            "fase": "NO_OPERABLE",
            "intencion": "RUIDO",
            "operabilidad": "NO_OPERABLE",
            "decision": "ESPERAR",
            "nota": "Faltan datos mínimos o formato inválido: modo seguro.",
            "estado_rebote": ESTADO_REBOTE_NEUTRO,
            "evento_rebote": "",
            "rebote_id": 0
        }
        # Memoria: registramos que estamos en modo seguro para no spamear
        if _MEM is not None:
            try:
                huella = _MEM.crear_huella(salida["decision"], salida["fase"], salida["intencion"])
                if not _MEM.ya_emitida("MODO_COGNITIVO", huella):
                    _MEM.registrar_senal("MODO_COGNITIVO", huella)
                    salida["memoria_emitir"] = True
                else:
                    salida["memoria_emitir"] = False
            except Exception:
                salida["memoria_emitir"] = True
        else:
            salida["memoria_emitir"] = True
        return salida

    fase = clasificar_fase_global(klines_4h, klines_1d)
    intencion = clasificar_intencion(klines_1h, klines_15m)
    operabilidad = decision_operativa(fase, intencion)

    # ---------------------------
    # REBOTE: estado + evento
    # ---------------------------
    estado_rebote, evento_rebote, rebote_id = _rebote_logic(fase, intencion)

    # Decisión final con regla rebote
    decision = decision_cognitiva(fase, intencion, operabilidad, estado_rebote)

    salida = {
        "fase": fase,
        "intencion": intencion,
        "operabilidad": operabilidad,
        "decision": decision,
        "estado_rebote": estado_rebote,
        "evento_rebote": evento_rebote,
        "rebote_id": rebote_id
    }

    # ---------------------------
    # Memoria anti-repetición
    # (con excepción: eventos rebote se emiten una vez)
    # ---------------------------
    if _MEM is not None:
        try:
            # Huella mínima base (tu lógica original)
            huella = _MEM.crear_huella(decision, fase, intencion)

            # Si hay evento de rebote, forzamos emisión UNA VEZ con huella propia
            if evento_rebote:
                huella_evento = _MEM.crear_huella("EVENTO_REBOTE", evento_rebote, str(rebote_id))
                if _MEM.ya_emitida("MODO_COGNITIVO_REBOTE", huella_evento):
                    # Evento ya dicho -> no forzar
                    # Pero mantenemos el anti-repetición normal
                    if _MEM.ya_emitida("MODO_COGNITIVO", huella):
                        salida["memoria_emitir"] = False
                    else:
                        _MEM.registrar_senal("MODO_COGNITIVO", huella)
                        salida["memoria_emitir"] = True
                else:
                    _MEM.registrar_senal("MODO_COGNITIVO_REBOTE", huella_evento)
                    # Emitimos sí o sí para que el detector de historia hable
                    salida["memoria_emitir"] = True
            else:
                # Lógica original: si ya dijimos exactamente lo mismo -> no emitir
                if _MEM.ya_emitida("MODO_COGNITIVO", huella):
                    salida["memoria_emitir"] = False
                else:
                    _MEM.registrar_senal("MODO_COGNITIVO", huella)
                    salida["memoria_emitir"] = True

            salida["memoria_huella"] = huella
        except Exception:
            # Si falla la memoria, no rompemos nada: permitimos emitir
            salida["memoria_emitir"] = True
            salida["memoria_huella"] = ""
    else:
        salida["memoria_emitir"] = True
        salida["memoria_huella"] = ""

    return salida