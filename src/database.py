"""
Capa de persistencia del Sistema Arcoíris.

- Elige una carpeta de datos escribible y PERSISTENTE según dónde corra la app
  (PC en desarrollo, .exe/.apk compilados con `flet build`, o servidor web).
- Crea el esquema SQLite (8 tablas) y siembra los catálogos SOLO la primera vez.
- Respaldos e importaciones trabajan con bytes, para que funcionen igual en
  Windows, Android y navegador web.
"""
import os
import shutil
import sqlite3
import tempfile
from datetime import datetime

NOMBRE_DB = "arcoiris.db"
APP_DIR = os.path.dirname(os.path.abspath(__file__))  # carpeta src/
PROYECTO_DIR = os.path.dirname(APP_DIR)  # raíz del proyecto (solo existe en desarrollo/servidor)


# ==================== 1. UBICACIÓN DE LA BASE DE DATOS ====================

def es_android() -> bool:
    if "ANDROID_ROOT" in os.environ or "ANDROID_DATA" in os.environ:
        return True
    return hasattr(os, "uname") and "android" in os.uname().release.lower()


def _es_modo_desarrollo() -> bool:  # (se conserva por compatibilidad)
    """True si se ejecuta desde el código fuente (python src/main.py, flet run o servidor Render)."""
    return os.path.exists(os.path.join(PROYECTO_DIR, "pyproject.toml")) and os.path.isdir(
        os.path.join(PROYECTO_DIR, "src")
    )


def obtener_carpeta_datos() -> str:
    """
    Prioridad:
      1. ARCOIRIS_DATA_DIR      -> servidor con disco persistente (ej. /var/data en Render).
      2. python main.py en PC   -> la carpeta del proyecto (junto a main.py, o la raíz si el código está en src/).
      3. App compilada (.exe/.apk) o `flet run` -> FLET_APP_STORAGE_DATA (carpeta privada y permanente).
    """
    ruta = os.environ.get("ARCOIRIS_DATA_DIR")
    if not ruta and not os.environ.get("FLET_APP_STORAGE_DATA") and not es_android():
        en_src = os.path.basename(APP_DIR).lower() == "src" and os.path.exists(os.path.join(PROYECTO_DIR, "pyproject.toml"))
        ruta = PROYECTO_DIR if en_src else APP_DIR
    if not ruta:
        ruta = os.environ.get("FLET_APP_STORAGE_DATA")
    if not ruta:
        ruta = os.path.join(os.path.expanduser("~"), "SistemaArcoiris")
    os.makedirs(ruta, exist_ok=True)
    return ruta


_ruta_db_cache = None


def obtener_ruta_db_activa() -> str:
    global _ruta_db_cache
    if _ruta_db_cache is None:
        ruta = os.path.join(obtener_carpeta_datos(), NOMBRE_DB)
        # Migración: si una versión anterior dejó la BD junto al código, se copia una sola vez.
        if not os.path.exists(ruta):
            for antigua in (os.path.join(APP_DIR, NOMBRE_DB), os.path.join(PROYECTO_DIR, NOMBRE_DB),
                            os.path.join(os.path.expanduser("~"), "SistemaArcoiris", NOMBRE_DB)):
                if os.path.exists(antigua) and os.path.abspath(antigua) != os.path.abspath(ruta):
                    try:
                        shutil.copy2(antigua, ruta)
                        print(f"Base de datos migrada desde {antigua}")
                    except OSError:
                        pass
                    break
        _ruta_db_cache = ruta
    return _ruta_db_cache


class _Conexion(sqlite3.Connection):
    """Conexión que, usada con `with`, hace commit/rollback Y además se cierra."""

    def __exit__(self, exc_type, exc, tb):
        try:
            return super().__exit__(exc_type, exc, tb)
        finally:
            self.close()


