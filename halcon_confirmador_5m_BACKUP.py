# -*- coding: utf-8 -*-
"""
HALCÓN 5M — CONFIRMACIÓN QUIRÚRGICA (SOP) — TODO EN CASTELLANO
--------------------------------------------------------------
Conexión directa con:
- estructura_1h_estado.json (sesgo grande)
- regla_veterano_5m_estado.json (regla parchís 5M)

Objetivo:
- Si la Regla Veterano dice "VENTA PERMITIDA" o "COMPRA PERMITIDA",
  el Halcón 5M genera CONFIRMACIÓN y la deja lista para que el motor la consuma.
- Si hay "BLOQUEO_OPERATIVO" o "CERRAR_Y_ESPERAR", el Halcón 5M lo respeta.
- No depende de halcón sectorial (si no existe, trabaja igual con BTC).

Salida:
- halcon_confirmaciones_5m.json

Modo:
- Modo niño
- Castellano (cero inglés)
"""

import os
import json
import time
from datetime import datetime

ARCHIVO_1H = "estructura_1h_estado.json"
ARCHIVO_REGLA_VETERANO = "regla_veterano_5m_estado.json"
ARCHIVO_SECTORIAL = "halcon_sectorial_estado.json"  # opcional, si existe
ARCHIVO_SALIDA = "halcon_confirmaciones_5m.json"

CADA_SEGUNDOS = 10


# -----------------------------
# UTILIDADES
# -----------------------------
def hora_espana() -> datetime:
    return datetime.now()


def leer_json_si_existe(ruta: str):
    if not os.path.exists(ruta):
        return None
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def guardar_json(ruta: str, data: dict):
    try:
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def dinero(x: float) -> str:
    s = f"{x:,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def leer_sesgo_1h() -> str:
    est = leer_json_si_existe(ARCHIVO_1H)
    if not est:
        return "DESCONOCIDO"
    val = str(est.get("sesgo_1h", "")).upper()
    if "OSO" in val:
        return "OSO"
    if "TORO" in val:
        return "TORO"
    if "NEUT" in val:
        return "NEUTRAL"
    return "DESCONOCIDO"


def obtener_linea_sectorial_opcional():
    """
    Si existe el halcón sectorial, intenta leer su ranking para saber
    si BTC está en primera/segunda/tercera línea.
    Si no existe, devolvemos 'NO_DISPONIBLE' y seguimos.
    """
    est = leer_json_si_existe(ARCHIVO_SECTORIAL)
    if not est:
        return "NO_DISPONIBLE"

    # Intentamos varios formatos típicos sin romper:
    # - est["lineas"]["PRIMERA"] = ["BTCUSDC", ...]
    # - est["primera_linea"] = [...]
    # - est["ranking"] = [{"symbol":"BTCUSDC","linea":"PRIMERA"}, ...]
    try:
        # formato 1
        lineas = est.get("lineas", None)
        if isinstance(lineas, dict):
            for nombre_linea in ["PRIMERA", "SEGUNDA", "TERCERA"]:
                lista = lineas.get(nombre_linea, [])
                if isinstance(lista, list) and any("BTC" in str(x).upper() for x in lista):
                    return nombre_linea

        # formato 2
        for key, nombre_linea in [("primera_linea", "PRIMERA"), ("segunda_linea", "SEGUNDA"), ("tercera_linea", "TERCERA")]:
            lista = est.get(key, [])
            if isinstance(lista, list) and any("BTC" in str(x).upper() for x in lista):
                return nombre_linea

        # formato 3
        ranking = est.get("ranking", [])
        if isinstance(ranking, list):
            for item in ranking:
                sym = str(item.get("symbol", "")).upper()
                if "BTC" in sym:
                    return str(item.get("linea", "NO_DISPONIBLE")).upper() or "NO_DISPONIBLE"

    except Exception:
        return "NO_DISPONIBLE"

    return "NO_DISPONIBLE"


