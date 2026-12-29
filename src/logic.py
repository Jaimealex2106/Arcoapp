"""
Reglas de negocio del Sistema Arcoíris: rúbricas, miembros, asistencias,
ranking ponderado, encuentros, algoritmo de colores y reportes CSV.

Las exportaciones ya NO escriben archivos en disco: devuelven (nombre, bytes)
y la interfaz decide cómo entregarlos (diálogo Guardar en Windows/Android
o descarga directa en el navegador).
"""
import csv
import io
import sqlite3
from datetime import datetime

import database

COLORES = ["Celeste", "Rojo", "Amarillo", "Café", "Verde", "Blanco"]

MAPA_NOMBRES_CORILLO = {
    "Celeste": "Celeste (Santa María)",
    "Rojo": "Rojo (San Felipe)",
    "Amarillo": "Amarillo (San Pablo)",
    "Café": "Café (San Pedro)",
    "Verde": "Verde (San José)",
    "Blanco": "Blanco (San Juan)",
}
OPCIONES_CORILLO = ["Por Asignar"] + list(MAPA_NOMBRES_CORILLO.values())

# Preencuentro: cada figura equivale a un color/corrillo
FIGURAS = ["Círculo", "Triángulo", "Cuadrado", "Rectángulo", "Rombo", "Estrella"]
COLOR_DE_FIGURA = dict(zip(FIGURAS, COLORES))
FIGURA_DE_COLOR = {c: f for f, c in COLOR_DE_FIGURA.items()}
SIMBOLO_FIGURA = {"Círculo": "●", "Triángulo": "▲", "Cuadrado": "■", "Rectángulo": "▬", "Rombo": "◆", "Estrella": "★"}

NOMBRES_SANTOS = {
    "Celeste": "SANTA MARÍA", "Rojo": "SAN FELIPE", "Amarillo": "SAN PABLO",
    "Café": "SAN PEDRO", "Verde": "SAN JOSÉ", "Blanco": "SAN JUAN",
}

# Palabras que no identifican a una familia si aparecen solas en el campo "tutor"
_TUTORES_GENERICOS = {
    "", "padre", "madre", "papa", "papá", "mama", "mamá", "tutor", "padre/tutor",
    "tutora", "abuela", "abuelo", "tio", "tío", "tia", "tía", "n/a", "na", "ninguno",
    "ninguna", "sin tutor", "-", ".", "no aplica",
}


def conectar_bd():
    return database.conectar_bd()


def inicializar_base_datos():
    database.inicializar_base_de_datos()


def _csv_bytes(filas) -> bytes:
    """Convierte filas a CSV en UTF-8 con BOM (Excel abre bien acentos y ñ)."""
    buffer = io.StringIO()
    csv.writer(buffer).writerows(filas)
    return buffer.getvalue().encode("utf-8-sig")


def _marca_tiempo() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M")


def _lista_historial(texto):
    return [c.strip() for c in (texto or "").split(",") if c.strip()]


def color_corto(corillo):
    """'Rojo (San Felipe)' -> 'Rojo'."""
    if not corillo:
        return ""
    return corillo.split(" (")[0].strip()


# ==================== GESTIÓN DE RÚBRICAS ====================

def obtener_rubricas():
    return obtener_todas_las_rubricas()


def obtener_todas_las_rubricas():
    """Rúbricas estándar (no individuales)."""
    with conectar_bd() as conn:
        return conn.execute(
            "SELECT id, nombre_rubrica FROM rubricas WHERE es_especial = 0 ORDER BY id"
        ).fetchall()


def obtener_rubrica_por_defecto():
    """ID de 'Normal' si existe; si no, la primera rúbrica estándar disponible."""
    with conectar_bd() as conn:
        fila = conn.execute("SELECT id FROM rubricas WHERE nombre_rubrica = 'Normal'").fetchone()
        if not fila:
            fila = conn.execute("SELECT id FROM rubricas WHERE es_especial = 0 ORDER BY id LIMIT 1").fetchone()
    return fila[0] if fila else None


def obtener_rubrica_id_por_nombre(nombre_rubrica):
    with conectar_bd() as conn:
        res = conn.execute("SELECT id FROM rubricas WHERE nombre_rubrica = ?", (nombre_rubrica,)).fetchone()
    return res[0] if res else obtener_rubrica_por_defecto()


def _resolver_rubrica_id(rubrica_id):
    if isinstance(rubrica_id, str):
        if rubrica_id.isdigit():
            return int(rubrica_id)
        return obtener_rubrica_id_por_nombre(rubrica_id)
    if rubrica_id:
        return int(rubrica_id)
    return obtener_rubrica_por_defecto()


def crear_rubrica_vacia(nombre_rubrica):
    with conectar_bd() as conn:
        cur = conn.execute("INSERT INTO rubricas (nombre_rubrica, es_especial) VALUES (?, 0)", (nombre_rubrica,))
        return cur.lastrowid


def crear_rubrica_base(nombre_rubrica, actividades_config=None):
    """Crea una rúbrica estándar. Devuelve (id | None, mensaje)."""
    nombre_rubrica = (nombre_rubrica or "").strip()
    if not nombre_rubrica:
        return None, "El nombre es obligatorio."
    if actividades_config:
        suma = sum(p for _, p in actividades_config)
        if abs(suma - 100.0) > 0.01:
            return None, f"Los porcentajes deben sumar 100% (suma actual: {suma:.1f}%)"
    try:
        with conectar_bd() as conn:
            cur = conn.cursor()
            cur.execute("INSERT INTO rubricas (nombre_rubrica, es_especial) VALUES (?, 0)", (nombre_rubrica,))
            rubrica_id = cur.lastrowid
            for tipo_id, porcentaje in actividades_config or []:
                cur.execute(
                    "INSERT INTO rubrica_actividades (rubrica_id, tipo_actividad_id, porcentaje) VALUES (?, ?, ?)",
                    (rubrica_id, tipo_id, porcentaje),
                )
        return rubrica_id, "Rúbrica creada con éxito"
    except sqlite3.IntegrityError:
        return None, f"Ya existe una rúbrica llamada '{nombre_rubrica}'."


def crear_o_actualizar_rubrica_especial_miembro(m_id, nombre_miembro, actividades_config):
    """Crea o actualiza la rúbrica individual (Caso Especial) de un integrante."""
    suma = sum(p for _, p in actividades_config)
    if abs(suma - 100.0) > 0.01:
        return False, f"Los porcentajes deben sumar 100% (suma actual: {suma:.1f}%)"

    with conectar_bd() as conn:
        cur = conn.cursor()
        res = cur.execute(
            "SELECT r.id, r.es_especial FROM miembros m JOIN rubricas r ON m.rubrica_id = r.id WHERE m.id_unico = ?",
            (m_id,),
        ).fetchone()

        if res and res[1] == 1:
            rubrica_id = res[0]
        else:
            nombre_unico = f"Caso Especial - {nombre_miembro} ({m_id})"
            existente = cur.execute("SELECT id FROM rubricas WHERE nombre_rubrica = ?", (nombre_unico,)).fetchone()
            if existente:
                rubrica_id = existente[0]
            else:
                cur.execute("INSERT INTO rubricas (nombre_rubrica, es_especial) VALUES (?, 1)", (nombre_unico,))
                rubrica_id = cur.lastrowid
            cur.execute("UPDATE miembros SET rubrica_id = ? WHERE id_unico = ?", (rubrica_id, m_id))

        cur.execute("DELETE FROM rubrica_actividades WHERE rubrica_id = ?", (rubrica_id,))
        cur.executemany(
            "INSERT INTO rubrica_actividades (rubrica_id, tipo_actividad_id, porcentaje) VALUES (?, ?, ?)",
            [(rubrica_id, t, p) for t, p in actividades_config],
        )
    return True, "Rúbrica especial asignada correctamente"


def quitar_rubrica_especial_miembro(m_id):
    """Regresa al integrante a la rúbrica 'Normal' y borra su rúbrica individual."""
    por_defecto = obtener_rubrica_por_defecto()
    with conectar_bd() as conn:
        res = conn.execute(
            "SELECT r.id FROM miembros m JOIN rubricas r ON m.rubrica_id = r.id WHERE m.id_unico = ? AND r.es_especial = 1",
            (m_id,),
        ).fetchone()
        conn.execute("UPDATE miembros SET rubrica_id = ? WHERE id_unico = ?", (por_defecto, m_id))
        if res:
            conn.execute("DELETE FROM rubricas WHERE id = ?", (res[0],))
    return True, "El integrante regresó a la rúbrica Normal."


def actualizar_o_crear_rubrica_dinamica_miembro(m_id, nombre_miembro, config_actividades):
    return crear_o_actualizar_rubrica_especial_miembro(m_id, nombre_miembro, config_actividades)


def guardar_rubrica_especial_dinamica(m_id, actividades_config):
    with conectar_bd() as conn:
        res = conn.execute("SELECT nombre_completo FROM miembros WHERE id_unico = ?", (m_id,)).fetchone()
    nombre_m = res[0] if res else "Miembro"
    return crear_o_actualizar_rubrica_especial_miembro(m_id, nombre_m, actividades_config)


def obtener_actividades_de_miembro(m_id):
    """{tipo_id: porcentaje} según la rúbrica del integrante."""
    with conectar_bd() as conn:
        filas = conn.execute("""
            SELECT ra.tipo_actividad_id, ra.porcentaje
            FROM rubrica_actividades ra
            JOIN miembros m ON m.rubrica_id = ra.rubrica_id
            WHERE m.id_unico = ?
        """, (m_id,)).fetchall()
    return {f[0]: f[1] for f in filas}


def obtener_actividades_miembro_especial(m_id):
    return obtener_actividades_de_miembro(m_id)


def obtener_rubrica_de_miembro(m_id):
    with conectar_bd() as conn:
        rubrica = conn.execute("""
            SELECT r.id, r.nombre_rubrica, r.es_especial
            FROM miembros m JOIN rubricas r ON m.rubrica_id = r.id
            WHERE m.id_unico = ?
        """, (m_id,)).fetchone()
    if not rubrica:
        return None
    return {
        "rubrica_id": rubrica[0],
        "nombre_rubrica": rubrica[1],
        "es_especial": rubrica[2],
        "actividades": obtener_actividades_rubrica(rubrica[0]),
    }


def renombrar_rubrica(rubrica_id, nuevo_nombre):
    try:
        with conectar_bd() as conn:
            conn.execute("UPDATE rubricas SET nombre_rubrica = ? WHERE id = ?", (nuevo_nombre.strip(), rubrica_id))
        return True, "Rúbrica renombrada."
    except sqlite3.IntegrityError:
        return False, f"Ya existe una rúbrica llamada '{nuevo_nombre}'."


def eliminar_rubrica(rubrica_id):
    """Devuelve (ok, mensaje). No borra rúbricas en uso ni la última rúbrica estándar."""
    with conectar_bd() as conn:
        en_uso = conn.execute("SELECT COUNT(*) FROM miembros WHERE rubrica_id = ?", (rubrica_id,)).fetchone()[0]
        if en_uso > 0:
            return False, f"Está asignada a {en_uso} integrante(s). Cámbialos de rúbrica primero."
        estandar = conn.execute("SELECT COUNT(*) FROM rubricas WHERE es_especial = 0").fetchone()[0]
        if estandar <= 1:
            return False, "Debe existir al menos una rúbrica estándar."
        conn.execute("DELETE FROM rubricas WHERE id = ?", (rubrica_id,))
    return True, "Rúbrica eliminada."


