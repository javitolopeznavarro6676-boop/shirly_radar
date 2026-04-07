# -*- coding: utf-8 -*-
"""
MODULO SCALPING INTELIGENTE — SHIRLY TRADING INTELLIGENCE
ARQUITECTURA OFICIAL: LOBO + HALCÓN + RATÓN

OBJETIVO:
- Leer eventos detectados por LOBO desde lobo_eventos.json
- Leer contexto superior desde matrix_superior_estado.json
- Aplicar lógica cognitiva oficial:
    * MODO OSO  -> dejar subir -> vigilar -> preparar disparo -> disparo confirmado
    * MODO TORO -> dejar bajar -> vigilar -> preparar disparo -> disparo confirmado
- Aplicar regla maestra de los 3 pisos:
    * Piso 3 = zona alta / premium
    * Piso 2 = zona media / cobro seguro
    * Piso 1 = zona baja / descuento
- REGLA FIJA:
    * Cortos: solo del piso 3 al piso 2
    * Largos: solo del piso 1 al piso 2
    * Prohibido buscar extremos completos
    * Prohibido 3 -> 1
    * Prohibido 1 -> 3
- Guardar salida oficial en scalping_estado.json
"""

import os
import json
import time
from datetime import datetime

ARCHIVO_LOBO = "lobo_eventos.json"
ARCHIVO_MATRIX = "matrix_superior_estado.json"
ARCHIVO_SALIDA = "scalping_estado.json"

CADA_SEGUNDOS = 10


# ============================================================
# UTILIDADES
# ============================================================

def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def limpiar():
    os.system("cls" if os.name == "nt" else "clear")


def leer_json_si_existe(ruta):
    if not os.path.exists(ruta):
        return None
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def guardar_json(ruta, data):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def a_float(valor, por_defecto=0.0):
    try:
        return float(valor)
    except Exception:
        return por_defecto


# ============================================================
# MATRIX / CONTEXTO SUPERIOR
# ============================================================

def extraer_favor_matrix(data_matrix):
    if not data_matrix:
        return "SIN DATOS"

    textos = []

    if isinstance(data_matrix, dict):
        for v in data_matrix.values():
            if isinstance(v, str):
                textos.append(v.upper())
            elif isinstance(v, dict):
                for sub_v in v.values():
                    if isinstance(sub_v, str):
                        textos.append(sub_v.upper())

    texto_total = " | ".join(textos)

    if "FAVOR OSO" in texto_total:
        return "FAVOR OSO"

    if "FAVOR TORO" in texto_total:
        return "FAVOR TORO"

    if "OSO" in texto_total and "TORO" not in texto_total:
        return "FAVOR OSO"

    if "TORO" in texto_total and "OSO" not in texto_total:
        return "FAVOR TORO"

    return "RANGO"


# ============================================================
# LOBO — DETECCIÓN
# ============================================================

def normalizar_evento(evento):
    return {
        "symbol": str(evento.get("symbol", "")).upper().strip(),
        "tipo": str(evento.get("tipo", "")).upper().strip(),
        "direccion": str(evento.get("direccion", "")).upper().strip(),
        "tendencia": str(evento.get("tendencia", "DESCONOCIDO")).upper().strip(),
        "precio": evento.get("precio"),
        "pct": a_float(evento.get("pct", 0)),
        "hora_pc": evento.get("hora_pc", ahora())
    }


def es_evento_valido(evento):
    tipo = evento["tipo"]
    pct = abs(evento["pct"])

    if tipo == "BTC":
        return pct >= 2.0

    if tipo == "ALT":
        return pct >= 4.0

    return pct >= 4.0


def cargar_eventos_lobo():
    data = leer_json_si_existe(ARCHIVO_LOBO)

    if not data:
        return [], []

    eventos = [normalizar_evento(e) for e in data.get("eventos", [])]
    validos = [e for e in eventos if es_evento_valido(e)]

    return eventos, validos


# ============================================================
# FILOSOFÍA DE LOS 3 PISOS
# ============================================================

