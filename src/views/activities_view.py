from datetime import datetime

import flet as ft

import logic
from views.shared import confirmar, mostrar_snackbar, opcion, validar_fecha


class ActivitiesView:
    def __init__(self, page: ft.Page, on_activity_created=None):
        self.page = page
        self.on_activity_created = on_activity_created

        self.dd_tipo_actividad = ft.Dropdown(label="Tipo de Actividad", expand=True, options=[])
        self.txt_fecha_actividad = ft.TextField(
            label="Fecha (AAAA-MM-DD)",
            value=datetime.now().strftime("%Y-%m-%d"),
            expand=True,
            keyboard_type=ft.KeyboardType.DATETIME,
        )
        self.txt_titulo_actividad = ft.TextField(
            label="Título / Descripción *", expand=True, multiline=True, min_lines=1, max_lines=3
        )
        self.lbl_mensaje_actividad = ft.Text("", weight=ft.FontWeight.BOLD)
        self.col_actividades = ft.Column(spacing=6)

        self.actualizar_dropdown_tipos_actividades()

        self.view = ft.Container(
            padding=15,
            expand=True,
            content=ft.Column(
                controls=[
                    ft.Text("Registrar Nueva Actividad o Evento", size=20, weight=ft.FontWeight.BOLD),
                    ft.ResponsiveRow([
                        ft.Container(self.dd_tipo_actividad, col={"xs": 12, "sm": 6}),
                        ft.Container(self.txt_fecha_actividad, col={"xs": 12, "sm": 6}),
                    ], run_spacing=10),
                    ft.ResponsiveRow([ft.Container(self.txt_titulo_actividad, col={"xs": 12})]),
                    ft.FilledButton("Crear Actividad", icon=ft.Icons.EVENT, on_click=self.guardar_actividad_click),
                    self.lbl_mensaje_actividad,
                    ft.Divider(),
                    ft.Text("Actividades registradas", size=16, weight=ft.FontWeight.BOLD),
                    self.col_actividades,
                ],
                spacing=15,
                scroll=ft.ScrollMode.AUTO,
                expand=True,
            ),
        )
        self.cargar_lista_actividades()

    def actualizar_dropdown_tipos_actividades(self):
        tipos = logic.obtener_tipos_actividades()
        valor = self.dd_tipo_actividad.value
        self.dd_tipo_actividad.options = [opcion(t_id, nombre.capitalize()) for t_id, nombre in tipos]
        claves = [str(t_id) for t_id, _ in tipos]
        if valor not in claves:
            self.dd_tipo_actividad.value = claves[0] if claves else None
        if self.page:
            self.page.update()

    def cargar_lista_actividades(self):
        self.col_actividades.controls.clear()
        actividades = logic.obtener_actividades()
        if not actividades:
            self.col_actividades.controls.append(ft.Text("Aún no hay actividades.", color=ft.Colors.GREY_600))
        for act_id, tipo, titulo, fecha in actividades[:100]:
            self.col_actividades.controls.append(ft.Container(
                content=ft.Row([
                    ft.Column([
                        ft.Text(f"{fecha} • {tipo.capitalize()}", size=12, color=ft.Colors.BLUE_700,
                                weight=ft.FontWeight.BOLD),
                        ft.Text(titulo, size=13),
                    ], spacing=2, expand=True),
                    ft.Text(f"{logic.contar_asistentes(act_id)} asist.", size=11, color=ft.Colors.GREY_700),
                    ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, icon_color=ft.Colors.RED_600, tooltip="Eliminar",
                                  on_click=lambda e, a=act_id, t=titulo: self.eliminar_click(a, t)),
                ]),
                padding=8, border=ft.Border.all(1, ft.Colors.GREY_300), border_radius=8,
            ))
        if self.page:
            self.page.update()

    def eliminar_click(self, act_id, titulo):
        def eliminar():
            logic.eliminar_actividad(act_id)
            self.cargar_lista_actividades()
            mostrar_snackbar(self.page, f"🗑️ Actividad '{titulo}' eliminada.", ft.Colors.ORANGE_800)
            if callable(self.on_activity_created):
                self.on_activity_created()

        confirmar(self.page, "Eliminar actividad",
                  f"¿Eliminar '{titulo}'? También se borrará el pase de lista de esa actividad.",
                  eliminar, texto_boton="Eliminar")

    def guardar_actividad_click(self, e):
        def error(msg):
            self.lbl_mensaje_actividad.value = msg
            self.lbl_mensaje_actividad.color = ft.Colors.RED_700
            self.page.update()

        if not self.dd_tipo_actividad.value:
            return error("⚠️ Debes seleccionar un tipo de actividad.")
        titulo = (self.txt_titulo_actividad.value or "").strip()
        if not titulo:
            return error("⚠️ El título/descripción es obligatorio.")
        fecha = (self.txt_fecha_actividad.value or "").strip()
        if not fecha or not validar_fecha(fecha):
            return error("⚠️ La fecha debe tener formato AAAA-MM-DD.")

        act_id = logic.crear_actividad(tipo=int(self.dd_tipo_actividad.value), titulo_descripcion=titulo, fecha=fecha)
        self.lbl_mensaje_actividad.value = f"✅ Actividad '{titulo}' creada (ID: {act_id}). Ya puedes pasar lista."
        self.lbl_mensaje_actividad.color = ft.Colors.GREEN_700
        self.txt_titulo_actividad.value = ""
        self.cargar_lista_actividades()
        if callable(self.on_activity_created):
            self.on_activity_created()