def suma_porcentajes_rubrica(rubrica_id):
    with conectar_bd() as conn:
        return conn.execute(
            "SELECT COALESCE(SUM(porcentaje), 0) FROM rubrica_actividades WHERE rubrica_id = ?", (rubrica_id,)
        ).fetchone()[0]


# ==================== MIEMBROS ====================

CAMPOS_MIEMBRO = [
    "nombre_completo", "fecha_nacimiento", "edad", "corillo", "ocupacion_actual", "grado_estudio",
    "direccion", "telefono", "telefono_emergencia", "tutor", "telefono_tutor", "encuentro_numero",
    "rubrica_id", "historial_morrales", "activo", "sexo", "salud", "notas",
]
SEXOS = ["Mujer", "Hombre"]


def registrar_miembro(nombre_completo, fecha_nac, edad, corillo, ocupacion, grado_estudio,
                      direccion, telefono, tel_emergencia, tutor, tel_tutor, encuentro_num, rubrica_id,
                      historial_morrales="", sexo=""):
    val_rubrica_id = _resolver_rubrica_id(rubrica_id)
    with conectar_bd() as conn:
        cur = conn.cursor()
        nuevo_id = database.generar_siguiente_id_miembro(cur)
        cur.execute("""
            INSERT INTO miembros (
                id_unico, nombre_completo, fecha_nacimiento, edad, corillo,
                ocupacion_actual, grado_estudio, direccion, telefono,
                telefono_emergencia, tutor, telefono_tutor, encuentro_numero, rubrica_id, historial_morrales, activo, sexo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
        """, (nuevo_id, nombre_completo.strip(), fecha_nac, edad, corillo, ocupacion, grado_estudio,
              direccion, telefono, tel_emergencia, tutor, tel_tutor, encuentro_num, val_rubrica_id,
              historial_morrales or "", sexo or ""))
    return nuevo_id


def obtener_miembro(m_id):
    """Ficha completa de un integrante como diccionario."""
    with conectar_bd() as conn:
        conn.row_factory = sqlite3.Row
        fila = conn.execute("SELECT * FROM miembros WHERE id_unico = ?", (m_id,)).fetchone()
    return dict(fila) if fila else None


def actualizar_miembro_completo(m_id, **campos):
    """Actualiza cualquier subconjunto de los campos de CAMPOS_MIEMBRO."""
    datos = {k: v for k, v in campos.items() if k in CAMPOS_MIEMBRO}
    if "rubrica_id" in datos:
        datos["rubrica_id"] = _resolver_rubrica_id(datos["rubrica_id"])
    if not datos:
        return
    asignaciones = ", ".join(f"{k} = ?" for k in datos)
    with conectar_bd() as conn:
        conn.execute(f"UPDATE miembros SET {asignaciones} WHERE id_unico = ?", (*datos.values(), m_id))
    _limpiar_rubricas_especiales_huerfanas()


def actualizar_miembro(m_id, nombre_completo, corillo, ocupacion, grado_estudio, rubrica_id, historial_morrales=""):
    actualizar_miembro_completo(
        m_id, nombre_completo=nombre_completo, corillo=corillo, ocupacion_actual=ocupacion,
        grado_estudio=grado_estudio, rubrica_id=rubrica_id, historial_morrales=historial_morrales,
    )


def _limpiar_rubricas_especiales_huerfanas():
    with conectar_bd() as conn:
        conn.execute("""
            DELETE FROM rubricas WHERE es_especial = 1
              AND id NOT IN (SELECT rubrica_id FROM miembros WHERE rubrica_id IS NOT NULL)
        """)


def eliminar_miembro(m_id):
    with conectar_bd() as conn:
        conn.execute("DELETE FROM miembros WHERE id_unico = ?", (m_id,))
    _limpiar_rubricas_especiales_huerfanas()


def eliminar_todos_los_miembros():
    return database.vaciar_base_datos()


def obtener_miembros_ordenados(criterio="nombre"):
    """(id, nombre, corillo, ocupación, grado, rúbrica, historial) — 7 columnas."""
    sql = """
        SELECT m.id_unico, m.nombre_completo, m.corillo, m.ocupacion_actual,
               m.grado_estudio, r.nombre_rubrica, m.historial_morrales
        FROM miembros m
        LEFT JOIN rubricas r ON m.rubrica_id = r.id
    """
    if criterio == "id":
        sql += " ORDER BY CAST(SUBSTR(m.id_unico, 5) AS INTEGER) ASC, m.id_unico ASC"
    elif criterio == "corillo":
        sql += " ORDER BY m.corillo ASC, m.nombre_completo ASC"
    else:
        sql += " ORDER BY m.nombre_completo ASC"
    with conectar_bd() as conn:
        return conn.execute(sql).fetchall()


# ==================== ACTIVIDADES Y ASISTENCIAS ====================

def obtener_actividades():
    """(id, tipo, título, fecha) de la más reciente a la más antigua."""
    with conectar_bd() as conn:
        return conn.execute("""
            SELECT a.id, ta.nombre_actividad, a.titulo_descripcion, a.fecha
            FROM actividades a
            JOIN tipos_actividades ta ON a.tipo_id = ta.id
            ORDER BY a.fecha DESC, a.id DESC
        """).fetchall()


def crear_actividad(tipo, titulo_descripcion, fecha):
    if isinstance(tipo, str) and not tipo.isdigit():
        tipo_id = crear_tipo_actividad(tipo)
    else:
        tipo_id = int(tipo)
    with conectar_bd() as conn:
        cur = conn.execute(
            "INSERT INTO actividades (tipo_id, titulo_descripcion, fecha) VALUES (?, ?, ?)",
            (tipo_id, titulo_descripcion, fecha.strip()),
        )
        return cur.lastrowid


def eliminar_actividad(act_id):
    with conectar_bd() as conn:
        conn.execute("DELETE FROM actividades WHERE id = ?", (int(act_id),))


def contar_asistentes(act_id):
    with conectar_bd() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM asistencias WHERE actividad_id = ? AND asistio = 1", (int(act_id),)
        ).fetchone()[0]


def marcar_asistencia(id_miembro, id_actividad, asistio):
    """Marca presente/falta. Estar presente quita el permiso (el permiso es para quien falta)."""
    val = 1 if (asistio is True or asistio == 1 or asistio == "Presente") else 0
    with conectar_bd() as conn:
        conn.execute("""
            INSERT INTO asistencias (miembro_id, actividad_id, asistio, permiso) VALUES (?, ?, ?, 0)
            ON CONFLICT(miembro_id, actividad_id) DO UPDATE SET
                asistio = excluded.asistio,
                permiso = CASE WHEN excluded.asistio = 1 THEN 0 ELSE asistencias.permiso END
        """, (id_miembro, id_actividad, val))


def marcar_permiso(id_miembro, id_actividad, permiso):
    """Marca que el integrante avisó y tenía permiso para faltar a esta actividad.
    Con permiso queda como no presente (si estaba presente se desmarca)."""
    val = 1 if (permiso is True or permiso == 1) else 0
    with conectar_bd() as conn:
        conn.execute("""
            INSERT INTO asistencias (miembro_id, actividad_id, asistio, permiso) VALUES (?, ?, 0, ?)
            ON CONFLICT(miembro_id, actividad_id) DO UPDATE SET
                permiso = excluded.permiso,
                asistio = CASE WHEN excluded.permiso = 1 THEN 0 ELSE asistencias.asistio END
        """, (id_miembro, id_actividad, val))


def contar_permisos(act_id):
    with conectar_bd() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM asistencias WHERE actividad_id = ? AND permiso = 1 AND asistio = 0",
            (int(act_id),)).fetchone()[0]


def obtener_estado_asistencia(id_actividad):
    with conectar_bd() as conn:
        filas = conn.execute("SELECT miembro_id, asistio FROM asistencias WHERE actividad_id = ?", (id_actividad,)).fetchall()
    return {f[0]: f[1] for f in filas}


def obtener_permisos(id_actividad):
    """{miembro_id: 1} de quienes tienen permiso en la actividad."""
    with conectar_bd() as conn:
        filas = conn.execute(
            "SELECT miembro_id FROM asistencias WHERE actividad_id = ? AND permiso = 1 AND asistio = 0",
            (id_actividad,)).fetchall()
    return {f[0]: 1 for f in filas}


# ==================== RANKING PONDERADO ====================

def obtener_ranking_servidores(fecha_inicio=None, fecha_fin=None):
    """Puntaje = Σ (asistencias del tipo i / actividades realizadas del tipo i) × porcentaje_i"""
    filtro, params = "", []
    if fecha_inicio and fecha_inicio.strip():
        filtro += " AND act.fecha >= ?"
        params.append(fecha_inicio.strip())
    if fecha_fin and fecha_fin.strip():
        filtro += " AND act.fecha <= ?"
        params.append(fecha_fin.strip())

    with conectar_bd() as conn:
        miembros = conn.execute(
            "SELECT id_unico, nombre_completo, corillo, rubrica_id FROM miembros WHERE COALESCE(activo, 1) = 1"
        ).fetchall()

        conteo_por_tipo = dict(conn.execute(
            f"SELECT act.tipo_id, COUNT(*) FROM actividades act WHERE 1=1{filtro} GROUP BY act.tipo_id", params
        ).fetchall())
        total_actividades = sum(conteo_por_tipo.values())

        # Asistencias por (miembro, tipo) en una sola consulta
        asistencias = {}
        for m_id, tipo_id, n in conn.execute(f"""
            SELECT a.miembro_id, act.tipo_id, COUNT(*)
            FROM asistencias a JOIN actividades act ON a.actividad_id = act.id
            WHERE a.asistio = 1{filtro}
            GROUP BY a.miembro_id, act.tipo_id
        """, params):
            asistencias[(m_id, tipo_id)] = n

        # Permisos (faltó con permiso) por (miembro, tipo): solo sirven para desempatar
        permisos = {}
        for m_id, tipo_id, n in conn.execute(f"""
            SELECT a.miembro_id, act.tipo_id, COUNT(*)
            FROM asistencias a JOIN actividades act ON a.actividad_id = act.id
            WHERE a.permiso = 1 AND a.asistio = 0{filtro}
            GROUP BY a.miembro_id, act.tipo_id
        """, params):
            permisos[(m_id, tipo_id)] = n

        pesos = {}
        for r_id, tipo_id, porc in conn.execute(
            "SELECT rubrica_id, tipo_actividad_id, porcentaje FROM rubrica_actividades"
        ):
            pesos.setdefault(r_id, []).append((tipo_id, porc))

    ranking = []
    for m_id, nombre, corillo, rubrica_id in miembros:
        puntaje, total_asist, total_perm = 0.0, 0, 0
        for tipo_id, porcentaje in pesos.get(rubrica_id, []):
            asist = asistencias.get((m_id, tipo_id), 0)
            total_asist += asist
            total_perm += permisos.get((m_id, tipo_id), 0)
            eventos = conteo_por_tipo.get(tipo_id, 0)
            if eventos > 0:
                puntaje += (asist / eventos) * porcentaje
        ranking.append({
            "id": m_id,
            "nombre": nombre,
            "corillo": corillo or "Sin Corillo",
            "asistencias": total_asist,
            "permisos": total_perm,
            "total_actividades": total_actividades,
            "puntaje": round(puntaje, 1),
        })

    # Desempate: mismo puntaje → más asistencias → más permisos → nombre
    ranking.sort(key=lambda x: (-x["puntaje"], -x["asistencias"], -x["permisos"], x["nombre"]))
    return ranking


def obtener_ranking_acumulado(fecha_inicio=None, fecha_fin=None):
    return obtener_ranking_servidores(fecha_inicio, fecha_fin)


# ==================== TIPOS DE ACTIVIDAD ====================

