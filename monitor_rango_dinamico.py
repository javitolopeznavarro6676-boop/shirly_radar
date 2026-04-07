# -*- coding: utf-8 -*-
"""
MONITOR DE REDEFINICIÓN DE RANGO DIARIO — SHIRLY (ESPAÑA)
Todo en castellano. Sin jerga inglesa. Sin señales de entrada.
No modifica el motor principal. Funciona en paralelo.

Muestra:
- Precio actual
- Máximo del día
- Mínimo del día
- Rango del día
Y cuando haya cambio estructural:
⚠️ RANGO DIARIO REDEFINIDO + Motivo en castellano
"""

import time
import os
import json
from detector_redefinicion_rango import RangoConfig, evaluar_redefinicion_rango

ARCHIVO_ESTADO = "estado_rango_dinamico.json"
INTERVALO_REVISION = 20  # segundos


def encabezado():
    print("============================================================")
    print("🟥 SHIRLY — DETECTOR DE REDEFINICIÓN DE RANGO DIARIO")
    print("Modo independiente (no modifica el motor principal)")
    print("Activo: BTC/USDC  |  Día según horario de España (Madrid)")
    print("============================================================")
    print("Si es la primera vez, crea referencia inicial y NO avisa.")
    print("Cuando el rango cambie de forma estructural, avisará.")
    print("============================================================")


def leer_motivos_desde_estado() -> list:
    """
    Lee los motivos guardados por el detector en el archivo de estado.
    (Así no tocamos el detector ni su lógica.)
    """
    try:
        if not os.path.exists(ARCHIVO_ESTADO):
            return []
        with open(ARCHIVO_ESTADO, "r", encoding="utf-8") as f:
            data = json.load(f) or {}
        prev = data.get("prev_rango", {}) or {}
        motivos = prev.get("motivos", []) or []
        if isinstance(motivos, list):
            return motivos
        return []
    except Exception:
        return []


def traducir_motivos(motivos: list) -> str:
    """
    Traduce motivos a castellano claro.
    """
    mapa = {
        "NUEVO_HOD_SIGNIFICATIVO": "Nuevo máximo del día (importante)",
        "NUEVO_LOD_SIGNIFICATIVO": "Nuevo mínimo del día (importante)",
        "ACEPTACION_FUERA_RANGO_ARRIBA": "Confirmación por encima del rango anterior",
        "ACEPTACION_FUERA_RANGO_ABAJO": "Confirmación por debajo del rango anterior",
        "NUEVO_MAXIMO_MAS_BAJO": "Nuevo máximo más bajo (estructura)",
        "NUEVO_MINIMO_MAS_ALTO": "Nuevo mínimo más alto (estructura)",
    }

    salida = []
    for m in motivos:
        if isinstance(m, str) and m.startswith("EXPANSION_RANGO_"):
            salida.append("Expansión del rango (más grande que antes)")
        else:
            salida.append(mapa.get(m, str(m)))

    # Quitar duplicados manteniendo orden
    limpio = []
    for x in salida:
        if x not in limpio:
            limpio.append(x)

    return ", ".join(limpio)


def main():
    configuracion = RangoConfig(
        symbol="BTCUSDC",
        significativo_pct=0.15,
        expansion_vs_prev_pct=12.0,
        aceptacion_cierres_consecutivos=3,
        aceptacion_margen_pct=0.03,
        cooldown_evento_sec=20 * 60,
        tz_name="Europe/Madrid"
    )

    encabezado()

    ruta_estado = os.path.abspath(ARCHIVO_ESTADO)
    print(f"Archivo de estado: {ruta_estado}")
    print("------------------------------------------------------------")

    while True:
        try:
            resultado = evaluar_redefinicion_rango(configuracion, ARCHIVO_ESTADO)

            if resultado.get("trigger"):
                datos = resultado.get("snapshot", {}) or {}
                motivos = leer_motivos_desde_estado()
                motivo_es = traducir_motivos(motivos)

                print()
                print("⚠️ RANGO DIARIO REDEFINIDO")
                print(f"- Máximo del día: {float(datos.get('hod', 0.0) or 0.0):.2f}")
                print(f"- Mínimo del día: {float(datos.get('lod', 0.0) or 0.0):.2f}")
                print(f"- Rango actual: {float(datos.get('rango_abs', 0.0) or 0.0):.2f}")
                print("- La hipótesis anterior ha quedado invalidada.")
                if motivo_es:
                    print(f"- Motivo: {motivo_es}")
                print("------------------------------------------------------------")
            else:
                datos = resultado.get("snapshot", {}) or {}

                if datos.get("init"):
                    print(
                        f"[INICIO] Referencia creada | "
                        f"Máx Día={float(datos.get('hod',0.0) or 0.0):.2f} | "
                        f"Mín Día={float(datos.get('lod',0.0) or 0.0):.2f} | "
                        f"Rango={float(datos.get('rango_abs',0.0) or 0.0):.2f}"
                    )
                else:
                    print(
                        f"[OK] Precio actual={float(datos.get('close',0.0) or 0.0):.2f} | "
                        f"Máx Día={float(datos.get('hod',0.0) or 0.0):.2f} | "
                        f"Mín Día={float(datos.get('lod',0.0) or 0.0):.2f} | "
                        f"Rango={float(datos.get('rango_abs',0.0) or 0.0):.2f}"
                    )

        except KeyboardInterrupt:
            print("\nPrograma detenido por el usuario.")
            break
        except Exception as error:
            print(f"[ERROR] {error}")

        time.sleep(INTERVALO_REVISION)


if __name__ == "__main__":
    main()