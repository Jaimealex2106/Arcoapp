"""
Reportes con formato del Sistema Arcoíris:
  - Excel (.xlsx) de las listas del encuentro, con una hoja por corrillo.
  - Plantilla de Excel para importar integrantes y lectura de .xlsx / .csv.
  - Gafetes en PDF (generador propio, sin librerías externas: funciona también en Android).
"""
import csv
import io
import unicodedata
from datetime import date, datetime

import logic

# Colores de cada corrillo (RGB 0-255) y si el texto encima debe ser oscuro
COLOR_RGB = {
    "Celeste": ((135, 206, 235), True),
    "Rojo": ((210, 38, 38), False),
    "Amarillo": ((250, 204, 21), True),
    "Café": ((120, 72, 40), False),
    "Verde": ((34, 150, 75), False),
    "Blanco": ((245, 245, 245), True),
    "Por Asignar": ((160, 160, 160), False),
}


def _hex(rgb):
    return "{:02X}{:02X}{:02X}".format(*rgb)


def _claro(rgb, factor=0.75):
    return tuple(int(c + (255 - c) * factor) for c in rgb)


def _nombre_retiro(numero):
    for n, desc in logic.obtener_retiros():
        if n == numero:
            return desc or f"Encuentro #{numero}"
    return f"Encuentro #{numero}"


# ============================================================
# 1. EXCEL DE LAS LISTAS DEL ENCUENTRO
# ============================================================