def obtener_tipos_actividades():
    with conectar_bd() as conn:
        return conn.execute("SELECT id, nombre_actividad FROM tipos_actividades ORDER BY nombre_actividad").fetchall()


def obtener_actividades_rubrica(rubrica_id):
    """(ra.id, tipo_id, nombre_actividad, porcentaje)"""
    with conectar_bd() as conn:
        return conn.execute("""
            SELECT ra.id, ta.id, ta.nombre_actividad, ra.porcentaje
            FROM rubrica_actividades ra
            JOIN tipos_actividades ta ON ra.tipo_actividad_id = ta.id
            WHERE ra.rubrica_id = ?
            ORDER BY ta.nombre_actividad
        """, (rubrica_id,)).fetchall()


def crear_tipo_actividad(nombre_actividad):
    """Crea un tipo de actividad global; si ya existe devuelve su id."""
    nombre = nombre_actividad.strip().lower()
    with conectar_bd() as conn:
        res = conn.execute("SELECT id FROM tipos_actividades WHERE nombre_actividad = ?", (nombre,)).fetchone()
        if res:
            return res[0]
        return conn.execute("INSERT INTO tipos_actividades (nombre_actividad) VALUES (?)", (nombre,)).lastrowid


def existe_tipo_actividad(nombre_actividad):
    with conectar_bd() as conn:
        return conn.execute(
            "SELECT 1 FROM tipos_actividades WHERE nombre_actividad = ?", (nombre_actividad.strip().lower(),)
        ).fetchone() is not None


def actualizar_actividades_rubrica(rubrica_id, actividades_config):
    suma = sum(p for _, p in actividades_config)
    if abs(suma - 100.0) > 0.01:
        return False, f"Los porcentajes deben sumar 100% (suma actual: {suma:.1f}%)"
    with conectar_bd() as conn:
        conn.execute("DELETE FROM rubrica_actividades WHERE rubrica_id = ?", (rubrica_id,))
        conn.executemany(
            "INSERT INTO rubrica_actividades (rubrica_id, tipo_actividad_id, porcentaje) VALUES (?, ?, ?)",
            [(rubrica_id, t, p) for t, p in actividades_config],
        )
    return True, "Actividades actualizadas correctamente"