def conectar_bd():
    """Conecta a la base de datos SQLite activa (se cierra sola al salir del `with`)."""
    conn = sqlite3.connect(obtener_ruta_db_activa(), timeout=15, factory=_Conexion)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def generar_siguiente_id_miembro(cursor=None) -> str:
    """Genera el siguiente ID correlativo con el formato ARC-001, ARC-002, etc."""
    conn = None
    if cursor is None:
        conn = conectar_bd()
        cursor = conn.cursor()
    try:
        cursor.execute("SELECT id_unico FROM miembros WHERE id_unico LIKE 'ARC-%'")
        max_num = 0
        for (m_id,) in cursor.fetchall():
            try:
                max_num = max(max_num, int(m_id.split("-")[1]))
            except (IndexError, ValueError):
                continue
        return f"ARC-{max_num + 1:03d}"
    finally:
        if conn is not None:
            conn.close()


# ==================== 2. ESQUEMA ====================

ACTIVIDADES_PREDEFINIDAS = [
    ("misa", 20.0),
    ("hora santa parroquial", 15.0),
    ("adoracion al santisimo", 15.0),
    ("actividades extras", 15.0),
    ("reunion de colores", 20.0),
    ("escuelita arcoiris", 15.0),
]
RUBRICAS_BASE = ["Normal", "Tarde", "Estudia y Trabaja", "Vive Lejos"]


