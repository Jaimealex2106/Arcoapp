"""Pestaña Medicamentos: recibir los medicamentos que entregan los tutores, dar cada toma a su hora
y devolverlos al final. Imprime el formato en blanco, los formatos llenos y el control por corrillo."""
import flet as ft

import logic
import medicamentos as meds
import reportes
from views.shared import al_seleccionar, confirmar, descargar_archivo, mostrar_snackbar, opcion

_ESTADO = {
    "toca": ("⏰ ¡Ya le toca!", ft.Colors.RED_700, ft.Colors.RED_50),
    "pronto": ("🔔 En menos de 30 min", ft.Colors.ORANGE_800, ft.Colors.ORANGE_50),
    "ok": ("", ft.Colors.GREY_800, ft.Colors.WHITE),
    "si_necesita": ("Solo si lo necesita", ft.Colors.BLUE_800, ft.Colors.WHITE),
    "sin_hora": ("Sin hora: anota la primera toma", ft.Colors.GREY_700, ft.Colors.WHITE),
    "devuelto": ("✓ Devuelto", ft.Colors.GREEN_800, ft.Colors.GREY_100),
}


def _hex(color):
    rgb, oscuro = reportes.COLOR_RGB.get(color, ((200, 200, 200), True))
    return "#{:02X}{:02X}{:02X}".format(*rgb), (ft.Colors.BLACK if oscuro else ft.Colors.WHITE)