def agregar_actividad_rubrica(rubrica_id, tipo_actividad_id, porcentaje):
    try:
        with conectar_bd() as conn:
            conn.execute(
                "INSERT INTO rubrica_actividades (rubrica_id, tipo_actividad_id, porcentaje) VALUES (?, ?, ?)",
                (rubrica_id, tipo_actividad_id, porcentaje),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def eliminar_actividad_rubrica(rubrica_id, tipo_actividad_id):
    with conectar_bd() as conn:
        conn.execute(
            "DELETE FROM rubrica_actividades WHERE rubrica_id = ? AND tipo_actividad_id = ?",
            (rubrica_id, tipo_actividad_id),
        )


# ==================== ENCUENTROS / RETIROS ====================

def crear_retiro(numero, descripcion):
    try:
        with conectar_bd() as conn:
            conn.execute(
                "INSERT INTO retiros (numero, descripcion, fecha) VALUES (?, ?, ?)",
                (int(numero), (descripcion or "").strip() or f"Encuentro #{numero}", datetime.now().strftime("%Y-%m-%d")),
            )
        return True, f"Encuentro #{numero} creado correctamente."
    except sqlite3.IntegrityError:
        return False, f"El Encuentro #{numero} ya existe."
    except Exception as e:
        return False, f"Error BD: {e}"


def obtener_retiros():
    with conectar_bd() as conn:
        return conn.execute("SELECT numero, descripcion FROM retiros ORDER BY numero DESC").fetchall()


def ultimo_numero_retiro():
    with conectar_bd() as conn:
        return conn.execute("SELECT MAX(numero) FROM retiros").fetchone()[0]


def existe_retiro(numero) -> bool:
    try:
        with conectar_bd() as conn:
            return conn.execute("SELECT 1 FROM retiros WHERE numero = ?", (int(numero),)).fetchone() is not None
    except (ValueError, TypeError):
        return False


def agregar_participante(retiro_numero, miembro_id, tipo, rol="", corillo=""):
    try:
        with conectar_bd() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO participaciones (retiro_numero, miembro_id, tipo_participacion, rol, corillo_asignado)
                VALUES (?, ?, ?, ?, ?)
            """, (retiro_numero, miembro_id, tipo, rol or "", corillo or "Por Asignar"))
        return True, f"Participante agregado como {tipo}."
    except Exception as e:
        return False, f"Error al agregar participante: {e}"


def eliminar_participante_retiro(retiro_numero, miembro_id):
    """Quita a alguien de un encuentro y revierte el color que se le había sumado al historial."""
    try:
        with conectar_bd() as conn:
            cur = conn.cursor()
            fila = cur.execute(
                "SELECT corillo_asignado, tipo_participacion FROM participaciones WHERE retiro_numero = ? AND miembro_id = ?",
                (retiro_numero, miembro_id),
            ).fetchone()
            if fila and fila[0] in COLORES:
                hist = cur.execute("SELECT historial_morrales FROM miembros WHERE id_unico = ?", (miembro_id,)).fetchone()
                lista = _lista_historial(hist[0] if hist else "")
                if lista and lista[-1] == fila[0]:
                    lista.pop()
                    corillo = MAPA_NOMBRES_CORILLO.get(lista[-1]) if lista else "Por Asignar"
                    cur.execute(
                        "UPDATE miembros SET historial_morrales = ?, corillo = ? WHERE id_unico = ?",
                        (",".join(lista), corillo, miembro_id),
                    )
            cur.execute("DELETE FROM participaciones WHERE retiro_numero = ? AND miembro_id = ?", (retiro_numero, miembro_id))
        return True, "Participante eliminado del encuentro."
    except Exception as e:
        return False, f"Error al eliminar del encuentro: {e}"


def obtener_candidatos_retiro(retiro_numero, tipo_candidato="Encuentrista"):
    """Miembros activos que AÚN NO están inscritos en el encuentro."""
    with conectar_bd() as conn:
        if tipo_candidato == "Encuentrista":
            return conn.execute("""
                SELECT m.id_unico, m.nombre_completo, m.corillo
                FROM miembros m
                WHERE COALESCE(m.activo, 1) = 1
                  AND (m.corillo IS NULL OR m.corillo = '' OR m.corillo = 'Por Asignar')
                  AND m.id_unico NOT IN (SELECT miembro_id FROM participaciones WHERE retiro_numero = ?)
                ORDER BY CAST(SUBSTR(m.id_unico, 5) AS INTEGER) DESC, m.nombre_completo ASC
            """, (retiro_numero,)).fetchall()
        return conn.execute("""
            SELECT m.id_unico, m.nombre_completo, m.corillo
            FROM miembros m
            WHERE COALESCE(m.activo, 1) = 1
              AND m.id_unico NOT IN (SELECT miembro_id FROM participaciones WHERE retiro_numero = ?)
            ORDER BY
                CASE WHEN m.corillo IS NOT NULL AND m.corillo != '' AND m.corillo != 'Por Asignar' THEN 0 ELSE 1 END,
                m.nombre_completo ASC
        """, (retiro_numero,)).fetchall()


def matricular_todos_los_nuevos(retiro_numero):
    try:
        candidatos = obtener_candidatos_retiro(retiro_numero, "Encuentrista")
        if not candidatos:
            return False, "No hay encuentristas nuevos pendientes por matricular."
        with conectar_bd() as conn:
            conn.executemany("""
                INSERT OR IGNORE INTO participaciones (retiro_numero, miembro_id, tipo_participacion, rol, corillo_asignado)
                VALUES (?, ?, 'Encuentrista', '', 'Por Asignar')
            """, [(retiro_numero, c[0]) for c in candidatos])
        return True, f"✅ Se matricularon {len(candidatos)} encuentristas nuevos."
    except Exception as e:
        return False, f"Error en matrícula masiva: {e}"


def obtener_participantes_retiro(retiro_numero, tipo):
    with conectar_bd() as conn:
        return conn.execute("""
            SELECT p.miembro_id, m.nombre_completo, p.rol, p.corillo_asignado, m.tutor
            FROM participaciones p JOIN miembros m ON p.miembro_id = m.id_unico
            WHERE p.retiro_numero = ? AND p.tipo_participacion = ?
        """, (retiro_numero, tipo)).fetchall()


def obtener_todos_participantes_edicion(retiro_numero):
    """(id, nombre, tipo, color, rol) de todos los inscritos del encuentro."""
    with conectar_bd() as conn:
        return conn.execute("""
            SELECT p.miembro_id, m.nombre_completo, p.tipo_participacion,
                   COALESCE(NULLIF(p.corillo_asignado, ''), 'Por Asignar'), COALESCE(p.rol, '')
            FROM participaciones p JOIN miembros m ON p.miembro_id = m.id_unico
            WHERE p.retiro_numero = ?
            ORDER BY p.tipo_participacion DESC, m.nombre_completo ASC
        """, (retiro_numero,)).fetchall()


def obtener_participantes_detallados_retiro(retiro_numero, tipo):
    with conectar_bd() as conn:
        return conn.execute("""
            SELECT p.miembro_id, m.nombre_completo, p.rol, p.corillo_asignado,
                   m.direccion, m.telefono, m.fecha_nacimiento, m.edad, m.tutor, m.corillo
            FROM participaciones p JOIN miembros m ON p.miembro_id = m.id_unico
            WHERE p.retiro_numero = ? AND p.tipo_participacion = ?
            ORDER BY m.nombre_completo ASC
        """, (retiro_numero, tipo)).fetchall()


# ==================== ALGORITMO DE COLORES ====================

def _llave_familia(nombre, tutor):
    tutor_limpio = (tutor or "").strip().lower()
    if len(tutor_limpio) > 3 and tutor_limpio not in _TUTORES_GENERICOS:
        return "tutor:" + tutor_limpio
    partes = (nombre or "").strip().lower().split()
    return "apellidos:" + " ".join(partes[-2:]) if len(partes) >= 3 else "solo:" + (nombre or "").strip().lower()


def _llaves_familia(nombre, tutor):
    """Un chico es familiar de otro si comparten tutor O los dos apellidos."""
    llaves = []
    t = _normalizar_nombre(tutor)
    if len(t) > 3 and t not in _TUTORES_GENERICOS and (tutor or "").strip().lower() not in _TUTORES_GENERICOS:
        llaves.append("tutor:" + t)
    partes = _normalizar_nombre(nombre).split()
    if len(partes) >= 3:
        llaves.append("apellidos:" + " ".join(partes[-2:]))
    return llaves


def _grupos_familia(personas):
    """personas: [(id, nombre, tutor)] → {id: id_de_su_familia}. Une por tutor o por apellidos."""
    padre = {}

    def raiz(x):
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    primero = {}
    for m_id, nombre, tutor in personas:
        padre.setdefault(m_id, m_id)
        for llave in _llaves_familia(nombre, tutor):
            if llave in primero:
                a, b = raiz(m_id), raiz(primero[llave])
                if a != b:
                    padre[a] = b
            else:
                primero[llave] = m_id
    return {m: raiz(m) for m in padre}


def edad_de(fecha_nacimiento, edad_guardada=None):
    """Edad calculada a hoy desde la fecha de nacimiento; si no hay fecha, la edad guardada."""
    try:
        nac = datetime.strptime((fecha_nacimiento or "").strip(), "%Y-%m-%d")
        hoy = datetime.now()
        return hoy.year - nac.year - ((hoy.month, hoy.day) < (nac.month, nac.day))
    except ValueError:
        try:
            return int(edad_guardada) if edad_guardada not in (None, "", 0) else None
        except (TypeError, ValueError):
            return None


def distribuir_corillos_automaticamente(retiro_numero):
    """Encuentristas: los familiares NUNCA en el mismo color, mismo número por color y, dentro de eso,
    edades y sexos lo más parejos posible. Quien vivió el preencuentro conserva el color de su figura
    (salvo que un familiar ya tenga ese color). Repetible sin ensuciar el historial."""
    try:
        with conectar_bd() as conn:
            cur = conn.cursor()
            filas = cur.execute("""
                SELECT p.miembro_id, m.nombre_completo, m.tutor, p.corillo_asignado, m.historial_morrales,
                       m.fecha_nacimiento, m.edad, COALESCE(m.sexo, ''), COALESCE(p.figura, '')
                FROM participaciones p JOIN miembros m ON p.miembro_id = m.id_unico
                WHERE p.retiro_numero = ? AND p.tipo_participacion = 'Encuentrista'
                ORDER BY CAST(SUBSTR(p.miembro_id, 5) AS INTEGER)
            """, (retiro_numero,)).fetchall()
            if not filas:
                return False, "No hay encuentristas registrados en este encuentro."

            grupo_de = _grupos_familia([(f[0], f[1], f[2]) for f in filas])
            personas = []
            edades_conocidas = []
            for m_id, nombre, tutor, previo, hist, fnac, edad, sexo, figura in filas:
                e = edad_de(fnac, edad)
                if e is not None:
                    edades_conocidas.append(e)
                personas.append({"id": m_id, "previo": previo, "hist": hist, "edad": e, "sexo": sexo,
                                 "fijo": COLOR_DE_FIGURA.get(figura), "fam": grupo_de[m_id]})
            edad_media = sum(edades_conocidas) / len(edades_conocidas) if edades_conocidas else 0
            tam_familia = {}
            for p in personas:
                tam_familia[p["fam"]] = tam_familia.get(p["fam"], 0) + 1

            conteo = {c: 0 for c in COLORES}
            suma_edad = {c: 0.0 for c in COLORES}
            n_edad = {c: 0 for c in COLORES}
            por_sexo = {c: {} for c in COLORES}
            colores_familia = {}

            def costo(color, p):
                """Menor es mejor: qué tanto se aleja el color de la edad media y cuántos del mismo sexo ya tiene."""
                total_n = n_edad[color] + (1 if p["edad"] is not None else 0)
                suma = suma_edad[color] + (p["edad"] or 0)
                desv_edad = abs(suma / total_n - edad_media) if total_n else 0
                mismo_sexo = por_sexo[color].get(p["sexo"], 0) if p["sexo"] else 0
                return desv_edad + mismo_sexo * 0.5

            def aplicar(p, color):
                conteo[color] += 1
                colores_familia.setdefault(p["fam"], set()).add(color)
                if p["edad"] is not None:
                    suma_edad[color] += p["edad"]
                    n_edad[color] += 1
                if p["sexo"]:
                    por_sexo[color][p["sexo"]] = por_sexo[color].get(p["sexo"], 0) + 1
                lista = _lista_historial(p["hist"])
                if p["previo"] in COLORES and lista and lista[-1] == p["previo"]:
                    lista.pop()
                if color not in lista:
                    lista.append(color)
                cur.execute(
                    "UPDATE participaciones SET corillo_asignado = ? WHERE retiro_numero = ? AND miembro_id = ?",
                    (color, retiro_numero, p["id"]),
                )
                cur.execute(
                    "UPDATE miembros SET corillo = ?, encuentro_numero = ?, historial_morrales = ? WHERE id_unico = ?",
                    (MAPA_NOMBRES_CORILLO[color], retiro_numero, ",".join(lista), p["id"]),
                )

            # 1) Quien vivió el preencuentro conserva el color de su figura, si ningún familiar lo tiene ya
            con_figura, movidos, pendientes = 0, 0, []
            for p in personas:
                if p["fijo"] and p["fijo"] not in colores_familia.get(p["fam"], set()):
                    aplicar(p, p["fijo"])
                    con_figura += 1
                else:
                    movidos += 1 if p["fijo"] else 0
                    pendientes.append(p)

            # 2) Familias grandes primero (son las más difíciles de separar); luego los demás
            #    alternando mayores y menores para emparejar edades
            en_familia = sorted([p for p in pendientes if tam_familia[p["fam"]] > 1],
                                key=lambda p: (-tam_familia[p["fam"]], p["fam"]))
            solos = sorted([p for p in pendientes if tam_familia[p["fam"]] == 1],
                           key=lambda p: (p["edad"] is None, p["edad"] or 0))
            intercalados = []
            while solos:
                intercalados.append(solos.pop(-1))
                if solos:
                    intercalados.append(solos.pop(0))

            for p in en_familia + intercalados:
                ocupados = colores_familia.get(p["fam"], set())
                permitidos = [c for c in COLORES if c not in ocupados] or list(COLORES)
                minimo = min(conteo[c] for c in permitidos)
                candidatos = [c for c in permitidos if conteo[c] == minimo]
                aplicar(p, min(candidatos, key=lambda c: (costo(c, p), COLORES.index(c))))

        resumen = ", ".join(
            f"{c}: {n}" + (f" (≈{suma_edad[c] / n_edad[c]:.0f} años)" if n_edad[c] else "") for c, n in conteo.items()
        )
        extra = f" ({con_figura} conservaron el color de su figura del preencuentro)" if con_figura else ""
        if movidos:
            extra += f" ({movidos} cambiaron de color para no quedar con un familiar)"
        return True, f"Encuentristas distribuidos, familias separadas{extra} → {resumen}."
    except Exception as e:
        return False, f"Error en el algoritmo: {e}"


def _opciones_color_servidor(lista_hist):
    """Colores que aún no ha vivido; si ya vivió los 6, los 4 que vivió hace más tiempo."""
    vividos = set(lista_hist)
    no_vividos = [c for c in COLORES if c not in vividos]
    if no_vividos:
        return no_vividos
    ultima_vez = {c: max(i for i, x in enumerate(lista_hist) if x == c) for c in COLORES}
    return sorted(COLORES, key=lambda c: ultima_vez[c])[:4]


def asignar_colores_servidores_por_historial(retiro_numero):
    """Servidores: color que no hayan vivido, equilibrando cuántos hay por color.
    Se asigna primero a quien tiene menos opciones. Repetible sin duplicar historial."""
    try:
        with conectar_bd() as conn:
            cur = conn.cursor()
            servidores = cur.execute("""
                SELECT p.miembro_id, p.corillo_asignado, m.historial_morrales
                FROM participaciones p JOIN miembros m ON p.miembro_id = m.id_unico
                WHERE p.retiro_numero = ? AND p.tipo_participacion = 'Servidor'
                ORDER BY m.nombre_completo
            """, (retiro_numero,)).fetchall()
            if not servidores:
                return False, "No hay servidores registrados en este encuentro."

            preparados = []
            for m_id, previo, hist in servidores:
                lista = _lista_historial(hist)
                if previo in COLORES and lista and lista[-1] == previo:
                    lista.pop()
                preparados.append((m_id, lista, _opciones_color_servidor(lista)))
            preparados.sort(key=lambda x: len(x[2]))

            conteo = {c: 0 for c in COLORES}
            for m_id, lista, opciones in preparados:
                nuevo = min(opciones, key=lambda c: (conteo[c], COLORES.index(c)))
                conteo[nuevo] += 1
                lista.append(nuevo)
                cur.execute(
                    "UPDATE participaciones SET corillo_asignado = ? WHERE retiro_numero = ? AND miembro_id = ?",
                    (nuevo, retiro_numero, m_id),
                )
                cur.execute(
                    "UPDATE miembros SET corillo = ?, historial_morrales = ? WHERE id_unico = ?",
                    (MAPA_NOMBRES_CORILLO[nuevo], ",".join(lista), m_id),
                )
        resumen = ", ".join(f"{c}: {n}" for c, n in conteo.items())
        return True, f"Servidores asignados ({resumen})."
    except Exception as e:
        return False, f"Error en historial de servidores: {e}"


def actualizar_corillo_individual(retiro_numero, miembro_id, nuevo_corillo):
    """Cambio manual de color en la previsualización. Corrige el historial sin pisar encuentros anteriores."""
    try:
        with conectar_bd() as conn:
            cur = conn.cursor()
            fila = cur.execute(
                "SELECT corillo_asignado, tipo_participacion FROM participaciones WHERE retiro_numero = ? AND miembro_id = ?",
                (retiro_numero, miembro_id),
            ).fetchone()
            if not fila:
                return False
            previo, tipo = fila
            hist = cur.execute("SELECT historial_morrales FROM miembros WHERE id_unico = ?", (miembro_id,)).fetchone()
            lista = _lista_historial(hist[0] if hist else "")

            if previo in COLORES and lista and lista[-1] == previo:
                lista.pop()
            if nuevo_corillo in COLORES:
                lista.append(nuevo_corillo)
                corillo_miembro = MAPA_NOMBRES_CORILLO[nuevo_corillo]
            elif tipo == "Encuentrista":
                corillo_miembro = "Por Asignar"
            else:
                corillo_miembro = MAPA_NOMBRES_CORILLO.get(lista[-1]) if lista else "Por Asignar"

            cur.execute(
                "UPDATE participaciones SET corillo_asignado = ? WHERE retiro_numero = ? AND miembro_id = ?",
                (nuevo_corillo, retiro_numero, miembro_id),
            )
            cur.execute(
                "UPDATE miembros SET corillo = ?, historial_morrales = ? WHERE id_unico = ?",
                (corillo_miembro, ",".join(lista), miembro_id),
            )
        return True
    except Exception:
        return False


# ==================== REPORTES CSV (devuelven nombre y bytes) ====================

def generar_csv_directorio():
    with conectar_bd() as conn:
        datos = conn.execute("""
            SELECT m.encuentro_numero, m.corillo, m.id_unico, m.nombre_completo, m.sexo, m.fecha_nacimiento, m.edad,
                   m.telefono, m.telefono_emergencia, m.tutor, m.telefono_tutor, m.direccion,
                   m.ocupacion_actual, m.grado_estudio, r.nombre_rubrica, m.historial_morrales
            FROM miembros m LEFT JOIN rubricas r ON m.rubrica_id = r.id
            ORDER BY CAST(m.encuentro_numero AS INTEGER) ASC, m.corillo ASC, m.nombre_completo ASC
        """).fetchall()
    filas = [[
        "No. Encuentro", "Corillo", "ID", "Nombre Completo", "Sexo", "Fecha Nac.", "Edad", "Teléfono",
        "Tel. Emergencia", "Tutor", "Tel. Tutor", "Dirección", "Ocupación", "Grado", "Rúbrica", "Historial Morrales",
    ]] + [list(d) for d in datos]
    return f"Directorio_Arcoiris_{_marca_tiempo()}.csv", _csv_bytes(filas)


def generar_csv_asistencia(act_id, criterio="nombre"):
    act = None
    with conectar_bd() as conn:
        if act_id:
            act = conn.execute("""
                SELECT ta.nombre_actividad, a.titulo_descripcion, a.fecha
                FROM actividades a JOIN tipos_actividades ta ON a.tipo_id = ta.id WHERE a.id = ?
            """, (act_id,)).fetchone()
    estado = obtener_estado_asistencia(act_id) if act_id else {}
    permisos = obtener_permisos(act_id) if act_id else {}
    filas = []
    if act:
        filas.append([f"Actividad: {act[0]} - {act[1]}", f"Fecha: {act[2]}"])
        filas.append([])
    filas.append(["ID", "Nombre", "Corillo", "Rúbrica", "Estado", "Permiso"])
    presentes = 0
    con_permiso = 0
    inactivos = ids_inactivos()
    for m_id, nombre, corillo, _ocup, _grado, rubrica, _hist in obtener_miembros_ordenados(criterio):
        if m_id in inactivos:
            continue
        asistio = estado.get(m_id, 0) == 1
        permiso = (not asistio) and m_id in permisos
        presentes += asistio
        con_permiso += permiso
        estado_txt = "Asistió" if asistio else ("Permiso" if permiso else "Falta")
        filas.append([m_id, nombre, corillo or "", rubrica or "", estado_txt, "P" if permiso else ""])
    filas.append([])
    filas.append(["", "Total presentes", presentes])
    filas.append(["", "Total con permiso", con_permiso])
    fecha = act[2] if act else datetime.now().strftime("%Y-%m-%d")
    return f"Asistencia_{fecha}_{_marca_tiempo()}.csv", _csv_bytes(filas)


def generar_csv_ranking(fecha_inicio=None, fecha_fin=None):
    filas = []
    if fecha_inicio or fecha_fin:
        filas.append([f"Periodo: {fecha_inicio or 'inicio'} a {fecha_fin or 'hoy'}"])
        filas.append([])
    filas.append(["Lugar", "ID", "Nombre", "Corillo", "Asistencias", "Permisos", "Total Actividades", "Puntaje (%)"])
    for lugar, it in enumerate(obtener_ranking_servidores(fecha_inicio, fecha_fin), start=1):
        filas.append([lugar, it["id"], it["nombre"], it["corillo"], it["asistencias"], it["permisos"], it["total_actividades"], it["puntaje"]])
    filas += [[], ["PROMEDIO POR CORRILLO"], ["Lugar", "Corrillo", "Integrantes", "Promedio (%)"]]
    for lugar, g in enumerate(ranking_por_corrillo(fecha_inicio, fecha_fin), start=1):
        filas.append([lugar, g["color"], g["integrantes"], g["promedio"]])
    return f"Ranking_Arcoiris_{_marca_tiempo()}.csv", _csv_bytes(filas)


def generar_csv_listas_encuentro(retiro_numero):
    servidores = obtener_participantes_detallados_retiro(retiro_numero, "Servidor")
    encuentristas = obtener_participantes_detallados_retiro(retiro_numero, "Encuentrista")
    filas = []

    # SECCIÓN 1: SERVIDORES
    filas.append(["", "", "", "S E R V I D O R E S", "", "", "", "", ""])
    filas.append(["No.", "NOMBRE", "ROL", "CORRILLO", "DIRECCION", "TELEFONO", "FECHA DE NAC.", "EDAD", "TUTOR"])
    lista_serv = []
    for s in servidores:
        color = s[3] if s[3] in COLORES else color_corto(s[9])
        corillo_txt = MAPA_NOMBRES_CORILLO.get(color, "Sin Corillo")
        lista_serv.append((corillo_txt, s[1], s[2] or "Servidor", s[4], s[5], s[6], s[7], s[8]))
    lista_serv.sort(key=lambda x: (x[0], x[1]))
    for i, s in enumerate(lista_serv, start=1):
        filas.append([i, s[1], s[2], s[0], s[3], s[4], s[5], s[6], s[7]])
    filas += [[], []]

    # SECCIÓN 2: ENCUENTRISTAS POR CORRILLO
    por_color = {}
    for e in encuentristas:
        por_color.setdefault(e[3] if e[3] in COLORES else "SIN ASIGNAR", []).append(e)
    orden = [c for c in COLORES if c in por_color] + (["SIN ASIGNAR"] if "SIN ASIGNAR" in por_color else [])
    for color in orden:
        lista = por_color[color]
        if color in NOMBRES_SANTOS:
            titulo = f"CORRILLO DE {NOMBRES_SANTOS[color]} ({color.upper()}) - TOTAL: {len(lista)} INTEGRANTES"
        else:
            titulo = f"ENCUENTRISTAS SIN CORRILLO ASIGNADO - TOTAL: {len(lista)}"
        filas.append(["", "", titulo, "", "", "", ""])
        filas.append(["No.", "NOMBRE", "DIRECCION", "TELEFONO", "FECHA DE NAC.", "EDAD", "TUTOR"])
        for i, e in enumerate(lista, start=1):
            filas.append([i, e[1], e[4], e[5], e[6], e[7], e[8]])
        filas += [[], []]

    return f"Listas_Encuentro_{retiro_numero}_{_marca_tiempo()}.csv", _csv_bytes(filas)


# ==================== FUNCIONES NUEVAS v2.1 ====================

def ids_inactivos():
    with conectar_bd() as conn:
        return {r[0] for r in conn.execute("SELECT id_unico FROM miembros WHERE COALESCE(activo, 1) = 0")}


def marcar_asistencia_masiva(ids_miembros, id_actividad, asistio=1):
    with conectar_bd() as conn:
        conn.executemany("""
            INSERT INTO asistencias (miembro_id, actividad_id, asistio, permiso) VALUES (?, ?, ?, 0)
            ON CONFLICT(miembro_id, actividad_id) DO UPDATE SET
                asistio = excluded.asistio,
                permiso = CASE WHEN excluded.asistio = 1 THEN 0 ELSE asistencias.permiso END
        """, [(m, id_actividad, 1 if asistio else 0) for m in ids_miembros])
    return len(ids_miembros)


def ranking_por_corrillo(fecha_inicio=None, fecha_fin=None):
    """Promedio del puntaje de los integrantes activos de cada color."""
    grupos = {}
    for it in obtener_ranking_servidores(fecha_inicio, fecha_fin):
        color = color_corto(it["corillo"])
        if color in COLORES:
            grupos.setdefault(color, []).append(it["puntaje"])
    resultado = [
        {"color": c, "integrantes": len(v), "promedio": round(sum(v) / len(v), 1)}
        for c, v in grupos.items()
    ]
    resultado.sort(key=lambda x: -x["promedio"])
    return resultado


def historial_asistencia_miembro(m_id, fecha_inicio=None, fecha_fin=None):
    """Detalle del puntaje de un integrante: por tipo de actividad y actividad por actividad."""
    filtro, params = "", []
    if fecha_inicio:
        filtro += " AND a.fecha >= ?"
        params.append(fecha_inicio)
    if fecha_fin:
        filtro += " AND a.fecha <= ?"
        params.append(fecha_fin)
    datos = obtener_miembro(m_id)
    if not datos:
        return None
    rub = obtener_rubrica_de_miembro(m_id)
    pesos = {a[1]: a[3] for a in rub["actividades"]} if rub else {}

    with conectar_bd() as conn:
        actividades = conn.execute(f"""
            SELECT a.id, a.fecha, a.tipo_id, ta.nombre_actividad, a.titulo_descripcion,
                   COALESCE(s.asistio, 0), CASE WHEN COALESCE(s.asistio, 0) = 0 THEN COALESCE(s.permiso, 0) ELSE 0 END
            FROM actividades a
            JOIN tipos_actividades ta ON a.tipo_id = ta.id
            LEFT JOIN asistencias s ON s.actividad_id = a.id AND s.miembro_id = ?
            WHERE 1=1{filtro}
            ORDER BY a.fecha DESC, a.id DESC
        """, (m_id, *params)).fetchall()

    por_tipo = {}
    for _id, _f, tipo_id, nombre_tipo, _t, asistio, permiso in actividades:
        d = por_tipo.setdefault(tipo_id, {"tipo": nombre_tipo, "asistio": 0, "realizadas": 0, "permisos": 0})
        d["realizadas"] += 1
        d["asistio"] += asistio
        d["permisos"] += permiso
    desglose, puntaje = [], 0.0
    for tipo_id, d in por_tipo.items():
        peso = pesos.get(tipo_id, 0.0)
        aporte = (d["asistio"] / d["realizadas"]) * peso if d["realizadas"] else 0
        puntaje += aporte
        desglose.append({**d, "peso": peso, "aporte": round(aporte, 1)})
    desglose.sort(key=lambda x: -x["peso"])
    return {
        "id": m_id,
        "nombre": datos["nombre_completo"],
        "rubrica": rub["nombre_rubrica"] if rub else "Sin rúbrica",
        "puntaje": round(puntaje, 1),
        "asistencias": sum(a[5] for a in actividades),
        "permisos": sum(a[6] for a in actividades),
        "total": len(actividades),
        "desglose": desglose,
        "actividades": [(f, n, t, bool(a), bool(p)) for _id, f, _tid, n, t, a, p in actividades],
    }


def renombrar_retiro(numero, descripcion):
    with conectar_bd() as conn:
        conn.execute("UPDATE retiros SET descripcion = ? WHERE numero = ?", ((descripcion or "").strip(), int(numero)))
    return True, f"Encuentro #{numero} actualizado."


def eliminar_retiro(numero):
    """Borra un encuentro y revierte en el historial de morrales los colores que se asignaron en él."""
    numero = int(numero)
    for m_id, *_ in obtener_todos_participantes_edicion(numero):
        eliminar_participante_retiro(numero, m_id)
    with conectar_bd() as conn:
        conn.execute("DELETE FROM retiros WHERE numero = ?", (numero,))
    return True, f"Encuentro #{numero} eliminado."


NOMBRES_MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                 "septiembre", "octubre", "noviembre", "diciembre"]


def cumpleaneros_del_mes(mes=None, anio=None):
    """[(día, id, nombre, años que cumple, es_hoy)] de integrantes activos que cumplen en ese mes."""
    hoy = datetime.now()
    mes = mes or hoy.month
    anio = anio or hoy.year
    resultado = []
    with conectar_bd() as conn:
        filas = conn.execute(
            "SELECT id_unico, nombre_completo, fecha_nacimiento FROM miembros WHERE COALESCE(activo, 1) = 1"
        ).fetchall()
    for m_id, nombre, fnac in filas:
        try:
            nac = datetime.strptime((fnac or "").strip(), "%Y-%m-%d")
        except ValueError:
            continue
        if nac.month == mes:
            es_hoy = mes == hoy.month and nac.day == hoy.day
            resultado.append((nac.day, m_id, nombre, anio - nac.year, es_hoy))
    resultado.sort()
    return resultado


def _normalizar_nombre(n):
    import unicodedata
    n = unicodedata.normalize("NFKD", (n or "").strip().lower())
    return " ".join("".join(c for c in n if not unicodedata.combining(c)).split())


def preparar_importacion(registros):
    """Revisa filas ya leídas del Excel. Devuelve (nuevos, duplicados, errores) sin guardar nada."""
    with conectar_bd() as conn:
        existentes = {_normalizar_nombre(r[0]) for r in conn.execute("SELECT nombre_completo FROM miembros")}
    rubricas = {_normalizar_nombre(n): r_id for r_id, n in obtener_rubricas()}
    nuevos, duplicados, errores = [], [], []
    vistos = set()
    for fila_num, r in registros:
        nombre = (r.get("nombre_completo") or "").strip()
        if not nombre:
            if any(str(v).strip() for v in r.values() if v is not None):
                errores.append(f"Fila {fila_num}: falta el nombre.")
            continue
        clave = _normalizar_nombre(nombre)
        if clave in existentes or clave in vistos:
            duplicados.append(nombre)
            continue
        fecha = r.get("fecha_nacimiento") or ""
        if fecha:
            try:
                datetime.strptime(fecha, "%Y-%m-%d")
            except ValueError:
                errores.append(f"Fila {fila_num} ({nombre}): fecha '{fecha}' no válida, se dejó vacía.")
                fecha = ""
        tipo = "Servidor" if (r.get("tipo") or "").strip().lower().startswith("serv") else "Encuentrista"
        color = color_corto((r.get("corillo") or "").strip().capitalize())
        color = next((c for c in COLORES if _normalizar_nombre(c) == _normalizar_nombre(color)), "")
        historial = ",".join(
            c for c in (next((x for x in COLORES if _normalizar_nombre(x) == _normalizar_nombre(h)), "")
                        for h in str(r.get("historial_morrales") or "").replace(";", ",").split(","))
            if c
        )
        if tipo == "Servidor" and not color and historial:
            color = historial.split(",")[-1]
        encuentro = str(r.get("encuentro_numero") or "").strip().split(".")[0]
        vistos.add(clave)
        nuevos.append({
            "nombre_completo": nombre,
            "fecha_nac": fecha,
            "edad": edad_de(fecha) or (int(str(r.get("edad")).split(".")[0])
                                        if str(r.get("edad") or "").split(".")[0].isdigit() else 0),
            "sexo": r.get("sexo") or "",
            "corillo": MAPA_NOMBRES_CORILLO[color] if (tipo == "Servidor" and color) else "Por Asignar",
            "ocupacion": r.get("ocupacion_actual") or "",
            "grado_estudio": r.get("grado_estudio") or "",
            "direccion": r.get("direccion") or "",
            "telefono": r.get("telefono") or "",
            "tel_emergencia": r.get("telefono_emergencia") or "",
            "tutor": r.get("tutor") or "",
            "tel_tutor": r.get("telefono_tutor") or "",
            "encuentro_num": int(encuentro) if encuentro.isdigit() else None,
            "rubrica_id": rubricas.get(_normalizar_nombre(r.get("rubrica") or "")),
            "historial_morrales": historial if tipo == "Servidor" else "",
            "_tipo": tipo,
        })
    return nuevos, duplicados, errores


def importar_miembros(nuevos):
    """Guarda los integrantes preparados. Encuentristas se matriculan si su encuentro ya existe."""
    ids = []
    for n in nuevos:
        datos = {k: v for k, v in n.items() if not k.startswith("_")}
        m_id = registrar_miembro(**datos)
        ids.append(m_id)
        if n["_tipo"] == "Encuentrista" and n["encuentro_num"] and existe_retiro(n["encuentro_num"]):
            agregar_participante(n["encuentro_num"], m_id, "Encuentrista", "", "Por Asignar")
    return ids


# ==================== v2.2: PARTICIPACIONES, COMISIONES Y MORRALES ====================

import re as _re

_PARTICULAS = {"de", "del", "la", "las", "los", "y", "e", "van", "von", "da", "do", "dos"}


def nombre_bonito(nombre):
    """'ÁNGEL DE JESÚS VELASCO' -> 'Ángel de Jesús Velasco' (para listas impresas)."""
    palabras = (nombre or "").strip().split()
    res = []
    for i, p in enumerate(palabras):
        low = p.lower()
        res.append(low if (i > 0 and low in _PARTICULAS) else low[:1].upper() + low[1:])
    return " ".join(res)


def es_adulto(nombre):
    """Los servidores adultos se registran como 'Mamá ...' / 'Papá ...'."""
    primera = _normalizar_nombre(nombre).split(" ")[0] if nombre else ""
    return primera in ("mama", "papa", "sr", "sra", "senor", "senora")


def obtener_participaciones_miembro(m_id):
    """[(retiro, descripción, tipo, comisión, color)] de un integrante."""
    with conectar_bd() as conn:
        return conn.execute("""
            SELECT p.retiro_numero, COALESCE(r.descripcion, ''), p.tipo_participacion, COALESCE(p.rol, ''),
                   COALESCE(NULLIF(p.corillo_asignado, ''), 'Por Asignar')
            FROM participaciones p LEFT JOIN retiros r ON r.numero = p.retiro_numero
            WHERE p.miembro_id = ? ORDER BY p.retiro_numero DESC
        """, (m_id,)).fetchall()


def actualizar_participacion(retiro_numero, miembro_id, tipo=None, rol=None, color=None):
    """Cambia tipo, comisión y/o color de una participación (el color corrige el historial)."""
    with conectar_bd() as conn:
        if tipo is not None:
            conn.execute("UPDATE participaciones SET tipo_participacion = ? WHERE retiro_numero = ? AND miembro_id = ?",
                         (tipo, retiro_numero, miembro_id))
        if rol is not None:
            conn.execute("UPDATE participaciones SET rol = ? WHERE retiro_numero = ? AND miembro_id = ?",
                         (rol.strip(), retiro_numero, miembro_id))
    if color is not None:
        actual = next((p[4] for p in obtener_participaciones_miembro(miembro_id) if p[0] == retiro_numero), None)
        if actual != color:
            actualizar_corillo_individual(retiro_numero, miembro_id, color)
    return True


def separar_comisiones(rol):
    """'Apoyo Secretaría / Asesora' -> ['Apoyo Secretaría', 'Asesora'] (separa con ' / ', ';' o salto de línea)."""
    partes = _re.split(r"\s+/\s+|;|\n|\|", rol or "")
    return [p.strip() for p in partes if p.strip()]


_PREFIJOS_COMISION = _re.compile(
    r"^((sub)?coordinador(a)?|encargad[oa]|apoyo|responsable|jef[ea]|auxiliar|ayudante|lider|líder)"
    r"(\s*/\s*(encargad[oa]|coordinador(a)?|responsable))?\s*(adult[oa])?\s*(de|del|de la|de los)?\s+",
    _re.IGNORECASE,
)


def area_de_comision(comision):
    """Agrupa variantes: 'Coordinador de Aseo', 'Apoyo de aseo' y 'Aseo' -> 'aseo'."""
    t = _normalizar_nombre(comision)
    anterior = None
    while anterior != t:
        anterior = t
        t = _PREFIJOS_COMISION.sub("", t + " ").strip() if _PREFIJOS_COMISION.match(t + " ") else t
    t = _re.sub(r"ora\b", "or", t)
    t = _re.sub(r"(?<=[a-z]{4})s\b", "", t)
    return t or _normalizar_nombre(comision)


def _rango_comision(comision):
    c = _normalizar_nombre(comision)
    if c.startswith("coordinador") and "adult" in c:
        return 1
    if c.startswith("coordinador"):
        return 0
    if c.startswith("subcoordinador"):
        return 2
    if c.startswith("apoyo"):
        return 4
    return 3


def servidores_por_comision(retiro_numero):
    """[(título del grupo, [(nombre, comisión)])]. Quien tiene varias comisiones aparece en cada una."""
    grupos, titulos = {}, {}
    sin_comision = []
    for m_id, nombre, rol, _color, *_ in obtener_participantes_retiro(retiro_numero, "Servidor"):
        comisiones = separar_comisiones(rol)
        if not comisiones:
            sin_comision.append((nombre_bonito(nombre), ""))
            continue
        for com in comisiones:
            area = area_de_comision(com)
            grupos.setdefault(area, []).append((nombre_bonito(nombre), com))
            sin_prefijo = not _PREFIJOS_COMISION.match(_normalizar_nombre(com) + " ")
            if sin_prefijo and (area not in titulos or len(com) < len(titulos[area])):
                titulos[area] = com
    resultado = []
    for area in sorted(grupos, key=lambda a: (a != "encuentro", a)):
        filas = sorted(grupos[area], key=lambda x: (_rango_comision(x[1]), not es_adulto(x[0]), x[0]))
        if area == "encuentro":
            titulo = "Coordinación del encuentro"
        else:
            base = titulos.get(area, area).strip()
            titulo = base if base.isupper() else base[:1].upper() + base[1:]
        resultado.append((titulo, filas))
    if sin_comision:
        resultado.append(("Sin comisión asignada", sorted(sin_comision)))
    return resultado


def lista_morrales(retiro_numero, tipo):
    """[(color, nombre bonito, comisión)] ordenada por color; adultos primero dentro de cada color."""
    orden = {c: i for i, c in enumerate(COLORES + ["Por Asignar"])}
    filas = []
    for m_id, nombre, rol, color, *_ in obtener_participantes_retiro(retiro_numero, tipo):
        color = color if color in COLORES else "Por Asignar"
        filas.append((color, nombre_bonito(nombre), rol or ""))
    filas.sort(key=lambda f: (orden[f[0]], not es_adulto(f[1]), _normalizar_nombre(f[1])))
    return filas


# ==================== PREENCUENTRO (figuras) Y LLEGADA AL ENCUENTRO (colores) ====================
#
# Preencuentro: cada chico recibe una FIGURA (sin color todavía).
# Día del encuentro: al llegar recibe el COLOR de su figura; si no vivió el preencuentro,
# el color con menos encuentristas. Los familiares (mismo tutor o mismos apellidos) NUNCA
# quedan en la misma figura ni en el mismo color.

def conteo_figuras(retiro_numero):
    conteo = {f: 0 for f in FIGURAS}
    with conectar_bd() as conn:
        for fig, n in conn.execute(
            "SELECT figura, COUNT(*) FROM participaciones WHERE retiro_numero = ? AND COALESCE(figura, '') != '' "
            "GROUP BY figura", (retiro_numero,)
        ):
            if fig in conteo:
                conteo[fig] = n
    return conteo


def _orden_mesa(lista, mesa):
    """Cada mesa empieza su rotación en un punto distinto (mesa 1: 1.ª, mesa 2: 3.ª, mesa 3: 5.ª…),
    así lo que le "sobra" a una mesa compensa lo de las otras."""
    inicio = ((int(mesa or 1) - 1) * 2) % len(lista)
    return {x: (i - inicio) % len(lista) for i, x in enumerate(lista)}


def _encuentristas_del_retiro(retiro_numero):
    """[(id, nombre, tutor, figura, color)] de los encuentristas inscritos (color '' si aún no llega)."""
    with conectar_bd() as conn:
        filas = conn.execute("""
            SELECT m.id_unico, m.nombre_completo, COALESCE(m.tutor, ''), COALESCE(p.figura, ''),
                   COALESCE(p.corillo_asignado, '')
            FROM participaciones p JOIN miembros m ON m.id_unico = p.miembro_id
            WHERE p.retiro_numero = ? AND p.tipo_participacion = 'Encuentrista'
        """, (retiro_numero,)).fetchall()
    return [(a, b, c, d, e if e in COLORES else "") for a, b, c, d, e in filas]


def familiares_en_encuentro(retiro_numero, miembro_id):
    """Familiares inscritos en el encuentro: [(id, nombre, figura, color)]."""
    filas = _encuentristas_del_retiro(retiro_numero)
    personas = [(f[0], f[1], f[2]) for f in filas]
    if miembro_id not in {f[0] for f in filas}:
        datos = obtener_miembro(miembro_id)
        if not datos:
            return []
        personas.append((miembro_id, datos["nombre_completo"], datos.get("tutor")))
    grupo = _grupos_familia(personas)
    return [(f[0], f[1], f[3], f[4]) for f in filas if f[0] != miembro_id and grupo[f[0]] == grupo[miembro_id]]


def _figuras_ocupadas_por_familia(familia):
    """Figuras que el chico NO debe recibir: la de cada familiar y la que corresponde al color de los que ya llegaron."""
    ocupadas = {fig for _, _, fig, _ in familia if fig}
    ocupadas |= {FIGURA_DE_COLOR[c] for _, _, _, c in familia if c}
    return ocupadas


def figura_sugerida(retiro_numero, mis_figuras=None, mesa=1, miembro_id=None):
    """Rotación: la figura con menos chicos (entre todas, o entre las marcadas),
    nunca la de un familiar (para que no queden en el mismo corrillo)."""
    opciones = list(mis_figuras or FIGURAS)
    if miembro_id:
        ocupadas = _figuras_ocupadas_por_familia(familiares_en_encuentro(retiro_numero, miembro_id))
        opciones = ([f for f in opciones if f not in ocupadas] or [f for f in FIGURAS if f not in ocupadas]
                    or opciones)
    conteo = conteo_figuras(retiro_numero)
    orden = _orden_mesa(FIGURAS, mesa)
    return min(opciones, key=lambda f: (conteo.get(f, 0), orden[f]))


def familiar_con_figura(retiro_numero, miembro_id, figura):
    """Nombre del familiar que ya tiene esa figura (o el color de esa figura), o None."""
    for _, nombre, fig, color in familiares_en_encuentro(retiro_numero, miembro_id):
        if fig == figura or (color and color == COLOR_DE_FIGURA.get(figura)):
            return nombre
    return None


def familiar_con_color(retiro_numero, miembro_id, color):
    """Nombre del familiar que ya llegó con ese color, o None."""
    for _, nombre, _, c in familiares_en_encuentro(retiro_numero, miembro_id):
        if c and c == color:
            return nombre
    return None


def _buscar(retiro_numero, texto, limite=12):
    q = _normalizar_nombre(texto)
    if len(q) < 2:
        return []
    with conectar_bd() as conn:
        filas = conn.execute("""
            SELECT m.id_unico, m.nombre_completo, COALESCE(m.telefono, ''), COALESCE(m.tutor, ''),
                   COALESCE(p.figura, ''), COALESCE(NULLIF(p.corillo_asignado, ''), 'Por Asignar'),
                   p.tipo_participacion, COALESCE(m.corillo, '')
            FROM miembros m
            LEFT JOIN participaciones p ON p.miembro_id = m.id_unico AND p.retiro_numero = ?
            WHERE COALESCE(m.activo, 1) = 1
        """, (retiro_numero,)).fetchall()
    palabras = q.split()
    resultado = []
    for m_id, nombre, tel, tutor, fig, color, tipo, corillo in filas:
        es_encuentrista = tipo == "Encuentrista" or (tipo is None and corillo in ("", "Por Asignar"))
        if not es_encuentrista:
            continue
        n = _normalizar_nombre(nombre)
        if all(p in n for p in palabras) or q in m_id.lower():
            resultado.append((m_id, nombre, tel, tutor, fig, color if tipo else "Por Asignar"))
    return resultado


def buscar_para_preencuentro(retiro_numero, texto, limite=12):
    """(id, nombre, teléfono, tutor, figura, color) — primero quienes aún no tienen figura."""
    r = _buscar(retiro_numero, texto)
    r.sort(key=lambda x: (bool(x[4]), _normalizar_nombre(x[1])))
    return r[:limite]


def buscar_para_llegada(retiro_numero, texto, limite=12):
    """(id, nombre, teléfono, tutor, figura, color) — primero quienes aún no llegan."""
    r = _buscar(retiro_numero, texto)
    r.sort(key=lambda x: (x[5] in COLORES, _normalizar_nombre(x[1])))
    return r[:limite]


def _asegurar_matricula(retiro_numero, miembro_id):
    with conectar_bd() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO participaciones (retiro_numero, miembro_id, tipo_participacion, rol, corillo_asignado, figura)
            VALUES (?, ?, 'Encuentrista', '', 'Por Asignar', '')
        """, (retiro_numero, miembro_id))


