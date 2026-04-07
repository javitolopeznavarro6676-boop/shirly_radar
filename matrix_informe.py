import csv
import os
from datetime import datetime
from collections import Counter, defaultdict

# ============================================================
#  🧠 MATRIX_INFORME.PY — MODO INFORME COMPLETO (MODO BEBÉ)
#  Lee los CSV generados por tu Matrix V14 y crea un informe
#  educativo: tendencia, rango, velas fuertes, mechas y sesiones.
#
#  👉 IMPORTANTE:
#  - Coloca este archivo en la MISMA carpeta que Matrix V14.
#  - Ajusta solo los nombres de archivo si son distintos.
# ============================================================

# -------------------------------
# Configuración de archivos CSV
# -------------------------------
PRECIOS_CSV = "matrix_precios.csv"          # precios crudos 1s / 30s
VELAS_FUERTES_CSV = "matrix_velas_fuertes.csv"  # velas ±500
MECHAS_CSV = "matrix_mechas.csv"            # mechas largas

# Cuántos últimos registros queremos analizar (None = todo el archivo)
LIMIT_PRECIOS = None
LIMIT_VELAS_FUERTES = None
LIMIT_MECHAS = None


# -------------------------------
# Funciones auxiliares
# -------------------------------

def archivo_existe(path: str) -> bool:
    return os.path.exists(path) and os.path.isfile(path)


def leer_csv_dict(path: str, limit: int | None = None):
    """
    Lee un CSV como lista de dicts.
    Si limit no es None, se queda con los últimos N registros.
    """
    if not archivo_existe(path):
        return []

    rows = []
    try:
        with open(path, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows.append(row)
    except UnicodeDecodeError:
        # Intento alternativo si no está en UTF-8
        with open(path, "r", newline="", encoding="latin-1") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows.append(row)

    if limit is not None and len(rows) > limit:
        return rows[-limit:]
    return rows


def parse_float_safe(value, default=None):
    try:
        return float(str(value).replace(",", "."))
    except (ValueError, TypeError):
        return default


def parse_datetime_guess(value):
    """
    Intenta convertir un texto a datetime con varios formatos típicos.
    Si no puede, devuelve None.
    """
    if not value:
        return None

    value = value.strip()
    formatos = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%Y-%m-%dT%H:%M:%S",
    ]
    for fmt in formatos:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def detectar_campos_precio(row: dict):
    """
    Intenta adivinar qué claves del dict son timestamp y precio.
    Devuelve (campo_timestamp, campo_precio) o (None, None) si no encuentra.
    """
    keys = {k.lower(): k for k in row.keys()}

    # Posibles nombres para timestamp
    candidatos_time = ["timestamp", "time", "fecha_hora", "fecha", "hora", "datetime"]
    campo_time = None
    for c in candidatos_time:
        if c in keys:
            campo_time = keys[c]
            break

    # Posibles nombres para precio
    candidatos_price = ["precio", "price", "last_price", "close"]
    campo_price = None
    for c in candidatos_price:
        if c in keys:
            campo_price = keys[c]
            break

    return campo_time, campo_price


def detectar_sesion(dt: datetime) -> str:
    """
    Clasificación muy sencilla por hora (CET/CEST aproximado):
    - Asia:       0:00–8:59
    - Europa:     9:00–14:59
    - WallStreet: 15:00–22:59
    - Off:        resto
    """
    if dt is None:
        return "Desconocida"
    h = dt.hour
    if 0 <= h < 9:
        return "Asia"
    if 9 <= h < 15:
        return "Europa"
    if 15 <= h < 23:
        return "WallStreet"
    return "Off"


def separar_por_sesion(fechas: list[datetime]):
    sesiones = Counter()
    for dt in fechas:
        sesiones[detectar_sesion(dt)] += 1
    return sesiones


# -------------------------------
# Análisis de precios
# -------------------------------

def analizar_precios(precios_rows: list[dict]):
    if not precios_rows:
        return None

    # Detectamos campos
    campo_time, campo_price = detectar_campos_precio(precios_rows[0])
    if campo_price is None:
        # No se puede calcular rango sin precios
        return None

    precios = []
    fechas = []
    for row in precios_rows:
        price = parse_float_safe(row.get(campo_price))
        if price is None:
            continue
        precios.append(price)

        if campo_time:
            dt = parse_datetime_guess(row.get(campo_time))
        else:
            dt = None
        fechas.append(dt)

    if not precios:
        return None

    minimo = min(precios)
    maximo = max(precios)
    rango = maximo - minimo

    primer_dt = next((d for d in fechas if d is not None), None)
    ultimo_dt = next((d for d in reversed(fechas) if d is not None), None)

    sesiones_counter = separar_por_sesion([d for d in fechas if d is not None])

    return {
        "minimo": minimo,
        "maximo": maximo,
        "rango": rango,
        "precio_inicial": precios[0],
        "precio_final": precios[-1],
        "primer_dt": primer_dt,
        "ultimo_dt": ultimo_dt,
        "sesiones_counter": sesiones_counter,
        "num_registros": len(precios),
    }


