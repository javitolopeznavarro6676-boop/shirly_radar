# -*- coding: utf-8 -*-
import time
import os
import json

ARCHIVO_JSON = "lobo_eventos.json"
ultimo = ""


def limpiar():
    os.system("cls" if os.name == "nt" else "clear")


def texto_seguro(valor, defecto="N/D"):
    if valor is None:
        return defecto
    texto = str(valor).strip()
    if texto == "":
        return defecto
    return texto


def imprimir_linea():
    print("############################################################")


def mostrar_superior(superior):
    if not isinstance(superior, dict):
        print("SIN BLOQUE SUPERIOR")
        return

    print("BLOQUE SUPERIOR")
    print("------------------------------------------------------------")
    print("LECTURA CORRECTA        :", texto_seguro(superior.get("lectura_correcta")))
    print("PERMISO GENERAL         :", texto_seguro(superior.get("permiso_general")))
    print("BLOQUEO SUPERIOR ACTIVO :", texto_seguro(superior.get("bloqueo_superior_activo")))
    print("PUEDE OPERAR            :", texto_seguro(superior.get("puede_operar")))
    print("VISION MATRIX           :", texto_seguro(superior.get("vision_matrix")))
    print("MOTIVO SUPERIOR         :", texto_seguro(superior.get("motivo")))
    print("DIRECCION 1D            :", texto_seguro(superior.get("direccion_1d")))
    print("DIRECCION 4H            :", texto_seguro(superior.get("direccion_4h")))
    print("ESTADO SUPERIOR         :", texto_seguro(superior.get("estado_superior")))
    print("------------------------------------------------------------")


def mostrar_evento(ev, numero):
    print(f"OPORTUNIDAD DETECTADA #{numero}")
    print("ACTIVO                 :", texto_seguro(ev.get("symbol")))
    print("DIRECCION              :", texto_seguro(ev.get("direccion")))
    print("PORCENTAJE             :", texto_seguro(ev.get("pct")))
    print("PRECIO                 :", texto_seguro(ev.get("precio")))
    print("TIPO                   :", texto_seguro(ev.get("tipo")))
    print("UMBRAL                 :", texto_seguro(ev.get("umbral")))

    if "maximo_dia" in ev:
        print("MAXIMO DIA             :", texto_seguro(ev.get("maximo_dia")))
    if "minimo_dia" in ev:
        print("MINIMO DIA             :", texto_seguro(ev.get("minimo_dia")))
    if "mitad_rango" in ev:
        print("MITAD DEL RANGO        :", texto_seguro(ev.get("mitad_rango")))
    if "clasificacion" in ev:
        print("CLASIFICACION          :", texto_seguro(ev.get("clasificacion")))
    if "motivo" in ev:
        print("MOTIVO                 :", texto_seguro(ev.get("motivo")))

    print("------------------------------------------------------------")


while True:
    try:
        if os.path.exists(ARCHIVO_JSON):

            with open(ARCHIVO_JSON, "r", encoding="utf-8") as f:
                contenido = f.read().strip()

            if not contenido:
                time.sleep(1)
                continue

            data = json.loads(contenido)

            actual = json.dumps(data, sort_keys=True, ensure_ascii=False)

            if actual != ultimo:
                ultimo = actual
                limpiar()

                imprimir_linea()
                print("################### SHIRLY VISUAL LOBO ######################")
                imprimir_linea()

                print("HORA PC                :", texto_seguro(data.get("hora_pc")))
                print("ESTADO GENERAL         :", texto_seguro(data.get("motivo")))
                print("TOTAL EVENTOS          :", len(data.get("eventos", [])))
                print("------------------------------------------------------------")

                superior = data.get("superior", {})
                mostrar_superior(superior)

                eventos = data.get("eventos", [])

                if not eventos:
                    print("SIN EVENTOS")
                    print("LOBO ESTA VIVO, PERO AHORA MISMO NO HA DETECTADO PRESA")
                    print("------------------------------------------------------------")
                else:
                    for i, ev in enumerate(eventos, start=1):
                        mostrar_evento(ev, i)

        else:
            limpiar()
            imprimir_linea()
            print("################### SHIRLY VISUAL LOBO ######################")
            imprimir_linea()
            print("NO EXISTE TODAVIA EL ARCHIVO:", ARCHIVO_JSON)
            print("ESPERANDO A QUE EL LOBO CAZADOR LO GENERE...")
            print("------------------------------------------------------------")

        time.sleep(1)

    except json.JSONDecodeError:
        time.sleep(1)

    except Exception as e:
        print("ERROR:", e)
        time.sleep(2)