def inicializar_base_de_datos():
    """Crea las tablas si no existen. Los catálogos se siembran SOLO si están vacíos,
    así no reaparecen rúbricas borradas ni se re-agregan porcentajes al reiniciar."""
    with conectar_bd() as conn:
        cursor = conn.cursor()

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS tipos_actividades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_actividad TEXT NOT NULL UNIQUE
        )""")

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS rubricas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_rubrica TEXT NOT NULL UNIQUE,
            es_especial INTEGER DEFAULT 0
        )""")

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS rubrica_actividades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rubrica_id INTEGER NOT NULL,
            tipo_actividad_id INTEGER NOT NULL,
            porcentaje REAL NOT NULL DEFAULT 0.0,
            FOREIGN KEY (rubrica_id) REFERENCES rubricas(id) ON DELETE CASCADE,
            FOREIGN KEY (tipo_actividad_id) REFERENCES tipos_actividades(id) ON DELETE CASCADE,
            UNIQUE(rubrica_id, tipo_actividad_id)
        )""")

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS miembros (
            id_unico TEXT PRIMARY KEY,
            nombre_completo TEXT NOT NULL,
            fecha_nacimiento TEXT,
            edad INTEGER,
            corillo TEXT,
            ocupacion_actual TEXT,
            grado_estudio TEXT,
            direccion TEXT,
            telefono TEXT,
            telefono_emergencia TEXT,
            tutor TEXT,
            telefono_tutor TEXT,
            encuentro_numero INTEGER,
            rubrica_id INTEGER,
            historial_morrales TEXT DEFAULT '',
            activo INTEGER DEFAULT 1,
            sexo TEXT DEFAULT '',
            salud TEXT DEFAULT '',
            notas TEXT DEFAULT '',
            FOREIGN KEY (rubrica_id) REFERENCES rubricas(id) ON DELETE SET NULL
        )""")

        # Migraciones seguras por si se importa una BD antigua
        columnas = {fila[1] for fila in cursor.execute("PRAGMA table_info(miembros)")}
        if "historial_morrales" not in columnas:
            cursor.execute("ALTER TABLE miembros ADD COLUMN historial_morrales TEXT DEFAULT ''")
        if "activo" not in columnas:
            cursor.execute("ALTER TABLE miembros ADD COLUMN activo INTEGER DEFAULT 1")
        if "sexo" not in columnas:
            cursor.execute("ALTER TABLE miembros ADD COLUMN sexo TEXT DEFAULT ''")
        if "salud" not in columnas:   # alergias, medicamentos, padecimientos
            cursor.execute("ALTER TABLE miembros ADD COLUMN salud TEXT DEFAULT ''")
        if "notas" not in columnas:   # notas u observaciones
            cursor.execute("ALTER TABLE miembros ADD COLUMN notas TEXT DEFAULT ''")

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS actividades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipo_id INTEGER NOT NULL,
            titulo_descripcion TEXT NOT NULL,
            fecha TEXT NOT NULL,
            FOREIGN KEY (tipo_id) REFERENCES tipos_actividades(id) ON DELETE CASCADE
        )""")

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS asistencias (
            miembro_id TEXT NOT NULL,
            actividad_id INTEGER NOT NULL,
            asistio INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (miembro_id, actividad_id),
            FOREIGN KEY (miembro_id) REFERENCES miembros(id_unico) ON DELETE CASCADE,
            FOREIGN KEY (actividad_id) REFERENCES actividades(id) ON DELETE CASCADE
        )""")

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS retiros (
            numero INTEGER PRIMARY KEY,
            descripcion TEXT,
            fecha TEXT
        )""")

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS participaciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            retiro_numero INTEGER NOT NULL,
            miembro_id TEXT NOT NULL,
            tipo_participacion TEXT NOT NULL,
            rol TEXT,
            corillo_asignado TEXT,
            FOREIGN KEY (retiro_numero) REFERENCES retiros(numero) ON DELETE CASCADE,
            FOREIGN KEY (miembro_id) REFERENCES miembros(id_unico) ON DELETE CASCADE,
            UNIQUE(retiro_numero, miembro_id)
        )""")

        # Medicamentos que los tutores entregan en el encuentro y registro de cada toma
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS medicamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            retiro_numero INTEGER NOT NULL,
            miembro_id TEXT NOT NULL,
            medicamento TEXT NOT NULL,
            dosis TEXT DEFAULT '',
            via TEXT DEFAULT '',
            frecuencia TEXT DEFAULT '',
            cada_horas REAL,
            horario TEXT DEFAULT '',
            primera_toma TEXT DEFAULT '',
            motivo TEXT DEFAULT '',
            indicaciones TEXT DEFAULT '',
            cantidad TEXT DEFAULT '',
            entrego TEXT DEFAULT '',
            recibio TEXT DEFAULT '',
            fecha_recepcion TEXT DEFAULT '',
            devuelto INTEGER DEFAULT 0,
            fecha_devolucion TEXT DEFAULT '',
            FOREIGN KEY (miembro_id) REFERENCES miembros(id_unico) ON DELETE CASCADE
        )""")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS tomas_medicamento (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicamento_id INTEGER NOT NULL,
            fecha_hora TEXT NOT NULL,
            dio TEXT DEFAULT '',
            FOREIGN KEY (medicamento_id) REFERENCES medicamentos(id) ON DELETE CASCADE
        )""")

        cols_asist = {fila[1] for fila in cursor.execute("PRAGMA table_info(asistencias)")}
        if "permiso" not in cols_asist:   # 1 = faltó pero tenía permiso (desempate del ranking)
            cursor.execute("ALTER TABLE asistencias ADD COLUMN permiso INTEGER NOT NULL DEFAULT 0")

        cols_part = {fila[1] for fila in cursor.execute("PRAGMA table_info(participaciones)")}
        if "figura" not in cols_part:
            cursor.execute("ALTER TABLE participaciones ADD COLUMN figura TEXT DEFAULT ''")

        # --- Siembra de catálogos (solo en una BD nueva) ---
        if cursor.execute("SELECT COUNT(*) FROM tipos_actividades").fetchone()[0] == 0:
            cursor.executemany(
                "INSERT INTO tipos_actividades (nombre_actividad) VALUES (?)",
                [(nombre,) for nombre, _ in ACTIVIDADES_PREDEFINIDAS],
            )

        if cursor.execute("SELECT COUNT(*) FROM rubricas").fetchone()[0] == 0:
            tipos = dict(cursor.execute("SELECT nombre_actividad, id FROM tipos_actividades").fetchall())
            for nombre_rubrica in RUBRICAS_BASE:
                cursor.execute("INSERT INTO rubricas (nombre_rubrica, es_especial) VALUES (?, 0)", (nombre_rubrica,))
                r_id = cursor.lastrowid
                cursor.executemany(
                    "INSERT OR IGNORE INTO rubrica_actividades (rubrica_id, tipo_actividad_id, porcentaje) VALUES (?, ?, ?)",
                    [(r_id, tipos[n], p) for n, p in ACTIVIDADES_PREDEFINIDAS if n in tipos],
                )

        total_miembros = cursor.execute("SELECT COUNT(*) FROM miembros").fetchone()[0]

    print(f"Base de datos de Arcoíris lista ({total_miembros} miembros) en: {obtener_ruta_db_activa()}")