def asignar_figura(retiro_numero, miembro_id, figura):
    """Preencuentro: guarda su figura (el color se da hasta que llegue al encuentro)."""
    if figura not in COLOR_DE_FIGURA:
        return False, "Figura no válida."
    _asegurar_matricula(retiro_numero, miembro_id)
    with conectar_bd() as conn:
        conn.execute("UPDATE participaciones SET figura = ? WHERE retiro_numero = ? AND miembro_id = ?",
                     (figura, retiro_numero, miembro_id))
    return True, f"{SIMBOLO_FIGURA[figura]} {figura}"


def quitar_figura(retiro_numero, miembro_id):
    with conectar_bd() as conn:
        conn.execute("UPDATE participaciones SET figura = '' WHERE retiro_numero = ? AND miembro_id = ?",
                     (retiro_numero, miembro_id))
    return True


def lista_preencuentro(retiro_numero, figuras=None):
    """[(id, nombre, figura, teléfono, tutor, tel. tutor)] de quienes tienen figura."""
    with conectar_bd() as conn:
        filas = conn.execute("""
            SELECT m.id_unico, m.nombre_completo, p.figura, COALESCE(m.telefono, ''), COALESCE(m.tutor, ''),
                   COALESCE(m.telefono_tutor, '')
            FROM participaciones p JOIN miembros m ON m.id_unico = p.miembro_id
            WHERE p.retiro_numero = ? AND COALESCE(p.figura, '') != ''
        """, (retiro_numero,)).fetchall()
    if figuras:
        filas = [f for f in filas if f[2] in figuras]
    orden = {f: i for i, f in enumerate(FIGURAS)}
    return sorted(filas, key=lambda f: (orden.get(f[2], 99), _normalizar_nombre(f[1])))