def calcular_piso_operativo(evento, favor_matrix):
    """
    Esta clasificación no busca extremo perfecto.
    Interpreta el % de desplazamiento como aproximación de posición
    dentro del recorrido útil del impulso detectado por LOBO.

    Para OSO:
    - subida contra contexto -> cuanto más sube, más cerca del piso 3
    Para TORO:
    - bajada contra contexto -> cuanto más cae, más cerca del piso 1
    """

    pct = abs(evento["pct"])
    direccion = evento["direccion"]

    if favor_matrix == "FAVOR OSO":
        if direccion != "SUBIDA":
            return {
                "piso_actual": "FUERA DE ESCENARIO",
                "zona_operativa": "NO APLICA",
                "recorrido_objetivo": "NINGUNO",
                "permite_trade": False,
                "frase_pisos": "No se abre corto porque ya cae a favor del contexto."
            }

        if pct >= 8.0:
            return {
                "piso_actual": "PISO 3",
                "zona_operativa": "ZONA ALTA / PREMIUM",
                "recorrido_objetivo": "PISO 3 -> PISO 2",
                "permite_trade": True,
                "frase_pisos": "Corto permitido solo del piso 3 al piso 2."
            }

        if pct >= 5.5:
            return {
                "piso_actual": "TRANSICIÓN 2-3",
                "zona_operativa": "ZONA DE PREPARACIÓN",
                "recorrido_objetivo": "AÚN NO COMPLETO",
                "permite_trade": False,
                "frase_pisos": "Aún puede subir más antes de dar corto seguro."
            }

        if pct >= 4.0:
            return {
                "piso_actual": "PISO 2",
                "zona_operativa": "ZONA MEDIA",
                "recorrido_objetivo": "NO INTERESA ABRIR EN MITAD",
                "permite_trade": False,
                "frase_pisos": "Prohibido abrir corto en mitad del recorrido."
            }

        return {
            "piso_actual": "PISO 1",
            "zona_operativa": "ZONA BAJA",
            "recorrido_objetivo": "NO APLICA",
            "permite_trade": False,
            "frase_pisos": "Demasiado abajo para pensar en corto seguro."
        }

    if favor_matrix == "FAVOR TORO":
        if direccion != "BAJADA":
            return {
                "piso_actual": "FUERA DE ESCENARIO",
                "zona_operativa": "NO APLICA",
                "recorrido_objetivo": "NINGUNO",
                "permite_trade": False,
                "frase_pisos": "No se abre largo porque ya sube a favor del contexto."
            }

        if pct >= 8.0:
            return {
                "piso_actual": "PISO 1",
                "zona_operativa": "ZONA BAJA / DESCUENTO",
                "recorrido_objetivo": "PISO 1 -> PISO 2",
                "permite_trade": True,
                "frase_pisos": "Largo permitido solo del piso 1 al piso 2."
            }

        if pct >= 5.5:
            return {
                "piso_actual": "TRANSICIÓN 1-2",
                "zona_operativa": "ZONA DE PREPARACIÓN",
                "recorrido_objetivo": "AÚN NO COMPLETO",
                "permite_trade": False,
                "frase_pisos": "Aún puede bajar más antes de dar largo seguro."
            }

        if pct >= 4.0:
            return {
                "piso_actual": "PISO 2",
                "zona_operativa": "ZONA MEDIA",
                "recorrido_objetivo": "NO INTERESA ABRIR EN MITAD",
                "permite_trade": False,
                "frase_pisos": "Prohibido abrir largo en mitad del recorrido."
            }

        return {
            "piso_actual": "PISO 3",
            "zona_operativa": "ZONA ALTA",
            "recorrido_objetivo": "NO APLICA",
            "permite_trade": False,
            "frase_pisos": "Demasiado arriba para pensar en largo seguro."
        }

    return {
        "piso_actual": "SIN CONTEXTO",
        "zona_operativa": "NO APLICA",
        "recorrido_objetivo": "NINGUNO",
        "permite_trade": False,
        "frase_pisos": "Sin contexto claro no hay operativa."
    }