class MedicamentosView:
    def __init__(self, page: ft.Page):
        self.page = page
        self.sel = None  # (id, nombre, tipo, color, salud)

        self.dd_retiro = ft.Dropdown(label="Encuentro", expand=True)
        al_seleccionar(self.dd_retiro, lambda e: self.refrescar_todo())
        self.tf_turno = ft.TextField(label="Servidor que da las tomas (tu nombre)", expand=True,
                                     hint_text="Se anota en cada toma que registres")

        # Próximas tomas
        self.col_proximas = ft.Column(spacing=6)
        self.lbl_resumen = ft.Text("", size=13, weight=ft.FontWeight.BOLD)

        # Recibir
        self.tf_buscar = ft.TextField(label="Buscar al adolescente (nombre)", prefix_icon=ft.Icons.SEARCH, expand=True,
                                      on_change=lambda e: self.buscar())
        self.col_busqueda = ft.Column(spacing=4)
        self.lbl_sel = ft.Text("", size=15, weight=ft.FontWeight.BOLD)
        self.tf_alergias = ft.TextField(label="Alergias / salud (se guarda en su ficha)", expand=True, dense=True)
        self.f_med = ft.TextField(label="Medicamento * (nombre y mg)", expand=True)
        self.f_dosis = ft.TextField(label="Dosis (ej. 1 tableta, 5 ml)", expand=True)
        self.f_via = ft.Dropdown(label="Vía", expand=True, value=meds.VIAS[0], options=[opcion(v) for v in meds.VIAS])
        self.f_frec = ft.Dropdown(label="¿Cada cuánto?", expand=True, value="Cada 8 horas",
                                  options=[opcion(f) for f, _ in meds.FRECUENCIAS])
        self.f_horario = ft.TextField(label="Horas (si es horario fijo: 8:00, 20:00)", expand=True)
        self.f_primera = ft.TextField(label="Primera toma aquí (hora, ej. 14:00)", expand=True)
        self.f_motivo = ft.TextField(label="Padecimiento o motivo", expand=True)
        self.f_indic = ft.TextField(label="Indicaciones (con alimento, no mezclar…)", expand=True)
        self.f_cant = ft.TextField(label="Cantidad entregada (ej. 6 tabletas)", expand=True)
        self.f_entrego = ft.TextField(label="Entregó (padre, madre o tutor)", expand=True)
        self.f_recibio = ft.TextField(label="Recibió (servidor)", expand=True)
        self.lbl_form = ft.Text("", weight=ft.FontWeight.BOLD)
        self.caja_form = ft.Column([
            self.lbl_sel,
            ft.ResponsiveRow([ft.Container(self.tf_alergias, col={"xs": 12})]),
            ft.ResponsiveRow([
                ft.Container(self.f_med, col={"xs": 12, "sm": 6}),
                ft.Container(self.f_dosis, col={"xs": 12, "sm": 6}),
                ft.Container(self.f_via, col={"xs": 12, "sm": 4}),
                ft.Container(self.f_frec, col={"xs": 12, "sm": 4}),
                ft.Container(self.f_primera, col={"xs": 12, "sm": 4}),
                ft.Container(self.f_horario, col={"xs": 12, "sm": 6}),
                ft.Container(self.f_cant, col={"xs": 12, "sm": 6}),
                ft.Container(self.f_motivo, col={"xs": 12, "sm": 6}),
                ft.Container(self.f_indic, col={"xs": 12, "sm": 6}),
                ft.Container(self.f_entrego, col={"xs": 12, "sm": 6}),
                ft.Container(self.f_recibio, col={"xs": 12, "sm": 6}),
            ], run_spacing=8),
            ft.Row([ft.FilledButton("Guardar medicamento", icon=ft.Icons.SAVE, on_click=self.guardar),
                    ft.TextButton("Cancelar", on_click=lambda e: self.seleccionar(None))], wrap=True),
        ], spacing=8, visible=False)

        # Lista
        self.col_lista = ft.Column(spacing=6)

        self.view = ft.Column(
            controls=[
                ft.Text("Medicamentos", size=20, weight=ft.FontWeight.BOLD),
                ft.ResponsiveRow([ft.Container(self.dd_retiro, col={"xs": 12, "sm": 6}),
                                  ft.Container(self.tf_turno, col={"xs": 12, "sm": 6})], run_spacing=8),
                ft.Row([
                    ft.OutlinedButton("Formato en blanco (PDF)", icon=ft.Icons.PRINT, on_click=self.pdf_blanco),
                    ft.OutlinedButton("Formatos llenos (PDF)", icon=ft.Icons.ASSIGNMENT, on_click=self.pdf_llenos),
                    ft.OutlinedButton("Control por corrillo (PDF)", icon=ft.Icons.TABLE_VIEW, on_click=self.pdf_control),
                ], wrap=True, spacing=8, run_spacing=8),
                self._seccion("⏰ Próximas tomas", self.lbl_resumen, self.col_proximas,
                              ayuda="Las que ya tocan salen en rojo. Toca «Dar toma» cuando se la tome."),
                self._seccion("1. Recibir medicamento",
                              ft.ResponsiveRow([ft.Container(self.tf_buscar, col={"xs": 12})]),
                              self.col_busqueda, self.caja_form,
                              ayuda="Busca al chico, llena los datos que vienen en la receta o que dice el tutor y "
                                    "guárdalo. Imprime su formato para que el tutor firme."),
                self._seccion("2. Medicamentos recibidos (por corrillo)", self.col_lista),
            ],
            spacing=12, scroll=ft.ScrollMode.AUTO, expand=True,
        )

    @staticmethod
    def _seccion(titulo, *controles, ayuda=None):
        hijos = [ft.Text(titulo, size=16, weight=ft.FontWeight.BOLD)]
        if ayuda:
            hijos.append(ft.Text(ayuda, size=12, color=ft.Colors.GREY_700))
        hijos.extend(controles)
        return ft.Container(padding=12, border=ft.Border.all(1, ft.Colors.GREY_300), border_radius=10,
                            content=ft.Column(hijos, spacing=8))

    def retiro(self):
        return int(self.dd_retiro.value) if self.dd_retiro.value else None

    # ------------------------------------------------------------------
    def refrescar_todo(self):
        retiros = logic.obtener_retiros()
        valor = self.dd_retiro.value
        self.dd_retiro.options = [opcion(n, f"Encuentro #{n} | {d}") for n, d in retiros]
        if valor not in [str(n) for n, _ in retiros]:
            self.dd_retiro.value = str(retiros[0][0]) if retiros else None
        self.buscar()
        self.cargar_proximas()
        self.cargar_lista()
        self.page.update()

    def cargar_proximas(self):
        self.col_proximas.controls.clear()
        r = self.retiro()
        if not r:
            self.lbl_resumen.value = "Primero crea el encuentro."
            return
        todos = meds.lista(r)
        activos = [m for m in todos if not m["devuelto"]]
        tocan = [m for m in activos if m["estado"] == "toca"]
        self.lbl_resumen.value = (f"{len(activos)} medicamento(s) en resguardo · {len(tocan)} toca(n) ahora"
                                  if todos else "Todavía no se ha recibido ningún medicamento.")
        for m in meds.proximas(r)[:12]:
            self.col_proximas.controls.append(self._fila(m, compacta=True))

    def cargar_lista(self):
        self.col_lista.controls.clear()
        r = self.retiro()
        if not r:
            return
        color_actual = None
        for m in meds.lista(r):
            if m["color"] != color_actual:
                color_actual = m["color"]
                fondo, tinta = _hex(color_actual)
                self.col_lista.controls.append(ft.Container(
                    ft.Text(color_actual, color=tinta, weight=ft.FontWeight.BOLD), bgcolor=fondo,
                    padding=ft.Padding(10, 4, 10, 4), border_radius=6))
            self.col_lista.controls.append(self._fila(m))
        if not self.col_lista.controls:
            self.col_lista.controls.append(ft.Text("Sin medicamentos registrados.", color=ft.Colors.GREY_600))

    def _fila(self, m, compacta=False):
        etiqueta, tinta_estado, fondo_fila = _ESTADO[m["estado"]]
        fondo_c, tinta_c = _hex(m["color"])
        cada = meds.texto_frecuencia(m)
        ultima = f"Última: {meds.texto_toma(m['tomas'][-1][0])}" if m["tomas"] else "Sin tomas aún"
        if m["tomas"] and m["tomas"][-1][1]:
            ultima += f" ({m['tomas'][-1][1]})"
        prox = f"Próxima: {meds.texto_hora(m['proxima'])}" if m["proxima"] else ""
        detalle = " · ".join(x for x in (cada, ultima, prox) if x)
        lineas = [
            ft.Row([
                ft.Container(width=14, height=14, bgcolor=fondo_c, border_radius=7,
                             border=ft.Border.all(1, ft.Colors.GREY_500)),
                ft.Text(m["nombre"], weight=ft.FontWeight.BOLD, size=14, expand=True),
                ft.Text(etiqueta, color=tinta_estado, weight=ft.FontWeight.BOLD, size=12),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Text(f"💊 {m['medicamento']}" + (f" · {m['dosis']}" if m["dosis"] else ""), size=13,
                    weight=ft.FontWeight.BOLD),
            ft.Text(detalle, size=12, color=ft.Colors.GREY_800),
        ]
        if m["salud"]:
            lineas.append(ft.Text(f"⚕ {m['salud']}", size=12, color=ft.Colors.RED_800, weight=ft.FontWeight.BOLD))
        if not compacta:
            extra = " · ".join(x for x in (
                f"Motivo: {m['motivo']}" if m["motivo"] else "", f"Indicaciones: {m['indicaciones']}" if m["indicaciones"] else "",
                f"Cantidad: {m['cantidad']}" if m["cantidad"] else "", f"Entregó: {m['entrego']}" if m["entrego"] else "",
                f"Recibió: {m['recibio']}" if m["recibio"] else "", f"{len(m['tomas'])} toma(s)") if x)
            lineas.append(ft.Text(extra, size=11, color=ft.Colors.GREY_700))
        botones = []
        if not m["devuelto"]:
            botones.append(ft.FilledButton("Dar toma", icon=ft.Icons.MEDICATION,
                                           on_click=lambda e, i=m["id"], n=m["nombre"]: self.dar_toma(i, n)))
            if m["tomas"]:
                botones.append(ft.TextButton("Deshacer última", icon=ft.Icons.UNDO,
                                             on_click=lambda e, i=m["id"]: self.deshacer(i)))
        if not compacta:
            if m["devuelto"]:
                botones.append(ft.TextButton("Quitar «devuelto»", on_click=lambda e, i=m["id"]: self.devolver(i, False)))
            else:
                botones.append(ft.OutlinedButton("Devuelto al tutor", icon=ft.Icons.ASSIGNMENT_RETURN,
                                                 on_click=lambda e, i=m["id"]: self.devolver(i, True)))
            botones.append(ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, icon_color=ft.Colors.RED_600,
                                         tooltip="Borrar este medicamento",
                                         on_click=lambda e, i=m["id"], t=m["medicamento"]: self.borrar(i, t)))
        lineas.append(ft.Row(botones, wrap=True, spacing=6, run_spacing=4))
        return ft.Container(padding=10, border_radius=8, bgcolor=fondo_fila,
                            border=ft.Border.all(2 if m["estado"] == "toca" else 1,
                                                 ft.Colors.RED_400 if m["estado"] == "toca" else ft.Colors.GREY_300),
                            content=ft.Column(lineas, spacing=3))

    # ------------------------------------------------------------------
    # Recibir
    # ------------------------------------------------------------------
    def buscar(self):
        self.col_busqueda.controls.clear()
        r = self.retiro()
        texto = (self.tf_buscar.value or "").strip()
        if not r or len(texto) < 2 or self.sel:
            return
        res = meds.personas_del_encuentro(r, texto)
        if not res:
            self.col_busqueda.controls.append(ft.Text("No está inscrito en este encuentro. Regístralo primero en "
                                                      "Preencuentro o en Directorio.", color=ft.Colors.GREY_700))
        for persona in res:
            m_id, nombre, tipo, color, salud = persona
            fondo, tinta = _hex(color)
            self.col_busqueda.controls.append(ft.Container(
                padding=8, border_radius=8, bgcolor=ft.Colors.GREY_100,
                on_click=lambda e, p=persona: self.seleccionar(p),
                content=ft.Row([
                    ft.Container(ft.Text(color, size=11, color=tinta, weight=ft.FontWeight.BOLD), bgcolor=fondo,
                                 padding=ft.Padding(6, 2, 6, 2), border_radius=6),
                    ft.Column([ft.Text(nombre, weight=ft.FontWeight.BOLD, size=14),
                               ft.Text(f"{m_id} · {tipo}" + (f" · ⚕ {salud}" if salud else ""), size=11,
                                       color=ft.Colors.GREY_700)], spacing=0, expand=True),
                    ft.FilledTonalButton("Elegir", on_click=lambda e, p=persona: self.seleccionar(p)),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER)))

    def seleccionar(self, persona):
        self.sel = persona
        self.lbl_form.value = ""
        if persona:
            m_id, nombre, tipo, color, salud = persona
            self.lbl_sel.value = f"💊 Medicamento para: {nombre} ({color})"
            self.tf_alergias.value = salud
            self.f_recibio.value = self.f_recibio.value or (self.tf_turno.value or "")
            datos = logic.obtener_miembro(m_id) or {}
            self.f_entrego.value = self.f_entrego.value or (datos.get("tutor") or "")
        else:
            self.tf_buscar.value = ""
            self._limpiar_form()
        self.caja_form.visible = bool(persona)
        self.buscar()
        self.page.update()

    def _limpiar_form(self):
        for c in (self.f_med, self.f_dosis, self.f_horario, self.f_primera, self.f_motivo, self.f_indic, self.f_cant,
                  self.f_entrego, self.f_recibio, self.tf_alergias):
            c.value = ""
        self.f_via.value = meds.VIAS[0]
        self.f_frec.value = "Cada 8 horas"

    def guardar(self, e):
        r = self.retiro()
        if not r or not self.sel:
            return
        if (self.f_primera.value or "").strip() and not meds.leer_hora(self.f_primera.value):
            mostrar_snackbar(self.page, "⚠️ No entendí la hora de la primera toma. Escríbela así: 14:00",
                             ft.Colors.RED_700)
            return
        m_id, nombre = self.sel[0], self.sel[1]
        ok, msj, _ = meds.registrar(
            r, m_id, medicamento=self.f_med.value, dosis=self.f_dosis.value, via=self.f_via.value,
            frecuencia=self.f_frec.value, horario=self.f_horario.value, primera_toma=self.f_primera.value,
            motivo=self.f_motivo.value, indicaciones=self.f_indic.value, cantidad=self.f_cant.value,
            entrego=self.f_entrego.value, recibio=self.f_recibio.value)
        if not ok:
            mostrar_snackbar(self.page, f"⚠️ {msj}", ft.Colors.RED_700)
            return
        alergias = (self.tf_alergias.value or "").strip()
        if alergias != (self.sel[4] or ""):
            logic.actualizar_miembro_completo(m_id, salud=alergias)
        mostrar_snackbar(self.page, f"✅ {self.f_med.value} de {nombre} registrado.")
        self.sel = None
        self.tf_buscar.value = ""
        self._limpiar_form()
        self.caja_form.visible = False
        self.refrescar_todo()

    # ------------------------------------------------------------------
    # Tomas y devolución
    # ------------------------------------------------------------------
    def dar_toma(self, med_id, nombre):
        cuando = meds.dar_toma(med_id, self.tf_turno.value or "")
        mostrar_snackbar(self.page, f"✅ Toma de {nombre} registrada ({meds.texto_toma(cuando)})."
                         + ("" if self.tf_turno.value else " Escribe tu nombre arriba para que quede quién la dio."))
        self.refrescar_todo()

    def deshacer(self, med_id):
        meds.deshacer_toma(med_id)
        mostrar_snackbar(self.page, "↩️ Se borró la última toma.", ft.Colors.ORANGE_800)
        self.refrescar_todo()

    def devolver(self, med_id, devuelto):
        meds.marcar_devuelto(med_id, devuelto)
        mostrar_snackbar(self.page, "✅ Marcado como devuelto al tutor." if devuelto else "Se quitó «devuelto».")
        self.refrescar_todo()

    def borrar(self, med_id, nombre_med):
        def hacer():
            meds.eliminar(med_id)
            mostrar_snackbar(self.page, f"🗑️ {nombre_med} borrado.", ft.Colors.ORANGE_800)
            self.refrescar_todo()

        confirmar(self.page, "Borrar medicamento", f"Se borrará «{nombre_med}» y todas sus tomas registradas.",
                  hacer, texto_boton="Borrar")

    # ------------------------------------------------------------------
    # PDF
    # ------------------------------------------------------------------
    async def pdf_blanco(self, e):
        await descargar_archivo(self.page, *reportes.generar_pdf_formato_medicamentos(self.retiro()))

    async def pdf_llenos(self, e):
        r = self.retiro()
        resultado = reportes.generar_pdf_formatos_llenos(r) if r else None
        if not resultado:
            mostrar_snackbar(self.page, "Todavía no hay medicamentos registrados.", ft.Colors.ORANGE_700)
            return
        await descargar_archivo(self.page, *resultado)

    async def pdf_control(self, e):
        r = self.retiro()
        resultado = reportes.generar_pdf_control_medicamentos(r) if r else None
        if not resultado:
            mostrar_snackbar(self.page, "Todavía no hay medicamentos registrados.", ft.Colors.ORANGE_700)
            return
        await descargar_archivo(self.page, *resultado)
