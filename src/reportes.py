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


_MED_ANCHO, _MED_ALTO = 792, 612          # carta horizontal
_MED_FILAS = 15                            # renglones por hoja
_MED_TOMAS = 6                             # casillas de toma por renglón
_MED_COLS = [  # (título, proporción)
    ("N°", 0.028), ("Adolescente", 0.150), ("Corrillo", 0.062), ("Alergias", 0.090),
    ("Medicamento · dosis · vía", 0.140), ("¿Cada cuánto?", 0.090), ("Cant.", 0.045),
    ("Tutor: nombre, tel. y firma", 0.150), ("Tomas: hora e inicial de quien la dio", 0.185),
    ("Devuelto", 0.060),
]


def _pagina_formato_medicamentos(titulo_retiro, renglones, inicio=1, pagina=1, total_paginas=1):
    """Hoja horizontal con varios adolescentes: un renglón por medicamento.
    renglones: lista de dicts de medicamentos.lista() (los que falten quedan en blanco para llenar a mano)."""
    import medicamentos
    ANCHO, ALTO, mx = _MED_ANCHO, _MED_ALTO, 24
    util = ANCHO - 2 * mx
    lz = _Lienzo()
    gris, borde, oscuro, azul = (110, 110, 110), (160, 160, 160), (30, 41, 59), (20, 60, 160)

    seg = ANCHO / len(logic.COLORES)
    for i, c in enumerate(logic.COLORES):
        lz.rect(i * seg, ALTO - 8, seg, 8, relleno=COLOR_RGB[c][0])
    y = ALTO - 30
    lz.texto(mx, y, "RECEPCIÓN Y CONTROL DE MEDICAMENTOS", 14, True, oscuro)
    t = f"{titulo_retiro} · Hoja {pagina} de {total_paginas}"
    lz.texto(ANCHO - mx - _ancho(t, 9), y, t, 9, False, gris)
    y -= 13
    aviso = ("Con su firma, el padre, madre o tutor autoriza que los servidores resguarden y den el medicamento en la "
             "dosis y horario indicados, y que en una emergencia se lleve al adolescente al médico avisándole de "
             "inmediato. Entregar el medicamento en su empaque original y con el nombre del adolescente.")
    for linea in _envolver_pdf(aviso, util, 7.5):
        lz.texto(mx, y, linea, 7.5, False, (60, 60, 60))
        y -= 9
    y -= 4
    lz.texto(mx, y, "Servidor(es) responsable(s):", 8, True, oscuro)
    lz.rect(mx + 118, y - 2, 260, 0.6, relleno=borde)
    lz.texto(mx + 400, y, "Fecha:", 8, True, oscuro)
    lz.rect(mx + 430, y - 2, 90, 0.6, relleno=borde)
    responsables = ", ".join(dict.fromkeys(r["recibio"] for r in renglones if r.get("recibio")))
    if responsables:
        lz.texto(mx + 121, y + 1, _ajustar(responsables, 255, 8.5, False)[0], 8.5, False, azul)
    fechas = [r["fecha_recepcion"] for r in renglones if r.get("fecha_recepcion")]
    if fechas:
        lz.texto(mx + 433, y + 1, _fecha_corta(min(fechas), anio=True), 8.5, False, azul)
    y -= 10

    # Encabezado de la tabla
    alto_enc, alto = 22, 31
    x = mx
    lz.rect(mx, y - alto_enc, util, alto_enc, relleno=oscuro)
    for nombre, prop in _MED_COLS:
        w = util * prop
        palabras = _envolver_pdf(nombre, w - 4, 7, True)[:2]
        for k, linea in enumerate(palabras):
            yy = y - (14 if len(palabras) == 1 else 9 + k * 8.5)
            lz.centrado(x + w / 2, yy, linea, 7, True, (255, 255, 255))
        x += w
    y -= alto_enc

    def celda(x, w, arriba="", abajo="", tam=8, negrita=False, centro=False):
        if arriba:
            t1, t = _ajustar(str(arriba), w - 5, tam, negrita)
            if centro:
                lz.centrado(x + w / 2, y - 12, t1, t, negrita, azul)
            else:
                lz.texto(x + 2.5, y - 12, t1, t, negrita, azul)
        if abajo:
            t2, t = _ajustar(str(abajo), w - 5, 6.8, False)
            lz.texto(x + 2.5, y - 22, t2, t, False, azul)

    for i in range(_MED_FILAS):
        r = renglones[i] if i < len(renglones) else None
        if i % 2 == 1:
            lz.rect(mx, y - alto, util, alto, relleno=(246, 247, 249))
        x = mx
        for col, (nombre, prop) in enumerate(_MED_COLS):
            w = util * prop
            lz.rect(x, y - alto, w, alto, borde=borde, grosor=0.5)
            if col == 0:
                lz.centrado(x + w / 2, y - 18, str(inicio + i), 8, True, gris)
            elif col == 8:   # casillas de tomas
                ancho_c = w / _MED_TOMAS
                for k in range(1, _MED_TOMAS):
                    lz.rect(x + k * ancho_c, y - alto, 0.4, alto, relleno=borde)
                if r:
                    for k, (fh, dio) in enumerate(r["tomas"][:_MED_TOMAS]):
                        cx = x + k * ancho_c + ancho_c / 2
                        lz.centrado(cx, y - 12, f"{fh[8:10]}/{fh[5:7]}", 6.3, False, azul)
                        lz.centrado(cx, y - 20, fh[11:16], 7.5, True, azul)
                        if dio:
                            iniciales = "".join(p[0] for p in dio.split()[:2]).upper()
                            lz.centrado(cx, y - 28, iniciales, 6.3, False, azul)
            elif col == 9:   # devuelto
                lz.rect(x + 4, y - 13, 8, 8, borde=(90, 90, 90), grosor=0.7)
                lz.texto(x + 14, y - 12, "Sí", 7, False, gris)
                if r and r["devuelto"]:
                    lz.texto(x + 5.3, y - 12, "X", 8, True, azul)
                    lz.texto(x + 2.5, y - 24, _fecha_corta(r["fecha_devolucion"]), 6.3, False, azul)
                else:
                    lz.texto(x + 2.5, y - 26, "firma:", 6, False, gris)
            elif r:
                color = r["color"] if r["color"] in logic.NOMBRES_SANTOS else ""
                textos = {
                    1: (logic.nombre_bonito(r["nombre"]), f"Edad: {r['edad']}" if r.get("edad") else ""),
                    2: (color, ""),
                    3: (r["salud"] or "Ninguna", ""),
                    4: (r["medicamento"], " · ".join(x for x in (r["dosis"], (r["via"] or "").split(" (")[0]) if x)),
                    5: (medicamentos.texto_frecuencia(r),
                        f"1ª: {r['primera_toma'][11:16]}" if r.get("primera_toma") else ""),
                    6: (r["cantidad"], ""),
                    7: (r["entrego"] or r["tutor"], r["tel_tutor"]),
                }[col]
                if col == 3 and r["salud"]:   # alergias en rojo, en dos renglones si no caben
                    lineas = _envolver_pdf(r["salud"], w - 5, 7, True)
                    for k, linea in enumerate(lineas[:2]):
                        t1, t = _ajustar(linea if k == 0 or len(lineas) <= 2 else linea + "…", w - 5, 7, True)
                        lz.texto(x + 2.5, y - 12 - k * 9, t1, t, True, (185, 28, 28))
                else:
                    celda(x, w, *textos, negrita=col == 1)
                if col == 2 and color:
                    lz.rect(x + w - 9, y - 10, 6, 6, relleno=COLOR_RGB[color][0], borde=(90, 90, 90), grosor=0.4)
            x += w
        y -= alto
    lz.texto(mx, 14, "Información confidencial · Uso exclusivo del equipo de servidores del encuentro.", 7, False, gris)
    lz.texto(ANCHO - mx - 230, 14, "Si un adolescente toma 2 medicamentos, usa un renglón para cada uno.", 7, False, gris)
    return lz.contenido()