# ============================================================
# HALCÓN — AUTORIZACIÓN
# ============================================================

def evaluar_halcon(evento, favor_matrix):
    symbol = evento["symbol"]
    tipo = evento["tipo"]
    direccion = evento["direccion"]
    pct = abs(evento["pct"])

    pisos = calcular_piso_operativo(evento, favor_matrix)

    estado_halcon = "SIN ESCENARIO"
    accion_halcon = "ESPERAR"
    razon_halcon = "Sin condiciones claras."
    confirmacion = False

    if favor_matrix == "FAVOR OSO":
        if direccion != "SUBIDA":
            estado_halcon = "NO PERSEGUIR CAÍDA"
            accion_halcon = "ESPERAR"
            razon_halcon = f"{symbol} ya cae a favor del contexto OSO. No perseguir."
        else:
            if pct >= 8.0:
                estado_halcon = "DISPARO CONFIRMADO"
                accion_halcon = "AUTORIZAR CORTO 3->2"
                razon_halcon = f"{symbol} está en zona premium contra contexto OSO. Ya no buscamos más arriba."
                confirmacion = True
            elif pct >= 5.5:
                estado_halcon = "PREPARAR DISPARO"
                accion_halcon = "VIGILAR RECHAZO ARRIBA"
                razon_halcon = f"{symbol} entra en zona de preparación. Puede faltarle una última subida."
            elif pct >= 4.0:
                estado_halcon = "DEJAR SUBIR"
                accion_halcon = "VIGILAR"
                razon_halcon = f"{symbol} sube contra contexto OSO, pero aún está demasiado en mitad."
            else:
                estado_halcon = "SIN INTERÉS"
                accion_halcon = "ESPERAR"
                razon_halcon = f"{symbol} todavía no ha hecho un desplazamiento útil para corto."

    elif favor_matrix == "FAVOR TORO":
        if direccion != "BAJADA":
            estado_halcon = "NO PERSEGUIR SUBIDA"
            accion_halcon = "ESPERAR"
            razon_halcon = f"{symbol} ya sube a favor del contexto TORO. No perseguir."
        else:
            if pct >= 8.0:
                estado_halcon = "DISPARO CONFIRMADO"
                accion_halcon = "AUTORIZAR LARGO 1->2"
                razon_halcon = f"{symbol} está en zona descuento contra contexto TORO. Ya no buscamos más abajo."
                confirmacion = True
            elif pct >= 5.5:
                estado_halcon = "PREPARAR DISPARO"
                accion_halcon = "VIGILAR REBOTE ABAJO"
                razon_halcon = f"{symbol} entra en zona de preparación. Puede faltarle una última bajada."
            elif pct >= 4.0:
                estado_halcon = "DEJAR BAJAR"
                accion_halcon = "VIGILAR"
                razon_halcon = f"{symbol} cae contra contexto TORO, pero aún está demasiado en mitad."
            else:
                estado_halcon = "SIN INTERÉS"
                accion_halcon = "ESPERAR"
                razon_halcon = f"{symbol} todavía no ha hecho un desplazamiento útil para largo."

    else:
        estado_halcon = "SIN CONTEXTO CLARO"
        accion_halcon = "ESPERAR"
        razon_halcon = "Matrix no define FAVOR OSO ni FAVOR TORO."

    return {
        "estado_halcon": estado_halcon,
        "accion_halcon": accion_halcon,
        "razon_halcon": razon_halcon,
        "confirmacion_disparo": confirmacion,
        "pisos": pisos,
        "tipo_evento": tipo
    }


# ============================================================
# RATÓN — EJECUCIÓN FINA
# ============================================================