# -------------------------------
# Análisis de velas fuertes
# -------------------------------

def detectar_campos_velas(row: dict):
    keys = {k.lower(): k for k in row.keys()}

    candidatos_tipo = ["tipo", "direction", "sentido"]
    campo_tipo = None
    for c in candidatos_tipo:
        if c in keys:
            campo_tipo = keys[c]
            break

    candidatos_delta = ["delta", "cambio", "movimiento", "rango"]
    campo_delta = None
    for c in candidatos_delta:
        if c in keys:
            campo_delta = keys[c]
            break

    candidatos_time = ["timestamp", "time", "fecha_hora", "fecha", "hora", "datetime"]
    campo_time = None
    for c in candidatos_time:
        if c in keys:
            campo_time = keys[c]
            break

    return campo_tipo, campo_delta, campo_time


def analizar_velas_fuertes(velas_rows: list[dict]):
    if not velas_rows:
        return None

    campo_tipo, campo_delta, campo_time = detectar_campos_velas(velas_rows[0])

    total = 0
    alcistas = 0
    bajistas = 0
    sesiones_counter = Counter()

    for row in velas_rows:
        total += 1

        # Determinar dirección
        direction = None

        # 1) Si hay campo tipo, miramos texto
        if campo_tipo:
            raw = str(row.get(campo_tipo, "")).strip().lower()
            if "alc" in raw or "bull" in raw or "up" in raw:
                direction = "alcista"
            elif "baj" in raw or "bear" in raw or "down" in raw:
                direction = "bajista"

        # 2) Si no hay tipo claro, miramos delta
        if direction is None and campo_delta:
            delta = parse_float_safe(row.get(campo_delta))
            if delta is not None:
                if delta > 0:
                    direction = "alcista"
                elif delta < 0:
                    direction = "bajista"

        if direction == "alcista":
            alcistas += 1
        elif direction == "bajista":
            bajistas += 1

        # Sesión
        if campo_time:
            dt = parse_datetime_guess(row.get(campo_time))
        else:
            dt = None
        if dt:
            sesiones_counter[detectar_sesion(dt)] += 1

    return {
        "total": total,
        "alcistas": alcistas,
        "bajistas": bajistas,
        "sesiones_counter": sesiones_counter,
    }


# -------------------------------
# Análisis de mechas
# -------------------------------

def detectar_campos_mechas(row: dict):
    keys = {k.lower(): k for k in row.keys()}

    candidatos_tipo = ["tipo", "direction", "sentido", "lado", "mecha_tipo"]
    campo_tipo = None
    for c in candidatos_tipo:
        if c in keys:
            campo_tipo = keys[c]
            break

    candidatos_longitud = ["longitud", "tamano", "size", "distancia"]
    campo_longitud = None
    for c in candidatos_longitud:
        if c in keys:
            campo_longitud = keys[c]
            break

    candidatos_time = ["timestamp", "time", "fecha_hora", "fecha", "hora", "datetime"]
    campo_time = None
    for c in candidatos_time:
        if c in keys:
            campo_time = keys[c]
            break

    return campo_tipo, campo_longitud, campo_time


def analizar_mechas(mechas_rows: list[dict]):
    if not mechas_rows:
        return None

    campo_tipo, campo_longitud, campo_time = detectar_campos_mechas(mechas_rows[0])

    arriba = 0   # mechas que barren cortos (mechas hacia arriba)
    abajo = 0   # mechas que barren largos (mechas hacia abajo)
    sesiones_counter = Counter()

    for row in mechas_rows:
        # Determinar sentido
        sentido = None

        if campo_tipo:
            raw = str(row.get(campo_tipo, "")).strip().lower()
            # buscamos palabras clave
            if "arr" in raw or "up" in raw or "superior" in raw:
                sentido = "arriba"
            elif "aba" in raw or "down" in raw or "inferior" in raw:
                sentido = "abajo"

        # si no se detecta por texto, intentamos por signo de longitud (si existe)
        if sentido is None and campo_longitud:
            lon = parse_float_safe(row.get(campo_longitud))
            if lon is not None:
                if lon > 0:
                    sentido = "arriba"
                elif lon < 0:
                    sentido = "abajo"

        if sentido == "arriba":
            arriba += 1
        elif sentido == "abajo":
            abajo += 1

        # Sesión
        if campo_time:
            dt = parse_datetime_guess(row.get(campo_time))
        else:
            dt = None
        if dt:
            sesiones_counter[detectar_sesion(dt)] += 1

    return {
        "arriba": arriba,
        "abajo": abajo,
        "sesiones_counter": sesiones_counter,
    }