def figura_de_familia(retiro_numero, miembro_id):
    """(nombre, figura) del primer familiar con figura, o None."""
    for _, nombre, fig, _ in familiares_en_encuentro(retiro_numero, miembro_id):
        if fig:
            return nombre, fig
    return None


# ---------- Día del encuentro ----------

def lista_llegadas(retiro_numero):
    """Encuentristas que ya llegaron (tienen color): [(id, nombre, color, figura, tutor, tel. tutor)]."""
    with conectar_bd() as conn:
        filas = conn.execute("""
            SELECT m.id_unico, m.nombre_completo, p.corillo_asignado, COALESCE(p.figura, ''),
                   COALESCE(m.tutor, ''), COALESCE(m.telefono_tutor, '')
            FROM participaciones p JOIN miembros m ON m.id_unico = p.miembro_id
            WHERE p.retiro_numero = ? AND p.tipo_participacion = 'Encuentrista'
        """, (retiro_numero,)).fetchall()
    orden = {c: i for i, c in enumerate(COLORES)}
    filas = [f for f in filas if f[2] in COLORES]
    return sorted(filas, key=lambda f: (orden[f[2]], _normalizar_nombre(f[1])))


def conteo_llegadas(retiro_numero):
    conteo = {c: 0 for c in COLORES}
    for f in lista_llegadas(retiro_numero):
        conteo[f[2]] += 1
    return conteo