def evaluar_raton(evento, favor_matrix, lectura_halcon):
    symbol = evento["symbol"]
    pct = abs(evento["pct"])

    estado_halcon = lectura_halcon["estado_halcon"]
    pisos = lectura_halcon["pisos"]

    estado_raton = "INACTIVO"
    accion_raton = "NO EJECUTAR"
    plan_raton = "Sin permiso."
    objetivo_raton = "NINGUNO"
    salida_segura = "NINGUNA"

    if not pisos["permite_trade"]:
        if estado_halcon in ["DEJAR SUBIR", "DEJAR BAJAR", "PREPARAR DISPARO"]:
            estado_raton = "EN ESPERA"
            accion_raton = "VIGILAR"
            plan_raton = "Ratón espera la autorización completa de HALCÓN."
        else:
            estado_raton = "BLOQUEADO"
            accion_raton = "NO EJECUTAR"
            plan_raton = "Regla de los 3 pisos bloquea la entrada."
        return {
            "estado_raton": estado_raton,
            "accion_raton": accion_raton,
            "plan_raton": plan_raton,
            "objetivo_raton": objetivo_raton,
            "salida_segura": salida_segura
        }

    if favor_matrix == "FAVOR OSO" and estado_halcon == "DISPARO CONFIRMADO":
        estado_raton = "ACTIVO"
        accion_raton = "EJECUTAR CORTO FINO"
        plan_raton = f"Entrada corta en {symbol} solo en zona alta. Cobro en zona media."
        objetivo_raton = "COBRAR DEL PISO 3 AL PISO 2"
        salida_segura = "SALIR EN PISO 2, NUNCA BUSCAR PISO 1"

    elif favor_matrix == "FAVOR TORO" and estado_halcon == "DISPARO CONFIRMADO":
        estado_raton = "ACTIVO"
        accion_raton = "EJECUTAR LARGO FINO"
        plan_raton = f"Entrada larga en {symbol} solo en zona baja. Cobro en zona media."
        objetivo_raton = "COBRAR DEL PISO 1 AL PISO 2"
        salida_segura = "SALIR EN PISO 2, NUNCA BUSCAR PISO 3"

    elif estado_halcon == "PREPARAR DISPARO":
        estado_raton = "ARMADO"
        accion_raton = "ESPERAR CONFIRMACIÓN"
        plan_raton = "Ratón preparado, pero aún no ejecuta."
        objetivo_raton = "PENDIENTE"
        salida_segura = "AÚN SIN ENTRADA"

    else:
        estado_raton = "EN ESPERA"
        accion_raton = "VIGILAR"
        plan_raton = "Ratón observa, no persigue ni adivina extremos."
        objetivo_raton = "NINGUNO"
        salida_segura = "SIN OPERACIÓN"

    if pct >= 12.0 and estado_raton == "ACTIVO":
        plan_raton += " Movimiento muy extendido: priorizar rapidez y no añadir tarde."

    return {
        "estado_raton": estado_raton,
        "accion_raton": accion_raton,
        "plan_raton": plan_raton,
        "objetivo_raton": objetivo_raton,
        "salida_segura": salida_segura
    }


# ============================================================
# SCORE COGNITIVO
# ============================================================

def score_evento_cognitivo(evento, favor_matrix):
    score = 0.0

    tipo = evento["tipo"]
    direccion = evento["direccion"]
    pct = abs(evento["pct"])

    if favor_matrix == "FAVOR OSO":
        if direccion == "SUBIDA":
            score += 100
        else:
            score -= 80

    elif favor_matrix == "FAVOR TORO":
        if direccion == "BAJADA":
            score += 100
        else:
            score -= 80

    else:
        score -= 100

    if tipo == "ALT":
        score += 30
    elif tipo == "BTC":
        score += 10

    score += pct * 6

    pisos = calcular_piso_operativo(evento, favor_matrix)
    piso_actual = pisos["piso_actual"]

    if piso_actual in ["PISO 3", "PISO 1"]:
        score += 40
    elif "TRANSICIÓN" in piso_actual:
        score += 20
    elif piso_actual == "PISO 2":
        score -= 10
    else:
        score -= 20

    return round(score, 2)


def enriquecer_evento(evento, favor_matrix):
    item = dict(evento)

    item["score_cognitivo"] = score_evento_cognitivo(evento, favor_matrix)

    lectura_halcon = evaluar_halcon(evento, favor_matrix)
    lectura_raton = evaluar_raton(evento, favor_matrix, lectura_halcon)

    item["halcon"] = lectura_halcon
    item["raton"] = lectura_raton

    return item


