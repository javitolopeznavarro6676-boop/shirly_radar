# ============================================================
# 🧪 MODULO ESTADO MERCADO — CAPA LAB (NO OPERATIVA)
# Observa comportamiento fuera de ciclo sin modificar decisiones
# ============================================================

import json

def evaluar_estado_mercado(ruta_ciclo="ciclo_macro.json"):

    estado = "NORMAL"
    detalle = "Comportamiento alineado con ciclo"

    try:
        with open(ruta_ciclo, "r") as f:
            ciclo = json.load(f)

        sesgo = ciclo.get("sesgo_macro", "DESCONOCIDO")
        fase = ciclo.get("fase", "desconocida")

        # Lógica básica inicial (expandible)
        if sesgo == "OSO" and fase == "correctiva":
            estado = "OBSERVACIÓN PROFUNDA"
            detalle = "Mercado en fase correctiva dentro de ciclo OSO"

        elif sesgo == "TORO" and fase == "expansiva":
            estado = "NORMAL"
            detalle = "Mercado expansivo dentro de ciclo TORO"

        else:
            estado = "INVESTIGACIÓN"
            detalle = "Comportamiento fuera de patrón habitual"

    except Exception as e:
        estado = "ERROR_LAB"
        detalle = f"No se pudo evaluar ciclo: {e}"

    print("🧪 ESTADO LAB:", estado)
    print("🧪 DETALLE:", detalle)

    return estado


# ============================================================
# EJECUCIÓN DIRECTA PARA PRUEBA AISLADA
# ============================================================

if __name__ == "__main__":
    evaluar_estado_mercado()