def _hojas_medicamentos(titulo, renglones):
    bloques = [renglones[i:i + _MED_FILAS] for i in range(0, len(renglones), _MED_FILAS)] or [[]]
    return [_pagina_formato_medicamentos(titulo, b, inicio=i * _MED_FILAS + 1, pagina=i + 1, total_paginas=len(bloques))
            for i, b in enumerate(bloques)]


def generar_pdf_formato_medicamentos(retiro_numero=None, copias=1):
    """Formato en blanco para imprimir: una hoja para varios adolescentes."""
    titulo = _nombre_retiro(retiro_numero) if retiro_numero else "Encuentro Arcoíris"
    paginas = [_pagina_formato_medicamentos(titulo, [], inicio=i * _MED_FILAS + 1, pagina=i + 1,
                                            total_paginas=max(1, copias)) for i in range(max(1, copias))]
    sufijo = f"_Encuentro_{retiro_numero}" if retiro_numero else ""
    return f"Formato_medicamentos{sufijo}.pdf", _escribir_pdf(paginas, _MED_ANCHO, _MED_ALTO)


def generar_pdf_formatos_llenos(retiro_numero):
    """La misma hoja con lo que ya se registró en la app (un renglón por medicamento, para que firmen los tutores).
    Los renglones que sobren quedan en blanco para llenarlos a mano."""
    import medicamentos
    renglones = medicamentos.lista(retiro_numero)
    if not renglones:
        return None
    paginas = _hojas_medicamentos(_nombre_retiro(retiro_numero), renglones)
    return (f"Formato_medicamentos_lleno_Encuentro_{retiro_numero}_{datetime.now():%Y%m%d_%H%M}.pdf",
            _escribir_pdf(paginas, _MED_ANCHO, _MED_ALTO))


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