def elegir_mejor_evento(eventos_validos, favor_matrix):
    if not eventos_validos:
        return None

    candidatos = [enriquecer_evento(e, favor_matrix) for e in eventos_validos]
    candidatos.sort(key=lambda x: x["score_cognitivo"], reverse=True)

    return candidatos[0]


# ============================================================
# CLASIFICACIÓN FINAL
# ============================================================

def clasificar_operativa(mejor_evento, favor_matrix):
    if not mejor_evento:
        return (
            "NO APLICA",
            "ESPERAR",
            "LOBO sin eventos válidos.",
            "Sin evento seleccionado."
        )

    symbol = mejor_evento["symbol"]
    halcon = mejor_evento["halcon"]
    raton = mejor_evento["raton"]
    pisos = halcon["pisos"]

    estado_halcon = halcon["estado_halcon"]
    accion_halcon = halcon["accion_halcon"]
    accion_raton = raton["accion_raton"]

    if favor_matrix == "FAVOR OSO":
        if estado_halcon == "DEJAR SUBIR":
            return (
                "CORTO EN PREPARACIÓN",
                "DEJAR SUBIR",
                f"{symbol} aún no está en zona premium.",
                pisos["frase_pisos"]
            )

        if estado_halcon == "PREPARAR DISPARO":
            return (
                "CORTO VIGILADO",
                "PREPARAR DISPARO",
                f"{symbol} entra en zona alta de preparación para corto.",
                pisos["frase_pisos"]
            )

        if estado_halcon == "DISPARO CONFIRMADO":
            return (
                "CORTO CONFIRMADO",
                accion_raton,
                f"{symbol} ya está en piso 3. Operativa permitida solo hacia piso 2.",
                pisos["frase_pisos"]
            )

        if estado_halcon == "NO PERSEGUIR CAÍDA":
            return (
                "NO APLICA",
                "ESPERAR",
                f"{symbol} ya corre a favor del contexto OSO. No perseguir.",
                pisos["frase_pisos"]
            )

    if favor_matrix == "FAVOR TORO":
        if estado_halcon == "DEJAR BAJAR":
            return (
                "LARGO EN PREPARACIÓN",
                "DEJAR BAJAR",
                f"{symbol} aún no está en zona descuento.",
                pisos["frase_pisos"]
            )

        if estado_halcon == "PREPARAR DISPARO":
            return (
                "LARGO VIGILADO",
                "PREPARAR DISPARO",
                f"{symbol} entra en zona baja de preparación para largo.",
                pisos["frase_pisos"]
            )

        if estado_halcon == "DISPARO CONFIRMADO":
            return (
                "LARGO CONFIRMADO",
                accion_raton,
                f"{symbol} ya está en piso 1. Operativa permitida solo hacia piso 2.",
                pisos["frase_pisos"]
            )

        if estado_halcon == "NO PERSEGUIR SUBIDA":
            return (
                "NO APLICA",
                "ESPERAR",
                f"{symbol} ya corre a favor del contexto TORO. No perseguir.",
                pisos["frase_pisos"]
            )

    return (
        "NO APLICA",
        accion_halcon,
        halcon["razon_halcon"],
        pisos["frase_pisos"]
    )


# ============================================================
# ESTADO FINAL
# ============================================================

def construir_estado():
    matrix = leer_json_si_existe(ARCHIVO_MATRIX)
    favor = extraer_favor_matrix(matrix)

    eventos_detectados, eventos_validos = cargar_eventos_lobo()
    mejor = elegir_mejor_evento(eventos_validos, favor)

    clasificacion, accion, motivo, regla_pisos = clasificar_operativa(mejor, favor)

    estado = {
        "hora_pc": ahora(),
        "arquitectura_oficial": {
            "lobo": "detecta",
            "halcon": "autoriza",
            "raton": "ejecuta"
        },
        "favor_matrix": favor,
        "eventos_lobo_detectados": len(eventos_detectados),
        "eventos_validos": len(eventos_validos),
        "clasificacion": clasificacion,
        "accion": accion,
        "motivo": motivo,
        "regla_maestra": "CORTOS 3->2 / LARGOS 1->2 / PROHIBIDO BUSCAR EXTREMOS",
        "regla_pisos_aplicada": regla_pisos,
        "mejor_evento": mejor
    }

    guardar_json(ARCHIVO_SALIDA, estado)
    return estado


