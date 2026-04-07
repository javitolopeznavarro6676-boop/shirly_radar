# -*- coding: utf-8 -*-
import time
import os
import json

LOBO_EVENTOS_JSON = "lobo_eventos.json"
ultimo = ""

while True:
    try:
        if os.path.exists(LOBO_EVENTOS_JSON):
            with open(LOBO_EVENTOS_JSON, "r", encoding="utf-8") as f:
                data = json.load(f)

            actual = json.dumps(data, sort_keys=True)

            if actual != ultimo:
                ultimo = actual
                os.system("cls")

                print("#############################")
                print("### SHIRLY VISUAL LOBO ######")
                print("#############################")
                print("HORA:", data.get("hora_pc"))
                print("ESTADO:", data.get("motivo"))
                print("-----------------------------")

                eventos = data.get("eventos", [])

                if not eventos:
                    print("SIN EVENTOS")
                else:
                    for ev in eventos:
                        print("OPORTUNIDAD DETECTADA")
                        print("ACTIVO:", ev.get("symbol"))
                        print("DIRECCION:", ev.get("direccion"))
                        print("PORCENTAJE:", ev.get("pct"))
                        print("PRECIO:", ev.get("precio"))
                        print("-----------------------------")

        time.sleep(1)

    except Exception as e:
        print("Error:", e)
        time.sleep(2)