def pendientes_de_llegar(retiro_numero):
    with conectar_bd() as conn:
        return conn.execute("""
            SELECT COUNT(*) FROM participaciones WHERE retiro_numero = ? AND tipo_participacion = 'Encuentrista'
              AND COALESCE(NULLIF(corillo_asignado, ''), 'Por Asignar') = 'Por Asignar'
        """, (retiro_numero,)).fetchone()[0]


def color_sugerido_llegada(retiro_numero, miembro_id, mesa=1):
    """(color, motivo). El color de su figura del preencuentro; si un familiar ya tiene ese color
    (o no vivió el preencuentro), el color con menos chicos que no tenga ningún familiar suyo."""
    with conectar_bd() as conn:
        fila = conn.execute("SELECT COALESCE(figura, '') FROM participaciones WHERE retiro_numero = ? AND miembro_id = ?",
                            (retiro_numero, miembro_id)).fetchone()
    figura = fila[0] if fila else ""
    familia = familiares_en_encuentro(retiro_numero, miembro_id)
    ocupados = {c: n for _, n, _, c in familia if c}           # color → familiar que ya llegó
    reservados = {COLOR_DE_FIGURA[f] for _, _, f, c in familia if f and not c}  # familiares que aún no llegan
    if figura in COLOR_DE_FIGURA and COLOR_DE_FIGURA[figura] not in ocupados:
        return COLOR_DE_FIGURA[figura], f"por su figura {SIMBOLO_FIGURA[figura]} {figura}"
    conteo = conteo_llegadas(retiro_numero)
    orden = _orden_mesa(COLORES, mesa)
    candidatos = ([c for c in COLORES if c not in ocupados and c not in reservados]
                  or [c for c in COLORES if c not in ocupados] or list(COLORES))
    color = min(candidatos, key=lambda c: (conteo[c], orden[c]))
    if figura in COLOR_DE_FIGURA:
        c_fig = COLOR_DE_FIGURA[figura]
        return color, (f"su figura era {SIMBOLO_FIGURA[figura]} {figura}, pero su familiar {ocupados[c_fig]} "
                       f"ya está en {c_fig}: se cambia para que no queden juntos")
    if familia:
        return color, "color con menos chicos, distinto al de su familia (" + ", ".join(n for _, n, _, _ in familia) + ")"
    return color, "es el color con menos encuentristas"


def marcar_llegada(retiro_numero, miembro_id, color=None, mesa=1):
    """Llegó al encuentro: recibe su color (el sugerido si no se indica otro)."""
    _asegurar_matricula(retiro_numero, miembro_id)
    if color not in COLORES:
        color, _ = color_sugerido_llegada(retiro_numero, miembro_id, mesa)
    actualizar_corillo_individual(retiro_numero, miembro_id, color)
    return color


def conflictos_familia(retiro_numero, campo="color"):
    """Familiares que quedaron juntos. campo='figura' (preencuentro) o 'color' (llegada).
    Devuelve [(valor, [(id, nombre), ...])] — cada grupo son familiares con la misma figura/color."""
    filas = _encuentristas_del_retiro(retiro_numero)
    grupo = _grupos_familia([(f[0], f[1], f[2]) for f in filas])
    juntos = {}
    for m_id, nombre, _tutor, fig, color in filas:
        valor = fig if campo == "figura" else color
        if valor:
            juntos.setdefault((grupo[m_id], valor), []).append((m_id, nombre))
    return [(valor, sorted(miembros, key=lambda x: x[0])) for (_, valor), miembros in juntos.items()
            if len(miembros) > 1]


def separar_familias(retiro_numero, campo="color", mesa=1):
    """Mueve a los familiares repetidos: el primero se queda, los demás pasan a la figura/color con menos
    chicos que no tenga nadie de su familia. Devuelve [(nombre, de, a)]."""
    cambios = []
    for valor, miembros in conflictos_familia(retiro_numero, campo):
        if campo == "color":
            # Se queda quien tiene ese color por su figura del preencuentro (si hay); los demás se mueven
            figuras = {f[0]: f[3] for f in _encuentristas_del_retiro(retiro_numero)}
            miembros = sorted(miembros, key=lambda x: (COLOR_DE_FIGURA.get(figuras.get(x[0])) != valor, x[0]))
        for m_id, nombre in miembros[1:]:
            familia = familiares_en_encuentro(retiro_numero, m_id)
            if campo == "figura":
                ocupadas = {fig for _, _, fig, _ in familia if fig}
                conteo = conteo_figuras(retiro_numero)
                orden = _orden_mesa(FIGURAS, mesa)
                libres = [f for f in FIGURAS if f not in ocupadas]
                if not libres:
                    continue
                nueva = min(libres, key=lambda f: (conteo[f], orden[f]))
                asignar_figura(retiro_numero, m_id, nueva)
            else:
                ocupados = {c for _, _, _, c in familia if c}
                conteo = conteo_llegadas(retiro_numero)
                orden = _orden_mesa(COLORES, mesa)
                libres = [c for c in COLORES if c not in ocupados]
                if not libres:
                    continue
                nueva = min(libres, key=lambda c: (conteo[c], orden[c]))
                actualizar_corillo_individual(retiro_numero, m_id, nueva)
            cambios.append((nombre, valor, nueva))
    return cambios


