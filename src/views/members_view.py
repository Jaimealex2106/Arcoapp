import flet as ft

from datetime import datetime

import database
import logic
import reportes
from views.historial import mostrar_historial_integrante
from views.shared import (
    abrir_dialogo, al_seleccionar, calcular_edad, cerrar_dialogo, confirmar, descargar_archivo,
    elegir_archivo, elegir_archivos, mostrar_snackbar, opcion, validar_fecha,
)

OPCIONES_OCUPACION = ["Estudiante", "Empleado", "Desempleado", "Hogar", "Otro"]
OPCIONES_GRADO = [
    "Primaria", "Secundaria", "Preparatoria", "Universidad / Licenciatura",
    "Maestría / Postgrado", "Ninguno / Otro",
]


def _checks_colores():
    return [ft.Checkbox(label=c) for c in logic.COLORES]


class MembersView:
    def __init__(self, page: ft.Page, state, on_data_change, on_db_replaced=None):
        self.page = page
        self.state = state
        self.on_data_change = on_data_change
        self.on_db_replaced = on_db_replaced or on_data_change

        # --- Buscador ---
        self.txt_buscar_directorio = ft.TextField(
            label="Buscar en el directorio",
            hint_text="Nombre, ID o Corillo",
            prefix_icon=ft.Icons.SEARCH,
            expand=True,
            on_change=lambda e: self.cargar_directorio_tabla(),
        )
        self.lbl_total = ft.Text("", size=12, color=ft.Colors.GREY_700)

        # --- Formulario de registro ---
        self.txt_nombre = ft.TextField(label="Nombre Completo *", expand=True)
        self.txt_fecha_nac = ft.TextField(
            label="Fecha Nacimiento (AAAA-MM-DD)",
            hint_text="2008-05-15",
            expand=True,
            on_change=self.actualizar_edad_automatica,
        )
        self.txt_edad = ft.TextField(label="Edad (Auto)", value="", read_only=True, expand=True)

        self.dd_tipo = ft.Dropdown(
            label="Tipo de Registro *",
            value="Encuentrista",
            options=[opcion("Encuentrista"), opcion("Servidor")],
            expand=True,
        )
        al_seleccionar(self.dd_tipo, self.cambiar_tipo_registro)

        self.dd_corillo = ft.Dropdown(
            label="Corillo Actual (Último asignado)",
            value="Por Asignar",
            expand=True,
            options=[opcion(c) for c in logic.OPCIONES_CORILLO],
        )

        # Historial cronológico de morrales
        self.txt_historial_ordenado = ft.TextField(
            label="Orden cronológico (se llena al marcar las casillas)", read_only=True, expand=True
        )
        self.checks_historial = _checks_colores()
        for chk in self.checks_historial:
            chk.on_change = self.actualizar_orden_historial

        self.container_corillo = ft.Container(self.dd_corillo, col={"xs": 12}, visible=False)
        self.container_historial = ft.Container(
            content=ft.Column([
                ft.Text("Historial (¡márcalos en el orden en que los vivió!):", weight=ft.FontWeight.BOLD, size=12),
                ft.Row(self.checks_historial, wrap=True),
                ft.ResponsiveRow([ft.Container(self.txt_historial_ordenado, col={"xs": 12})]),
            ]),
            col={"xs": 12}, bgcolor=ft.Colors.GREY_100, padding=10, border_radius=5, visible=False,
        )

        self.dd_sexo = ft.Dropdown(label="Sexo", expand=True, options=[opcion(x) for x in logic.SEXOS])
        self.dd_ocupacion = ft.Dropdown(label="Ocupación", value="Estudiante", expand=True,
                                        options=[opcion(o) for o in OPCIONES_OCUPACION])
        self.dd_grado = ft.Dropdown(label="Grado de Estudio", value="Preparatoria", expand=True,
                                    options=[opcion(g) for g in OPCIONES_GRADO])

        self.txt_direccion = ft.TextField(label="Dirección", expand=True)
        self.txt_telefono = ft.TextField(label="Teléfono", expand=True, keyboard_type=ft.KeyboardType.PHONE)
        self.txt_tel_emergencia = ft.TextField(label="Tel. Emergencia", expand=True, keyboard_type=ft.KeyboardType.PHONE)
        self.txt_tutor = ft.TextField(label="Nombre del Tutor", expand=True)
        self.txt_tel_tutor = ft.TextField(label="Teléfono del Tutor", expand=True, keyboard_type=ft.KeyboardType.PHONE)
        self.txt_encuentro = ft.TextField(label="No. Encuentro", value=self._encuentro_por_defecto(), expand=True,
                                          keyboard_type=ft.KeyboardType.NUMBER)

        self.dd_rubrica = ft.Dropdown(label="Tipo de Rúbrica", expand=True)
        self.cargar_opciones_rubrica()

        self.lbl_mensaje_registro = ft.Text("", color=ft.Colors.GREEN_700, weight=ft.FontWeight.BOLD)
        self.col_tabla_directorio = ft.Column(spacing=10)

        # --- Barra administrativa (visible solo en modo administrador) ---
        self.row_admin = ft.Container(
            ft.Row([
                ft.FilledButton("Exportar Directorio", icon=ft.Icons.TABLE_CHART, on_click=self.exportar_directorio_click),
                ft.FilledButton("Gestión Encuentros", icon=ft.Icons.GROUPS, on_click=self.abrir_gestion_encuentros),
                ft.FilledButton("Respaldar BD", icon=ft.Icons.BACKUP, on_click=self.exportar_bd_click),
                ft.FilledButton("Combinar BD", icon=ft.Icons.MERGE_TYPE, on_click=self.combinar_bd_click,
                                bgcolor=ft.Colors.GREEN_700, color=ft.Colors.WHITE),
                ft.FilledButton("Importar BD", icon=ft.Icons.RESTORE_PAGE, on_click=self.importar_bd_click),
                ft.FilledButton("Importar Excel", icon=ft.Icons.UPLOAD_FILE, on_click=self.importar_excel_click),
                ft.FilledButton("Datos Ejemplo", icon=ft.Icons.AUTO_FIX_HIGH, on_click=self.llenar_datos_ejemplo),
                ft.FilledButton("Vaciar BD", icon=ft.Icons.DELETE_FOREVER, bgcolor=ft.Colors.RED_400,
                                color=ft.Colors.WHITE, on_click=self.vaciar_bd_click),
            ], wrap=True),
            col={"xs": 12}, visible=False,
        )

        hoy = datetime.now()
        self._mes_cumple = [hoy.month, hoy.year]
        self.lbl_cumple_titulo = ft.Text("", weight=ft.FontWeight.BOLD, size=15, expand=True)
        self.col_cumple = ft.Column(spacing=2)
        self.tarjeta_cumple = ft.Container(
            bgcolor=ft.Colors.AMBER_50, border=ft.Border.all(1, ft.Colors.AMBER_200), border_radius=8, padding=10,
            content=ft.Column([
                ft.Row([
                    ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, tooltip="Mes anterior",
                                  on_click=lambda e: self.cambiar_mes_cumple(-1)),
                    self.lbl_cumple_titulo,
                    ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, tooltip="Mes siguiente",
                                  on_click=lambda e: self.cambiar_mes_cumple(1)),
                ]),
                self.col_cumple,
            ], spacing=4),
        )
        self.cargar_cumpleanos()

        self.view = ft.Column(
            controls=[
                self.tarjeta_cumple,
                ft.ResponsiveRow([
                    ft.Container(ft.Text("Registrar Integrante", size=20, weight=ft.FontWeight.BOLD), col={"xs": 12}),
                    self.row_admin,
                ]),
                ft.ResponsiveRow([
                    ft.Container(self.txt_nombre, col={"xs": 12, "sm": 7}),
                    ft.Container(self.dd_tipo, col={"xs": 12, "sm": 5}),
                    ft.Container(self.txt_fecha_nac, col={"xs": 8, "sm": 4}),
                    ft.Container(self.txt_edad, col={"xs": 4, "sm": 2}),
                    ft.Container(self.dd_sexo, col={"xs": 12, "sm": 2}),
                    ft.Container(self.dd_ocupacion, col={"xs": 6, "sm": 2}),
                    ft.Container(self.dd_grado, col={"xs": 6, "sm": 2}),
                    self.container_corillo,
                    self.container_historial,
                    ft.Container(self.txt_direccion, col={"xs": 12}),
                    ft.Container(self.txt_telefono, col={"xs": 12, "sm": 6}),
                    ft.Container(self.txt_tel_emergencia, col={"xs": 12, "sm": 6}),
                    ft.Container(self.txt_tutor, col={"xs": 12, "sm": 6}),
                    ft.Container(self.txt_tel_tutor, col={"xs": 12, "sm": 6}),
                    ft.Container(self.txt_encuentro, col={"xs": 12, "sm": 6}),
                    ft.Container(self.dd_rubrica, col={"xs": 12, "sm": 6}),
                ], run_spacing=8),
                ft.FilledButton("Guardar en Directorio", icon=ft.Icons.SAVE, on_click=self.guardar_miembro_click),
                self.lbl_mensaje_registro,
                ft.Divider(),
                ft.Text("Directorio", size=18, weight=ft.FontWeight.BOLD),
                ft.ResponsiveRow([ft.Container(self.txt_buscar_directorio, col={"xs": 12})]),
                ft.Row([
                    ft.Text("Ordenar por:", weight=ft.FontWeight.BOLD, size=12),
                    ft.OutlinedButton("ID", on_click=lambda e: self.cambiar_orden("id")),
                    ft.OutlinedButton("Nombre", on_click=lambda e: self.cambiar_orden("nombre")),
                    ft.OutlinedButton("Corillo", on_click=lambda e: self.cambiar_orden("corillo")),
                    self.lbl_total,
                ], scroll=ft.ScrollMode.AUTO),
                self.col_tabla_directorio,
            ],
            scroll=ft.ScrollMode.AUTO, spacing=12, expand=True,
        )

    # ------------------------------------------------------------------
    # Utilidades del formulario
    # ------------------------------------------------------------------
    def _mensaje(self, texto, color=ft.Colors.GREEN_700):
        self.lbl_mensaje_registro.value = texto
        self.lbl_mensaje_registro.color = color
        self.page.update()

    @staticmethod
    def _encuentro_por_defecto():
        try:
            ultimo = logic.ultimo_numero_retiro()
        except Exception:
            ultimo = None
        return str(ultimo) if ultimo else "1"

    def calcular_edad(self, fecha_str: str) -> int:
        return calcular_edad(fecha_str)

    def actualizar_edad_automatica(self, e):
        fecha = (self.txt_fecha_nac.value or "").strip()
        self.txt_edad.value = str(calcular_edad(fecha)) if len(fecha) == 10 and validar_fecha(fecha) else ""
        self.page.update()

    def actualizar_orden_historial(self, e):
        color = e.control.label
        actuales = [c.strip() for c in (self.txt_historial_ordenado.value or "").split(",") if c.strip()]
        if e.control.value and color not in actuales:
            actuales.append(color)
        elif not e.control.value and color in actuales:
            actuales.remove(color)
        self.txt_historial_ordenado.value = ",".join(actuales)
        self.page.update()

    def cambiar_tipo_registro(self, e=None):
        es_servidor = self.dd_tipo.value == "Servidor"
        self.container_corillo.visible = es_servidor
        self.container_historial.visible = es_servidor
        if not es_servidor:
            self.dd_corillo.value = "Por Asignar"
            for chk in self.checks_historial:
                chk.value = False
            self.txt_historial_ordenado.value = ""
        self.page.update()

    def cargar_opciones_rubrica(self):
        rubricas = logic.obtener_rubricas()
        valor_previo = self.dd_rubrica.value
        self.dd_rubrica.options = [opcion(r[0], r[1]) for r in rubricas]
        claves = [str(r[0]) for r in rubricas]
        if valor_previo not in claves:
            por_defecto = logic.obtener_rubrica_por_defecto()
            self.dd_rubrica.value = str(por_defecto) if por_defecto else (claves[0] if claves else None)

    def actualizar_dropdown_miembros_especiales(self):
        """Opciones de integrantes para la sección de Casos Especiales."""
        return [opcion(m[0], f"{m[1]} ({m[0]}) - [{m[5] or 'Sin rúbrica'}]")
                for m in logic.obtener_miembros_ordenados("nombre")]

    # ------------------------------------------------------------------
    # Respaldo e importación (funcionan en Windows, Android y web)
    # ------------------------------------------------------------------
    async def exportar_bd_click(self, e):
        try:
            datos = database.obtener_bytes_respaldo()
        except Exception as ex:
            mostrar_snackbar(self.page, f"⚠️ No se pudo leer la base de datos: {ex}", ft.Colors.RED_700)
            return
        await descargar_archivo(self.page, database.nombre_archivo_respaldo(), datos)

    def importar_bd_click(self, e):
        confirmar(
            self.page,
            "Importar respaldo",
            "Se reemplazarán TODOS los datos actuales por los del archivo que elijas.\n"
            "Antes se guardará una copia de seguridad automática de la base actual.",
            self._importar_bd,
            texto_boton="Elegir archivo",
            color=ft.Colors.BLUE_700,
        )

    async def _importar_bd(self):
        try:
            elegido = await elegir_archivo(self.page, "Selecciona el respaldo arcoiris (.db)")
        except Exception as ex:
            mostrar_snackbar(self.page, f"⚠️ No se pudo abrir el selector: {ex}", ft.Colors.RED_700)
            return
        if not elegido:
            mostrar_snackbar(self.page, "ℹ️ Importación cancelada.", ft.Colors.ORANGE_700)
            return
        _nombre, datos = elegido
        exito, mensaje = database.restaurar_desde_bytes(datos)
        if exito:
            self.cargar_opciones_rubrica()
            self.cargar_directorio_tabla()
            self.on_db_replaced()
            self._mensaje(f"✅ {mensaje}")
            mostrar_snackbar(self.page, f"✅ {mensaje}")
        else:
            self._mensaje(f"⚠️ {mensaje}", ft.Colors.RED_700)

    # ------------------------------------------------------------------
    # Cumpleaños del mes
    # ------------------------------------------------------------------
    def cambiar_mes_cumple(self, delta):
        mes, anio = self._mes_cumple
        mes += delta
        if mes == 0:
            mes, anio = 12, anio - 1
        elif mes == 13:
            mes, anio = 1, anio + 1
        self._mes_cumple = [mes, anio]
        self.cargar_cumpleanos()
        self.page.update()

    def cargar_cumpleanos(self):
        mes, anio = self._mes_cumple
        lista = logic.cumpleaneros_del_mes(mes, anio)
        self.lbl_cumple_titulo.value = f"🎂 Cumpleaños de {logic.NOMBRES_MESES[mes - 1]} {anio} ({len(lista)})"
        self.col_cumple.controls.clear()
        if not lista:
            self.col_cumple.controls.append(ft.Text("Nadie cumple años este mes (o falta su fecha de nacimiento).",
                                                    size=12, color=ft.Colors.GREY_700))
        for dia, m_id, nombre, anios, es_hoy in lista:
            self.col_cumple.controls.append(ft.Text(
                f"{'🎉 ¡HOY! ' if es_hoy else ''}{dia:02d} — {nombre} ({m_id}) cumple {anios}",
                size=13 if es_hoy else 12,
                weight=ft.FontWeight.BOLD if es_hoy else None,
                color=ft.Colors.DEEP_ORANGE_800 if es_hoy else ft.Colors.BLACK_87,
            ))

    # ------------------------------------------------------------------
    # Importar integrantes desde Excel / CSV
    # ------------------------------------------------------------------
    def importar_excel_click(self, e):
        async def bajar_plantilla(ev):
            nombre, datos = reportes.generar_plantilla_importacion()
            await descargar_archivo(self.page, nombre, datos)

        async def elegir(ev):
            cerrar_dialogo(self.page, dlg)
            await self._leer_excel()

        dlg = ft.AlertDialog(
            title=ft.Text("Importar integrantes desde Excel", weight=ft.FontWeight.BOLD),
            content=ft.Column([
                ft.Text("1. Descarga la plantilla y llénala (una persona por fila).\n"
                        "2. Elige el archivo (.xlsx o .csv). Antes de guardar verás un resumen.\n"
                        "Las personas que ya existen con el mismo nombre se omiten."),
                ft.OutlinedButton("Descargar plantilla", icon=ft.Icons.DOWNLOAD, on_click=bajar_plantilla),
            ], tight=True, spacing=12),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda ev: cerrar_dialogo(self.page, dlg)),
                ft.FilledButton("Elegir archivo", icon=ft.Icons.UPLOAD_FILE, on_click=elegir),
            ],
        )
        abrir_dialogo(self.page, dlg)

    async def _leer_excel(self):
        try:
            elegido = await elegir_archivo(self.page, "Selecciona el Excel de integrantes")
        except Exception as ex:
            mostrar_snackbar(self.page, f"⚠️ No se pudo abrir el selector: {ex}", ft.Colors.RED_700)
            return
        if not elegido:
            return
        nombre, datos = elegido
        try:
            filas = reportes.leer_archivo_integrantes(nombre, datos)
            nuevos, duplicados, errores = logic.preparar_importacion(filas)
        except Exception as ex:
            mostrar_snackbar(self.page, f"⚠️ No se pudo leer el archivo: {ex}", ft.Colors.RED_700)
            return

        detalle = [ft.Text(f"✅ {len(nuevos)} integrantes nuevos para registrar", weight=ft.FontWeight.BOLD)]
        if nuevos:
            vista = ", ".join(n["nombre_completo"] for n in nuevos[:8]) + ("…" if len(nuevos) > 8 else "")
            detalle.append(ft.Text(vista, size=12, color=ft.Colors.GREY_700))
        if duplicados:
            detalle.append(ft.Text(f"↩️ {len(duplicados)} ya existían y se omitirán: "
                                   + ", ".join(duplicados[:6]) + ("…" if len(duplicados) > 6 else ""), size=12))
        for err in errores[:10]:
            detalle.append(ft.Text(f"⚠️ {err}", size=12, color=ft.Colors.RED_700))

        def confirmar_importacion(ev):
            ids = logic.importar_miembros(nuevos)
            cerrar_dialogo(self.page, dlg)
            self.cargar_directorio_tabla()
            self.cargar_cumpleanos()
            self.on_data_change()
            self._mensaje(f"✅ Se importaron {len(ids)} integrantes ({ids[0]} a {ids[-1]})." if ids else
                          "ℹ️ No había integrantes nuevos que importar.")

        dlg = ft.AlertDialog(
            title=ft.Text("Resumen de la importación", weight=ft.FontWeight.BOLD),
            content=ft.Container(width=480, height=300, content=ft.Column(detalle, scroll=ft.ScrollMode.AUTO, spacing=8)),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda ev: cerrar_dialogo(self.page, dlg)),
                ft.FilledButton(f"Importar {len(nuevos)}", icon=ft.Icons.CHECK, on_click=confirmar_importacion,
                                disabled=not nuevos),
            ],
        )
        abrir_dialogo(self.page, dlg)

    # ------------------------------------------------------------------
    # Combinar respaldos de otras máquinas
    # ------------------------------------------------------------------
    def combinar_bd_click(self, e):
        confirmar(
            self.page,
            "Combinar respaldos de otras máquinas",
            "Elige uno o varios respaldos (.db) de tus compañeros. Se AGREGAN a tu base:\n"
            "• Cada persona nueva recibe un ID nuevo de tu base.\n"
            "• Quien ya existe con el mismo nombre se omite (no se duplica).\n"
            "• Se conservan sus encuentros y su matrícula.\n"
            "Tu información actual no se borra. Antes se guarda una copia automática.",
            self._combinar_bd,
            texto_boton="Elegir respaldos",
            color=ft.Colors.GREEN_700,
        )

    async def _combinar_bd(self):
        try:
            archivos = await elegir_archivos(self.page, "Selecciona los respaldos (.db) de tus compañeros")
        except Exception as ex:
            mostrar_snackbar(self.page, f"⚠️ No se pudo abrir el selector: {ex}", ft.Colors.RED_700)
            return
        if not archivos:
            return
        renglones, total_nuevos = [], 0
        for nombre, datos in archivos:
            ok, msj, res = database.combinar_desde_bytes(datos)
            if not ok:
                renglones.append(ft.Text(f"⚠️ {nombre}: {msj}", color=ft.Colors.RED_700, size=12))
                continue
            total_nuevos += len(res["nuevos"])
            renglones.append(ft.Text(f"📁 {nombre}", weight=ft.FontWeight.BOLD))
            renglones.append(ft.Text(f"✅ {len(res['nuevos'])} agregados"
                                     + (f" ({res['nuevos'][0][0]} a {res['nuevos'][-1][0]})" if res["nuevos"] else ""),
                                     size=12))
            if res["nuevos"]:
                renglones.append(ft.Text(", ".join(n for _, n in res["nuevos"][:10])
                                         + ("…" if len(res["nuevos"]) > 10 else ""), size=11, color=ft.Colors.GREY_700))
            if res["omitidos"]:
                renglones.append(ft.Text(f"↩️ {len(res['omitidos'])} ya existían: " + ", ".join(res["omitidos"][:6])
                                         + ("…" if len(res["omitidos"]) > 6 else ""), size=12))
            if res["matriculas"]:
                renglones.append(ft.Text(f"⛺ {res['matriculas']} matrículas a encuentros", size=12))
            if res.get("figuras"):
                renglones.append(ft.Text(f"🔷 {res['figuras']} figuras del preencuentro", size=12))
            if res.get("completados"):
                renglones.append(ft.Text(f"📝 {res['completados']} fichas completadas con datos de la otra mesa",
                                         size=12))
            if res.get("medicamentos") or res.get("tomas"):
                renglones.append(ft.Text(f"💊 {res.get('medicamentos', 0)} medicamentos y {res.get('tomas', 0)} tomas",
                                         size=12))
            if res.get("colores"):
                renglones.append(ft.Text(f"🎒 {res['colores']} llegadas con color", size=12))
            for choque in res.get("choques", [])[:10]:
                renglones.append(ft.Text(f"⚠️ Figura distinta: {choque}", size=12, color=ft.Colors.ORANGE_800))
            if res["encuentros_creados"]:
                renglones.append(ft.Text("➕ Encuentros nuevos: " + ", ".join(f"#{n}" for n in res["encuentros_creados"]),
                                         size=12))

        # Hermanos registrados en mesas distintas pueden haber quedado con la misma figura o color
        for num, _desc in logic.obtener_retiros():
            for campo, nombre_campo in (("figura", "la misma figura"), ("color", "el mismo color")):
                conflictos = logic.conflictos_familia(num, campo)
                if conflictos:
                    renglones.append(ft.Text(
                        f"👪 Encuentro #{num}: {len(conflictos)} familia(s) con {nombre_campo}. "
                        "Ve a Preencuentro y toca «Separar familias».",
                        size=12, color=ft.Colors.ORANGE_800, weight=ft.FontWeight.BOLD))

        self.cargar_opciones_rubrica()
        self.cargar_directorio_tabla()
        self.cargar_cumpleanos()
        self.on_db_replaced()
        self._mensaje(f"✅ Combinación terminada: {total_nuevos} integrantes nuevos.")

        dlg = ft.AlertDialog(
            title=ft.Text("Resultado de la combinación", weight=ft.FontWeight.BOLD),
            content=ft.Container(width=480, height=320, content=ft.Column(renglones, spacing=6, scroll=ft.ScrollMode.AUTO)),
            actions=[ft.FilledButton("Listo", on_click=lambda ev: cerrar_dialogo(self.page, dlg))],
        )
        abrir_dialogo(self.page, dlg)

    async def exportar_directorio_click(self, e):
        nombre, datos = logic.generar_csv_directorio()
        await descargar_archivo(self.page, nombre, datos)

    # ------------------------------------------------------------------
    # Altas, datos de ejemplo y vaciado
    # ------------------------------------------------------------------
    def guardar_miembro_click(self, e):
        nombre = (self.txt_nombre.value or "").strip()
        if not nombre:
            self._mensaje("⚠️ El nombre completo es obligatorio.", ft.Colors.RED_700)
            return
        if not validar_fecha(self.txt_fecha_nac.value):
            self._mensaje("⚠️ La fecha de nacimiento debe tener formato AAAA-MM-DD.", ft.Colors.RED_700)
            return
        encuentro_txt = (self.txt_encuentro.value or "").strip()
        if not encuentro_txt.isdigit():
            self._mensaje("⚠️ El número de encuentro debe ser un número entero.", ft.Colors.RED_700)
            return

        es_servidor = self.dd_tipo.value == "Servidor"
        encuentro_num = int(encuentro_txt)
        nuevo_id = logic.registrar_miembro(
            nombre_completo=nombre,
            fecha_nac=(self.txt_fecha_nac.value or "").strip(),
            edad=calcular_edad(self.txt_fecha_nac.value),
            corillo=self.dd_corillo.value if es_servidor else "Por Asignar",
            ocupacion=self.dd_ocupacion.value,
            grado_estudio=self.dd_grado.value,
            direccion=self.txt_direccion.value,
            telefono=self.txt_telefono.value,
            tel_emergencia=self.txt_tel_emergencia.value,
            tutor=self.txt_tutor.value,
            tel_tutor=self.txt_tel_tutor.value,
            encuentro_num=encuentro_num,
            rubrica_id=self.dd_rubrica.value,
            historial_morrales=self.txt_historial_ordenado.value if es_servidor else "",
            sexo=self.dd_sexo.value or "",
        )

        nota = ""
        if not es_servidor and logic.existe_retiro(encuentro_num):
            logic.agregar_participante(encuentro_num, nuevo_id, "Encuentrista", "", "Por Asignar")
            nota = f" y matriculado en el Encuentro #{encuentro_num}"

        # Limpiar el formulario (se conservan encuentro, rúbrica y tipo para capturar en serie)
        for campo in (self.txt_nombre, self.txt_fecha_nac, self.txt_edad, self.txt_direccion, self.txt_telefono,
                      self.txt_tel_emergencia, self.txt_tutor, self.txt_tel_tutor, self.txt_historial_ordenado):
            campo.value = ""
        for chk in self.checks_historial:
            chk.value = False
        self.dd_sexo.value = None

        self.lbl_mensaje_registro.value = f"✅ Integrante registrado: {nuevo_id}{nota}"
        self.lbl_mensaje_registro.color = ft.Colors.GREEN_700
        self.cargar_directorio_tabla()
        self.on_data_change()
        self.page.update()

    def llenar_datos_ejemplo(self, e):
        rubricas = {nombre: r_id for r_id, nombre in logic.obtener_rubricas()}
        ejemplos = [
            ("María Guadalupe Pérez López", "2007-03-12", "Celeste (Santa María)", "Estudiante", "Preparatoria", "Normal"),
            ("Carlos Eduardo Gómez Ruiz", "2006-11-20", "Rojo (San Felipe)", "Empleado", "Preparatoria", "Tarde"),
        ]
        for nombre, fnac, corillo, ocup, grado, nombre_rubrica in ejemplos:
            logic.registrar_miembro(
                nombre_completo=nombre, fecha_nac=fnac, edad=calcular_edad(fnac), corillo=corillo,
                ocupacion=ocup, grado_estudio=grado, direccion="Av. Central #123",
                telefono="9611234567", tel_emergencia="9617654321", tutor="",
                tel_tutor="", encuentro_num=1, rubrica_id=rubricas.get(nombre_rubrica),
            )
        self.cargar_directorio_tabla()
        self.on_data_change()
        self._mensaje("⚡ Se cargaron 2 integrantes de ejemplo.", ft.Colors.BLUE_700)

    def vaciar_bd_click(self, e):
        def vaciar():
            exito, msj = database.vaciar_base_datos()
            self.cargar_directorio_tabla()
            self.on_db_replaced()
            self._mensaje(("🗑️ " if exito else "⚠️ ") + msj, ft.Colors.ORANGE_800 if exito else ft.Colors.RED_700)

        confirmar(
            self.page,
            "¿Vaciar toda la base de datos?",
            "Se borrarán integrantes, actividades, asistencias y encuentros. "
            "Esta acción NO se puede deshacer. Te recomendamos usar 'Respaldar BD' antes.",
            vaciar,
            texto_boton="Sí, borrar todo",
        )

    def cambiar_orden(self, criterio):
        self.state.criterio_orden = criterio
        self.cargar_directorio_tabla()

    # ------------------------------------------------------------------
    # Edición completa de un integrante
    # ------------------------------------------------------------------
    def abrir_modal_editar(self, m_id, *args):
        """Editor completo: todos los datos de la ficha + su participación en cada encuentro."""
        datos = logic.obtener_miembro(m_id)
        if not datos:
            mostrar_snackbar(self.page, "⚠️ El integrante ya no existe.", ft.Colors.RED_700)
            self.cargar_directorio_tabla()
            return
        page = self.page

        # --- Historial de morrales (casillas en orden cronológico) ---
        historial_previo = datos.get("historial_morrales") or ""
        lista_prev = [c.strip() for c in historial_previo.split(",") if c.strip()]
        txt_hist = ft.TextField(label="Historial de morrales (orden cronológico)", value=historial_previo,
                                read_only=True, expand=True)
        checks = _checks_colores()

        def chk_change(e):
            actuales = [c.strip() for c in (txt_hist.value or "").split(",") if c.strip()]
            color = e.control.label
            if e.control.value and color not in actuales:
                actuales.append(color)
            elif not e.control.value:
                actuales = [c for c in actuales if c != color]
            txt_hist.value = ",".join(actuales)
            page.update()

        for chk in checks:
            chk.on_change = chk_change
            chk.value = chk.label in lista_prev

        def limpiar_historial(e):
            txt_hist.value = ""
            for chk in checks:
                chk.value = False
            page.update()

        # --- Opciones de listas desplegables (incluye valores antiguos para no perderlos) ---
        def con_valor_actual(opciones, actual):
            lista = list(opciones)
            if actual and actual not in lista:
                lista.append(actual)
            return lista

        corillo_actual = datos.get("corillo") or "Por Asignar"
        rubricas = list(logic.obtener_rubricas())
        rub_actual = logic.obtener_rubrica_de_miembro(m_id)
        if rub_actual and rub_actual["es_especial"]:
            rubricas.append((rub_actual["rubrica_id"], f"⭐ {rub_actual['nombre_rubrica']}"))
        valor_rubrica = str(rub_actual["rubrica_id"]) if rub_actual else str(logic.obtener_rubrica_por_defecto())

        def campo(label, clave, **kw):
            return ft.TextField(label=label, value=str(datos.get(clave) or ""), expand=True, **kw)

        e_nombre = campo("Nombre completo *", "nombre_completo")
        e_fecha = campo("Fecha de nacimiento (AAAA-MM-DD)", "fecha_nacimiento")
        e_edad = ft.TextField(label="Edad", value=str(datos.get("edad") or ""), expand=True,
                              keyboard_type=ft.KeyboardType.NUMBER,
                              helper="Se calcula sola si hay fecha")
        e_dir = campo("Dirección", "direccion")
        e_tel = campo("Teléfono", "telefono", keyboard_type=ft.KeyboardType.PHONE)
        e_tel_em = campo("Tel. emergencia", "telefono_emergencia", keyboard_type=ft.KeyboardType.PHONE)
        e_tutor = campo("Tutor", "tutor")
        e_tel_tutor = campo("Tel. tutor", "telefono_tutor", keyboard_type=ft.KeyboardType.PHONE)
        e_salud = campo("Salud: alergias, medicamentos, padecimientos", "salud", multiline=True, min_lines=1,
                        max_lines=3)
        e_notas = campo("Notas u observaciones", "notas", multiline=True, min_lines=1, max_lines=4)
        e_encuentro = campo("No. de encuentro", "encuentro_numero", keyboard_type=ft.KeyboardType.NUMBER)
        e_corillo = ft.Dropdown(label="Corillo actual", value=corillo_actual, expand=True,
                                options=[opcion(c) for c in con_valor_actual(logic.OPCIONES_CORILLO, corillo_actual)])
        e_sexo = ft.Dropdown(label="Sexo", value=datos.get("sexo") or None, expand=True,
                             options=[opcion(x) for x in logic.SEXOS])
        e_ocup = ft.Dropdown(label="Ocupación", value=datos.get("ocupacion_actual") or None, expand=True,
                             options=[opcion(o) for o in con_valor_actual(OPCIONES_OCUPACION, datos.get("ocupacion_actual"))])
        e_grado = ft.Dropdown(label="Grado de estudio", value=datos.get("grado_estudio") or None, expand=True,
                              options=[opcion(g) for g in con_valor_actual(OPCIONES_GRADO, datos.get("grado_estudio"))])
        e_rubrica = ft.Dropdown(label="Rúbrica", value=valor_rubrica, expand=True,
                                options=[opcion(r[0], r[1]) for r in rubricas])
        e_activo = ft.Switch(label="Activo (sale en pase de lista, ranking y candidatos)",
                             value=bool(datos.get("activo", 1) if datos.get("activo") is not None else 1))
        lbl_error = ft.Text("", color=ft.Colors.RED_700, weight=ft.FontWeight.BOLD)

        def fecha_cambio(e):
            f = (e_fecha.value or "").strip()
            if len(f) == 10 and validar_fecha(f):
                e_edad.value = str(calcular_edad(f))
                page.update()

        e_fecha.on_change = fecha_cambio

        # --- Participación en encuentros ---
        filas_part = []
        col_part = ft.Column(spacing=8)
        for retiro, desc, tipo, rol, color in logic.obtener_participaciones_miembro(m_id):
            dd_tipo = ft.Dropdown(label="Tipo", value=tipo, expand=True,
                                  options=[opcion("Servidor"), opcion("Encuentrista")])
            tf_rol = ft.TextField(label="Comisión(es)", value=rol, expand=True,
                                  hint_text="Varias: sepáralas con  /  (ej. Coro / Asesor)")
            dd_color = ft.Dropdown(label="Morral", value=color, expand=True,
                                   options=[opcion(c) for c in logic.COLORES + ["Por Asignar"]])
            filas_part.append((retiro, tipo, rol, color, dd_tipo, tf_rol, dd_color))
            col_part.controls.append(ft.Container(
                padding=8, border=ft.Border.all(1, ft.Colors.GREY_300), border_radius=6,
                content=ft.Column([
                    ft.Text(f"Encuentro #{retiro}" + (f" · {desc}" if desc else ""), weight=ft.FontWeight.BOLD,
                            size=13),
                    ft.ResponsiveRow([
                        ft.Container(dd_tipo, col={"xs": 6, "sm": 3}),
                        ft.Container(dd_color, col={"xs": 6, "sm": 3}),
                        ft.Container(tf_rol, col={"xs": 12, "sm": 6}),
                    ], run_spacing=6),
                ], spacing=6),
            ))
        if not filas_part:
            col_part.controls.append(ft.Text("No está inscrito en ningún encuentro.", size=12,
                                             color=ft.Colors.GREY_600))

        def guardar(e):
            if not (e_nombre.value or "").strip():
                lbl_error.value = "⚠️ El nombre es obligatorio."
                page.update()
                return
            fecha = (e_fecha.value or "").strip()
            if not validar_fecha(fecha):
                lbl_error.value = "⚠️ Fecha inválida, usa AAAA-MM-DD (ej. 2009-03-04)."
                page.update()
                return
            edad_txt = (e_edad.value or "").strip()
            if fecha:
                edad = calcular_edad(fecha)
            elif edad_txt.isdigit():
                edad = int(edad_txt)
            else:
                edad = datos.get("edad")
            enc = (e_encuentro.value or "").strip()
            logic.actualizar_miembro_completo(
                m_id,
                nombre_completo=e_nombre.value.strip(),
                fecha_nacimiento=fecha,
                edad=edad,
                sexo=e_sexo.value or "",
                corillo=e_corillo.value,
                ocupacion_actual=e_ocup.value,
                grado_estudio=e_grado.value,
                direccion=e_dir.value,
                telefono=e_tel.value,
                telefono_emergencia=e_tel_em.value,
                tutor=e_tutor.value,
                telefono_tutor=e_tel_tutor.value,
                salud=(e_salud.value or "").strip(),
                notas=(e_notas.value or "").strip(),
                encuentro_numero=int(enc) if enc.isdigit() else None,
                rubrica_id=e_rubrica.value,
                historial_morrales=txt_hist.value,
                activo=1 if e_activo.value else 0,
            )
            # Participaciones (después de la ficha, para que el cambio de morral corrija el historial)
            for retiro, tipo0, rol0, color0, dd_tipo, tf_rol, dd_color in filas_part:
                logic.actualizar_participacion(
                    retiro, m_id,
                    tipo=dd_tipo.value if dd_tipo.value != tipo0 else None,
                    rol=tf_rol.value if (tf_rol.value or "") != rol0 else None,
                    color=dd_color.value if dd_color.value != color0 else None,
                )
            cerrar_dialogo(page, dlg)
            self.cargar_directorio_tabla()
            self.cargar_cumpleanos()
            self.on_data_change()
            mostrar_snackbar(page, f"✅ {m_id} actualizado.")

        def seccion(texto):
            return ft.Text(texto, weight=ft.FontWeight.BOLD, size=14, color=ft.Colors.BLUE_800)

        dlg = ft.AlertDialog(
            title=ft.Text(f"Editar integrante · {m_id}", weight=ft.FontWeight.BOLD),
            content=ft.Container(
                width=700, height=560,
                content=ft.Column([
                    seccion("Datos personales"),
                    ft.ResponsiveRow([
                        ft.Container(e_nombre, col={"xs": 12}),
                        ft.Container(e_fecha, col={"xs": 12, "sm": 5}),
                        ft.Container(e_edad, col={"xs": 6, "sm": 3}),
                        ft.Container(e_sexo, col={"xs": 6, "sm": 4}),
                        ft.Container(e_ocup, col={"xs": 12, "sm": 6}),
                        ft.Container(e_grado, col={"xs": 12, "sm": 6}),
                    ], run_spacing=8),
                    seccion("Contacto"),
                    ft.ResponsiveRow([
                        ft.Container(e_dir, col={"xs": 12}),
                        ft.Container(e_tel, col={"xs": 12, "sm": 6}),
                        ft.Container(e_tel_em, col={"xs": 12, "sm": 6}),
                        ft.Container(e_tutor, col={"xs": 12, "sm": 6}),
                        ft.Container(e_tel_tutor, col={"xs": 12, "sm": 6}),
                    ], run_spacing=8),
                    seccion("Salud y notas"),
                    ft.ResponsiveRow([
                        ft.Container(e_salud, col={"xs": 12}),
                        ft.Container(e_notas, col={"xs": 12}),
                    ], run_spacing=8),
                    seccion("Grupo"),
                    ft.ResponsiveRow([
                        ft.Container(e_corillo, col={"xs": 12, "sm": 6}),
                        ft.Container(e_rubrica, col={"xs": 12, "sm": 6}),
                        ft.Container(e_encuentro, col={"xs": 12, "sm": 6}),
                    ], run_spacing=8),
                    ft.Text("Historial de morrales (márcalos en el orden en que los vivió):", size=12),
                    ft.Row(checks, wrap=True),
                    ft.ResponsiveRow([
                        ft.Container(txt_hist, col={"xs": 9, "sm": 10}),
                        ft.Container(ft.IconButton(icon=ft.Icons.CLEAR_ALL, tooltip="Borrar historial",
                                                   on_click=limpiar_historial), col={"xs": 3, "sm": 2}),
                    ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    e_activo,
                    seccion("Participación en encuentros"),
                    col_part,
                    lbl_error,
                ], spacing=10, scroll=ft.ScrollMode.AUTO),
            ),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: cerrar_dialogo(page, dlg)),
                ft.FilledButton("Guardar cambios", icon=ft.Icons.SAVE, on_click=guardar),
            ],
        )
        abrir_dialogo(page, dlg)

    def eliminar_miembro_click(self, m_id, nombre=""):
        def eliminar():
            logic.eliminar_miembro(m_id)
            self.cargar_directorio_tabla()
            self.on_data_change()
            mostrar_snackbar(self.page, f"🗑️ {m_id} eliminado.", ft.Colors.ORANGE_800)

        confirmar(self.page, "Eliminar integrante",
                  f"¿Eliminar a {nombre} ({m_id})? También se borrarán sus asistencias y participaciones.",
                  eliminar, texto_boton="Eliminar")

    # ------------------------------------------------------------------
    # Directorio
    # ------------------------------------------------------------------
    def cargar_directorio_tabla(self):
        self.col_tabla_directorio.controls.clear()
        miembros = logic.obtener_miembros_ordenados(self.state.criterio_orden)
        total = len(miembros)
        filtro = (self.txt_buscar_directorio.value or "").lower().strip()
        if filtro:
            miembros = [m for m in miembros
                        if filtro in m[0].lower() or filtro in (m[1] or "").lower() or filtro in (m[2] or "").lower()]
        self.lbl_total.value = f"Mostrando {len(miembros)} de {total}"

        if not miembros:
            self.col_tabla_directorio.controls.append(ft.Text("Directorio vacío." if not total else "Sin resultados."))
            self.page.update()
            return

        inactivos = logic.ids_inactivos()
        for m_id, nombre, corillo, ocupacion, grado, rubrica, historial in miembros:
            inactivo = m_id in inactivos
            self.col_tabla_directorio.controls.append(ft.Container(
                bgcolor=ft.Colors.GREY_100 if inactivo else None,
                content=ft.Column([
                    ft.Row([
                        ft.Row([
                            ft.Text(f"ID: {m_id}", weight=ft.FontWeight.BOLD, size=12, color=ft.Colors.BLUE_700),
                            ft.Container(ft.Text("INACTIVO", size=10, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
                                         bgcolor=ft.Colors.GREY_600, border_radius=4,
                                         padding=ft.Padding(6, 2, 6, 2), visible=inactivo),
                        ]),
                        ft.Row([
                            ft.IconButton(icon=ft.Icons.RECEIPT_LONG, icon_size=20, tooltip="Historial de asistencia",
                                          on_click=lambda e, mi=m_id: mostrar_historial_integrante(self.page, mi)),
                            ft.IconButton(icon=ft.Icons.EDIT, icon_size=20, tooltip="Editar",
                                          on_click=lambda e, mi=m_id: self.abrir_modal_editar(mi)),
                            ft.IconButton(icon=ft.Icons.DELETE, icon_size=20, icon_color=ft.Colors.RED_600,
                                          tooltip="Eliminar",
                                          on_click=lambda e, mi=m_id, n=nombre: self.eliminar_miembro_click(mi, n)),
                        ], spacing=0),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Text(nombre, weight=ft.FontWeight.BOLD, size=14),
                    ft.Text(f"Corillo: {corillo or 'Sin asignación'}  •  Rúbrica: {rubrica or '—'}",
                            size=12, color=ft.Colors.GREY_800),
                    ft.Text(f"{ocupacion or ''} | {grado or ''}"
                            + (f"  •  Morrales: {historial}" if historial else ""),
                            size=11, color=ft.Colors.GREY_600),
                ], spacing=3),
                padding=10,
                border=ft.Border.all(1, ft.Colors.GREY_300),
                border_radius=8,
            ))
        self.page.update()

    # ------------------------------------------------------------------
    # Gestión de Encuentros
    # ------------------------------------------------------------------
    def abrir_gestion_encuentros(self, e):
        page = self.page
        txt_num_encuentro = ft.TextField(label="Número de Encuentro", keyboard_type=ft.KeyboardType.NUMBER)
        txt_desc_encuentro = ft.TextField(label="Descripción", expand=True)
        dd_retiro = ft.Dropdown(label="Selecciona el Encuentro", expand=True)
        fila_retiro = ft.ResponsiveRow([ft.Container(dd_retiro, col={"xs": 12})])

        txt_filtro_servidor = ft.TextField(label="Filtrar servidor por nombre o ID", prefix_icon=ft.Icons.SEARCH,
                                           text_size=12, dense=True)
        dd_servidor = ft.Dropdown(label="Seleccionar Servidor", options=[], expand=True)
        txt_rol_servidor = ft.TextField(label="Comisión (varias: Coro / Asesor)")

        txt_filtro_encuentrista = ft.TextField(label="Filtrar encuentrista nuevo por nombre o ID",
                                               prefix_icon=ft.Icons.SEARCH, text_size=12, dense=True)
        dd_encuentrista = ft.Dropdown(label="Seleccionar Encuentrista (últimos agregados arriba)", options=[], expand=True)
        lbl_retiro_actual = ft.Text("", weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_800)

        def retiro_sel():
            return int(dd_retiro.value) if dd_retiro.value else None

        def refrescar_listas_candidatos(e=None):
            r = retiro_sel()
            lbl_retiro_actual.value = f"Trabajando en: Encuentro #{r}" if r else "Primero crea un encuentro en la pestaña 1."
            if not r:
                page.update()
                return
            serv = logic.obtener_candidatos_retiro(r, "Servidor")
            q = (txt_filtro_servidor.value or "").lower().strip()
            if q:
                serv = [s for s in serv if q in s[1].lower() or q in s[0].lower()]
            dd_servidor.options = [opcion(s[0], f"{s[1]} ({s[0]})") for s in serv]
            dd_servidor.value = serv[0][0] if serv else None

            enc = logic.obtener_candidatos_retiro(r, "Encuentrista")
            q = (txt_filtro_encuentrista.value or "").lower().strip()
            if q:
                enc = [x for x in enc if q in x[1].lower() or q in x[0].lower()]
            dd_encuentrista.options = [opcion(x[0], f"{x[0]} - {x[1]}") for x in enc]
            dd_encuentrista.value = enc[0][0] if enc else None
            cargar_lista_edicion()

        def refrescar_dropdown_retiros(seleccionar=None):
            retiros = logic.obtener_retiros()
            dd_retiro.options = [opcion(r[0], f"Encuentro #{r[0]} | {r[1]}") for r in retiros]
            if seleccionar is not None:
                dd_retiro.value = str(seleccionar)
            elif retiros and dd_retiro.value not in [str(r[0]) for r in retiros]:
                dd_retiro.value = str(retiros[0][0])
            refrescar_listas_candidatos()

        al_seleccionar(dd_retiro, refrescar_listas_candidatos)
        txt_filtro_servidor.on_change = refrescar_listas_candidatos
        txt_filtro_encuentrista.on_change = refrescar_listas_candidatos

        def crear_retiro(e):
            num = (txt_num_encuentro.value or "").strip()
            if not num.isdigit():
                mostrar_snackbar(page, "⚠️ El número debe ser entero.", ft.Colors.RED_700)
                return
            exito, msj = logic.crear_retiro(int(num), txt_desc_encuentro.value)
            mostrar_snackbar(page, msj, ft.Colors.GREEN_700 if exito else ft.Colors.RED_700)
            if exito:
                txt_num_encuentro.value = ""
                txt_desc_encuentro.value = ""
                refrescar_dropdown_retiros(seleccionar=int(num))
                cargar_lista_retiros()
                self.txt_encuentro.value = num

        def add_servidor(e):
            if retiro_sel() and dd_servidor.value:
                logic.agregar_participante(retiro_sel(), dd_servidor.value, "Servidor", txt_rol_servidor.value)
                mostrar_snackbar(page, "Servidor agregado.")
                txt_rol_servidor.value = ""
                refrescar_listas_candidatos()

        def add_encuentrista(e):
            if retiro_sel() and dd_encuentrista.value:
                logic.agregar_participante(retiro_sel(), dd_encuentrista.value, "Encuentrista", "", "Por Asignar")
                mostrar_snackbar(page, "Encuentrista matriculado.")
                refrescar_listas_candidatos()

        def matricular_masivo(e):
            if retiro_sel():
                exito, msj = logic.matricular_todos_los_nuevos(retiro_sel())
                mostrar_snackbar(page, msj, ft.Colors.GREEN_700 if exito else ft.Colors.ORANGE_700)
                refrescar_listas_candidatos()

        def despues_de_distribuir(msj, exito=True):
            mostrar_snackbar(page, msj, ft.Colors.GREEN_700 if exito else ft.Colors.ORANGE_700)
            refrescar_listas_candidatos()
            self.cargar_directorio_tabla()
            self.on_data_change()

        def distribuir_encuentristas(e):
            if retiro_sel():
                exito, msj = logic.distribuir_corillos_automaticamente(retiro_sel())
                despues_de_distribuir(msj, exito)

        def revision_final(e):
            if retiro_sel():
                from views.revision import abrir_revision_final

                def tras_cambios():
                    cargar_lista_edicion()
                    self.cargar_directorio_tabla()
                    self.on_data_change()

                abrir_revision_final(page, retiro_sel(), al_cambiar=tras_cambios)

        def distribuir_todos(e):
            if retiro_sel():
                ok1, m1 = logic.distribuir_corillos_automaticamente(retiro_sel())
                ok2, m2 = logic.asignar_colores_servidores_por_historial(retiro_sel())
                despues_de_distribuir(f"{m1}\n{m2}", ok1 or ok2)

        async def exportar_listas(e):
            if retiro_sel():
                try:
                    nombre, datos = reportes.generar_xlsx_listas_encuentro(retiro_sel())
                except ImportError:
                    nombre, datos = logic.generar_csv_listas_encuentro(retiro_sel())
                await descargar_archivo(page, nombre, datos)

        def opciones_quienes():
            return [opcion("todos", "Todos"), opcion("servidores", "Solo servidores"),
                    opcion("encuentristas", "Solo encuentristas")]

        dd_gafetes = ft.Dropdown(label="¿De quiénes?", value="todos", width=200, text_size=13, options=opciones_quienes())
        dd_morrales = ft.Dropdown(label="¿De quiénes?", value="todos", width=200, text_size=13, options=opciones_quienes())

        async def exportar_morrales(e):
            if retiro_sel():
                resultado = reportes.generar_pdf_morrales(retiro_sel(), dd_morrales.value or "todos")
                if not resultado:
                    mostrar_snackbar(page, "No hay inscritos en este encuentro.", ft.Colors.ORANGE_700)
                    return
                await descargar_archivo(page, *resultado)

        async def exportar_servidores(e):
            if retiro_sel():
                resultado = reportes.generar_pdf_servidores(retiro_sel())
                if not resultado:
                    mostrar_snackbar(page, "No hay servidores en este encuentro.", ft.Colors.ORANGE_700)
                    return
                await descargar_archivo(page, *resultado)

        async def exportar_gafetes(e):
            if retiro_sel():
                resultado = reportes.generar_pdf_gafetes(retiro_sel(), dd_gafetes.value or "todos")
                if not resultado:
                    mostrar_snackbar(page, "No hay inscritos para generar gafetes.", ft.Colors.ORANGE_700)
                    return
                await descargar_archivo(page, *resultado)

        lista_edicion = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, expand=True)
        lbl_totales = ft.Text("", weight=ft.FontWeight.BOLD, color=ft.Colors.GREEN_800)

        def cambiar_color_manual(e, miembro_id):
            if retiro_sel():
                logic.actualizar_corillo_individual(retiro_sel(), miembro_id, e.control.value)
                cargar_lista_edicion()
                self.cargar_directorio_tabla()
                mostrar_snackbar(page, f"Color actualizado a {e.control.value}")

        def guardar_rol(e, miembro_id, valor_anterior):
            nuevo = (e.control.value or "").strip()
            if retiro_sel() and nuevo != (valor_anterior or ""):
                logic.actualizar_participacion(retiro_sel(), miembro_id, rol=nuevo)
                mostrar_snackbar(page, "✅ Comisión guardada.")

        def quitar_participante(miembro_id, nombre_m):
            if retiro_sel():
                exito, msj = logic.eliminar_participante_retiro(retiro_sel(), miembro_id)
                mostrar_snackbar(page, f"🗑️ {nombre_m} quitado del encuentro." if exito else msj,
                                 ft.Colors.ORANGE_800 if exito else ft.Colors.RED_700)
                refrescar_listas_candidatos()
                self.cargar_directorio_tabla()

        def cargar_lista_edicion():
            lista_edicion.controls.clear()
            r = retiro_sel()
            if not r:
                lbl_totales.value = ""
                page.update()
                return
            participantes = logic.obtener_todos_participantes_edicion(r)
            conteo_enc = {c: 0 for c in logic.COLORES}
            conteo_serv = {c: 0 for c in logic.COLORES}
            for p in participantes:
                destino = conteo_enc if p[2] == "Encuentrista" else conteo_serv
                if p[3] in destino:
                    destino[p[3]] += 1
            txt_e = " | ".join(f"{c}: {n}" for c, n in conteo_enc.items() if n)
            txt_s = " | ".join(f"{c}: {n}" for c, n in conteo_serv.items() if n)
            lbl_totales.value = (f"📊 Encuentristas → {txt_e or 'sin asignar'}\n"
                                 f"⭐ Servidores → {txt_s or 'sin asignar'}\n"
                                 f"Total inscritos: {len(participantes)}")

            colores_ops = [opcion(c) for c in logic.COLORES + ["Por Asignar"]]
            for m_id, nombre, tipo, color, rol in participantes:
                dd_color = ft.Dropdown(value=color, options=colores_ops, width=135, text_size=12)
                al_seleccionar(dd_color, lambda e, mi=m_id: cambiar_color_manual(e, mi))
                if tipo == "Servidor":
                    tf_rol = ft.TextField(value=rol, hint_text="Comisión(es)", dense=True, text_size=12,
                                          tooltip="Varias comisiones: sepáralas con  /  · Enter para guardar")
                    tf_rol.on_submit = lambda e, mi=m_id, r=rol: guardar_rol(e, mi, r)
                    tf_rol.on_blur = lambda e, mi=m_id, r=rol: guardar_rol(e, mi, r)
                    detalle = ft.Container(tf_rol, col={"xs": 12, "sm": 5})
                else:
                    detalle = ft.Container(ft.Text("Encuentrista", size=11, italic=True, color=ft.Colors.GREY_600),
                                           col={"xs": 12, "sm": 5}, alignment=ft.Alignment(-1, 0))
                lista_edicion.controls.append(ft.Container(
                    bgcolor=ft.Colors.WHITE, border_radius=6, padding=ft.Padding(8, 4, 4, 4),
                    content=ft.ResponsiveRow([
                        ft.Container(ft.Row([
                            ft.Icon(ft.Icons.STAR if tipo == "Servidor" else ft.Icons.PERSON, size=16,
                                    color=ft.Colors.AMBER_700 if tipo == "Servidor" else ft.Colors.BLUE),
                            ft.Text(nombre, size=12, expand=True),
                        ]), col={"xs": 12, "sm": 4}, alignment=ft.Alignment(-1, 0)),
                        detalle,
                        ft.Container(ft.Row([
                            dd_color,
                            ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, icon_color=ft.Colors.RED_600, icon_size=20,
                                          tooltip="Quitar de este encuentro",
                                          on_click=lambda e, mi=m_id, n=nombre: quitar_participante(mi, n)),
                        ], spacing=0, alignment=ft.MainAxisAlignment.END), col={"xs": 12, "sm": 3}),
                    ], vertical_alignment=ft.CrossAxisAlignment.CENTER, run_spacing=2),
                ))
            page.update()

        col_retiros = ft.Column(spacing=6)

        def cargar_lista_retiros():
            col_retiros.controls.clear()
            retiros = logic.obtener_retiros()
            if not retiros:
                col_retiros.controls.append(ft.Text("Aún no hay encuentros.", color=ft.Colors.GREY_600))
            for numero, desc in retiros:
                txt_desc = ft.TextField(value=desc or "", dense=True, text_size=13, label=f"Encuentro #{numero}")
                btn_borrar = ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, icon_color=ft.Colors.RED_600,
                                           tooltip="Eliminar encuentro")

                def guardar_desc(e, n=numero, t=txt_desc):
                    logic.renombrar_retiro(n, t.value)
                    refrescar_dropdown_retiros()
                    mostrar_snackbar(page, f"✅ Encuentro #{n} renombrado.")

                def borrar(e, n=numero, b=btn_borrar):
                    # Primer toque: pide confirmación en el mismo botón; segundo toque: borra.
                    if b.data != "confirmar":
                        b.data = "confirmar"
                        b.icon = ft.Icons.WARNING
                        b.tooltip = "Toca otra vez para borrar definitivamente"
                        mostrar_snackbar(page, f"⚠️ Toca otra vez el ícono para borrar el Encuentro #{n} "
                                               "(se quitan sus inscritos y se revierten sus colores en el historial).",
                                         ft.Colors.ORANGE_800)
                        page.update()
                        return
                    ok, msj = logic.eliminar_retiro(n)
                    mostrar_snackbar(page, msj, ft.Colors.ORANGE_800)
                    dd_retiro.value = None
                    refrescar_dropdown_retiros()
                    cargar_lista_retiros()
                    self.cargar_directorio_tabla()
                    self.on_data_change()

                btn_borrar.on_click = borrar
                col_retiros.controls.append(ft.ResponsiveRow([
                    ft.Container(txt_desc, col={"xs": 8, "sm": 9}),
                    ft.Container(ft.Row([
                        ft.IconButton(icon=ft.Icons.SAVE, tooltip="Guardar nombre", on_click=guardar_desc),
                        btn_borrar,
                    ], spacing=0), col={"xs": 4, "sm": 3}),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER))
            page.update()

        vista_crear = ft.Container(padding=15, content=ft.Column([
            ft.Text("Registrar un nuevo Encuentro:", weight=ft.FontWeight.BOLD),
            ft.ResponsiveRow([
                ft.Container(txt_num_encuentro, col={"xs": 12, "sm": 4}),
                ft.Container(txt_desc_encuentro, col={"xs": 12, "sm": 8}),
            ], run_spacing=8),
            ft.FilledButton("Crear Encuentro", icon=ft.Icons.ADD, on_click=crear_retiro),
            ft.Divider(),
            ft.Text("Después ve a '2. Matricular' para inscribir servidores y encuentristas.",
                    size=12, italic=True, color=ft.Colors.GREY_700),
            ft.Divider(),
            ft.Text("Encuentros registrados (renombrar o eliminar):", weight=ft.FontWeight.BOLD),
            col_retiros,
        ], spacing=15, scroll=ft.ScrollMode.AUTO))

        vista_matricular = ft.Container(padding=15, content=ft.Column([
            fila_retiro, ft.Divider(),
            ft.Text("A) Registrar Servidores:", weight=ft.FontWeight.BOLD),
            txt_filtro_servidor,
            ft.ResponsiveRow([
                ft.Container(dd_servidor, col={"xs": 12, "sm": 7}),
                ft.Container(txt_rol_servidor, col={"xs": 10, "sm": 4}),
                ft.Container(ft.IconButton(ft.Icons.ADD_CIRCLE, on_click=add_servidor, icon_color=ft.Colors.GREEN,
                                           tooltip="Agregar servidor"),
                             col={"xs": 2, "sm": 1}, alignment=ft.Alignment(0, 0)),
            ], run_spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Divider(),
            ft.Text("B) Registrar Encuentristas Nuevos:", weight=ft.FontWeight.BOLD),
            ft.FilledTonalButton("⚡ Matricular todos los nuevos", on_click=matricular_masivo),
            txt_filtro_encuentrista,
            ft.Row([dd_encuentrista,
                    ft.IconButton(ft.Icons.ADD_CIRCLE, on_click=add_encuentrista, icon_color=ft.Colors.BLUE,
                                  tooltip="Matricular encuentrista")]),
        ], spacing=8, scroll=ft.ScrollMode.AUTO))

        vista_magia = ft.Container(padding=10, expand=True, content=ft.Column([
            ft.ResponsiveRow([
                ft.Container(ft.FilledTonalButton("🎒 Repartir encuentristas (familias separadas)", on_click=distribuir_encuentristas),
                             col={"xs": 12, "sm": 6}),
                ft.Container(ft.FilledTonalButton("🎨 Repartir todos (servidores + encuentristas)",
                                                  on_click=distribuir_todos),
                             col={"xs": 12, "sm": 6}),
            ], run_spacing=6),
            ft.Text("Separa a las familias y empareja número, edades y sexo. Puedes repetirlo sin duplicar "
                    "historiales. Las listas e impresos están en la pestaña 4.",
                    size=11, italic=True, color=ft.Colors.GREY_700),
            ft.FilledButton("✅ Revisión final (antes de sacar listas)", icon=ft.Icons.FACT_CHECK,
                            on_click=revision_final),
            lbl_totales,
            ft.Text("Revisión manual: cambia morral o comisión (Enter para guardar), o quita a alguien:",
                    weight=ft.FontWeight.BOLD, size=12),
            ft.Container(content=lista_edicion, expand=True, bgcolor=ft.Colors.GREY_100, padding=6, border_radius=5),
        ], spacing=8))

        def tarjeta(titulo, descripcion, *controles):
            return ft.Container(
                padding=12, border=ft.Border.all(1, ft.Colors.GREY_300), border_radius=8,
                content=ft.Column([
                    ft.Text(titulo, weight=ft.FontWeight.BOLD, size=14),
                    ft.Text(descripcion, size=12, color=ft.Colors.GREY_700),
                    ft.Row(list(controles), wrap=True, spacing=10, run_spacing=8,
                           vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ], spacing=6),
            )

        vista_listas = ft.Container(padding=10, expand=True, content=ft.Column([
            ft.Text("Descargas del encuentro seleccionado", weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE),
            tarjeta("🎒 Lista de morrales (PDF)",
                    "Servidores y encuentristas con el color que se les asignó, agrupados por color.",
                    dd_morrales,
                    ft.FilledButton("Descargar", icon=ft.Icons.DOWNLOAD, on_click=exportar_morrales)),
            tarjeta("📋 Lista de servidores por comisión (PDF)",
                    "Agrupada por comisión, con coordinadores primero. Quien tiene varias aparece en cada una.",
                    ft.FilledButton("Descargar", icon=ft.Icons.DOWNLOAD, on_click=exportar_servidores)),
            tarjeta("📊 Excel completo (.xlsx)",
                    "Resumen, servidores, una hoja por corrillo, morrales y comisiones.",
                    ft.FilledButton("Descargar", icon=ft.Icons.DOWNLOAD, on_click=exportar_listas)),
            tarjeta("🪪 Gafetes (PDF, 8 por hoja carta)",
                    "Con el color y el santo del corrillo de cada persona.",
                    dd_gafetes,
                    ft.FilledButton("Descargar", icon=ft.Icons.DOWNLOAD, on_click=exportar_gafetes)),
        ], spacing=10, scroll=ft.ScrollMode.AUTO))

        contenedor_vistas = ft.Container(content=vista_crear, expand=True)

        def cambiar_pestana(e):
            for b in (btn_tab1, btn_tab2, btn_tab3, btn_tab4):
                b.icon = None
            e.control.icon = ft.Icons.CHECK_CIRCLE
            if e.control.data == 1:
                contenedor_vistas.content = vista_crear
                cargar_lista_retiros()
            elif e.control.data == 2:
                contenedor_vistas.content = vista_matricular
                refrescar_listas_candidatos()
            elif e.control.data == 3:
                contenedor_vistas.content = vista_magia
                cargar_lista_edicion()
            else:
                contenedor_vistas.content = vista_listas
            page.update()

        btn_tab1 = ft.TextButton("1. Crear", data=1, on_click=cambiar_pestana, icon=ft.Icons.CHECK_CIRCLE)
        btn_tab2 = ft.TextButton("2. Matricular", data=2, on_click=cambiar_pestana)
        btn_tab3 = ft.TextButton("3. Previsualizar", data=3, on_click=cambiar_pestana)
        btn_tab4 = ft.TextButton("4. Listas y PDF", data=4, on_click=cambiar_pestana)

        dlg = ft.AlertDialog(
            title=ft.Text("⛺ Gestión de Encuentros"),
            content=ft.Container(
                width=680, height=580,
                content=ft.Column([
                    ft.Row([btn_tab1, btn_tab2, btn_tab3, btn_tab4], alignment=ft.MainAxisAlignment.CENTER, wrap=True),
                    ft.Row([lbl_retiro_actual], alignment=ft.MainAxisAlignment.CENTER),
                    ft.Divider(height=1),
                    contenedor_vistas,
                ], expand=True),
            ),
            actions=[ft.TextButton("Cerrar", on_click=lambda e: cerrar_dialogo(page, dlg))],
        )

        refrescar_dropdown_retiros()
        cargar_lista_retiros()
        abrir_dialogo(page, dlg)
