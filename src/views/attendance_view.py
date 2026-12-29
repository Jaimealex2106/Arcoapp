import flet as ft

import logic
from reportes import COLOR_RGB
from views.historial import mostrar_historial_integrante
from views.shared import al_seleccionar, confirmar, descargar_archivo, mostrar_snackbar, opcion, validar_fecha


class AttendanceView:
    def __init__(self, page: ft.Page, state, on_data_change):
        self.page = page
        self.state = state
        self.on_data_change = on_data_change
        self._ranking_pendiente = True

        self.txt_buscar_asistencia = ft.TextField(
            label="Buscar", hint_text="Nombre, ID o corillo", prefix_icon=ft.Icons.SEARCH, expand=True,
            on_change=lambda e: self.cargar_lista_asistencia(),
        )
        self.txt_fecha_inicio_ranking = ft.TextField(label="Fecha inicio", hint_text="AAAA-MM-DD", expand=True,
                                                     keyboard_type=ft.KeyboardType.DATETIME)
        self.txt_fecha_fin_ranking = ft.TextField(label="Fecha fin", hint_text="AAAA-MM-DD", expand=True,
                                                  keyboard_type=ft.KeyboardType.DATETIME)

        self.dd_actividades_existentes = ft.Dropdown(label="Actividad para pasar lista", expand=True)
        al_seleccionar(self.dd_actividades_existentes, lambda e: self.cargar_lista_asistencia())

        self.lbl_presentes = ft.Text("", weight=ft.FontWeight.BOLD, color=ft.Colors.GREEN_800)
        self.col_lista_asistencia = ft.Column(spacing=8)
        self.col_ranking_servidores = ft.Column(spacing=8)
        self.row_por_corrillo = ft.ResponsiveRow(run_spacing=8)
        self._visibles = []

        self.view_asistencia = ft.Column(
            controls=[
                ft.ResponsiveRow([
                    ft.Container(self.dd_actividades_existentes, col={"xs": 10, "sm": 11}),
                    ft.Container(
                        ft.IconButton(icon=ft.Icons.REFRESH, tooltip="Refrescar lista",
                                      on_click=lambda e: self.actualizar_dropdown_actividades(recargar=True)),
                        col={"xs": 2, "sm": 1}, alignment=ft.Alignment(0, 0),
                    ),
                ]),
                ft.ResponsiveRow([ft.Container(self.txt_buscar_asistencia, col={"xs": 12})]),
                ft.Row([
                    ft.Text("Ordenar por:", size=12, weight=ft.FontWeight.BOLD),
                    ft.OutlinedButton("ID", on_click=lambda e: self.cambiar_orden("id")),
                    ft.OutlinedButton("Nombre", on_click=lambda e: self.cambiar_orden("nombre")),
                    ft.OutlinedButton("Corillo", on_click=lambda e: self.cambiar_orden("corillo")),
                ], scroll=ft.ScrollMode.AUTO),
                ft.Row([
                    ft.FilledTonalButton("Todos presentes", icon=ft.Icons.DONE_ALL, on_click=self.todos_presentes_click),
                    ft.OutlinedButton("Exportar Asistencia", icon=ft.Icons.DOWNLOAD, on_click=self.exportar_asistencia_csv),
                    self.lbl_presentes,
                ], wrap=True),
                ft.Text("P = permiso (avisó que faltaría). Si hay empate en el ranking, desempata quien tenga más permisos. "
                        "Los integrantes marcados como inactivos no aparecen aquí ni en el ranking.",
                        size=11, italic=True, color=ft.Colors.GREY_600),
                ft.Divider(),
                self.col_lista_asistencia,
            ],
        )

        self.view_ranking = ft.Column(
            controls=[
                ft.ResponsiveRow([
                    ft.Container(self.txt_fecha_inicio_ranking, col={"xs": 6}),
                    ft.Container(self.txt_fecha_fin_ranking, col={"xs": 6}),
                ]),
                ft.ResponsiveRow([
                    ft.Container(ft.FilledButton("Aplicar filtro", icon=ft.Icons.FILTER_ALT,
                                                 on_click=self.calcular_ranking_click), col={"xs": 12, "sm": 6}),
                    ft.Container(ft.OutlinedButton("Exportar Ranking", icon=ft.Icons.DOWNLOAD,
                                                   on_click=self.exportar_ranking_csv), col={"xs": 12, "sm": 6}),
                ], run_spacing=8),
                ft.Divider(),
                ft.Text("Promedio por corrillo", size=16, weight=ft.FontWeight.BOLD),
                self.row_por_corrillo,
                ft.Divider(),
                ft.Text("Ranking individual (toca 📋 para ver el detalle)", size=16, weight=ft.FontWeight.BOLD),
                self.col_ranking_servidores,
            ],
        )

        self.container_contenido = ft.Container(content=self.view_asistencia)

        def cambiar_pestana(e):
            seleccion = list(e.control.selected or [])
            if "0" in seleccion:
                self.container_contenido.content = self.view_asistencia
            else:
                self.container_contenido.content = self.view_ranking
                if self._ranking_pendiente:
                    self.calcular_ranking_click(None)
            self.page.update()

        self.selector_pestanas = ft.SegmentedButton(
            selected=["0"],
            on_change=cambiar_pestana,
            segments=[
                ft.Segment(value="0", label=ft.Text("Pase de Lista"), icon=ft.Icon(ft.Icons.CHECK_BOX)),
                ft.Segment(value="1", label=ft.Text("Ranking"), icon=ft.Icon(ft.Icons.LEADERBOARD)),
            ],
        )

        self.view = ft.Container(
            padding=10,
            expand=True,
            content=ft.Column(
                controls=[
                    ft.Text("Asistencia y Puntajes", size=20, weight=ft.FontWeight.BOLD),
                    ft.Row([self.selector_pestanas], alignment=ft.MainAxisAlignment.CENTER),
                    self.container_contenido,
                ],
                expand=True,
                scroll=ft.ScrollMode.AUTO,
            ),
        )

    # ------------------------------------------------------------------
    def actualizar_dropdown_actividades(self, recargar=False):
        actividades = logic.obtener_actividades()
        valor = self.dd_actividades_existentes.value
        self.dd_actividades_existentes.options = [
            opcion(a[0], f"[{a[3]}] {a[1].capitalize()} - {a[2]}") for a in actividades
        ]
        claves = [str(a[0]) for a in actividades]
        if valor not in claves:
            self.dd_actividades_existentes.value = claves[0] if claves else None
        self._ranking_pendiente = True
        if recargar:
            self.cargar_lista_asistencia()
        else:
            self.page.update()

    def cambiar_orden(self, criterio):
        self.state.criterio_orden = criterio
        self.cargar_lista_asistencia()

    def _act_id(self):
        v = self.dd_actividades_existentes.value
        return int(v) if v else None

    def _actualizar_contador(self):
        act_id = self._act_id()
        if act_id:
            total = len(logic.obtener_miembros_ordenados("id")) - len(logic.ids_inactivos())
            self.lbl_presentes.value = (f"Presentes: {logic.contar_asistentes(act_id)} / {total}"
                                        f"  ·  Permisos: {logic.contar_permisos(act_id)}")
        else:
            self.lbl_presentes.value = ""

    def cargar_lista_asistencia(self):
        self.col_lista_asistencia.controls.clear()
        self._ranking_pendiente = True
        act_id = self._act_id()

        if not act_id:
            self.col_lista_asistencia.controls.append(
                ft.Text("Primero crea una actividad en la pestaña 'Actividades'.", color=ft.Colors.GREY_700))
            self.lbl_presentes.value = ""
            self.page.update()
            return

        inactivos = logic.ids_inactivos()
        miembros = [m for m in logic.obtener_miembros_ordenados(self.state.criterio_orden) if m[0] not in inactivos]
        filtro = (self.txt_buscar_asistencia.value or "").lower().strip()
        if filtro:
            miembros = [m for m in miembros
                        if filtro in m[0].lower() or filtro in (m[1] or "").lower() or filtro in (m[2] or "").lower()]
        self._visibles = [m[0] for m in miembros]

        if not miembros:
            self.col_lista_asistencia.controls.append(ft.Text("No hay integrantes que coincidan."))
            self._actualizar_contador()
            self.page.update()
            return

        guardadas = logic.obtener_estado_asistencia(act_id)
        con_permiso = logic.obtener_permisos(act_id)

        for m_id, nombre, corillo, _ocup, _grado, rubrica, _hist in miembros:
            sw = ft.Switch(value=bool(guardadas.get(m_id, 0)))
            chk = ft.Checkbox(label="P", tooltip="Permiso: avisó que no podía asistir",
                              value=bool(con_permiso.get(m_id, 0)) and not guardadas.get(m_id, 0))

            def switch_changed(e, id_m=m_id, act=act_id, chk=chk):
                logic.marcar_asistencia(id_m, act, 1 if e.control.value else 0)
                if e.control.value:
                    chk.value = False          # presente: ya no necesita permiso
                self._ranking_pendiente = True
                self._actualizar_contador()
                self.page.update()

            def permiso_changed(e, id_m=m_id, act=act_id, sw=sw):
                logic.marcar_permiso(id_m, act, 1 if e.control.value else 0)
                if e.control.value:
                    sw.value = False           # con permiso no está presente
                self._ranking_pendiente = True
                self._actualizar_contador()
                self.page.update()

            sw.on_change = switch_changed
            chk.on_change = permiso_changed
            self.col_lista_asistencia.controls.append(ft.Container(
                content=ft.Row([
                    ft.Column([
                        ft.Row([
                            ft.Text(f"ID: {m_id}", weight=ft.FontWeight.BOLD, size=12, color=ft.Colors.BLUE_700),
                            ft.Text(f"• {rubrica or 'Sin rúbrica'}", size=11, italic=True, color=ft.Colors.GREY_700),
                        ], wrap=True),
                        ft.Text(nombre, weight=ft.FontWeight.BOLD, size=14),
                        ft.Text(corillo or "Sin corillo", size=11, color=ft.Colors.GREY_600),
                    ], expand=True, spacing=2),
                    ft.Row([chk, sw], spacing=4, tight=True),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                padding=12, border=ft.Border.all(1, ft.Colors.GREY_300), border_radius=8,
            ))

        self._actualizar_contador()
        self.page.update()

    def _fechas_ranking(self, avisar=True):
        ini = (self.txt_fecha_inicio_ranking.value or "").strip()
        fin = (self.txt_fecha_fin_ranking.value or "").strip()
        if ini and not validar_fecha(ini):
            if avisar:
                mostrar_snackbar(self.page, "⚠️ Fecha de inicio incorrecta. Usa AAAA-MM-DD.", ft.Colors.RED_700)
            return None
        if fin and not validar_fecha(fin):
            if avisar:
                mostrar_snackbar(self.page, "⚠️ Fecha fin incorrecta. Usa AAAA-MM-DD.", ft.Colors.RED_700)
            return None
        return ini or None, fin or None

    def calcular_ranking_click(self, e):
        fechas = self._fechas_ranking(avisar=e is not None)
        if fechas is None:
            return
        self._ranking_pendiente = False
        self._fechas_actuales = fechas
        self.col_ranking_servidores.controls.clear()
        self.row_por_corrillo.controls.clear()
        for lugar, g in enumerate(logic.ranking_por_corrillo(*fechas), start=1):
            rgb, oscuro = COLOR_RGB.get(g["color"], ((150, 150, 150), False))
            tinta = ft.Colors.BLACK if oscuro else ft.Colors.WHITE
            self.row_por_corrillo.controls.append(ft.Container(
                col={"xs": 6, "sm": 4, "md": 2},
                bgcolor="#{:02X}{:02X}{:02X}".format(*rgb),
                border=ft.Border.all(1, ft.Colors.GREY_400),
                border_radius=8, padding=10,
                content=ft.Column([
                    ft.Text(f"{lugar}. {g['color']}", weight=ft.FontWeight.BOLD, color=tinta),
                    ft.Text(f"{g['promedio']}%", size=20, weight=ft.FontWeight.BOLD, color=tinta),
                    ft.Text(f"{g['integrantes']} integrantes", size=11, color=tinta),
                ], spacing=2),
            ))
        ranking = logic.obtener_ranking_servidores(*fechas)
        if not ranking:
            self.col_ranking_servidores.controls.append(ft.Text("No hay integrantes registrados."))

        for lugar, item in enumerate(ranking, start=1):
            medalla = {1: "🥇", 2: "🥈", 3: "🥉"}.get(lugar, f"#{lugar}")
            self.col_ranking_servidores.controls.append(ft.Container(
                content=ft.Row([
                    ft.Text(medalla, size=18, width=40),
                    ft.Column([
                        ft.Text(f"{item['id']} - {item['nombre']}", weight=ft.FontWeight.BOLD, size=13),
                        ft.Text(f"Corillo: {item['corillo']}", size=11, color=ft.Colors.GREY_700),
                    ], expand=True, spacing=2),
                    ft.Column([
                        ft.Text(f"Asist. {item['asistencias']}/{item['total_actividades']}", size=12,
                                weight=ft.FontWeight.BOLD),
                        ft.Text(f"Permisos: {item['permisos']}", size=11, color=ft.Colors.ORANGE_800),
                        ft.Text(f"{item['puntaje']}%", size=14, color=ft.Colors.BLUE_800, weight=ft.FontWeight.BOLD),
                    ], horizontal_alignment=ft.CrossAxisAlignment.END, spacing=2),
                    ft.IconButton(icon=ft.Icons.RECEIPT_LONG, tooltip="Ver historial", icon_size=20,
                                  on_click=lambda e, mi=item["id"]: mostrar_historial_integrante(
                                      self.page, mi, *getattr(self, "_fechas_actuales", (None, None)))),
                ]),
                padding=10,
                bgcolor=ft.Colors.BLUE_50 if lugar <= 3 else ft.Colors.GREY_100,
                border_radius=8,
            ))
        self.page.update()

    def todos_presentes_click(self, e):
        act_id = self._act_id()
        if not act_id:
            mostrar_snackbar(self.page, "⚠️ Selecciona una actividad primero.", ft.Colors.ORANGE_700)
            return
        ids = list(self._visibles)
        if not ids:
            return
        filtro = " (solo los que coinciden con la búsqueda)" if (self.txt_buscar_asistencia.value or "").strip() else ""

        def marcar():
            n = logic.marcar_asistencia_masiva(ids, act_id, 1)
            self.cargar_lista_asistencia()
            mostrar_snackbar(self.page, f"✅ {n} marcados como presentes. Ahora desmarca a quienes faltaron.")

        confirmar(self.page, "Marcar a todos como presentes",
                  f"Se marcarán {len(ids)} integrantes como presentes{filtro}. Después solo desmarca a los que faltaron.",
                  marcar, texto_boton="Marcar todos", color=ft.Colors.GREEN_700)

    async def exportar_asistencia_csv(self, e):
        act_id = self._act_id()
        if not act_id:
            mostrar_snackbar(self.page, "⚠️ Selecciona una actividad primero.", ft.Colors.ORANGE_700)
            return
        nombre, datos = logic.generar_csv_asistencia(act_id, self.state.criterio_orden)
        await descargar_archivo(self.page, nombre, datos)

    async def exportar_ranking_csv(self, e):
        fechas = self._fechas_ranking()
        if fechas is None:
            return
        nombre, datos = logic.generar_csv_ranking(*fechas)
        await descargar_archivo(self.page, nombre, datos)