# ============================================================
# PANTALLA
# ============================================================

def imprimir_bloque_vacio():
    print("MEJOR EVENTO:")
    print("   Sin evento operativo.")
    print("-" * 70)


def imprimir_estado(estado):
    limpiar()

    print("=" * 70)
    print("MODULO SCALPING INTELIGENTE — SHIRLY TRADING INTELLIGENCE")
    print("=" * 70)

    print(f"Hora PC:                     {estado['hora_pc']}")
    print(f"Favor Matrix:                {estado['favor_matrix']}")
    print(f"Eventos LOBO detectados:     {estado['eventos_lobo_detectados']:4}")
    print(f"Eventos válidos:             {estado['eventos_validos']:4}")
    print(f"Regla maestra:               {estado['regla_maestra']}")

    print("-" * 70)
    print("ARQUITECTURA OFICIAL:")
    print("   LOBO   -> detecta")
    print("   HALCÓN -> autoriza")
    print("   RATÓN  -> ejecuta")
    print("-" * 70)

    mejor = estado.get("mejor_evento")

    if not mejor:
        imprimir_bloque_vacio()
    else:
        halcon = mejor["halcon"]
        raton = mejor["raton"]
        pisos = halcon["pisos"]

        print("MEJOR EVENTO:")
        print(f"   Symbol:                    {mejor['symbol']}")
        print(f"   Tipo:                      {mejor['tipo']}")
        print(f"   Dirección detectada:       {mejor['direccion']}")
        print(f"   % Movimiento:              {mejor['pct']}")
        print(f"   Precio:                    {mejor['precio']}")
        print(f"   Score cognitivo:           {mejor['score_cognitivo']}")
        print("-" * 70)

        print("LECTURA DE PISOS:")
        print(f"   Piso actual:               {pisos['piso_actual']}")
        print(f"   Zona operativa:            {pisos['zona_operativa']}")
        print(f"   Recorrido objetivo:        {pisos['recorrido_objetivo']}")
        print(f"   Permite trade:             {pisos['permite_trade']}")
        print(f"   Regla aplicada:            {pisos['frase_pisos']}")
        print("-" * 70)

        print("HALCÓN:")
        print(f"   Estado:                    {halcon['estado_halcon']}")
        print(f"   Acción:                    {halcon['accion_halcon']}")
        print(f"   Motivo:                    {halcon['razon_halcon']}")
        print(f"   Confirmación disparo:      {halcon['confirmacion_disparo']}")
        print("-" * 70)

        print("RATÓN:")
        print(f"   Estado:                    {raton['estado_raton']}")
        print(f"   Acción:                    {raton['accion_raton']}")
        print(f"   Plan:                      {raton['plan_raton']}")
        print(f"   Objetivo:                  {raton['objetivo_raton']}")
        print(f"   Salida segura:             {raton['salida_segura']}")
        print("-" * 70)

    print(f"CLASIFICACIÓN FINAL:         {estado['clasificacion']}")
    print(f"ACCIÓN FINAL:               {estado['accion']}")
    print(f"MOTIVO FINAL:               {estado['motivo']}")
    print(f"REGLA PISOS FINAL:          {estado['regla_pisos_aplicada']}")
    print("=" * 70)


# ============================================================
# MAIN
# ============================================================

def main():
    while True:
        try:
            estado = construir_estado()
            imprimir_estado(estado)
            time.sleep(CADA_SEGUNDOS)

        except KeyboardInterrupt:
            print("\nScalping detenido.")
            break

        except Exception as e:
            print("ERROR:", e)
            time.sleep(CADA_SEGUNDOS)


if __name__ == "__main__":
    main()