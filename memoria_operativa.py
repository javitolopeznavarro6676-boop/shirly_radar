# -*- coding: utf-8 -*-
"""
memoria_operativa.py — Shirly Trading Intelligence

Memoria persistente para:
- evitar repetir señales (huella / huella avanzada)
- recordar estado del trade (ABIERTO / CERRADO)
- recordar movimiento operado (movement_id) para no repetirlo

Archivo de memoria:
- shirly_memoria.json (en la misma carpeta del bot)

Compatibilidad:
- Mantiene soporte para la huella mínima antigua: "DECISION|FASE|INTENCION"
- Añade soporte para huella avanzada (fingerprint de contexto):
  "DECISION|MACRO|MICRO|EVENTO|ANCLA:xxxx"
"""

import json
import os
import time


class MemoriaOperativa:

    def __init__(self, archivo="shirly_memoria.json"):
        self.archivo = archivo
        self.memoria = {
            "senales": {},   # simbolo -> huella última (string)
            "trades": {},    # simbolo -> dict trade
            "usados": {},    # simbolo -> { movement_id: timestamp }
            "meta": {}       # espacio para compatibilidad / futuras versiones
        }
        self.cargar()

    # -------------------------
    # Cargar / Guardar memoria
    # -------------------------
    def cargar(self):
        if os.path.exists(self.archivo):
            try:
                with open(self.archivo, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    # Compatibilidad: si faltan claves, las añade
                    self.memoria.update(data)
                    self.memoria.setdefault("senales", {})
                    self.memoria.setdefault("trades", {})
                    self.memoria.setdefault("usados", {})
                    self.memoria.setdefault("meta", {})
            except Exception:
                # Si algo está raro, no rompemos: mantenemos memoria en RAM
                pass

    def guardar(self):
        try:
            with open(self.archivo, "w", encoding="utf-8") as f:
                json.dump(self.memoria, f, indent=2, ensure_ascii=False)
        except Exception:
            # No romper el bot si falla el disco
            pass

    # -------------------------
    # Limpieza suave (opcional)
    # -------------------------
    def _limpiar_texto(self, x):
        try:
            return str(x).strip()
        except Exception:
            return ""

    def _norm_simbolo(self, simbolo):
        return self._limpiar_texto(simbolo).upper()

    # -------------------------
    # Señales (anti repetición)
    # -------------------------
    def ya_emitida(self, simbolo, huella):
        """
        True si la huella es exactamente igual a la última guardada.
        """
        simbolo = self._norm_simbolo(simbolo)
        huella = self._limpiar_texto(huella)

        if not simbolo:
            return False

        if simbolo not in self.memoria.get("senales", {}):
            return False

        ultima = self.memoria["senales"].get(simbolo, "")
        return str(ultima) == str(huella)

    def registrar_senal(self, simbolo, huella):
        simbolo = self._norm_simbolo(simbolo)
        huella = self._limpiar_texto(huella)

        if not simbolo:
            return

        self.memoria.setdefault("senales", {})
        self.memoria["senales"][simbolo] = str(huella)
        self.guardar()

    # -------------------------
    # Huellas (mínima + avanzada)
    # -------------------------
    def crear_huella(self, decision, fase_o_macro, intencion_o_fingerprint):
        """
        Huella estable. Compatible con 2 modos:

        Modo 1 (antiguo/minimo):
          crear_huella(decision, fase, intencion) -> "DECISION|FASE|INTENCION"

        Modo 2 (avanzado):
          crear_huella(decision, "MACRO|MICRO", fingerprint) -> "DECISION|MACRO|MICRO|fingerprint"

        Nota: Este método no valida semántica. Solo normaliza.
        """
        d = self._limpiar_texto(decision).upper()
        f = self._limpiar_texto(fase_o_macro).upper()
        i = self._limpiar_texto(intencion_o_fingerprint).upper()

        # Si fingerprint ya contiene DECISION al principio, no lo duplicamos
        if i.startswith(d + "|"):
            return i

        return f"{d}|{f}|{i}"

    def crear_huella_avanzada(self, decision, contexto_macro, contexto_micro, evento_cambio_historia, nivel_ancla_rebote=None):
        """
        Huella avanzada de personalidad (recomendada).
        """
        d = self._limpiar_texto(decision).upper()
        macro = self._limpiar_texto(contexto_macro).upper()
        micro = self._limpiar_texto(contexto_micro).upper()
        evento = self._limpiar_texto(evento_cambio_historia).upper()

        ancla_txt = "NA"
        try:
            if nivel_ancla_rebote is not None:
                ancla_txt = str(round(float(nivel_ancla_rebote), 2))
        except Exception:
            ancla_txt = "NA"

        return f"{d}|{macro}|{micro}|{evento}|ANCLA:{ancla_txt}"

    # -------------------------
    # Movimiento usado (anti re-trade)
    # -------------------------
    def movimiento_usado(self, simbolo, movement_id):
        simbolo = self._norm_simbolo(simbolo)
        movement_id = self._limpiar_texto(movement_id)

        if not simbolo or not movement_id:
            return False

        self.memoria.setdefault("usados", {})
        self.memoria["usados"].setdefault(simbolo, {})
        return movement_id in self.memoria["usados"][simbolo]

    def marcar_movimiento_usado(self, simbolo, movement_id):
        simbolo = self._norm_simbolo(simbolo)
        movement_id = self._limpiar_texto(movement_id)

        if not simbolo or not movement_id:
            return

        self.memoria.setdefault("usados", {})
        self.memoria["usados"].setdefault(simbolo, {})
        self.memoria["usados"][simbolo][movement_id] = int(time.time())
        self.guardar()

    # -------------------------
    # Estado del trade (memoria real)
    # -------------------------
    def trade_abierto(self, simbolo):
        simbolo = self._norm_simbolo(simbolo)
        t = self.memoria.get("trades", {}).get(simbolo)
        if not isinstance(t, dict):
            return False
        return t.get("estado") == "ABIERTO"

    def get_trade(self, simbolo):
        simbolo = self._norm_simbolo(simbolo)
        t = self.memoria.get("trades", {}).get(simbolo)
        if isinstance(t, dict):
            return t
        return {}

    def abrir_trade(self, simbolo, lado, precio, movement_id=""):
        """
        Abre trade virtual (memoria). Si ya está abierto, no lo pisa.
        """
        simbolo = self._norm_simbolo(simbolo)
        if not simbolo:
            return

        if self.trade_abierto(simbolo):
            return

        trade = {
            "estado": "ABIERTO",
            "lado": self._limpiar_texto(lado).upper().strip(),  # TORO->LONG / OSO->SHORT (lo decides arriba)
            "precio_entrada": float(precio) if precio is not None else 0.0,
            "timestamp_entrada": int(time.time()),
            "movement_id": self._limpiar_texto(movement_id),
            "precio_salida": 0.0,
            "timestamp_salida": 0
        }
        self.memoria.setdefault("trades", {})
        self.memoria["trades"][simbolo] = trade

        # En cuanto abrimos, marcamos movimiento como usado
        if movement_id:
            self.marcar_movimiento_usado(simbolo, movement_id)

        self.guardar()

    def cerrar_trade(self, simbolo, precio_salida):
        """
        Cierra trade virtual (memoria). Si no hay trade, no rompe.
        """
        simbolo = self._norm_simbolo(simbolo)
        if not simbolo:
            return

        t = self.get_trade(simbolo)
        if not t:
            return

        if t.get("estado") != "ABIERTO":
            return

        t["estado"] = "CERRADO"
        t["precio_salida"] = float(precio_salida) if precio_salida is not None else 0.0
        t["timestamp_salida"] = int(time.time())
        self.memoria["trades"][simbolo] = t
        self.guardar()