# -------------------------------
# Generación del informe
# -------------------------------

def imprimir_linea():
    print("-" * 70)


def generar_informe():
    print("\n\n==============================================================")
    print("        🧾 INFORME MATRIX — MODO EDUCATIVO (MODO BEBÉ)")
    print("==============================================================\n")

    # 1) Cargar datos
    precios_rows = leer_csv_dict(PRECIOS_CSV, LIMIT_PRECIOS)
    velas_rows = leer_csv_dict(VELAS_FUERTES_CSV, LIMIT_VELAS_FUERTES)
    mechas_rows = leer_csv_dict(MECHAS_CSV, LIMIT_MECHAS)

    # 2) Analizar
    info_precios = analizar_precios(precios_rows)
    info_velas = analizar_velas_fuertes(velas_rows) if velas_rows else None
    info_mechas = analizar_mechas(mechas_rows) if mechas_rows else None

    # -----------------------------------------------------------
    # BLOQUE 1. RESUMEN FLASH
    # -----------------------------------------------------------
    imprimir_linea()
    print("📌 1. RESUMEN FLASH\n")

    if info_precios is None:
        print("No se han encontrado datos de precios. "
              "Asegúrate de que Matrix V14 ha estado encendido y ha generado CSV.\n")
    else:
        rango = info_precios["rango"]
        precio_inicial = info_precios["precio_inicial"]
        precio_final = info_precios["precio_final"]
        direccion = "lateral"

        if rango >= 0:
            if precio_final > precio_inicial:
                direccion = "toro (subida)"
            elif precio_final < precio_inicial:
                direccion = "oso (bajada)"

        fecha_inicio = (info_precios["primer_dt"].strftime("%d/%m %H:%M")
                        if info_precios["primer_dt"] else "desconocido")
        fecha_fin = (info_precios["ultimo_dt"].strftime("%d/%m %H:%M")
                     if info_precios["ultimo_dt"] else "desconocido")

        print(f"- Periodo analizado: desde {fecha_inicio} hasta {fecha_fin}.")
        print(f"- Precio inicial aprox.: {precio_inicial:.2f}")
        print(f"- Precio final aprox.:   {precio_final:.2f}")
        print(f"- Rango total del periodo: {rango:.2f} $")
        print(f"- Traducción modo bebé: el mercado ha estado en modo **{direccion}**.\n")

    # -----------------------------------------------------------
    # BLOQUE 2. TENDENCIA Y RANGO (lectura educativa)
    # -----------------------------------------------------------
    imprimir_linea()
    print("📈 2. TENDENCIA Y RANGO (LECTURA EDUCATIVA)\n")

    if info_precios is None:
        print("Sin datos de precios no puedo calcular bien el rango ni la tendencia.\n")
    else:
        rango = info_precios["rango"]
        sesiones_counter = info_precios["sesiones_counter"]

        # Definición muy sencilla de rango
        if rango < 500:
            modo_rango = "micro-rango (muy estrecho, casi sin movimiento real)"
        elif rango < 2000:
            modo_rango = "rango normal (se puede trabajar pero con paciencia)"
        else:
            modo_rango = "rango amplio (ha habido oportunidades fuertes)"

        print(f"- Rango aproximado trabajado: {rango:.2f} $.")
        print(f"- Lectura modo bebé: el mercado ha estado en **{modo_rango}**.\n")

        if sesiones_counter:
            mas_activa, cuenta = sesiones_counter.most_common(1)[0]
            print(f"- Sesión con más actividad de precios: {mas_activa} "
                  f"({cuenta} registros aprox.).")
            print("  Traducción: es donde más se ha movido el mercado en este periodo.\n")

    # -----------------------------------------------------------
    # BLOQUE 3. VELAS FUERTES
    # -----------------------------------------------------------
    imprimir_linea()
    print("💥 3. VELAS FUERTES (MOVIMIENTOS RÁPIDOS)\n")

    if info_velas is None:
        print("No se han encontrado datos de velas fuertes o el CSV está vacío.\n")
    else:
        total = info_velas["total"]
        alcistas = info_velas["alcistas"]
        bajistas = info_velas["bajistas"]

        print(f"- Total de velas fuertes detectadas: {total}.")
        print(f"  · Alcistas (toros atacando): {alcistas}.")
        print(f"  · Bajistas (osos atacando): {bajistas}.\n")

        if total > 0:
            if alcistas > bajistas:
                lectura = "los toros han presionado más que los osos."
            elif bajistas > alcistas:
                lectura = "los osos han mandado más que los toros."
            else:
                lectura = "ha habido empate entre toros y osos."
            print(f"- Lectura modo bebé: {lectura}")

            sesiones_velas = info_velas["sesiones_counter"]
            if sesiones_velas:
                mas_activa, cuenta = sesiones_velas.most_common(1)[0]
                print(f"- Sesión con más velas fuertes: {mas_activa} ({cuenta} velas).")
                print("  Traducción: ahí han estado los movimientos rápidos más serios.\n")
        else:
            print("- No se han detectado velas realmente fuertes en este periodo.\n")

    # -----------------------------------------------------------
    # BLOQUE 4. MECHAS Y BARRIDAS
    # -----------------------------------------------------------
    imprimir_linea()
    print("🕯️ 4. MECHAS Y BARRIDAS (CAZA DE IMPACIENTES)\n")

    if info_mechas is None:
        print("No se han encontrado datos de mechas o el CSV está vacío.\n")
    else:
        arriba = info_mechas["arriba"]
        abajo = info_mechas["abajo"]

        print(f"- Mechas largas hacia ARRIBA (barridas de cortos): {arriba}.")
        print(f"- Mechas largas hacia ABAJO (barridas de largos): {abajo}.\n")

        if arriba == 0 and abajo == 0:
            print("- No se han visto grandes barridas. "
                  "El mercado ha estado relativamente limpio en este sentido.\n")
        else:
            if arriba > abajo:
                lectura = ("han cazado más a la gente que se puso corta demasiado pronto; "
                           "los que iban en contra de la subida.")
            elif abajo > arriba:
                lectura = ("han cazado más a la gente que se puso larga sin paciencia; "
                           "los que compraron tarde.")
            else:
                lectura = ("han repartido la caza entre largos y cortos; "
                           "el mercado ha sido muy traicionero para todos.")

            print(f"- Lectura modo bebé: {lectura}\n")

        sesiones_mechas = info_mechas["sesiones_counter"]
        if sesiones_mechas:
            mas_activa, cuenta = sesiones_mechas.most_common(1)[0]
            print(f"- Sesión con más mechas largas: {mas_activa} ({cuenta} mechas).")
            print("  Traducción: ahí han hecho más trampas visuales con velas.\n")

    # -----------------------------------------------------------
    # BLOQUE 5. LECTURA EDUCATIVA FINAL (NO CONSEJO)
    # -----------------------------------------------------------
    imprimir_linea()
    print("🎓 5. LECTURA EDUCATIVA (NO ES CONSEJO DE INVERSIÓN)\n")

    if info_precios is None:
        print("Sin datos suficientes no puedo hacer una lectura educativa completa.\n")
    else:
        rango = info_precios["rango"]
        precio_inicial = info_precios["precio_inicial"]
        precio_final = info_precios["precio_final"]

        # Determinar “sensación general”
        if rango < 500:
            ambiente = ("día de poca acción, mejor para observar, estudiar y "
                        "no forzar operaciones.")
        elif rango < 2000:
            ambiente = ("día normal de rango, se puede trabajar pero con cabeza, "
                        "buscando entradas en los extremos del pasillo.")
        else:
            ambiente = ("día con mucho movimiento, ideal solo si se tiene un plan claro, "
                        "porque también se puede perder rápido si se improvisa.")

        if precio_final > precio_inicial:
            sesgo = "ligeramente alcista (toro suave)."
        elif precio_final < precio_inicial:
            sesgo = "ligeramente bajista (oso suave)."
        else:
            sesgo = "totalmente lateral."

        print(f"- Ambiente general del periodo: {ambiente}")
        print(f"- Sesgo de cierre del precio: {sesgo}\n")

        print("Modo bebé:")
        print("Hoy el mercado ha dado una lección clara sobre paciencia y lectura del rango.")
        print("La idea no es adivinar el futuro, sino entender:")
        print("· Dónde se han movido más los toros y los osos.")
        print("· Cuándo han hecho trampas con mechas y barridas.")
        print("· Qué sesión ha mandado más.\n")

        print("👉 Este informe es SOLO educativo. No te dice 'compra' o 'vende'.")
        print("   Te enseña a leer el comportamiento del precio como un profesional,\n"
              "   pero explicando todo como si se lo contáramos a un niño.\n")

    imprimir_linea()
    print("\nFin del informe Matrix. Puedes cerrar o volver a ejecutar cuando quieras.\n")


if __name__ == "__main__":
    generar_informe()