# ==================== 3. ADMINISTRACIÓN Y RESPALDO ====================

def vaciar_base_datos() -> tuple[bool, str]:
    """Borra integrantes, actividades, asistencias, encuentros y rúbricas especiales.
    Conserva los catálogos (tipos de actividad y rúbricas estándar)."""
    try:
        with conectar_bd() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM tomas_medicamento")
            cursor.execute("DELETE FROM medicamentos")
            cursor.execute("DELETE FROM asistencias")
            cursor.execute("DELETE FROM participaciones")
            cursor.execute("DELETE FROM retiros")
            cursor.execute("DELETE FROM actividades")
            cursor.execute("DELETE FROM miembros")
            cursor.execute("DELETE FROM rubricas WHERE es_especial = 1")
        return True, "Base de datos vaciada con éxito."
    except Exception as e:
        return False, f"Error al vaciar base de datos: {e}"


def obtener_bytes_respaldo() -> bytes:
    """Devuelve una copia consistente de la BD (API de respaldo de SQLite) como bytes."""
    with tempfile.TemporaryDirectory() as tmp:
        destino = os.path.join(tmp, "respaldo.db")
        origen = sqlite3.connect(obtener_ruta_db_activa(), timeout=15)
        copia = sqlite3.connect(destino)
        try:
            origen.backup(copia)
        finally:
            copia.close()
            origen.close()
        with open(destino, "rb") as f:
            return f.read()


def nombre_archivo_respaldo() -> str:
    return f"arcoiris_respaldo_{datetime.now().strftime('%Y%m%d_%H%M')}.db"


