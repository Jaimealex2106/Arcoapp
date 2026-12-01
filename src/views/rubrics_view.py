import flet as ft

import logic
from views.shared import (
    abrir_dialogo, al_seleccionar, cerrar_dialogo, confirmar, mostrar_snackbar, opcion,
)


def _a_numero(texto):
    return float(str(texto or "0").replace(",", ".").replace("%", "").strip() or 0)


class RubricsView:
    def __init__(self, page: ft.Page, get_miembros_especiales=None, on_data_change=None):
        self.page = page
        self.get_miembros_especiales = get_miembros_especiales
        self.on_data_change = on_data_change

        self.col_rubricas_generales = ft.Column(spacing=8)
        self.dd_miembros_especiales = ft.Dropdown(label="Seleccionar integrante para Caso Especial", expand=True)
        al_seleccionar(self.dd_miembros_especiales, self.al_seleccionar_miembro_especial)
        self.lbl_msg_rubrica = ft.Text("", weight=ft.FontWeight.BOLD)
        self.lbl_suma_especial = ft.Text("Suma: 0.0%", weight=ft.FontWeight.BOLD)

        self.row_inputs_dinamicos = ft.Row(wrap=True, spacing=10, run_spacing=10)
        self.dic_entradas_actividades = {}

        self.generar_campos_dinamicos_actividades()

        self.view = ft.Column(
            controls=[
                ft.Text("Rúbricas y Casos Especiales", size=20, weight=ft.FontWeight.BOLD),
                self.lbl_msg_rubrica,
                ft.Text("1. Rúbricas estándar", size=16, weight=ft.FontWeight.BOLD),
                ft.FilledButton("Agregar Nueva Rúbrica", icon=ft.Icons.ADD, on_click=self.abrir_modal_nueva_rubrica),
                self.col_rubricas_generales,
                ft.Divider(),
                ft.Text("2. Rúbrica personalizada (Caso Especial individual)", size=16, weight=ft.FontWeight.BOLD),
                ft.Text("Elige al integrante, reparte el 100% entre las actividades que sí puede cumplir y guarda.",
                        size=12, italic=True, color=ft.Colors.GREY_700),
                ft.ResponsiveRow([ft.Container(self.dd_miembros_especiales, col={"xs": 12})]),
                self.row_inputs_dinamicos,
                self.lbl_suma_especial,
                ft.Row([
                    ft.FilledButton("Guardar Caso Especial", icon=ft.Icons.STAR, on_click=self.guardar_caso_especial_click),
                    ft.OutlinedButton("Quitar Caso Especial", icon=ft.Icons.UNDO, on_click=self.quitar_caso_especial_click),
                ], wrap=True),
            ],
            scroll=ft.ScrollMode.AUTO,
            spacing=15,
            expand=True,
        )

    def _msg(self, texto, color=ft.Colors.GREEN_700):
        self.lbl_msg_rubrica.value = texto
        self.lbl_msg_rubrica.color = color
        self.page.update()

    def _notificar(self):
        if callable(self.on_data_change):
            self.on_data_change()

    # ------------------------------------------------------------------
    def _recalcular_suma(self, e=None):
        try:
            suma = sum(_a_numero(t.value) for t in self.dic_entradas_actividades.values())
            ok = abs(suma - 100) <= 0.01
            self.lbl_suma_especial.value = f"Suma: {suma:.1f}% {'✅' if ok else '(debe ser 100%)'}"
            self.lbl_suma_especial.color = ft.Colors.GREEN_700 if ok else ft.Colors.RED_700
        except ValueError:
            self.lbl_suma_especial.value = "Suma: revisa los números"
            self.lbl_suma_especial.color = ft.Colors.RED_700
        if e is not None:
            self.page.update()

    def generar_campos_dinamicos_actividades(self, valores_previos=None):
        valores_previos = valores_previos or {}
        self.row_inputs_dinamicos.controls.clear()
        self.dic_entradas_actividades.clear()
        for t_id, nombre in logic.obtener_tipos_actividades():
            txt = ft.TextField(
                label=f"{nombre.capitalize()} (%)",
                value=str(valores_previos.get(t_id, 0.0)),
                width=170,
                text_align=ft.TextAlign.RIGHT,
                keyboard_type=ft.KeyboardType.NUMBER,
                on_change=self._recalcular_suma,
            )
            self.dic_entradas_actividades[t_id] = txt
            self.row_inputs_dinamicos.controls.append(txt)
        self._recalcular_suma()
        if self.page:
            self.page.update()

    def cargar_tabla_rubricas_generales(self):
        self.col_rubricas_generales.controls.clear()
        for r_id, nombre in logic.obtener_todas_las_rubricas():
            actividades = logic.obtener_actividades_rubrica(r_id)
            suma = sum(a[3] for a in actividades)
            resumen = ", ".join(f"{n.capitalize()}: {p:g}%" for _, _, n, p in actividades) or "Sin actividades configuradas"
            aviso = (ft.Text(f"⚠️ Los porcentajes suman {suma:g}% — usa 'Personalizar' para corregir a 100%.",
                             size=12, color=ft.Colors.RED_700)
                     if abs(suma - 100) > 0.01 else ft.Container())

            self.col_rubricas_generales.controls.append(ft.Container(
                content=ft.Column([
                    ft.Text(f"🔹 {nombre}", weight=ft.FontWeight.BOLD, size=15),
                    ft.Row([
                            ft.OutlinedButton("Personalizar", icon=ft.Icons.SETTINGS,
                                              on_click=lambda e, rid=r_id, nom=nombre: self.abrir_modal_personalizar_actividades(rid, nom)),
                            ft.OutlinedButton("Renombrar", icon=ft.Icons.EDIT,
                                              on_click=lambda e, rid=r_id, nom=nombre: self.abrir_modal_editar_nombre(rid, nom)),
                            ft.IconButton(icon=ft.Icons.DELETE, icon_color=ft.Colors.RED_600, tooltip="Eliminar",
                                          on_click=lambda e, rid=r_id, nom=nombre: self.eliminar_rubrica_click(rid, nom)),
                    ], wrap=True),
                    ft.Text(f"Actividades: {resumen}", size=12, italic=True, color=ft.Colors.GREY_700),
                    aviso,
                ]),
                padding=10, border=ft.Border.all(1, ft.Colors.GREY_300), border_radius=8,
            ))
        self.generar_campos_dinamicos_actividades()

    def eliminar_rubrica_click(self, r_id, nombre):
        def eliminar():
            ok, msj = logic.eliminar_rubrica(r_id)
            if ok:
                self.cargar_tabla_rubricas_generales()
                self._notificar()
                self._msg(f"✅ Rúbrica '{nombre}' eliminada.")
            else:
                self._msg(f"⚠️ No se puede eliminar '{nombre}': {msj}", ft.Colors.RED_700)

        confirmar(self.page, "Eliminar rúbrica", f"¿Eliminar la rúbrica '{nombre}'?", eliminar, texto_boton="Eliminar")

    # ------------------------------------------------------------------
    def actualizar_dropdown_miembros_especiales(self):
        valor = self.dd_miembros_especiales.value
        miembros = logic.obtener_miembros_ordenados("nombre")
        self.dd_miembros_especiales.options = [
            opcion(m[0], f"{m[1]} ({m[0]}) - [{m[5] or 'Sin rúbrica'}]") for m in miembros
        ]
        if valor not in [m[0] for m in miembros]:
            self.dd_miembros_especiales.value = None
        if self.page:
            self.page.update()

    def al_seleccionar_miembro_especial(self, e):
        m_id = self.dd_miembros_especiales.value
        if m_id:
            self.generar_campos_dinamicos_actividades(valores_previos=logic.obtener_actividades_de_miembro(m_id))

    def _nombre_seleccionado(self, m_id):
        sel = next((op for op in self.dd_miembros_especiales.options if op.key == m_id), None)
        return sel.text.split(" (")[0] if sel else m_id

    def guardar_caso_especial_click(self, e):
        m_id = self.dd_miembros_especiales.value
        if not m_id:
            return self._msg("⚠️ Selecciona un integrante para aplicar la rúbrica especial.", ft.Colors.RED_700)
        nombre_m = self._nombre_seleccionado(m_id)
        try:
            config = []
            for t_id, txt in self.dic_entradas_actividades.items():
                val = _a_numero(txt.value)
                if val < 0:
                    return self._msg("⚠️ Los porcentajes no pueden ser negativos.", ft.Colors.RED_700)
                if val > 0:
                    config.append((t_id, val))
        except ValueError:
            return self._msg("⚠️ Revisa los números de los porcentajes.", ft.Colors.RED_700)

        ok, msj = logic.guardar_rubrica_especial_dinamica(m_id, config)
        if not ok:
            return self._msg(f"⚠️ {msj}", ft.Colors.RED_700)
        self.actualizar_dropdown_miembros_especiales()
        self._notificar()
        self._msg(f"⭐ Rúbrica especial de '{nombre_m}' guardada.", ft.Colors.BLUE_800)

    def quitar_caso_especial_click(self, e):
        m_id = self.dd_miembros_especiales.value
        if not m_id:
            return self._msg("⚠️ Selecciona un integrante.", ft.Colors.RED_700)
        ok, msj = logic.quitar_rubrica_especial_miembro(m_id)
        self.actualizar_dropdown_miembros_especiales()
        self.generar_campos_dinamicos_actividades(logic.obtener_actividades_de_miembro(m_id))
        self._notificar()
        self._msg(f"✅ {msj}")

    # ------------------------------------------------------------------
    def abrir_modal_nueva_rubrica(self, e):
        txt_nombre = ft.TextField(label="Nombre de la Rúbrica *", autofocus=True)
        lbl_error = ft.Text("", color=ft.Colors.RED_700, weight=ft.FontWeight.BOLD)

        def guardar(e):
            nombre = (txt_nombre.value or "").strip()
            if not nombre:
                lbl_error.value = "⚠️ El nombre es obligatorio."
                self.page.update()
                return
            # Se crea con el reparto predeterminado de la rúbrica Normal para que sume 100% desde el inicio
            base = logic.obtener_rubrica_por_defecto()
            config = [(a[1], a[3]) for a in logic.obtener_actividades_rubrica(base)] if base else None
            if config and abs(sum(p for _, p in config) - 100) > 0.01:
                config = None
            r_id, msj = logic.crear_rubrica_base(nombre, config)
            if not r_id:
                lbl_error.value = f"⚠️ {msj}"
                self.page.update()
                return
            cerrar_dialogo(self.page, dlg)
            self.cargar_tabla_rubricas_generales()
            self._notificar()
            self._msg(f"✅ Rúbrica '{nombre}' creada (copiando los porcentajes de Normal). Usa 'Personalizar' para ajustarla.")

        dlg = ft.AlertDialog(
            title=ft.Text("Crear Nueva Rúbrica", weight=ft.FontWeight.BOLD),
            content=ft.Column([txt_nombre, lbl_error], tight=True, spacing=8),
            actions=[ft.TextButton("Cancelar", on_click=lambda e: cerrar_dialogo(self.page, dlg)),
                     ft.FilledButton("Crear", on_click=guardar)],
        )
        abrir_dialogo(self.page, dlg)

    def abrir_modal_editar_nombre(self, r_id, nombre_actual):
        txt = ft.TextField(label="Nuevo nombre", value=nombre_actual, autofocus=True)
        lbl_error = ft.Text("", color=ft.Colors.RED_700, weight=ft.FontWeight.BOLD)

        def guardar(e):
            nuevo = (txt.value or "").strip()
            if not nuevo:
                lbl_error.value = "⚠️ El nombre no puede estar vacío."
                self.page.update()
                return
            ok, msj = logic.renombrar_rubrica(r_id, nuevo)
            if not ok:
                lbl_error.value = f"⚠️ {msj}"
                self.page.update()
                return
            cerrar_dialogo(self.page, dlg)
            self.cargar_tabla_rubricas_generales()
            self._notificar()
            self._msg(f"✅ Rúbrica renombrada a '{nuevo}'.")

        dlg = ft.AlertDialog(
            title=ft.Text("Renombrar Rúbrica", weight=ft.FontWeight.BOLD),
            content=ft.Column([txt, lbl_error], tight=True, spacing=10),
            actions=[ft.TextButton("Cancelar", on_click=lambda e: cerrar_dialogo(self.page, dlg)),
                     ft.FilledButton("Guardar", on_click=guardar)],
        )
        abrir_dialogo(self.page, dlg)

    def abrir_modal_personalizar_actividades(self, r_id, nombre_rubrica):
        actuales = {tipo_id: porc for _, tipo_id, _, porc in logic.obtener_actividades_rubrica(r_id)}
        campos = {}
        filas = []
        lbl_suma = ft.Text("", weight=ft.FontWeight.BOLD)
        lbl_error = ft.Text("", color=ft.Colors.RED_700, weight=ft.FontWeight.BOLD)

        def recalcular(e=None):
            try:
                suma = sum(_a_numero(t.value) for c, t in campos.values() if c.value)
                ok = abs(suma - 100) <= 0.01
                lbl_suma.value = f"Suma: {suma:.1f}% {'✅' if ok else '(debe ser 100%)'}"
                lbl_suma.color = ft.Colors.GREEN_700 if ok else ft.Colors.RED_700
            except ValueError:
                lbl_suma.value = "Suma: revisa los números"
                lbl_suma.color = ft.Colors.RED_700
            if e is not None:
                self.page.update()

        for tipo_id, nombre_act in logic.obtener_tipos_actividades():
            sel = tipo_id in actuales
            chk = ft.Checkbox(value=sel)
            txt = ft.TextField(value=f"{actuales.get(tipo_id, 0.0):g}", width=80, text_align=ft.TextAlign.CENTER,
                               disabled=not sel, keyboard_type=ft.KeyboardType.NUMBER, on_change=recalcular)
            campos[tipo_id] = (chk, txt)

            def al_marcar(e, c=chk, t=txt):
                t.disabled = not c.value
                if c.value and _a_numero(t.value) == 0:
                    t.value = "10"
                recalcular(e)

            chk.on_change = al_marcar
            filas.append(ft.Row([
                ft.Container(ft.Row([chk, ft.Text(nombre_act.capitalize(), size=13)], spacing=5), width=230),
                txt, ft.Text("%"),
            ], spacing=5))

        txt_nueva = ft.TextField(label="Crear nuevo tipo de actividad", hint_text="Ej: Oración, Estudio", expand=True)

        def guardar(e):
            config = []
            for tipo_id, (chk, txt) in campos.items():
                if chk.value:
                    try:
                        porc = _a_numero(txt.value)
                    except ValueError:
                        lbl_error.value = "⚠️ Ingresa números válidos."
                        self.page.update()
                        return
                    if porc < 0:
                        lbl_error.value = "⚠️ Los porcentajes no pueden ser negativos."
                        self.page.update()
                        return
                    config.append((tipo_id, porc))
            if not config:
                lbl_error.value = "⚠️ Selecciona al menos una actividad."
                self.page.update()
                return
            ok, msj = logic.actualizar_actividades_rubrica(r_id, config)
            if not ok:
                lbl_error.value = f"⚠️ {msj}"
                self.page.update()
                return
            cerrar_dialogo(self.page, dlg)
            self.cargar_tabla_rubricas_generales()
            self._notificar()
            self._msg(f"✅ Actividades de '{nombre_rubrica}' actualizadas.")

        def crear_tipo(e):
            nombre = (txt_nueva.value or "").strip()
            if not nombre:
                lbl_error.value = "⚠️ Escribe el nombre de la nueva actividad."
                self.page.update()
                return
            if logic.existe_tipo_actividad(nombre):
                lbl_error.value = f"⚠️ '{nombre}' ya existe."
                self.page.update()
                return
            logic.crear_tipo_actividad(nombre)
            self._notificar()
            cerrar_dialogo(self.page, dlg)
            self.generar_campos_dinamicos_actividades()
            self.abrir_modal_personalizar_actividades(r_id, nombre_rubrica)

        recalcular()
        dlg = ft.AlertDialog(
            title=ft.Text(f"⚙️ Personalizar: {nombre_rubrica}", weight=ft.FontWeight.BOLD),
            content=ft.Container(
                width=420, height=450,
                content=ft.Column([
                    ft.Text("Marca las actividades que cuentan y reparte el 100%.", size=11, italic=True,
                            color=ft.Colors.GREY_700),
                    ft.Column(filas, spacing=4),
                    lbl_suma,
                    ft.Divider(height=5),
                    ft.Row([txt_nueva, ft.FilledButton("Agregar", on_click=crear_tipo)]),
                    lbl_error,
                ], spacing=8, scroll=ft.ScrollMode.AUTO),
            ),
            actions=[ft.TextButton("Cancelar", on_click=lambda e: cerrar_dialogo(self.page, dlg)),
                     ft.FilledButton("💾 Guardar", on_click=guardar)],
        )
        abrir_dialogo(self.page, dlg)