# -----------------------------
# LÓGICA HALCÓN 5M
# -----------------------------
def construir_confirmacion():
    dt = hora_espana()
    sesgo_1h = leer_sesgo_1h()
    linea_btc = obtener_linea_sectorial_opcional()

    regla = leer_json_si_existe(ARCHIVO_REGLA_VETERANO)
    if not regla:
        return {
            "ok": True,
            "estado": "ESPERAR",
            "mensaje": "Espera: no existe regla_veterano_5m_estado.json (aún).",
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "sesgo_1h": sesgo_1h,
            "linea_btc": linea_btc
        }

    estado_regla = str(regla.get("estado", "ESPERAR")).upper()
    mensaje_regla = str(regla.get("mensaje", "")).strip()
    simbolo = regla.get("simbolo", "BTC").upper()
    precio = regla.get("precio", None)

    # 1) Respeto absoluto a bloqueo / cerrar
    if estado_regla == "BLOQUEO_OPERATIVO":
        return {
            "ok": True,
            "estado": "BLOQUEO_OPERATIVO",
            "mensaje": "Bloqueo operativo activo: no operar.",
            "detalle": mensaje_regla,
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "sesgo_1h": sesgo_1h,
            "linea_btc": linea_btc,
            "simbolo": simbolo,
            "precio": precio
        }

    if estado_regla == "CERRAR_Y_ESPERAR":
        return {
            "ok": True,
            "estado": "CERRAR_Y_ESPERAR",
            "mensaje": "Orden: cerrar y esperar (disciplina).",
            "detalle": mensaje_regla,
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "sesgo_1h": sesgo_1h,
            "linea_btc": linea_btc,
            "simbolo": simbolo,
            "precio": precio
        }

    # 2) Si no hay sesgo 1H, no confirmamos
    if sesgo_1h not in ["OSO", "TORO"]:
        return {
            "ok": True,
            "estado": "ESPERAR",
            "mensaje": "Sin dirección grande clara (1H): no confirmo nada.",
            "detalle": f"Regla 5M dice: {estado_regla}.",
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "sesgo_1h": sesgo_1h,
            "linea_btc": linea_btc,
            "simbolo": simbolo,
            "precio": precio
        }

    # 3) Confirmación de venta / compra según regla veterano
    propuesta = regla.get("propuesta", None)

    if estado_regla == "VENTA_PERMITIDA":
        # Solo confirmo venta si 1H = OSO (coherencia)
        if sesgo_1h != "OSO":
            return {
                "ok": True,
                "estado": "ESPERAR",
                "mensaje": "La regla 5M permite venta, pero 1H no está en OSO. No confirmo.",
                "detalle": mensaje_regla,
                "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "sesgo_1h": sesgo_1h,
                "linea_btc": linea_btc,
                "simbolo": simbolo,
                "precio": precio
            }

        return {
            "ok": True,
            "estado": "CONFIRMACION_5M",
            "mensaje": "CONFIRMACIÓN: Venta permitida (jugada veterana).",
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "sesgo_1h": sesgo_1h,
            "linea_btc": linea_btc,
            "simbolo": simbolo,
            "precio": precio,
            "accion": "VENTA",
            "propuesta": propuesta,
            "origen": {
                "modulo": "regla_veterano_5m",
                "estado_origen": estado_regla,
                "mensaje_origen": mensaje_regla
            }
        }

    if estado_regla == "COMPRA_PERMITIDA":
        # Solo confirmo compra si 1H = TORO (coherencia)
        if sesgo_1h != "TORO":
            return {
                "ok": True,
                "estado": "ESPERAR",
                "mensaje": "La regla 5M permite compra, pero 1H no está en TORO. No confirmo.",
                "detalle": mensaje_regla,
                "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "sesgo_1h": sesgo_1h,
                "linea_btc": linea_btc,
                "simbolo": simbolo,
                "precio": precio
            }

        return {
            "ok": True,
            "estado": "CONFIRMACION_5M",
            "mensaje": "CONFIRMACIÓN: Compra permitida (jugada veterana).",
            "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "sesgo_1h": sesgo_1h,
            "linea_btc": linea_btc,
            "simbolo": simbolo,
            "precio": precio,
            "accion": "COMPRA",
            "propuesta": propuesta,
            "origen": {
                "modulo": "regla_veterano_5m",
                "estado_origen": estado_regla,
                "mensaje_origen": mensaje_regla
            }
        }

    # 4) Caso normal: esperar
    return {
        "ok": True,
        "estado": "ESPERAR",
        "mensaje": "Sin jugada confirmada: esperar.",
        "detalle": mensaje_regla or f"Regla 5M estado: {estado_regla}",
        "hora_espana": dt.strftime("%Y-%m-%d %H:%M:%S"),
        "sesgo_1h": sesgo_1h,
        "linea_btc": linea_btc,
        "simbolo": simbolo,
        "precio": precio
    }


def imprimir(res: dict):
    print("===============================================")
    print("HALCÓN 5M — Confirmación quirúrgica (Modo niño)")
    print("Hora España:", res.get("hora_espana"))
    print("Sesgo 1H:", res.get("sesgo_1h"), "| Línea BTC:", res.get("linea_btc"))
    print("Estado:", res.get("estado"))
    print("Mensaje:", res.get("mensaje"))

    if res.get("simbolo"):
        print("Símbolo:", res.get("simbolo"))
    if res.get("precio") is not None:
        try:
            print("Precio:", dinero(float(res.get("precio"))))
        except Exception:
            print("Precio:", res.get("precio"))

    propuesta = res.get("propuesta")
    if propuesta and isinstance(propuesta, dict):
        print("--- PROPUESTA ---")
        print("Acción:", res.get("accion"))
        for k in ["entrada", "stop", "objetivo_1", "objetivo_2"]:
            if k in propuesta and propuesta[k] is not None:
                try:
                    print(k.replace("_", " ").capitalize() + ":", dinero(float(propuesta[k])))
                except Exception:
                    print(k.replace("_", " ").capitalize() + ":", propuesta[k])
        nota = propuesta.get("nota")
        if nota:
            print("Nota:", nota)

    detalle = res.get("detalle")
    if detalle:
        print("Detalle:", detalle)

    print("Guarda:", ARCHIVO_SALIDA)
    print("===============================================")


def main():
    while True:
        res = construir_confirmacion()
        guardar_json(ARCHIVO_SALIDA, res)
        imprimir(res)
        time.sleep(CADA_SEGUNDOS)


if __name__ == "__main__":
    main()