def restaurar_desde_bytes(datos: bytes) -> tuple[bool, str]:
    """Valida un archivo .db subido y reemplaza la BD actual (guardando antes una copia de seguridad)."""
    if not datos or not datos.startswith(b"SQLite format 3\x00"):
        return False, "El archivo seleccionado no es una base de datos SQLite válida."

    with tempfile.TemporaryDirectory() as tmp:
        ruta_tmp = os.path.join(tmp, "importada.db")
        with open(ruta_tmp, "wb") as f:
            f.write(datos)

        origen = sqlite3.connect(ruta_tmp)
        try:
            tablas = {r[0] for r in origen.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "miembros" not in tablas:
                return False, "El archivo no parece ser un respaldo del Sistema Arcoíris (no tiene tabla 'miembros')."
            if origen.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                return False, "El archivo de respaldo está dañado."
            total = origen.execute("SELECT COUNT(*) FROM miembros").fetchone()[0]

            ruta_actual = obtener_ruta_db_activa()
            if os.path.exists(ruta_actual):
                shutil.copy2(ruta_actual, ruta_actual + ".antes_de_importar")

            destino = sqlite3.connect(ruta_actual, timeout=15)
            try:
                origen.backup(destino)
            finally:
                destino.close()
        except sqlite3.DatabaseError as e:
            return False, f"No se pudo leer el respaldo: {e}"
        finally:
            origen.close()

    inicializar_base_de_datos()  # aplica migraciones si el respaldo es de una versión anterior
    return True, f"Base de datos importada con éxito ({total} integrantes)."


if __name__ == "__main__":
    inicializar_base_de_datos()


# ==================== COMBINAR RESPALDOS DE VARIAS MÁQUINAS ====================

def combinar_desde_bytes(datos: bytes) -> tuple[bool, str, dict]:
    """Suma a la base actual los integrantes de otro respaldo (por ejemplo, de otra máquina de secretaría).

    - Cada integrante nuevo recibe un ID nuevo de ESTA base (las máquinas numeran por separado).
    - Quien ya existe con el mismo nombre no se duplica: solo se llenan los datos que aquí están vacíos
      (fecha, sexo, teléfonos, tutor, dirección…); salud y notas distintas se juntan.
    - Se conservan los encuentros y la participación (tipo, comisión, color) de cada integrante.
    - Si un encuentrista nuevo trae un número de encuentro que existe aquí, se matricula.
    - Antes de combinar se guarda una copia: arcoiris.db.antes_de_combinar
    """
    import unicodedata

    def norm(n):
        n = unicodedata.normalize("NFKD", (n or "").strip().lower())
        return " ".join("".join(c for c in n if not unicodedata.combining(c)).split())

    import logic  # importación diferida (logic importa database)

    resumen = {"nuevos": [], "omitidos": [], "encuentros_creados": [], "matriculas": 0,
               "figuras": 0, "colores": 0, "choques": [], "completados": 0, "medicamentos": 0, "tomas": 0}
    mapa_ids = {}
    llenar_si_vacio = ["fecha_nacimiento", "edad", "sexo", "direccion", "telefono", "telefono_emergencia",
                       "tutor", "telefono_tutor", "ocupacion_actual", "grado_estudio"]
    juntar_textos = ["salud", "notas"]
    if not datos or not datos.startswith(b"SQLite format 3\x00"):
        return False, "El archivo no es una base de datos SQLite válida.", resumen

    with tempfile.TemporaryDirectory() as tmp:
        ruta_tmp = os.path.join(tmp, "otra.db")
        with open(ruta_tmp, "wb") as f:
            f.write(datos)
        otra = sqlite3.connect(ruta_tmp)
        otra.row_factory = sqlite3.Row
        try:
            tablas = {r[0] for r in otra.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "miembros" not in tablas:
                return False, "El archivo no es un respaldo del Sistema Arcoíris.", resumen
            miembros = [dict(r) for r in otra.execute("SELECT * FROM miembros ORDER BY id_unico")]
            rubricas_otra = dict(otra.execute("SELECT id, nombre_rubrica FROM rubricas").fetchall()) \
                if "rubricas" in tablas else {}
            retiros_otra = {r["numero"]: dict(r) for r in otra.execute("SELECT * FROM retiros")} \
                if "retiros" in tablas else {}
            meds_otra = [dict(r) for r in otra.execute("SELECT * FROM medicamentos")] \
                if "medicamentos" in tablas else []
            tomas_otra = {}
            if "tomas_medicamento" in tablas:
                for t in otra.execute("SELECT * FROM tomas_medicamento"):
                    tomas_otra.setdefault(t["medicamento_id"], []).append(dict(t))
            parts_otra = {}
            if "participaciones" in tablas:
                for p in otra.execute("SELECT * FROM participaciones"):
                    parts_otra.setdefault(p["miembro_id"], []).append(dict(p))
        except sqlite3.DatabaseError as e:
            return False, f"No se pudo leer el respaldo: {e}", resumen
        finally:
            otra.close()

    ruta_actual = obtener_ruta_db_activa()
    if os.path.exists(ruta_actual):
        shutil.copy2(ruta_actual, ruta_actual + ".antes_de_combinar")

    with conectar_bd() as conn:
        cur = conn.cursor()
        existentes = {norm(n): i for i, n in cur.execute("SELECT id_unico, nombre_completo FROM miembros")}
        rubricas_aqui = {n: i for i, n in cur.execute("SELECT id, nombre_rubrica FROM rubricas WHERE es_especial = 0")}
        por_defecto = rubricas_aqui.get("Normal") or (min(rubricas_aqui.values()) if rubricas_aqui else None)
        retiros_aqui = {r[0] for r in cur.execute("SELECT numero FROM retiros")}

        def asegurar_retiro(numero):
            if numero in retiros_aqui:
                return
            info = retiros_otra.get(numero, {})
            cur.execute("INSERT INTO retiros (numero, descripcion, fecha) VALUES (?, ?, ?)",
                        (numero, info.get("descripcion") or f"Encuentro #{numero}", info.get("fecha") or ""))
            retiros_aqui.add(numero)
            resumen["encuentros_creados"].append(numero)

        for m in miembros:
            nombre = (m.get("nombre_completo") or "").strip()
            if not nombre:
                continue
            clave = norm(nombre)
            es_nuevo = clave not in existentes
            if not es_nuevo:
                resumen["omitidos"].append(nombre)
                destino_id = existentes[clave]
                # Datos capturados en otra mesa (p. ej. fecha de nacimiento o notas del día del encuentro)
                cur.row_factory = sqlite3.Row
                aqui = dict(cur.execute("SELECT * FROM miembros WHERE id_unico = ?", (destino_id,)).fetchone())
                cur.row_factory = None
                cambios = {}
                for campo in llenar_si_vacio:
                    if campo in aqui and str(m.get(campo) or "").strip() and not str(aqui.get(campo) or "").strip():
                        cambios[campo] = m.get(campo)
                for campo in juntar_textos:
                    if campo not in aqui:
                        continue
                    suyo, mio = str(m.get(campo) or "").strip(), str(aqui.get(campo) or "").strip()
                    if suyo and suyo not in mio:
                        cambios[campo] = f"{mio} | {suyo}" if mio else suyo
                if cambios.get("fecha_nacimiento"):
                    edad = logic.edad_de(cambios["fecha_nacimiento"])
                    if edad is not None:
                        cambios["edad"] = edad
                if cambios:
                    cur.execute(f"UPDATE miembros SET {', '.join(k + ' = ?' for k in cambios)} WHERE id_unico = ?",
                                (*cambios.values(), destino_id))
                    resumen["completados"] += 1
            else:
                destino_id = generar_siguiente_id_miembro(cur)
                rub_nombre = rubricas_otra.get(m.get("rubrica_id"))
                cur.execute("""
                    INSERT INTO miembros (id_unico, nombre_completo, fecha_nacimiento, edad, corillo, ocupacion_actual,
                        grado_estudio, direccion, telefono, telefono_emergencia, tutor, telefono_tutor,
                        encuentro_numero, rubrica_id, historial_morrales, activo, sexo, salud, notas)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (destino_id, nombre, m.get("fecha_nacimiento"), m.get("edad"), m.get("corillo") or "Por Asignar",
                      m.get("ocupacion_actual"), m.get("grado_estudio"), m.get("direccion"), m.get("telefono"),
                      m.get("telefono_emergencia"), m.get("tutor"), m.get("telefono_tutor"), m.get("encuentro_numero"),
                      rubricas_aqui.get(rub_nombre, por_defecto), m.get("historial_morrales") or "",
                      1 if m.get("activo") is None else m.get("activo"), m.get("sexo") or "",
                      m.get("salud") or "", m.get("notas") or ""))
                existentes[clave] = destino_id
                resumen["nuevos"].append((destino_id, nombre))

            mapa_ids[m.get("id_unico")] = destino_id
            # Participaciones en encuentros
            participaciones = parts_otra.get(m.get("id_unico"), [])
            for p in participaciones:
                asegurar_retiro(p["retiro_numero"])
                fig_otra = (p.get("figura") or "").strip()
                existente = cur.execute(
                    "SELECT COALESCE(figura, ''), COALESCE(corillo_asignado, '') FROM participaciones "
                    "WHERE retiro_numero = ? AND miembro_id = ?", (p["retiro_numero"], destino_id)).fetchone()
                if existente is None:
                    cur.execute("""
                        INSERT INTO participaciones (retiro_numero, miembro_id, tipo_participacion, rol, corillo_asignado, figura)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (p["retiro_numero"], destino_id, p["tipo_participacion"], p.get("rol") or "",
                          p.get("corillo_asignado") or "Por Asignar", fig_otra))
                    resumen["matriculas"] += 1
                    if fig_otra:
                        resumen["figuras"] += 1
                    continue
                # Ya estaba inscrito aquí: traer figura (preencuentro) y color (llegada) que aquí no tenga
                fig_aqui, color_aqui = existente
                if fig_otra and not fig_aqui:
                    cur.execute("UPDATE participaciones SET figura = ? WHERE retiro_numero = ? AND miembro_id = ?",
                                (fig_otra, p["retiro_numero"], destino_id))
                    resumen["figuras"] += 1
                elif fig_otra and fig_aqui and fig_otra != fig_aqui:
                    resumen["choques"].append(f"{nombre}: figura {fig_aqui} aquí y {fig_otra} en el respaldo (se dejó {fig_aqui})")
                color_otra = p.get("corillo_asignado") or ""
                if color_otra in logic.COLORES and color_aqui not in logic.COLORES:
                    cur.execute("UPDATE participaciones SET corillo_asignado = ? WHERE retiro_numero = ? AND miembro_id = ?",
                                (color_otra, p["retiro_numero"], destino_id))
                    hist = cur.execute("SELECT COALESCE(historial_morrales, '') FROM miembros WHERE id_unico = ?",
                                       (destino_id,)).fetchone()[0]
                    lista = [c for c in hist.split(",") if c.strip()]
                    if color_otra not in lista:
                        lista.append(color_otra)
                    cur.execute("UPDATE miembros SET corillo = ?, historial_morrales = ? WHERE id_unico = ?",
                                (logic.MAPA_NOMBRES_CORILLO[color_otra], ",".join(lista), destino_id))
                    resumen["colores"] += 1
                elif color_otra in logic.COLORES and color_aqui in logic.COLORES and color_otra != color_aqui:
                    resumen["choques"].append(f"{nombre}: color {color_aqui} aquí y {color_otra} en el respaldo (se dejó {color_aqui})")
            # Encuentrista nuevo sin matrícula en el otro respaldo: matricular si su encuentro existe aquí
            num = m.get("encuentro_numero")
            if (es_nuevo and not participaciones
                    and (m.get("corillo") in (None, "", "Por Asignar")) and num in retiros_aqui):
                cur.execute("""
                    INSERT OR IGNORE INTO participaciones (retiro_numero, miembro_id, tipo_participacion, rol, corillo_asignado)
                    VALUES (?, ?, 'Encuentrista', '', 'Por Asignar')
                """, (num, destino_id))
                resumen["matriculas"] += cur.rowcount

        # Medicamentos: mismo chico + mismo encuentro + mismo medicamento = el mismo (se suman las tomas)
        campos_med = ["medicamento", "dosis", "via", "frecuencia", "cada_horas", "horario", "primera_toma", "motivo",
                      "indicaciones", "cantidad", "entrego", "recibio", "fecha_recepcion", "devuelto",
                      "fecha_devolucion"]
        for med in meds_otra:
            destino = mapa_ids.get(med.get("miembro_id"))
            if not destino or not (med.get("medicamento") or "").strip():
                continue
            asegurar_retiro(med["retiro_numero"])
            ya = None
            for mid, nom_med in cur.execute("SELECT id, medicamento FROM medicamentos WHERE retiro_numero = ? "
                                            "AND miembro_id = ?", (med["retiro_numero"], destino)).fetchall():
                if norm(nom_med) == norm(med["medicamento"]):
                    ya = mid
                    break
            if ya is None:
                cur.execute(f"INSERT INTO medicamentos (retiro_numero, miembro_id, {', '.join(campos_med)}) "
                            f"VALUES (?, ?, {', '.join('?' for _ in campos_med)})",
                            (med["retiro_numero"], destino, *[med.get(c) for c in campos_med]))
                ya = cur.lastrowid
                resumen["medicamentos"] += 1
            elif med.get("devuelto"):
                cur.execute("UPDATE medicamentos SET devuelto = 1, fecha_devolucion = ? WHERE id = ? AND devuelto = 0",
                            (med.get("fecha_devolucion") or "", ya))
            tengo = {r[0] for r in cur.execute("SELECT fecha_hora FROM tomas_medicamento WHERE medicamento_id = ?", (ya,))}
            for t in tomas_otra.get(med["id"], []):
                if t["fecha_hora"] not in tengo:
                    cur.execute("INSERT INTO tomas_medicamento (medicamento_id, fecha_hora, dio) VALUES (?, ?, ?)",
                                (ya, t["fecha_hora"], t.get("dio") or ""))
                    resumen["tomas"] += 1

    msj = f"{len(resumen['nuevos'])} integrantes agregados, {len(resumen['omitidos'])} ya existían."
    return True, msj, resumen