# ---------- Datos faltantes ----------

DATOS_PARA_COMPLETAR = [
    ("fecha_nacimiento", "Fecha de nacimiento (AAAA-MM-DD)"),
    ("sexo", "Sexo"),
    ("telefono", "Teléfono"),
    ("tutor", "Nombre del tutor"),
    ("telefono_tutor", "Teléfono del tutor"),
]


def datos_faltantes(miembro_id):
    """Campos de DATOS_PARA_COMPLETAR que están vacíos en su ficha: [(campo, etiqueta)]."""
    datos = obtener_miembro(miembro_id) or {}
    return [(c, e) for c, e in DATOS_PARA_COMPLETAR if not str(datos.get(c) or "").strip()]


def completar_datos(miembro_id, **campos):
    """Guarda solo los campos que traen valor (no borra lo que ya había). Calcula la edad si llega la fecha."""
    limpios = {k: str(v).strip() for k, v in campos.items() if v is not None and str(v).strip()}
    if "fecha_nacimiento" in limpios:
        e = edad_de(limpios["fecha_nacimiento"])
        if e is not None:
            limpios["edad"] = e
    actualizar_miembro_completo(miembro_id, **limpios)
    return list(limpios)


def deshacer_llegada(retiro_numero, miembro_id):
    actualizar_corillo_individual(retiro_numero, miembro_id, "Por Asignar")


def quitar_no_llegaron(retiro_numero):
    """Al cerrar el registro del encuentro: quita a los encuentristas que nunca llegaron (siguen en el directorio)."""
    with conectar_bd() as conn:
        ids = [r[0] for r in conn.execute("""
            SELECT miembro_id FROM participaciones WHERE retiro_numero = ? AND tipo_participacion = 'Encuentrista'
              AND COALESCE(NULLIF(corillo_asignado, ''), 'Por Asignar') = 'Por Asignar'
        """, (retiro_numero,))]
    for m_id in ids:
        eliminar_participante_retiro(retiro_numero, m_id)
    return len(ids)


def existe_nombre(nombre):
    clave = _normalizar_nombre(nombre)
    with conectar_bd() as conn:
        for m_id, n in conn.execute("SELECT id_unico, nombre_completo FROM miembros"):
            if _normalizar_nombre(n) == clave:
                return m_id
    return None


# Compatibilidad con nombres anteriores
def importar_base_de_datos():
    return False, "Usa el botón 'Importar BD' para elegir el archivo de respaldo."


# ==================== v2.5: REVISIÓN FINAL DEL ENCUENTRO ====================
#
# Después de terminar el registro de llegada: revisa número por corrillo, familiares juntos,
# sexo y edades disparejas, datos faltantes y salud; propone cambios mínimos para corregirlo.

def _encuentristas_para_revision(retiro_numero):
    """[{id, nombre, tutor, color, figura, sexo, edad, salud, notas}] de los encuentristas del encuentro."""
    with conectar_bd() as conn:
        filas = conn.execute("""
            SELECT m.id_unico, m.nombre_completo, COALESCE(m.tutor, ''), COALESCE(p.corillo_asignado, ''),
                   COALESCE(p.figura, ''), COALESCE(m.sexo, ''), m.fecha_nacimiento, m.edad,
                   COALESCE(m.salud, ''), COALESCE(m.notas, '')
            FROM participaciones p JOIN miembros m ON m.id_unico = p.miembro_id
            WHERE p.retiro_numero = ? AND p.tipo_participacion = 'Encuentrista'
        """, (retiro_numero,)).fetchall()
    return [{"id": a, "nombre": b, "tutor": c, "color": d if d in COLORES else "", "figura": e, "sexo": f,
             "edad": edad_de(g, h), "salud": i.strip(), "notas": j.strip()}
            for a, b, c, d, e, f, g, h, i, j in filas]


def revision_final(retiro_numero):
    """Diagnóstico: {'tabla': {color: {...}}, 'problemas': [(nivel, texto)], 'salud': [...], 'total': n}.
    nivel: 'error' (hay que corregir), 'aviso' (conviene revisar) o 'info'."""
    personas = _encuentristas_para_revision(retiro_numero)
    con_color = [p for p in personas if p["color"]]
    tabla = {}
    for c in COLORES:
        grupo = [p for p in con_color if p["color"] == c]
        edades = [p["edad"] for p in grupo if p["edad"] is not None]
        tabla[c] = {
            "total": len(grupo),
            "sexo": {s: sum(1 for p in grupo if p["sexo"] == s) for s in SEXOS},
            "sin_sexo": sum(1 for p in grupo if not p["sexo"]),
            "edad": round(sum(edades) / len(edades), 1) if edades else None,
            "salud": sum(1 for p in grupo if p["salud"]),
        }
    problemas = []
    pendientes = len(personas) - len(con_color)
    if pendientes:
        problemas.append(("aviso", f"{pendientes} inscrito(s) todavía sin color (no han llegado). Si ya no van a llegar, "
                                   "usa «Quitar a los que no llegaron» antes de sacar la lista final."))
    if not con_color:
        problemas.append(("info", "Todavía no ha llegado nadie."))
        return {"tabla": tabla, "problemas": problemas, "salud": [], "total": 0}

    totales = {c: tabla[c]["total"] for c in COLORES}
    mayor, menor = max(totales, key=totales.get), min(totales, key=totales.get)
    if totales[mayor] - totales[menor] > 1:
        problemas.append(("error", f"Corrillos desequilibrados: {mayor} tiene {totales[mayor]} y {menor} tiene "
                                   f"{totales[menor]} (lo ideal es que no se lleven más de 1)."))
    for valor, miembros in conflictos_familia(retiro_numero, "color"):
        problemas.append(("error", f"Familiares juntos en {valor}: " + ", ".join(n for _, n in miembros) + "."))
    for s in SEXOS:
        cuenta = {c: tabla[c]["sexo"][s] for c in COLORES}
        if sum(cuenta.values()) and max(cuenta.values()) - min(cuenta.values()) > 1:
            plural = "Mujeres disparejas" if s == "Mujer" else "Hombres disparejos"
            problemas.append(("aviso", f"{plural}: " + ", ".join(f"{c} {n}" for c, n in cuenta.items()) + "."))
    edades = [p["edad"] for p in con_color if p["edad"] is not None]
    if edades:
        media = sum(edades) / len(edades)
        for c in COLORES:
            e = tabla[c]["edad"]
            if e is not None and abs(e - media) > 2:
                problemas.append(("aviso", f"Edad: {c} promedia {e:.0f} años y el grupo {media:.0f}."))
    sin_sexo = sum(1 for p in con_color if not p["sexo"])
    sin_fecha = sum(1 for p in con_color if p["edad"] is None)
    if sin_sexo or sin_fecha:
        partes = ([f"{sin_sexo} sin sexo"] if sin_sexo else []) + ([f"{sin_fecha} sin fecha de nacimiento"] if sin_fecha else [])
        problemas.append(("info", "Datos faltantes: " + " y ".join(partes) + ". Sin esos datos no se pueden "
                                  "emparejar bien sexo y edades (se llenan en la tarjeta del chico o en Directorio)."))
    salud = sorted([(p["color"], p["nombre"], p["salud"], p["notas"]) for p in con_color if p["salud"] or p["notas"]],
                   key=lambda x: (COLORES.index(x[0]), _normalizar_nombre(x[1])))
    if any(s for _, _, s, _ in salud):
        problemas.append(("info", f"{sum(1 for _, _, s, _ in salud if s)} chico(s) con datos de salud: "
                                  "compártelos con los servidores de su corrillo (PDF «Salud y notas»)."))
    return {"tabla": tabla, "problemas": problemas, "salud": salud, "total": len(con_color)}


def propuesta_equilibrio(retiro_numero, max_cambios=40):
    """Cambios mínimos para que no haya familiares juntos, los corrillos queden parejos en número,
    sexo y edad. Solo mueve a quienes ya tienen color. Devuelve [(id, nombre, de, a)]."""
    personas = [p for p in _encuentristas_para_revision(retiro_numero) if p["color"]]
    if len(personas) < 2:
        return []
    grupo = _grupos_familia([(p["id"], p["nombre"], p["tutor"]) for p in personas])
    n = len(personas)
    idx = {c: i for i, c in enumerate(COLORES)}
    original = [idx[p["color"]] for p in personas]
    asig = list(original)
    fam = [grupo[p["id"]] for p in personas]
    sexo = [p["sexo"] for p in personas]
    edad = [p["edad"] for p in personas]
    fija = [COLOR_DE_FIGURA.get(p["figura"]) == p["color"] for p in personas]
    media_n = n / len(COLORES)
    media_sexo = {s: sexo.count(s) / len(COLORES) for s in SEXOS}
    edades = [e for e in edad if e is not None]
    media_edad = sum(edades) / len(edades) if edades else 0

    def costo(a):
        total = 0.0
        cnt = [0] * len(COLORES)
        cnt_s = {s: [0] * len(COLORES) for s in SEXOS}
        suma_e, n_e = [0.0] * len(COLORES), [0] * len(COLORES)
        vistos = set()
        for i in range(n):
            c = a[i]
            cnt[c] += 1
            if sexo[i] in cnt_s:
                cnt_s[sexo[i]][c] += 1
            if edad[i] is not None:
                suma_e[c] += edad[i]
                n_e[c] += 1
            clave = (fam[i], c)
            if clave in vistos:
                total += 50          # familiares juntos: lo más grave
            vistos.add(clave)
            if a[i] != original[i]:
                total += 0.4 + (0.3 if fija[i] else 0)   # cada cambio cuesta (un morral nuevo)
        total += 3 * sum((x - media_n) ** 2 for x in cnt)
        for s in SEXOS:
            total += sum((x - media_sexo[s]) ** 2 for x in cnt_s[s])
        total += 0.15 * sum((suma_e[c] / n_e[c] - media_edad) ** 2 for c in range(len(COLORES)) if n_e[c])
        return total

    actual = costo(asig)
    for _ in range(max_cambios):
        mejor, mejor_cambio = actual, None
        for i in range(n):                       # mover a alguien a otro color
            viejo = asig[i]
            for c in range(len(COLORES)):
                if c == viejo:
                    continue
                asig[i] = c
                k = costo(asig)
                if k < mejor - 1e-9:
                    mejor, mejor_cambio = k, ("mover", i, c)
            asig[i] = viejo
        for i in range(n):                       # intercambiar a dos (no cambia el número por color)
            for j in range(i + 1, n):
                if asig[i] == asig[j]:
                    continue
                asig[i], asig[j] = asig[j], asig[i]
                k = costo(asig)
                if k < mejor - 1e-9:
                    mejor, mejor_cambio = k, ("cambiar", i, j)
                asig[i], asig[j] = asig[j], asig[i]
        if not mejor_cambio:
            break
        if mejor_cambio[0] == "mover":
            asig[mejor_cambio[1]] = mejor_cambio[2]
        else:
            i, j = mejor_cambio[1], mejor_cambio[2]
            asig[i], asig[j] = asig[j], asig[i]
        actual = mejor
    return [(personas[i]["id"], personas[i]["nombre"], COLORES[original[i]], COLORES[asig[i]])
            for i in range(n) if asig[i] != original[i]]


def aplicar_cambios_color(retiro_numero, cambios):
    """cambios: [(id, nombre, de, a)] → aplica cada uno (corrige el historial de morrales)."""
    for m_id, _nombre, _de, a in cambios:
        actualizar_corillo_individual(retiro_numero, m_id, a)
    return len(cambios)