def generar_xlsx_listas_encuentro(retiro_numero):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    titulo_retiro = _nombre_retiro(retiro_numero)
    servidores = logic.obtener_participantes_detallados_retiro(retiro_numero, "Servidor")
    encuentristas = logic.obtener_participantes_detallados_retiro(retiro_numero, "Encuentrista")

    def color_de(p):
        return p[3] if p[3] in logic.COLORES else "Por Asignar"

    delgado = Side(style="thin", color="BBBBBB")
    borde = Border(left=delgado, right=delgado, top=delgado, bottom=delgado)
    wb = Workbook()

    def preparar_hoja(ws, titulo, subtitulo, encabezados, color, anchos):
        rgb, oscuro = COLOR_RGB.get(color, ((60, 80, 160), False))
        ncol = len(encabezados)
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncol)
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncol)
        ws["A1"] = titulo
        ws["A1"].font = Font(bold=True, size=14, color="000000" if oscuro else "FFFFFF")
        ws["A1"].fill = PatternFill("solid", fgColor=_hex(rgb))
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 26
        ws["A2"] = subtitulo
        ws["A2"].font = Font(italic=True, size=10, color="555555")
        ws["A2"].alignment = Alignment(horizontal="center")
        for i, enc in enumerate(encabezados, start=1):
            c = ws.cell(row=4, column=i, value=enc)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="374151")
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = borde
            ws.column_dimensions[get_column_letter(i)].width = anchos[i - 1]
        ws.freeze_panes = "A5"
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_title_rows = "4:4"
        return 5

    def escribir_fila(ws, fila, valores, relleno=None):
        for i, v in enumerate(valores, start=1):
            c = ws.cell(row=fila, column=i, value=v)
            c.border = borde
            c.alignment = Alignment(vertical="center", wrap_text=i in (2, 5))
            if relleno:
                c.fill = PatternFill("solid", fgColor=relleno)

    def edad(p):
        return logic.edad_de(p[6], p[7])

    # --- Hoja Resumen ---
    ws = wb.active
    ws.title = "Resumen"
    fila = preparar_hoja(ws, f"{titulo_retiro} — Resumen", f"Generado el {datetime.now():%d/%m/%Y %H:%M}",
                         ["Corrillo", "Santo patrón", "Servidores", "Encuentristas", "Edad promedio enc."],
                         "Celeste", [16, 18, 12, 14, 18])
    for color in logic.COLORES + ["Por Asignar"]:
        s = [p for p in servidores if color_de(p) == color]
        e = [p for p in encuentristas if color_de(p) == color]
        if color == "Por Asignar" and not s and not e:
            continue
        edades = [x for x in (edad(p) for p in e) if x is not None]
        rgb, _ = COLOR_RGB[color]
        escribir_fila(ws, fila, [color, logic.NOMBRES_SANTOS.get(color, "—"), len(s), len(e),
                                 round(sum(edades) / len(edades), 1) if edades else "—"], _hex(_claro(rgb, 0.6)))
        fila += 1
    escribir_fila(ws, fila, ["TOTAL", "", len(servidores), len(encuentristas), ""])
    for c in range(1, 6):
        ws.cell(row=fila, column=c).font = Font(bold=True)

    # --- Hoja Servidores ---
    ws = wb.create_sheet("Servidores")
    fila = preparar_hoja(ws, f"{titulo_retiro} — SERVIDORES", f"Total: {len(servidores)}",
                         ["No.", "Nombre", "Rol", "Corrillo", "Dirección", "Teléfono", "Fecha Nac.", "Edad", "Tutor"],
                         "Por Asignar", [6, 32, 16, 22, 34, 15, 13, 7, 24])
    orden = {c: i for i, c in enumerate(logic.COLORES + ["Por Asignar"])}
    for i, s in enumerate(sorted(servidores, key=lambda p: (orden[color_de(p)], p[1])), start=1):
        color = color_de(s)
        escribir_fila(ws, fila, [i, s[1], s[2] or "Servidor", logic.MAPA_NOMBRES_CORILLO.get(color, "Sin asignar"),
                                 s[4], s[5], s[6], edad(s), s[8]], _hex(_claro(COLOR_RGB[color][0])))
        fila += 1

    # --- Una hoja por corrillo ---
    for color in logic.COLORES + ["Por Asignar"]:
        enc = [p for p in encuentristas if color_de(p) == color]
        serv = [p for p in servidores if color_de(p) == color]
        if not enc and not serv:
            continue
        nombre_hoja = f"{color} - {logic.NOMBRES_SANTOS[color].title()}" if color in logic.NOMBRES_SANTOS else "Sin asignar"
        ws = wb.create_sheet(nombre_hoja[:31])
        titulo = (f"CORRILLO DE {logic.NOMBRES_SANTOS[color]} ({color.upper()})"
                  if color in logic.NOMBRES_SANTOS else "ENCUENTRISTAS SIN CORRILLO")
        fila = preparar_hoja(ws, titulo, f"{titulo_retiro} · {len(enc)} encuentristas · {len(serv)} servidores",
                             ["No.", "Nombre", "Sexo", "Edad", "Dirección", "Teléfono", "Fecha Nac.", "Tutor",
                              "Salud (alergias, medicamentos)", "Notas"],
                             color, [6, 32, 9, 7, 34, 15, 13, 24, 30, 30])
        if serv:
            ws.cell(row=fila, column=1, value="Servidores: " + ", ".join(
                f"{p[1]}{' (' + p[2] + ')' if p[2] else ''}" for p in sorted(serv, key=lambda p: p[1])))
            ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=10)
            ws.cell(row=fila, column=1).font = Font(bold=True, color="374151")
            ws.cell(row=fila, column=1).alignment = Alignment(wrap_text=True, vertical="top")
            ws.row_dimensions[fila].height = 15 * (1 + len(serv) // 4)
            fila += 1
        relleno = _hex(_claro(COLOR_RGB[color][0], 0.85))
        with logic.conectar_bd() as conn:
            extra = {r[0]: r[1:] for r in conn.execute(
                "SELECT id_unico, COALESCE(sexo,''), COALESCE(salud,''), COALESCE(notas,'') FROM miembros")}
        for i, e in enumerate(enc, start=1):
            sexo, salud, notas = extra.get(e[0], ("", "", ""))
            escribir_fila(ws, fila, [i, e[1], sexo, edad(e), e[4], e[5], e[6], e[8], salud, notas],
                          relleno if i % 2 == 0 else None)
            if salud:
                ws.cell(row=fila, column=9).font = Font(bold=True, color="B91C1C")
            fila += 1

    # --- Hoja Morrales (servidores y encuentristas por color) ---
    ws = wb.create_sheet("Morrales")
    fila = preparar_hoja(ws, f"{titulo_retiro} — MORRALES", "Ordenados por color; adultos primero",
                         ["N°", "Color Asignado", "Nombre", "Tipo", "Comisión"], "Celeste", [6, 16, 38, 14, 34])
    n = 0
    for tipo in ("Servidor", "Encuentrista"):
        for color, nombre, comision in logic.lista_morrales(retiro_numero, tipo):
            n += 1
            rgb, oscuro = COLOR_RGB[color]
            escribir_fila(ws, fila, [n, color, nombre, tipo, comision], _hex(rgb))
            if not oscuro:
                for c in range(1, 6):
                    ws.cell(row=fila, column=c).font = Font(color="FFFFFF")
            fila += 1

    # --- Hoja Comisiones ---
    ws = wb.create_sheet("Comisiones")
    fila = preparar_hoja(ws, f"{titulo_retiro} — SERVIDORES POR COMISIÓN", "Quien tiene varias comisiones aparece en cada una",
                         ["Servidor", "Comisión"], "Celeste", [40, 42])
    for i, (titulo_grupo, miembros) in enumerate(logic.servidores_por_comision(retiro_numero)):
        fondo = _PASTELES[i % len(_PASTELES)]
        escribir_fila(ws, fila, [titulo_grupo.upper(), f"{len(miembros)}"], _hex(tuple(max(0, c - 25) for c in fondo)))
        ws.cell(row=fila, column=1).font = Font(bold=True)
        fila += 1
        for nombre, comision in miembros:
            escribir_fila(ws, fila, [nombre, comision], _hex(fondo))
            fila += 1

    salida = io.BytesIO()
    wb.save(salida)
    return f"Listas_Encuentro_{retiro_numero}_{datetime.now():%Y%m%d_%H%M}.xlsx", salida.getvalue()


# ============================================================
# 2. IMPORTAR INTEGRANTES DESDE EXCEL / CSV
# ============================================================

COLUMNAS_PLANTILLA = [
    ("Nombre Completo", "nombre_completo", "Obligatorio. Nombre(s) y dos apellidos"),
    ("Fecha Nacimiento", "fecha_nacimiento", "AAAA-MM-DD o DD/MM/AAAA"),
    ("Sexo", "sexo", "Mujer / Hombre"),
    ("Teléfono", "telefono", ""),
    ("Tel. Emergencia", "telefono_emergencia", ""),
    ("Tutor", "tutor", "Ayuda a separar a los hermanos en corrillos distintos"),
    ("Tel. Tutor", "telefono_tutor", ""),
    ("Dirección", "direccion", ""),
    ("Ocupación", "ocupacion_actual", "Estudiante, Empleado, Desempleado, Hogar, Otro"),
    ("Grado de Estudio", "grado_estudio", "Primaria, Secundaria, Preparatoria..."),
    ("No. Encuentro", "encuentro_numero", "Número del encuentro donde entra o entró"),
    ("Tipo", "tipo", "Encuentrista / Servidor"),
    ("Corrillo", "corillo", "Solo servidores: Celeste, Rojo, Amarillo, Café, Verde, Blanco"),
    ("Historial Morrales", "historial_morrales", "Solo servidores, en orden: Rojo,Verde,Café"),
    ("Rúbrica", "rubrica", "Normal, Tarde, Estudia y Trabaja, Vive Lejos (vacío = Normal)"),
]


def _norm(texto):
    t = unicodedata.normalize("NFKD", str(texto or "").strip().lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return "".join(c for c in t if c.isalnum())


_ALIAS = {
    "nombrecompleto": "nombre_completo", "nombre": "nombre_completo", "nombres": "nombre_completo",
    "fechanacimiento": "fecha_nacimiento", "fechadenacimiento": "fecha_nacimiento", "fechanac": "fecha_nacimiento",
    "nacimiento": "fecha_nacimiento", "sexo": "sexo", "genero": "sexo",
    "telefono": "telefono", "tel": "telefono", "celular": "telefono",
    "telemergencia": "telefono_emergencia", "telefonoemergencia": "telefono_emergencia",
    "telefonodeemergencia": "telefono_emergencia", "emergencia": "telefono_emergencia",
    "tutor": "tutor", "nombredeltutor": "tutor", "teltutor": "telefono_tutor", "telefonotutor": "telefono_tutor",
    "telefonodeltutor": "telefono_tutor", "direccion": "direccion", "domicilio": "direccion",
    "ocupacion": "ocupacion_actual", "grado": "grado_estudio", "gradodeestudio": "grado_estudio",
    "escolaridad": "grado_estudio", "noencuentro": "encuentro_numero", "encuentro": "encuentro_numero",
    "numeroencuentro": "encuentro_numero", "tipo": "tipo", "corrillo": "corillo", "corillo": "corillo",
    "color": "corillo", "historialmorrales": "historial_morrales", "historial": "historial_morrales",
    "morrales": "historial_morrales", "rubrica": "rubrica", "edad": "edad",
}


def generar_plantilla_importacion():
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Integrantes"
    for i, (titulo, _, ayuda) in enumerate(COLUMNAS_PLANTILLA, start=1):
        c = ws.cell(row=1, column=i, value=titulo)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="2563EB" if i > 1 else "DC2626")
        c.alignment = Alignment(horizontal="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = max(14, len(titulo) + 4)
    ws.column_dimensions["A"].width = 32
    ejemplo = ["Ana Sofía Ramírez Cruz", "2010-02-28", "Mujer", "961 123 4567", "961 765 4321", "Rosa Cruz Pérez",
               "961 000 0000", "Col. Centro #12", "Estudiante", "Secundaria", 6, "Encuentrista", "", "", "Normal"]
    for i, v in enumerate(ejemplo, start=1):
        ws.cell(row=2, column=i, value=v).font = Font(italic=True, color="6B7280")
    ws.freeze_panes = "B2"

    ayuda = wb.create_sheet("Instrucciones")
    ayuda["A1"] = "Cómo llenar la plantilla"
    ayuda["A1"].font = Font(bold=True, size=14)
    ayuda["A2"] = "Borra la fila de ejemplo (fila 2). Solo 'Nombre Completo' es obligatorio. Las personas que ya existen (mismo nombre) se omiten."
    for i, (titulo, _, texto) in enumerate(COLUMNAS_PLANTILLA, start=4):
        ayuda.cell(row=i, column=1, value=titulo).font = Font(bold=True)
        ayuda.cell(row=i, column=2, value=texto)
    ayuda.column_dimensions["A"].width = 22
    ayuda.column_dimensions["B"].width = 80

    salida = io.BytesIO()
    wb.save(salida)
    return "Plantilla_Integrantes_Arcoiris.xlsx", salida.getvalue()


def _celda_a_texto(clave, valor):
    if valor is None:
        return ""
    if isinstance(valor, (datetime, date)):
        return valor.strftime("%Y-%m-%d")
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    texto = str(valor).strip()
    if clave == "fecha_nacimiento" and texto:
        for formato in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(texto, formato).strftime("%Y-%m-%d")
            except ValueError:
                continue
    if clave == "sexo" and texto:
        t = _norm(texto)
        if t in ("m", "mujer", "femenino", "f", "fem"):
            return "Mujer"
        if t in ("h", "hombre", "masculino", "varon", "masc"):
            return "Hombre"
        return ""
    return texto


def leer_archivo_integrantes(nombre_archivo, datos):
    """Devuelve [(número_de_fila, {campo: valor})] desde un .xlsx o .csv."""
    filas = []
    if nombre_archivo.lower().endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(datos), read_only=True, data_only=True)
        ws = wb["Integrantes"] if "Integrantes" in wb.sheetnames else wb.worksheets[0]
        filas = [list(f) for f in ws.iter_rows(values_only=True)]
        wb.close()
    elif nombre_archivo.lower().endswith((".csv", ".txt")):
        for codificacion in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                texto = datos.decode(codificacion)
                break
            except UnicodeDecodeError:
                continue
        dialecto = csv.Sniffer().sniff(texto[:2000], delimiters=",;\t") if texto.strip() else csv.excel
        filas = list(csv.reader(io.StringIO(texto), dialecto))
    else:
        raise ValueError("Formato no soportado. Usa un archivo de Excel (.xlsx) o .csv.")

    # Buscar la fila de encabezados (la primera que tenga "nombre")
    inicio = next((i for i, f in enumerate(filas[:10])
                   if any(_ALIAS.get(_norm(c)) == "nombre_completo" for c in f)), None)
    if inicio is None:
        raise ValueError("No encontré la columna 'Nombre Completo'. Usa la plantilla.")
    claves = [_ALIAS.get(_norm(c)) for c in filas[inicio]]

    resultado = []
    for n, fila in enumerate(filas[inicio + 1:], start=inicio + 2):
        registro = {}
        for clave, valor in zip(claves, fila):
            if clave:
                registro[clave] = _celda_a_texto(clave, valor)
        if registro.get("nombre_completo", "").lower().startswith("ana sofía ramírez cruz") and n == 2:
            continue  # fila de ejemplo de la plantilla
        if any(registro.values()):
            resultado.append((n, registro))
    return resultado


# ============================================================
# 3. GAFETES EN PDF (sin dependencias)
# ============================================================

# Anchos de Helvetica / Helvetica-Bold (unidades de 1/1000) para centrar texto
_ANCHO_BOLD = dict(zip(
    " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~",
    [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278] + [556] * 10 +
    [333, 333, 584, 584, 584, 611, 975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
     667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556, 333, 556, 611, 556, 611, 556,
     333, 611, 611, 278, 278, 556, 278, 889, 611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389,
     280, 389, 584]))
_ANCHO_REG = dict(zip(
    " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~",
    [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278] + [556] * 10 +
    [278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
     667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556,
     278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334,
     260, 334, 584]))


def _sin_acento(c):
    return unicodedata.normalize("NFKD", c)[0] if c else c


def _ancho(texto, tam, negrita=False):
    tabla = _ANCHO_BOLD if negrita else _ANCHO_REG
    return sum(tabla.get(c, tabla.get(_sin_acento(c), 556)) for c in texto) * tam / 1000


def _pdf_texto(texto):
    crudo = texto.encode("cp1252", "replace")
    return crudo.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


class _Lienzo:
    def __init__(self):
        self.ops = []

    def rect(self, x, y, w, h, relleno=None, borde=None, grosor=1):
        if relleno:
            self.ops.append(f"{relleno[0]/255:.3f} {relleno[1]/255:.3f} {relleno[2]/255:.3f} rg".encode())
        if borde:
            self.ops.append(f"{borde[0]/255:.3f} {borde[1]/255:.3f} {borde[2]/255:.3f} RG {grosor} w".encode())
        op = "B" if relleno and borde else ("f" if relleno else "S")
        self.ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re {op}".encode())

    def texto(self, x, y, txt, tam, negrita=False, color=(0, 0, 0)):
        fuente = "F2" if negrita else "F1"
        self.ops.append(f"{color[0]/255:.3f} {color[1]/255:.3f} {color[2]/255:.3f} rg".encode())
        self.ops.append(b"BT /" + fuente.encode() + f" {tam} Tf {x:.2f} {y:.2f} Td (".encode()
                        + _pdf_texto(txt) + b") Tj ET")

    def centrado(self, cx, y, txt, tam, negrita=False, color=(0, 0, 0)):
        self.texto(cx - _ancho(txt, tam, negrita) / 2, y, txt, tam, negrita, color)

    def contenido(self):
        return b"\n".join(self.ops)


def _escribir_pdf(paginas, ancho, alto):
    objetos = []

    def agregar(cuerpo):
        objetos.append(cuerpo)
        return len(objetos)

    cat = agregar(None)
    pags = agregar(None)
    f1 = agregar(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    f2 = agregar(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    kids = []
    for contenido in paginas:
        c = agregar(b"<< /Length " + str(len(contenido)).encode() + b" >>\nstream\n" + contenido + b"\nendstream")
        kids.append(agregar(
            f"<< /Type /Page /Parent {pags} 0 R /MediaBox [0 0 {ancho} {alto}] "
            f"/Resources << /Font << /F1 {f1} 0 R /F2 {f2} 0 R >> >> /Contents {c} 0 R >>".encode()))
    objetos[cat - 1] = f"<< /Type /Catalog /Pages {pags} 0 R >>".encode()
    objetos[pags - 1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()

    salida = io.BytesIO()
    salida.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    posiciones = []
    for i, cuerpo in enumerate(objetos, start=1):
        posiciones.append(salida.tell())
        salida.write(f"{i} 0 obj\n".encode() + cuerpo + b"\nendobj\n")
    xref = salida.tell()
    salida.write(f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode())
    for p in posiciones:
        salida.write(f"{p:010d} 00000 n \n".encode())
    salida.write(f"trailer\n<< /Size {len(objetos) + 1} /Root {cat} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return salida.getvalue()


def _partir_nombre(nombre, ancho_max, tam_max=22, tam_min=10):
    """Elige el tamaño más grande posible, en una línea o dividido en dos."""
    una = next((t for t in range(tam_max, tam_min - 1, -1) if _ancho(nombre, t, True) <= ancho_max), tam_min)
    palabras = nombre.split()
    if una >= 17 or len(palabras) < 2:
        return [nombre], una
    mejor = min(
        ([" ".join(palabras[:c]), " ".join(palabras[c:])] for c in range(1, len(palabras))),
        key=lambda ls: max(_ancho(l, 1, True) for l in ls),
    )
    largo = max(_ancho(l, 1, True) for l in mejor)
    dos = next((t for t in range(tam_max - 2, tam_min - 1, -1) if largo * t <= ancho_max), tam_min)
    return (mejor, dos) if dos > una else ([nombre], una)


def generar_pdf_gafetes(retiro_numero, incluir="todos"):
    """8 gafetes por hoja carta (2 x 4), ordenados por corrillo. incluir: todos | servidores | encuentristas."""
    titulo_retiro = _nombre_retiro(retiro_numero)
    personas = []
    if incluir in ("todos", "servidores"):
        personas += [(p, "Servidor") for p in logic.obtener_participantes_detallados_retiro(retiro_numero, "Servidor")]
    if incluir in ("todos", "encuentristas"):
        personas += [(p, "Encuentrista") for p in logic.obtener_participantes_detallados_retiro(retiro_numero, "Encuentrista")]
    orden = {c: i for i, c in enumerate(logic.COLORES + ["Por Asignar"])}

    def color_de(p):
        return p[3] if p[3] in logic.COLORES else "Por Asignar"

    personas.sort(key=lambda x: (orden[color_de(x[0])], x[1] != "Servidor", x[0][1]))
    with logic.conectar_bd() as conn:
        figuras = dict(conn.execute("SELECT miembro_id, COALESCE(figura, '') FROM participaciones WHERE retiro_numero = ?",
                                    (retiro_numero,)).fetchall())
    if not personas:
        return None

    ANCHO, ALTO = 612, 792  # carta
    margen_x, margen_y, sep = 30, 30, 12
    columnas, filas = 2, 4
    gw = (ANCHO - 2 * margen_x - sep) / columnas
    gh = (ALTO - 2 * margen_y - (filas - 1) * sep) / filas

    paginas = []
    for inicio in range(0, len(personas), columnas * filas):
        lz = _Lienzo()
        for k, (p, tipo) in enumerate(personas[inicio:inicio + columnas * filas]):
            col, fil = k % columnas, k // columnas
            x = margen_x + col * (gw + sep)
            y = ALTO - margen_y - (fil + 1) * gh - fil * sep
            color = color_de(p)
            rgb, texto_oscuro = COLOR_RGB[color]
            tinta = (30, 30, 30) if texto_oscuro else (255, 255, 255)
            cx = x + gw / 2

            lz.rect(x, y, gw, gh, relleno=(255, 255, 255), borde=(170, 170, 170), grosor=0.8)
            banda = 40
            lz.rect(x, y + gh - banda, gw, banda, relleno=rgb, borde=(170, 170, 170) if color == "Blanco" else None)
            encabezado = (f"CORRILLO DE {logic.NOMBRES_SANTOS[color]}" if color in logic.NOMBRES_SANTOS
                          else "CORRILLO POR ASIGNAR")
            lz.centrado(cx, y + gh - 25, encabezado, 13, True, tinta)
            if figuras.get(p[0]):
                lz.centrado(cx, y + gh - 54, f"Figura: {figuras[p[0]]}", 10, True, (110, 110, 110))

            lineas, tam = _partir_nombre(p[1].upper() if p[1] else "", gw - 24)
            alto_bloque = len(lineas) * tam * 1.15
            y_nombre = y + gh / 2 + alto_bloque / 2 - tam + 4
            for i, linea in enumerate(lineas):
                lz.centrado(cx, y_nombre - i * tam * 1.15, linea, tam, True, (20, 20, 20))

            detalle = f"Servidor · {p[2]}" if tipo == "Servidor" and p[2] else tipo
            lz.centrado(cx, y + 34, detalle, 12, False, (90, 90, 90))
            lz.centrado(cx, y + 18, f"{titulo_retiro}  ·  {p[0]}", 8, False, (140, 140, 140))
            lz.rect(x, y, gw, 8, relleno=rgb)
        paginas.append(lz.contenido())

    return (f"Gafetes_Encuentro_{retiro_numero}_{datetime.now():%Y%m%d_%H%M}.pdf",
            _escribir_pdf(paginas, ANCHO, ALTO))


# ============================================================
# 4. TABLAS EN PDF: LISTA DE MORRALES Y LISTA DE SERVIDORES
# ============================================================

_CIAN = (0, 176, 240)
_PASTELES = [(216, 236, 208), (236, 236, 236), (252, 228, 206), (226, 216, 236), (214, 228, 236),
             (255, 242, 204), (222, 235, 247), (248, 215, 218)]


def _ajustar(texto, ancho, tam, negrita):
    """Reduce la letra hasta 7 pt y, si no cabe, recorta con '…'."""
    texto = str(texto if texto is not None else "")
    while tam > 7 and _ancho(texto, tam, negrita) > ancho:
        tam -= 0.5
    while texto and _ancho(texto, tam, negrita) > ancho:
        texto = texto[:-2] + "…"
    return texto, tam


def _pdf_tabla(titulo, subtitulo, secciones):
    """secciones: [{'titulo', 'columnas': [(nombre, proporción, 'c'|'i')], 'filas': [{'valores','fondo','tinta','negrita'}],
    'nueva_pagina': bool}]"""
    ANCHO, ALTO = 612, 792
    mx, arriba, abajo = 40, 50, 40
    util = ANCHO - 2 * mx
    alto_fila = 17
    paginas = []
    estado = {"lz": None, "y": 0, "num": 0}

    def nueva_pagina(sec=None, primera=False):
        if estado["lz"] is not None:
            paginas.append(estado["lz"].contenido())
        lz = _Lienzo()
        estado.update(lz=lz, num=estado["num"] + 1)
        y = ALTO - arriba
        lz.centrado(ANCHO / 2, y, titulo, 15 if estado["num"] == 1 else 11, True)
        y -= 18
        if subtitulo and estado["num"] == 1:
            lz.centrado(ANCHO / 2, y, subtitulo, 9, False, (110, 110, 110))
            y -= 16
        lz.centrado(ANCHO / 2, 22, f"Página {estado['num']}", 8, False, (150, 150, 150))
        estado["y"] = y - 6
        if sec is not None and not primera:
            encabezado(sec)

    def encabezado(sec):
        lz, y = estado["lz"], estado["y"]
        x = mx
        lz.rect(mx, y - alto_fila, util, alto_fila, relleno=_CIAN)
        for nombre, prop, _al in sec["columnas"]:
            w = util * prop
            t, tam = _ajustar(nombre, w - 6, 9.5, True)
            lz.centrado(x + w / 2, y - alto_fila + 5, t, tam, True, (0, 0, 0))
            x += w
        estado["y"] = y - alto_fila

    for i, sec in enumerate(secciones):
        if estado["lz"] is None or sec.get("nueva_pagina"):
            nueva_pagina(sec, primera=True)
        elif estado["y"] - 3 * alto_fila < abajo:
            nueva_pagina(sec, primera=True)
        if sec.get("titulo"):
            estado["y"] -= 8
            estado["lz"].texto(mx, estado["y"] - 12, sec["titulo"], 12, True, (40, 40, 40))
            estado["y"] -= 18
        encabezado(sec)
        for fila in sec["filas"]:
            if estado["y"] - alto_fila < abajo:
                nueva_pagina(sec)
            lz, y = estado["lz"], estado["y"]
            fondo = fila.get("fondo") or (255, 255, 255)
            lz.rect(mx, y - alto_fila, util, alto_fila, relleno=fondo, borde=(205, 205, 205), grosor=0.4)
            x = mx
            for (nombre, prop, alin), valor in zip(sec["columnas"], fila["valores"]):
                w = util * prop
                t, tam = _ajustar(valor, w - 8, 9.5, fila.get("negrita", False))
                tinta = fila.get("tinta") or (0, 0, 0)
                if alin == "i":
                    lz.texto(x + 5, y - alto_fila + 5, t, tam, fila.get("negrita", False), tinta)
                else:
                    lz.centrado(x + w / 2, y - alto_fila + 5, t, tam, fila.get("negrita", False), tinta)
                lz.rect(x, y - alto_fila, w, alto_fila, borde=(205, 205, 205), grosor=0.4)
                x += w
            estado["y"] = y - alto_fila
    if estado["lz"] is not None:
        paginas.append(estado["lz"].contenido())
    return _escribir_pdf(paginas, ANCHO, ALTO)


def _filas_morrales(lista):
    filas = []
    for n, (color, nombre, _com) in enumerate(lista, start=1):
        rgb, oscuro = COLOR_RGB[color]
        etiqueta = f"{color} ({logic.FIGURA_DE_COLOR[color]})" if color in logic.FIGURA_DE_COLOR else color
        filas.append({"valores": [n, etiqueta, nombre], "fondo": rgb,
                      "tinta": (0, 0, 0) if oscuro else (255, 255, 255)})
    return filas


def generar_pdf_morrales(retiro_numero, incluir="todos"):
    """Lista de morrales del encuentro: Servidores y/o Encuentristas agrupados por color."""
    titulo_retiro = _nombre_retiro(retiro_numero)
    columnas = [("N°", 0.08, "c"), ("Color Asignado", 0.22, "c")]
    secciones = []
    if incluir in ("todos", "servidores"):
        serv = logic.lista_morrales(retiro_numero, "Servidor")
        if serv:
            secciones.append({"titulo": f"Servidores ({len(serv)})", "columnas": columnas + [("Servidor", 0.70, "c")],
                              "filas": _filas_morrales(serv)})
    if incluir in ("todos", "encuentristas"):
        enc = logic.lista_morrales(retiro_numero, "Encuentrista")
        if enc:
            secciones.append({"titulo": f"Encuentristas ({len(enc)})", "columnas": columnas + [("Encuentrista", 0.70, "c")],
                              "filas": _filas_morrales(enc), "nueva_pagina": bool(secciones)})
    if not secciones:
        return None
    pdf = _pdf_tabla(f"Morrales — {titulo_retiro}", f"Generado el {datetime.now():%d/%m/%Y}", secciones)
    return f"Morrales_Encuentro_{retiro_numero}_{datetime.now():%Y%m%d_%H%M}.pdf", pdf


def generar_pdf_servidores(retiro_numero):
    """Lista de servidores por comisión (quien tiene varias comisiones aparece en cada una)."""
    grupos = logic.servidores_por_comision(retiro_numero)
    if not grupos:
        return None
    filas = []
    for i, (titulo_grupo, miembros) in enumerate(grupos):
        fondo = _PASTELES[i % len(_PASTELES)]
        filas.append({"valores": [titulo_grupo.upper(), f"{len(miembros)} servidor{'es' if len(miembros) != 1 else ''}"], "fondo": tuple(max(0, c - 25) for c in fondo), "negrita": True})
        for nombre, comision in miembros:
            filas.append({"valores": [nombre, comision or "—"], "fondo": fondo})
    total = len({n for _, ms in grupos for n, _ in ms})
    seccion = {"columnas": [("Servidor", 0.55, "c"), ("Comisión", 0.45, "c")], "filas": filas}
    pdf = _pdf_tabla(f"Lista de Servidores — {_nombre_retiro(retiro_numero)}",
                     f"{total} servidores · {len(grupos)} comisiones · generado el {datetime.now():%d/%m/%Y}", [seccion])
    return f"Servidores_Encuentro_{retiro_numero}_{datetime.now():%Y%m%d_%H%M}.pdf", pdf


def generar_pdf_preencuentro(retiro_numero):
    """Lista del preencuentro agrupada por figura (con su color), con teléfonos del tutor."""
    filas_db = logic.lista_preencuentro(retiro_numero)
    if not filas_db:
        return None
    secciones = []
    for figura in logic.FIGURAS:
        grupo = [f for f in filas_db if f[2] == figura]
        if not grupo:
            continue
        color = logic.COLOR_DE_FIGURA[figura]
        rgb, oscuro = COLOR_RGB[color]
        filas = [{"valores": [i, logic.nombre_bonito(f[1]), f[3] or "—",
                              (logic.obtener_miembro(f[0]) or {}).get("direccion") or "—",
                              logic.nombre_bonito(f[4]) or "—", f[5] or "—"],
                  "fondo": _claro(rgb, 0.75)} for i, f in enumerate(grupo, start=1)]
        secciones.append({
            "titulo": f"{figura.upper()} — {color} ({len(grupo)})",
            "columnas": [("N°", 0.05, "c"), ("Encuentrista", 0.27, "i"), ("Teléfono", 0.13, "c"),
                         ("Dirección", 0.19, "i"), ("Tutor", 0.23, "i"), ("Tel. tutor", 0.13, "c")],
            "filas": filas,
        })
    resumen = " · ".join(f"{f}: {n}" for f, n in logic.conteo_figuras(retiro_numero).items())
    pdf = _pdf_tabla(f"Preencuentro — {_nombre_retiro(retiro_numero)}", resumen, secciones)
    return f"Preencuentro_{retiro_numero}_{datetime.now():%Y%m%d_%H%M}.pdf", pdf


def generar_pdf_salud(retiro_numero):
    """Salud (alergias, medicamentos) y notas de los encuentristas, por corrillo. None si no hay nada que listar."""
    revision = logic.revision_final(retiro_numero)
    if not revision["salud"]:
        return None
    secciones = []
    for color in logic.COLORES:
        filas_color = [x for x in revision["salud"] if x[0] == color]
        if not filas_color:
            continue
        rgb, _ = COLOR_RGB[color]
        filas = []
        for n, (_c, nombre, salud, notas) in enumerate(filas_color, start=1):
            filas.append({"valores": [n, logic.nombre_bonito(nombre), salud or "—", notas or "—"],
                          "fondo": _claro(rgb, 0.8) if n % 2 == 0 else None})
        secciones.append({
            "titulo": f"{color} · {logic.NOMBRES_SANTOS[color].title()} ({len(filas)})",
            "columnas": [("N°", 0.06, "c"), ("Encuentrista", 0.30, "i"), ("Salud", 0.32, "i"), ("Notas", 0.32, "i")],
            "filas": filas,
        })
    datos = _pdf_tabla(f"{_nombre_retiro(retiro_numero)} — Salud y notas",
                       "Para los servidores de cada corrillo. Información confidencial.", secciones)
    return f"Salud_y_notas_Encuentro_{retiro_numero}_{datetime.now():%Y%m%d_%H%M}.pdf", datos


# ============================================================
# MEDICAMENTOS
# ============================================================

def _envolver_pdf(texto, ancho, tam, negrita=False):
    lineas, actual = [], ""
    for palabra in (texto or "").split():
        prueba = (actual + " " + palabra).strip()
        if _ancho(prueba, tam, negrita) <= ancho:
            actual = prueba
        else:
            if actual:
                lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


def _fecha_corta(fh, anio=False):
    """'2026-12-11 19:24' → '11/12 19:24' (o '11/12/2026' con anio=True)."""
    fh = fh or ""
    if len(fh) < 10:
        return ""
    return f"{fh[8:10]}/{fh[5:7]}/{fh[:4]}" if anio else f"{fh[8:10]}/{fh[5:7]} {fh[11:16]}".strip()


def _pagina_formato_medicamentos(titulo_retiro, persona=None, meds=None):
    """Una hoja carta del formato. persona: dict de medicamentos.lista() (o None = en blanco)."""
    import medicamentos
    ANCHO, ALTO, mx = 612, 792, 36
    util = ANCHO - 2 * mx
    lz = _Lienzo()
    gris, borde, oscuro = (110, 110, 110), (170, 170, 170), (30, 41, 59)
    tinta_dato = (20, 60, 160)
    meds = meds or []

    # Franja arcoíris y título
    seg = ANCHO / len(logic.COLORES)
    for i, c in enumerate(logic.COLORES):
        lz.rect(i * seg, ALTO - 10, seg, 10, relleno=COLOR_RGB[c][0])
    y = ALTO - 38
    lz.centrado(ANCHO / 2, y, "FORMATO DE RECEPCIÓN DE MEDICAMENTOS", 15, True, oscuro)
    y -= 15
    lz.centrado(ANCHO / 2, y, f"{titulo_retiro} · Sistema Arcoíris", 9, False, gris)
    y -= 14

    def seccion(texto):
        nonlocal y
        y -= 6
        lz.rect(mx, y - 15, util, 15, relleno=oscuro)
        lz.texto(mx + 6, y - 11, texto, 9.5, True, (255, 255, 255))
        y -= 21

    def campo(x, ancho, etiqueta, valor="", alto=23):
        """Etiqueta pequeña arriba a la izquierda y raya para escribir; el dato (si hay) en azul."""
        lz.texto(x, y - 8, etiqueta, 7, True, gris)
        lz.rect(x, y - alto, ancho - 8, 0.6, relleno=borde)
        if valor:
            t, tam = _ajustar(str(valor), ancho - 12, 10, False)
            lz.texto(x + 2, y - alto + 4, t, tam, False, tinta_dato)

    def casilla(x, yy, marcada=False):
        lz.rect(x, yy, 8, 8, borde=(90, 90, 90), grosor=0.8)
        if marcada:
            lz.texto(x + 1.2, yy + 1, "X", 8, True, tinta_dato)

    def tabla(columnas, filas, n_filas, alto_fila=20):
        nonlocal y
        x = mx
        lz.rect(mx, y - 16, util, 16, relleno=(226, 232, 240), borde=borde, grosor=0.5)
        for nombre, prop in columnas:
            w = util * prop
            t, tam = _ajustar(nombre, w - 4, 7.5, True)
            lz.centrado(x + w / 2, y - 11, t, tam, True, oscuro)
            x += w
        y -= 16
        for i in range(n_filas):
            valores = filas[i] if i < len(filas) else [""] * len(columnas)
            x = mx
            for (nombre, prop), v in zip(columnas, valores):
                w = util * prop
                lz.rect(x, y - alto_fila, w, alto_fila, borde=borde, grosor=0.5)
                if v:
                    t, tam = _ajustar(str(v), w - 6, 8.5, False)
                    lz.texto(x + 3, y - alto_fila + 6, t, tam, False, tinta_dato)
                x += w
            y -= alto_fila

    p = persona or {}
    # 1. Datos del adolescente
    seccion("1. DATOS DEL ADOLESCENTE")
    campo(mx, util * 0.78, "Nombre completo", p.get("nombre", ""))
    campo(mx + util * 0.78, util * 0.22, "Edad", p.get("edad") or "")
    y -= 28
    color = p.get("color", "")
    corrillo = f"{color} ({logic.NOMBRES_SANTOS[color].title()})" if color in logic.NOMBRES_SANTOS else ""
    campo(mx, util * 0.30, "Corrillo / color de morral", corrillo)
    campo(mx + util * 0.30, util * 0.70, "Nombre del tutor", p.get("tutor", ""))
    y -= 28
    campo(mx, util * 0.5, "Teléfono del tutor", p.get("tel_tutor", ""))
    campo(mx + util * 0.5, util * 0.5, "Teléfono de emergencia (otra persona)", p.get("tel_emergencia", ""))
    y -= 30
    salud = p.get("salud", "")
    lz.texto(mx, y - 8, "¿Es alérgico(a) a algún medicamento o alimento?", 8, True, oscuro)
    casilla(mx + 205, y - 9, False)
    lz.texto(mx + 216, y - 8, "No", 8)
    casilla(mx + 236, y - 9, bool(salud))
    lz.texto(mx + 247, y - 8, "Sí, ¿a qué?", 8)
    lz.rect(mx + 295, y - 10, util - 303, 0.6, relleno=borde)
    if salud:
        t, tam = _ajustar(salud, util - 310, 9.5, False)
        lz.texto(mx + 298, y - 7, t, tam, False, tinta_dato)
    y -= 20
    motivos = "; ".join(dict.fromkeys(m["motivo"] for m in meds if m.get("motivo")))
    campo(mx, util, "Padecimiento o motivo del tratamiento", motivos)
    y -= 24

    # 2. Medicamentos
    seccion("2. MEDICAMENTOS QUE SE ENTREGAN (en su empaque original y con el nombre del adolescente)")
    cols = [("Medicamento (nombre y mg)", 0.22), ("Dosis", 0.12), ("Vía", 0.10), ("¿Cada cuánto? / horario", 0.18),
            ("Primera toma", 0.10), ("Cantidad", 0.11), ("Indicaciones", 0.17)]
    filas = []
    for m in meds:
        cada = medicamentos.texto_frecuencia(m)
        primera = m.get("primera_toma", "")[11:] if m.get("primera_toma") else ""
        filas.append([m.get("medicamento", ""), m.get("dosis", ""), (m.get("via", "") or "").split(" (")[0], cada,
                      primera, m.get("cantidad", ""), m.get("indicaciones", "")])
    tabla(cols, filas, max(4, len(filas)), 20)

    # 3. Control de tomas
    seccion("3. CONTROL DE TOMAS (lo llena el servidor cada vez que da el medicamento)")
    tomas = []
    for m in meds:
        for fh, dio in m.get("tomas", []):
            tomas.append((fh, m.get("medicamento", ""), m.get("dosis", ""), dio))
    tomas.sort()
    filas_t = [[fh[8:10] + "/" + fh[5:7], fh[11:16], med, dosis, dio, ""] for fh, med, dosis, dio in tomas]
    tabla([("Fecha", 0.10), ("Hora", 0.09), ("Medicamento", 0.27), ("Dosis", 0.14), ("Lo dio (nombre)", 0.24),
           ("Firma", 0.16)], filas_t, max(8, len(filas_t)), 17)

    # 4. Autorización
    seccion("4. AUTORIZACIÓN DEL PADRE, MADRE O TUTOR")
    texto = ("Autorizo al equipo de servidores del encuentro a resguardar y dar a mi hijo(a) los medicamentos "
             "descritos en este formato, en la dosis y horario indicados. Declaro que la información es correcta y "
             "que avisaré de cualquier cambio. En caso de emergencia autorizo que se le lleve al servicio médico más "
             "cercano y que se me avise de inmediato.")
    for linea in _envolver_pdf(texto, util, 8.5):
        lz.texto(mx, y - 9, linea, 8.5, False, (40, 40, 40))
        y -= 11
    y -= 18
    campo(mx, util * 0.62, "Nombre y firma del padre, madre o tutor", p.get("entrego", ""), 24)
    campo(mx + util * 0.62, util * 0.38, "Fecha", _fecha_corta(p.get("fecha_recepcion", ""), anio=True), 24)
    y -= 34

    # 5. Recepción y devolución
    seccion("5. RECEPCIÓN Y DEVOLUCIÓN")
    mitad = util / 2
    lz.texto(mx, y - 9, "RECIBIÓ (servidor)", 8, True, oscuro)
    lz.texto(mx + mitad + 6, y - 9, "DEVOLUCIÓN AL TUTOR AL TERMINAR", 8, True, oscuro)
    y -= 12
    campo(mx, mitad, "Nombre", p.get("recibio", ""))
    devuelto = bool(meds) and all(m.get("devuelto") for m in meds)
    casilla(mx + mitad + 6, y - 15, devuelto)
    lz.texto(mx + mitad + 18, y - 14, "Se devolvió el medicamento sobrante", 8)
    y -= 26
    campo(mx, mitad * 0.55, "Firma")
    campo(mx + mitad * 0.55, mitad * 0.45, "Fecha y hora", _fecha_corta(p.get("fecha_recepcion", "")))
    fdev = next((m.get("fecha_devolucion") for m in meds if m.get("fecha_devolucion")), "")
    campo(mx + mitad + 6, mitad * 0.5, "Firma del tutor")
    campo(mx + mitad * 1.5, mitad * 0.5, "Fecha y hora", _fecha_corta(fdev))
    y -= 30
    lz.centrado(ANCHO / 2, 22, "Información confidencial · Uso exclusivo del equipo de servidores del encuentro.",
                7.5, False, gris)
    return lz.contenido()


def generar_pdf_formato_medicamentos(retiro_numero=None, copias=1):
    """Formato en blanco para imprimir (una hoja por adolescente)."""
    titulo = _nombre_retiro(retiro_numero) if retiro_numero else "Encuentro Arcoíris"
    paginas = [_pagina_formato_medicamentos(titulo) for _ in range(max(1, copias))]
    sufijo = f"_Encuentro_{retiro_numero}" if retiro_numero else ""
    return f"Formato_medicamentos{sufijo}.pdf", _escribir_pdf(paginas, 612, 792)


def generar_pdf_formatos_llenos(retiro_numero):
    """Un formato por adolescente con lo que ya se registró en la app (para firmar y archivar)."""
    import medicamentos
    por_persona = {}
    for m in medicamentos.lista(retiro_numero):
        por_persona.setdefault(m["miembro_id"], []).append(m)
    if not por_persona:
        return None
    titulo = _nombre_retiro(retiro_numero)
    paginas = [_pagina_formato_medicamentos(titulo, meds[0], meds) for meds in por_persona.values()]
    return (f"Formatos_medicamentos_Encuentro_{retiro_numero}_{datetime.now():%Y%m%d_%H%M}.pdf",
            _escribir_pdf(paginas, 612, 792))


def generar_pdf_control_medicamentos(retiro_numero):
    """Lista por corrillo: quién toma qué, cada cuánto, última y próxima toma."""
    import medicamentos
    meds = medicamentos.lista(retiro_numero)
    if not meds:
        return None
    secciones = []
    for color in logic.COLORES + ["Por Asignar"]:
        grupo = [m for m in meds if m["color"] == color]
        if not grupo:
            continue
        rgb = COLOR_RGB.get(color, ((200, 200, 200), True))[0]
        filas = []
        for n, m in enumerate(grupo, start=1):
            ultima = medicamentos.texto_toma(m["tomas"][-1][0]) if m["tomas"] else "—"
            prox = "Devuelto" if m["devuelto"] else (medicamentos.texto_hora(m["proxima"]) if m["proxima"]
                                                      else ("Si lo necesita" if m["estado"] == "si_necesita" else "—"))
            filas.append({"valores": [n, logic.nombre_bonito(m["nombre"]), f"{m['medicamento']} {m['dosis']}".strip(),
                                      medicamentos.texto_frecuencia(m),
                                      m["salud"] or "—", ultima, prox],
                          "fondo": _claro(rgb, 0.8) if n % 2 == 0 else None})
        titulo = (f"{color} · {logic.NOMBRES_SANTOS[color].title()}" if color in logic.NOMBRES_SANTOS
                  else "Sin corrillo") + f" ({len(grupo)})"
        secciones.append({"titulo": titulo, "filas": filas, "columnas": [
            ("N°", 0.05, "c"), ("Nombre", 0.22, "i"), ("Medicamento y dosis", 0.19, "i"), ("¿Cada cuánto?", 0.16, "i"),
            ("Alergias / salud", 0.14, "i"), ("Última toma", 0.12, "c"), ("Próxima", 0.12, "c")]})
    datos = _pdf_tabla(f"{_nombre_retiro(retiro_numero)} — Control de medicamentos",
                       f"Generado el {datetime.now():%d/%m/%Y %H:%M} · Información confidencial", secciones)
    return f"Control_medicamentos_Encuentro_{retiro_numero}_{datetime.now():%Y%m%d_%H%M}.pdf", datos
