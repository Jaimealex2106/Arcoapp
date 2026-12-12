"""Pestaña Preencuentro.

Modo 1 · Preencuentro: cada chico recibe una FIGURA (rotación: la que tenga menos chicos en esta computadora).
Modo 2 · Día del encuentro: al llegar recibe su COLOR (el de su figura; si es nuevo, el color con menos chicos).
Los familiares nunca quedan en la misma figura ni en el mismo color.
Si ya está en la lista, la tarjeta pide los datos que le faltan (fecha de nacimiento, sexo, teléfonos, tutor).
"""
import json
import os

import flet as ft

import database
import logic
import reportes
from views.revision import abrir_revision_final
from views.shared import (
    al_seleccionar, calcular_edad, confirmar, descargar_archivo, es_web, mostrar_snackbar, opcion, validar_fecha,
)


def _hex(color):
    rgb, oscuro = reportes.COLOR_RGB[color]
    return "#{:02X}{:02X}{:02X}".format(*rgb), (ft.Colors.BLACK if oscuro else ft.Colors.WHITE)


def _fig(f):
    return f"{logic.SIMBOLO_FIGURA[f]} {f}"


class PreencuentroView:
    def __init__(self, page: ft.Page, on_data_change=None):
        self.page = page
        self.on_data_change = on_data_change
        self.modo = "pre"
        self._extras = {}
        pref = self._cargar_preferencia()
        self.mis_figuras = pref.get("figuras") or list(logic.FIGURAS)
        self.mesa = int(pref.get("mesa") or 1)

        self.dd_retiro = ft.Dropdown(label="Encuentro", expand=True)
        al_seleccionar(self.dd_retiro, lambda e: self.refrescar_todo())
        self.lbl_aviso = ft.Text("", color=ft.Colors.RED_700, weight=ft.FontWeight.BOLD)

        self.selector = ft.SegmentedButton(
            selected=["pre"],
            on_change=self.cambiar_modo,
            segments=[
                ft.Segment(value="pre", label=ft.Text("Preencuentro · figuras"), icon=ft.Icon(ft.Icons.CATEGORY)),
                ft.Segment(value="llegada", label=ft.Text("Día del encuentro · llegada"),
                           icon=ft.Icon(ft.Icons.HOW_TO_REG)),
            ],
        )

        # ----- Controles comunes -----
        self.fila_conteos = ft.ResponsiveRow(run_spacing=8, spacing=8)
        self.lbl_conteo_extra = ft.Text("", size=13, weight=ft.FontWeight.BOLD)
        self.txt_buscar = ft.TextField(label="Buscar por nombre (escribe al menos 2 letras)",
                                       prefix_icon=ft.Icons.SEARCH, expand=True,
                                       on_change=lambda e: self.actualizar_resultados())
        self.col_resultados = ft.Column(spacing=8)

        # Alta rápida
        self.n_nombre = ft.TextField(label="Nombre completo *", expand=True)
        self.n_tel = ft.TextField(label="Teléfono", expand=True, keyboard_type=ft.KeyboardType.PHONE)
        self.n_tutor = ft.TextField(label="Nombre del tutor", expand=True)
        self.n_tel_tutor = ft.TextField(label="Teléfono del tutor", expand=True, keyboard_type=ft.KeyboardType.PHONE)
        self.n_fecha = ft.TextField(label="Fecha nac. (AAAA-MM-DD, opcional)", expand=True)
        self.n_dir = ft.TextField(label="Dirección (colonia)", expand=True)
        self.n_sexo = ft.Dropdown(label="Sexo", expand=True, options=[opcion(x) for x in logic.SEXOS])
        self.n_salud = ft.TextField(label="Salud: alergias, medicamentos, padecimientos", expand=True)
        self.n_notas = ft.TextField(label="Notas u observaciones", expand=True, multiline=True, min_lines=1, max_lines=3)
        self.n_opcion = ft.Dropdown(label="Figura", expand=True)
        self.btn_nuevo = ft.FilledButton("Registrar", icon=ft.Icons.PERSON_ADD, on_click=self.registrar_nuevo)
        self.lbl_nuevo = ft.Text("", weight=ft.FontWeight.BOLD)
        self.titulo_nuevo = ft.Text("", size=16, weight=ft.FontWeight.BOLD)

        # Lista
        self.titulo_lista = ft.Text("", size=16, weight=ft.FontWeight.BOLD)
        self.lbl_total = ft.Text("", size=12, color=ft.Colors.GREY_700)
        self.col_lista = ft.Column(spacing=4)
        self.fila_acciones = ft.Row(wrap=True, spacing=10, run_spacing=8)

        # Mis figuras (opcional)
        self.checks = []
        for fig in logic.FIGURAS:
            chk = ft.Checkbox(label=_fig(fig), value=fig in self.mis_figuras, data=fig)
            chk.on_change = self.cambiar_mis_figuras
            self.checks.append(chk)
        self.dd_mesa = ft.Dropdown(label="Número de mesa", value=str(self.mesa), width=170,
                                   options=[opcion(i, f"Mesa {i}") for i in range(1, 7)])
        al_seleccionar(self.dd_mesa, self.cambiar_mesa)
        self.caja_figuras = self._seccion(
            "Esta computadora",
            ft.Row([self.dd_mesa, ft.Text("Cada computadora con un número distinto (Mesa 1, Mesa 2, Mesa 3).",
                                          size=12, color=ft.Colors.GREY_700)], wrap=True,
                   vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Text("Figuras que reparto:", size=13, weight=ft.FontWeight.BOLD),
            ft.Row(self.checks, wrap=True),
            ayuda="Déjalas todas marcadas: la app rota las 6 figuras y así queda parejo aunque una persona "
                  "registre más chicos que otra. Cada mesa necesita material de las 6 figuras.")
        self.instrucciones = ft.Text("", size=13, color=ft.Colors.BLUE_900)
        self.col_conflictos = ft.Column(spacing=4)
        self.btn_separar = ft.FilledButton("Separar familias", icon=ft.Icons.CALL_SPLIT,
                                           bgcolor=ft.Colors.ORANGE_800, color=ft.Colors.WHITE,
                                           on_click=self.separar_familias)
        self.caja_conflictos = ft.Container(
            visible=False, padding=12, border_radius=10, bgcolor=ft.Colors.ORANGE_50,
            border=ft.Border.all(2, ft.Colors.ORANGE_700),
            content=ft.Column([
                ft.Text("👪 Hay familiares juntos", size=16, weight=ft.FontWeight.BOLD, color=ft.Colors.ORANGE_900),
                ft.Text("Los familiares no deben quedar en el mismo corrillo. El botón deja a uno y cambia a los demás "
                        "a la opción con menos chicos que no tenga nadie de su familia.", size=12,
                        color=ft.Colors.GREY_800),
                self.col_conflictos,
                self.btn_separar,
            ], spacing=6))

        self.view = ft.Column(
            controls=[
                ft.Text("Preencuentro y llegada al encuentro", size=20, weight=ft.FontWeight.BOLD),
                ft.ResponsiveRow([ft.Container(self.dd_retiro, col={"xs": 12, "sm": 6})]),
                self.lbl_aviso,
                ft.Row([self.selector], scroll=ft.ScrollMode.AUTO),
                ft.Container(self.instrucciones, bgcolor=ft.Colors.BLUE_50, padding=10, border_radius=8),
                self.caja_figuras,
                self.fila_conteos,
                self.lbl_conteo_extra,
                self.caja_conflictos,
                self._seccion("1. Buscar en la lista",
                              ft.ResponsiveRow([ft.Container(self.txt_buscar, col={"xs": 12})]),
                              self.col_resultados),
                ft.Container(padding=12, border=ft.Border.all(1, ft.Colors.GREY_300), border_radius=10,
                             content=ft.Column([
                                 self.titulo_nuevo,
                                 ft.ResponsiveRow([
                                     ft.Container(self.n_nombre, col={"xs": 12}),
                                     ft.Container(self.n_dir, col={"xs": 12}),
                                     ft.Container(self.n_tel, col={"xs": 12, "sm": 6}),
                                     ft.Container(self.n_fecha, col={"xs": 12, "sm": 6}),
                                     ft.Container(self.n_sexo, col={"xs": 12, "sm": 6}),
                                     ft.Container(self.n_salud, col={"xs": 12, "sm": 6}),
                                     ft.Container(self.n_notas, col={"xs": 12, "sm": 6}),
                                     ft.Container(self.n_tutor, col={"xs": 12, "sm": 6}),
                                     ft.Container(self.n_tel_tutor, col={"xs": 12, "sm": 6}),
                                     ft.Container(self.n_opcion, col={"xs": 12, "sm": 6}),
                                 ], run_spacing=8),
                                 self.btn_nuevo,
                                 self.lbl_nuevo,
                             ], spacing=8)),
                ft.Container(padding=12, border=ft.Border.all(1, ft.Colors.GREY_300), border_radius=10,
                             content=ft.Column([self.titulo_lista, self.fila_acciones, self.lbl_total, self.col_lista],
                                               spacing=8)),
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

    # ------------------------------------------------------------------
    # Preferencias
    # ------------------------------------------------------------------
    def _ruta_pref(self):
        return os.path.join(database.obtener_carpeta_datos(), "preencuentro_mis_figuras.json")

    def _cargar_preferencia(self):
        if es_web(self.page):
            return {}
        try:
            with open(self._ruta_pref(), encoding="utf-8") as f:
                datos = json.load(f)
            if isinstance(datos, list):
                datos = {"figuras": datos}
            datos["figuras"] = [x for x in datos.get("figuras", []) if x in logic.FIGURAS]
            return datos
        except Exception:
            return {}

    def _guardar_preferencia(self):
        if es_web(self.page):
            return
        try:
            with open(self._ruta_pref(), "w", encoding="utf-8") as f:
                json.dump({"figuras": self.mis_figuras, "mesa": self.mesa}, f, ensure_ascii=False)
        except Exception:
            pass

    def cambiar_mis_figuras(self, e):
        self.mis_figuras = [c.data for c in self.checks if c.value] or list(logic.FIGURAS)
        self._guardar_preferencia()
        self.refrescar_todo()

    def cambiar_mesa(self, e):
        self.mesa = int(self.dd_mesa.value or 1)
        self._guardar_preferencia()
        self.refrescar_todo()

    def cambiar_modo(self, e):
        self.modo = (list(e.control.selected or ["pre"]) or ["pre"])[0]
        self.txt_buscar.value = ""
        self.lbl_nuevo.value = ""
        self.refrescar_todo()

    # ------------------------------------------------------------------
    def retiro(self):
        return int(self.dd_retiro.value) if self.dd_retiro.value else None

    def refrescar_todo(self):
        retiros = logic.obtener_retiros()
        valor = self.dd_retiro.value
        self.dd_retiro.options = [opcion(n, f"Encuentro #{n} | {d}") for n, d in retiros]
        if valor not in [str(n) for n, _ in retiros]:
            self.dd_retiro.value = str(retiros[0][0]) if retiros else None
        self.lbl_aviso.value = ("" if retiros else
                                "Primero crea el encuentro: Directorio › modo administrador › Gestión Encuentros › 1. Crear.")
        pre = self.modo == "pre"
        for c in self.checks:
            c.disabled = not pre
        if pre:
            self.instrucciones.value = ("PREENCUENTRO: busca al chico, llena los datos que le falten, toca el botón "
                                        "grande y dale la figura que dice. Todavía no se asigna color. "
                                        "Los hermanos reciben figuras distintas.")
            self.titulo_nuevo.value = "2. ¿No está en la lista? Regístralo y dale su figura"
            self.btn_nuevo.content = "Registrar y dar figura"
            self.n_opcion.label = "Figura"
            self.titulo_lista.value = "3. Registrados en el preencuentro"
        else:
            self.instrucciones.value = ("DÍA DEL ENCUENTRO: busca al chico que llegó, llena los datos que le falten y toca "
                                        "«Llegó». Recibe el color de su figura; si no vivió el preencuentro (o un familiar "
                                        "ya tiene ese color), el color con menos chicos.")
            self.titulo_nuevo.value = "2. Llegó y no está en la lista"
            self.btn_nuevo.content = "Registrar llegada"
            self.n_opcion.label = "Color"
            self.titulo_lista.value = "3. Ya llegaron"
        self.cargar_conteos()
        self.cargar_conflictos()
        self.actualizar_resultados()
        self.cargar_opciones_nuevo()
        self.cargar_lista()
        self.page.update()

    def _tarjeta(self, color, titulo, numero, pie, resaltar=False):
        fondo, tinta = _hex(color)
        return ft.Container(
            col={"xs": 4, "sm": 2}, bgcolor=fondo, border_radius=10, padding=8,
            border=ft.Border.all(4 if resaltar else 1, ft.Colors.BLUE_900 if resaltar else ft.Colors.GREY_400),
            content=ft.Column([
                ft.Text(titulo, color=tinta, weight=ft.FontWeight.BOLD, size=13),
                ft.Text(str(numero), color=tinta, size=26, weight=ft.FontWeight.BOLD),
                ft.Text(pie, color=tinta, size=11),
            ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        )

    def cargar_conteos(self):
        self.fila_conteos.controls.clear()
        r = self.retiro()
        if self.modo == "pre":
            conteo = logic.conteo_figuras(r) if r else {f: 0 for f in logic.FIGURAS}
            sug = logic.figura_sugerida(r, self.mis_figuras, self.mesa) if r else None
            for fig in logic.FIGURAS:
                color = logic.COLOR_DE_FIGURA[fig]
                self.fila_conteos.controls.append(
                    self._tarjeta(color, _fig(fig), conteo[fig], "siguiente" if fig == sug else color, fig == sug))
            self.lbl_conteo_extra.value = f"Total con figura: {sum(conteo.values())}" if r else ""
        else:
            conteo = logic.conteo_llegadas(r) if r else {c: 0 for c in logic.COLORES}
            for color in logic.COLORES:
                self.fila_conteos.controls.append(
                    self._tarjeta(color, color, conteo[color], _fig(logic.FIGURA_DE_COLOR[color])))
            if r:
                self.lbl_conteo_extra.value = (f"Llegaron: {sum(conteo.values())} · "
                                               f"Inscritos que aún no llegan: {logic.pendientes_de_llegar(r)}")
            else:
                self.lbl_conteo_extra.value = ""

    def cargar_opciones_nuevo(self):
        r = self.retiro()
        if self.modo == "pre":
            sug = logic.figura_sugerida(r, self.mis_figuras, self.mesa) if r else None
            self.n_opcion.options = [opcion(f, _fig(f) + (" (siguiente)" if f == sug else "")) for f in logic.FIGURAS]
            self.n_opcion.value = sug
            self._sug_nuevo = sug
        else:
            conteo = logic.conteo_llegadas(r) if r else {c: 0 for c in logic.COLORES}
            orden = logic._orden_mesa(logic.COLORES, self.mesa)
            sug = min(logic.COLORES, key=lambda c: (conteo[c], orden[c]))
            self.n_opcion.options = [opcion(c, c + (" (menos chicos)" if c == sug else "")) for c in logic.COLORES]
            self.n_opcion.value = sug
            self._sug_nuevo = sug

    def cargar_conflictos(self):
        self.col_conflictos.controls.clear()
        r = self.retiro()
        campo = "figura" if self.modo == "pre" else "color"
        conflictos = logic.conflictos_familia(r, campo) if r else []
        for valor, miembros in conflictos:
            etiqueta = _fig(valor) if campo == "figura" else valor
            self.col_conflictos.controls.append(ft.Text(
                f"• {etiqueta}: " + ", ".join(n for _, n in miembros), size=13, weight=ft.FontWeight.BOLD))
        n = sum(len(m) - 1 for _, m in conflictos)
        self.btn_separar.content = f"Separar familias ({n} cambio{'s' if n != 1 else ''})"
        self.caja_conflictos.visible = bool(conflictos)

    # ------------------------------------------------------------------
    # Búsqueda
    # ------------------------------------------------------------------
    def actualizar_resultados(self):
        self.col_resultados.controls.clear()
        self._extras = {}
        r = self.retiro()
        texto = (self.txt_buscar.value or "").strip()
        if not r or len(texto) < 2:
            return
        buscar = logic.buscar_para_preencuentro if self.modo == "pre" else logic.buscar_para_llegada
        resultados = buscar(r, texto)
        if not resultados:
            self.col_resultados.controls.append(
                ft.Text("No está en la lista. Regístralo en la sección 2.", color=ft.Colors.GREY_700))
        for m_id, nombre, tel, tutor, fig, color in resultados:
            detalle = " · ".join(x for x in (f"Tel. {tel}" if tel else "", f"Tutor: {tutor}" if tutor else "") if x)
            filas = [ft.Text(nombre, weight=ft.FontWeight.BOLD, size=15),
                     ft.Text(f"{m_id}" + (f" · {detalle}" if detalle else ""), size=12, color=ft.Colors.GREY_700)]
            filas += self._campos_faltantes(m_id)
            if self.modo == "pre":
                filas += self._acciones_figura(r, m_id, fig)
                listo = bool(fig)
            else:
                filas += self._acciones_llegada(r, m_id, fig, color)
                listo = color in logic.COLORES
            self.col_resultados.controls.append(ft.Container(
                padding=10, border_radius=8, bgcolor=ft.Colors.GREEN_50 if listo else ft.Colors.GREY_100,
                content=ft.Column(filas, spacing=6)))

    def _campos_faltantes(self, m_id):
        """Dirección siempre; además, un campo por cada dato que le falta en su ficha."""
        datos = logic.obtener_miembro(m_id) or {}
        controles = {}
        tf_dir = ft.TextField(label="Dirección (colonia)", value=datos.get("direccion") or "", expand=True,
                              dense=True, hint_text="Escríbela antes de tocar el botón",
                              on_submit=lambda e, mi=m_id: self._guardar_datos(mi, avisar=True))
        controles["direccion"] = tf_dir
        celdas = [ft.Container(tf_dir, col={"xs": 12, "sm": 8})]
        faltan = logic.datos_faltantes(m_id)
        for campo, etiqueta in faltan:
            if campo == "sexo":
                ctl = ft.Dropdown(label=etiqueta, dense=True, expand=True, options=[opcion(x) for x in logic.SEXOS])
            else:
                extra = {"keyboard_type": ft.KeyboardType.PHONE} if campo.startswith("telefono") else {}
                ctl = ft.TextField(label=etiqueta, dense=True, expand=True, **extra,
                                   on_submit=lambda e, mi=m_id: self._guardar_datos(mi, avisar=True))
            controles[campo] = ctl
            celdas.append(ft.Container(ctl, col={"xs": 12, "sm": 6, "md": 4}))
        tf_salud = ft.TextField(label="Salud: alergias, medicamentos, padecimientos", value=datos.get("salud") or "",
                                dense=True, expand=True)
        tf_notas = ft.TextField(label="Notas u observaciones", value=datos.get("notas") or "", dense=True,
                                expand=True, multiline=True, min_lines=1, max_lines=3)
        controles["salud"], controles["notas"] = tf_salud, tf_notas
        celdas += [ft.Container(tf_salud, col={"xs": 12, "sm": 6}), ft.Container(tf_notas, col={"xs": 12, "sm": 6})]
        self._extras[m_id] = controles
        filas = []
        if faltan:
            filas.append(ft.Text("📝 Faltan datos: " + ", ".join(e.split(" (")[0].lower() for _, e in faltan)
                                 + ". Pregúntaselos y escríbelos aquí.", size=12, color=ft.Colors.ORANGE_900,
                                 weight=ft.FontWeight.BOLD))
        filas.append(ft.ResponsiveRow(celdas, run_spacing=6))
        return filas

    def _texto_familia(self, familia, campo):
        partes = []
        for _, nombre, fig, color in familia:
            valor = (_fig(fig) if fig else "sin figura") if campo == "figura" else (color or "aún no llega")
            partes.append(f"{nombre} ({valor})")
        return "👪 Familia en este encuentro: " + ", ".join(partes) + ". No deben quedar juntos."

    def _acciones_figura(self, r, m_id, fig):
        controles = []
        if fig:
            controles.append(ft.Text(f"✓ Ya tiene figura: {_fig(fig)}", color=ft.Colors.GREEN_800,
                                     weight=ft.FontWeight.BOLD))
        familia = logic.familiares_en_encuentro(r, m_id)
        sug = logic.figura_sugerida(r, self.mis_figuras, self.mesa, miembro_id=m_id)
        if familia:
            controles.append(ft.Text(self._texto_familia(familia, "figura"), size=12, color=ft.Colors.BLUE_800,
                                     weight=ft.FontWeight.BOLD))
        otra = ft.Dropdown(label="u otra figura", width=200, text_size=13,
                           options=[opcion(f, _fig(f)) for f in logic.FIGURAS])
        al_seleccionar(otra, lambda e, mi=m_id: self.dar_figura(mi, e.control.value))
        botones = []
        if not fig:
            fondo, tinta = _hex(logic.COLOR_DE_FIGURA[sug])
            botones.append(ft.FilledButton(f"Dar {_fig(sug)}", bgcolor=fondo, color=tinta, icon=ft.Icons.CHECK,
                                           on_click=lambda e, mi=m_id: self.dar_figura(mi, None)))
        botones.append(otra)
        controles.append(ft.Row(botones, wrap=True, spacing=10, run_spacing=6,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER))
        return controles

    def _acciones_llegada(self, r, m_id, fig, color_actual):
        controles = []
        if fig:
            controles.append(ft.Text(f"Vivió el preencuentro con {_fig(fig)}", size=12, color=ft.Colors.BLUE_800,
                                     weight=ft.FontWeight.BOLD))
        else:
            controles.append(ft.Text("No vivió el preencuentro", size=12, color=ft.Colors.GREY_700))
        familia = logic.familiares_en_encuentro(r, m_id)
        if familia:
            controles.append(ft.Text(self._texto_familia(familia, "color"), size=12, color=ft.Colors.BLUE_800,
                                     weight=ft.FontWeight.BOLD))
        if color_actual in logic.COLORES:
            controles.append(ft.Text(f"✓ Ya llegó: {color_actual}", color=ft.Colors.GREEN_800, weight=ft.FontWeight.BOLD))
            controles.append(ft.OutlinedButton("Deshacer llegada", icon=ft.Icons.UNDO,
                                               on_click=lambda e, mi=m_id: self.deshacer_llegada(mi)))
            return controles
        color, motivo = logic.color_sugerido_llegada(r, m_id, self.mesa)
        fondo, tinta = _hex(color)
        otro = ft.Dropdown(label="u otro color", width=180, text_size=13,
                           options=[opcion(c) for c in logic.COLORES])
        al_seleccionar(otro, lambda e, mi=m_id: self.llegada(mi, e.control.value))
        controles.append(ft.Text(f"Color: {color} ({motivo})", size=12))
        controles.append(ft.Row([
            ft.FilledButton(f"Llegó → {color}", bgcolor=fondo, color=tinta, icon=ft.Icons.HOW_TO_REG,
                            on_click=lambda e, mi=m_id: self.llegada(mi, None)),
            otro,
        ], wrap=True, spacing=10, run_spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        return controles

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def _despues(self, mensaje, color=ft.Colors.GREEN_700):
        mostrar_snackbar(self.page, mensaje, color)
        self.txt_buscar.value = ""
        self.refrescar_todo()
        if callable(self.on_data_change):
            self.on_data_change()

    def _guardar_datos(self, m_id, avisar=False):
        """Guarda dirección y datos faltantes escritos en la tarjeta. False si la fecha está mal."""
        controles = self._extras.get(m_id, {})
        valores = {campo: (ctl.value or "").strip() for campo, ctl in controles.items()}
        fecha = valores.get("fecha_nacimiento", "")
        if not validar_fecha(fecha):
            mostrar_snackbar(self.page, "⚠️ Fecha de nacimiento inválida. Usa AAAA-MM-DD, por ejemplo 2010-05-23.",
                             ft.Colors.RED_700)
            return False
        actual = logic.obtener_miembro(m_id) or {}
        cambios = {k: v for k, v in valores.items() if v and v != str(actual.get(k) or "")}
        if cambios:
            logic.completar_datos(m_id, **cambios)
            if avisar:
                mostrar_snackbar(self.page, "✅ Datos guardados.")
        return True

    def _nombre(self, m_id):
        return (logic.obtener_miembro(m_id) or {}).get("nombre_completo", m_id)

    def dar_figura(self, m_id, figura):
        """figura=None → la sugerida (se calcula después de guardar los datos, por si cambió el tutor)."""
        r = self.retiro()
        if not r or not self._guardar_datos(m_id):
            return
        if not figura:
            figura = logic.figura_sugerida(r, self.mis_figuras, self.mesa, miembro_id=m_id)
        familiar = logic.familiar_con_figura(r, m_id, figura)
        ok, msj = logic.asignar_figura(r, m_id, figura)
        if not ok:
            self._despues(f"⚠️ {msj}", ft.Colors.RED_700)
        elif familiar:
            self._despues(f"⚠️ {self._nombre(m_id)} → {msj}, igual que su familiar {familiar}. "
                          "Quedarían en el mismo corrillo.", ft.Colors.ORANGE_800)
        else:
            self._despues(f"✅ {self._nombre(m_id)} → {msj}")

    def quitar_figura(self, m_id):
        r = self.retiro()
        if r:
            logic.quitar_figura(r, m_id)
            self._despues(f"↩️ Se quitó la figura de {self._nombre(m_id)}.", ft.Colors.ORANGE_800)

    def llegada(self, m_id, color):
        """color=None → el sugerido (su figura, o el de menos chicos sin familiares)."""
        r = self.retiro()
        if not r or not self._guardar_datos(m_id):
            return
        if color:
            familiar = logic.familiar_con_color(r, m_id, color)
        else:
            familiar = None
            color, _ = logic.color_sugerido_llegada(r, m_id, self.mesa)
        c = logic.marcar_llegada(r, m_id, color, self.mesa)
        if familiar:
            self._despues(f"⚠️ Llegó {self._nombre(m_id)} → morral {c}, igual que su familiar {familiar}. "
                          "Quedarían en el mismo corrillo.", ft.Colors.ORANGE_800)
        else:
            self._despues(f"✅ Llegó {self._nombre(m_id)} → morral {c}")

    def separar_familias(self, e):
        r = self.retiro()
        if not r:
            return
        campo = "figura" if self.modo == "pre" else "color"
        cambios = logic.separar_familias(r, campo, self.mesa)
        if not cambios:
            self._despues("No se pudo separar: la familia tiene más integrantes que opciones.", ft.Colors.ORANGE_800)
            return
        fmt = _fig if campo == "figura" else (lambda x: x)
        detalle = "; ".join(f"{n}: {fmt(a)} → {fmt(b)}" for n, a, b in cambios)
        aviso = " Avísales del cambio de figura." if campo == "figura" else " Entrégales el morral nuevo."
        self._despues(f"👪 Familias separadas. {detalle}.{aviso}", ft.Colors.BLUE_800)

    def deshacer_llegada(self, m_id):
        r = self.retiro()
        if r:
            logic.deshacer_llegada(r, m_id)
            self._despues(f"↩️ Se deshizo la llegada de {self._nombre(m_id)}.", ft.Colors.ORANGE_800)

    def registrar_nuevo(self, e):
        r = self.retiro()
        nombre = (self.n_nombre.value or "").strip()
        fecha = (self.n_fecha.value or "").strip()

        def error(msj):
            self.lbl_nuevo.value = msj
            self.lbl_nuevo.color = ft.Colors.RED_700
            self.page.update()

        if not r:
            return error("⚠️ Primero crea el encuentro.")
        if not nombre:
            return error("⚠️ Escribe el nombre completo.")
        if not validar_fecha(fecha):
            return error("⚠️ Fecha inválida. Usa AAAA-MM-DD o déjala vacía.")
        if not self.n_opcion.value:
            return error("⚠️ Elige la figura." if self.modo == "pre" else "⚠️ Elige el color.")
        existente = logic.existe_nombre(nombre)
        if existente:
            self.txt_buscar.value = nombre
            self.actualizar_resultados()
            return error(f"⚠️ «{nombre}» ya existe ({existente}). Te lo busqué en la sección 1.")
        m_id = logic.registrar_miembro(
            nombre_completo=nombre, fecha_nac=fecha, edad=calcular_edad(fecha), corillo="Por Asignar",
            ocupacion="", grado_estudio="", direccion=(self.n_dir.value or "").strip(),
            telefono=(self.n_tel.value or "").strip(),
            tel_emergencia="", tutor=(self.n_tutor.value or "").strip(),
            tel_tutor=(self.n_tel_tutor.value or "").strip(), encuentro_num=r, rubrica_id=None,
        )
        logic.completar_datos(m_id, sexo=self.n_sexo.value, salud=self.n_salud.value, notas=self.n_notas.value)
        elegido = self.n_opcion.value
        # Si dejaron la sugerencia, se recalcula ya con su tutor/apellidos para no juntarlo con un familiar
        cambiado = ""
        if self.modo == "pre":
            figura = elegido
            if elegido == getattr(self, "_sug_nuevo", None):
                figura = logic.figura_sugerida(r, self.mis_figuras, self.mesa, miembro_id=m_id)
                if figura != elegido:
                    cambiado = f" (no {_fig(elegido)}: un familiar ya la tiene)"
            familiar = logic.familiar_con_figura(r, m_id, figura)
            _, msj = logic.asignar_figura(r, m_id, figura)
        else:
            color = elegido
            if elegido == getattr(self, "_sug_nuevo", None):
                color, _ = logic.color_sugerido_llegada(r, m_id, self.mesa)
                if color != elegido:
                    cambiado = f" (no {elegido}: un familiar ya lo tiene)"
            familiar = logic.familiar_con_color(r, m_id, color)
            msj = "morral " + logic.marcar_llegada(r, m_id, color, self.mesa)
        if familiar:
            cambiado += f" ⚠️ igual que su familiar {familiar}"
        for campo in (self.n_nombre, self.n_dir, self.n_tel, self.n_tutor, self.n_tel_tutor, self.n_fecha,
                      self.n_salud, self.n_notas):
            campo.value = ""
        self.n_sexo.value = None
        self.lbl_nuevo.value = f"✅ {nombre} registrado como {m_id} → {msj}{cambiado}"
        self.lbl_nuevo.color = ft.Colors.GREEN_700
        self.refrescar_todo()
        if callable(self.on_data_change):
            self.on_data_change()

    # ------------------------------------------------------------------
    # Lista
    # ------------------------------------------------------------------
    def cargar_lista(self):
        self.col_lista.controls.clear()
        self.fila_acciones.controls.clear()
        r = self.retiro()
        if not r:
            self.lbl_total.value = ""
            return
        if self.modo == "pre":
            self.fila_acciones.controls.append(ft.OutlinedButton("Lista del preencuentro (PDF)", icon=ft.Icons.DOWNLOAD,
                                                                 on_click=self.exportar_pdf_pre))
            filas = logic.lista_preencuentro(r)
            self.lbl_total.value = f"{len(filas)} con figura"
            opciones = [opcion(f, _fig(f)) for f in logic.FIGURAS]
            for m_id, nombre, fig, tel, tutor, tel_tutor in filas:
                dd = ft.Dropdown(value=fig, options=opciones, width=170, text_size=12)
                al_seleccionar(dd, lambda e, mi=m_id: self.dar_figura(mi, e.control.value))
                self.col_lista.controls.append(self._fila_lista(
                    logic.COLOR_DE_FIGURA[fig], logic.SIMBOLO_FIGURA[fig], nombre, m_id, tutor, tel_tutor, dd,
                    "Quitar su figura", lambda e, mi=m_id: self.quitar_figura(mi)))
        else:
            pendientes = logic.pendientes_de_llegar(r)
            self.fila_acciones.controls += [
                ft.FilledButton("Revisión final", icon=ft.Icons.FACT_CHECK, on_click=self.revision_final),
                ft.OutlinedButton("Lista de morrales (PDF)", icon=ft.Icons.DOWNLOAD, on_click=self.exportar_morrales),
                ft.OutlinedButton(f"Quitar a los que no llegaron ({pendientes})", icon=ft.Icons.PERSON_REMOVE,
                                  on_click=self.quitar_no_llegaron, disabled=pendientes == 0),
            ]
            filas = logic.lista_llegadas(r)
            self.lbl_total.value = f"{len(filas)} llegaron"
            opciones = [opcion(c) for c in logic.COLORES]
            for m_id, nombre, color, fig, tutor, tel_tutor in filas:
                dd = ft.Dropdown(value=color, options=opciones, width=150, text_size=12)
                al_seleccionar(dd, lambda e, mi=m_id: self.llegada(mi, e.control.value))
                marca = logic.SIMBOLO_FIGURA.get(fig, "·")
                self.col_lista.controls.append(self._fila_lista(
                    color, marca, nombre, m_id, tutor, tel_tutor, dd,
                    "Deshacer llegada", lambda e, mi=m_id: self.deshacer_llegada(mi)))

    @staticmethod
    def _fila_lista(color, marca, nombre, m_id, tutor, tel_tutor, dropdown, tooltip, al_deshacer):
        fondo, tinta = _hex(color)
        return ft.Container(
            padding=ft.Padding(8, 4, 4, 4), border_radius=6, bgcolor=ft.Colors.WHITE,
            border=ft.Border.all(1, ft.Colors.GREY_300),
            content=ft.Row([
                ft.Container(ft.Text(marca, color=tinta, size=16), bgcolor=fondo, width=34, height=34,
                             border_radius=17, alignment=ft.Alignment(0, 0)),
                ft.Column([ft.Text(nombre, size=13, weight=ft.FontWeight.BOLD),
                           ft.Text(f"{m_id}" + (f" · Tutor: {tutor} {tel_tutor}" if tutor or tel_tutor else ""),
                                   size=11, color=ft.Colors.GREY_700)], spacing=0, expand=True),
                dropdown,
                ft.IconButton(icon=ft.Icons.UNDO, icon_color=ft.Colors.RED_600, tooltip=tooltip, on_click=al_deshacer),
            ]),
        )

    def revision_final(self, e):
        r = self.retiro()
        if r:
            abrir_revision_final(self.page, r, al_cambiar=self._tras_revision)

    def _tras_revision(self):
        self.refrescar_todo()
        if callable(self.on_data_change):
            self.on_data_change()

    def quitar_no_llegaron(self, e):
        r = self.retiro()
        if not r:
            return
        n = logic.pendientes_de_llegar(r)

        def quitar():
            q = logic.quitar_no_llegaron(r)
            self._despues(f"🗑️ Se quitaron {q} inscritos que no llegaron (siguen en el directorio).",
                          ft.Colors.ORANGE_800)

        confirmar(self.page, "Cerrar el registro de llegada",
                  f"Se quitarán del Encuentro #{r} los {n} encuentristas que no llegaron. Siguen en el directorio "
                  "por si vienen a otro encuentro. Hazlo solo cuando ya no vaya a llegar nadie.",
                  quitar, texto_boton=f"Quitar {n}")

    async def exportar_pdf_pre(self, e):
        r = self.retiro()
        resultado = reportes.generar_pdf_preencuentro(r) if r else None
        if not resultado:
            mostrar_snackbar(self.page, "Todavía no hay chicos con figura.", ft.Colors.ORANGE_700)
            return
        await descargar_archivo(self.page, *resultado)

    async def exportar_morrales(self, e):
        r = self.retiro()
        resultado = reportes.generar_pdf_morrales(r, "encuentristas") if r else None
        if not resultado:
            mostrar_snackbar(self.page, "Todavía no ha llegado nadie.", ft.Colors.ORANGE_700)
            return
        await descargar_archivo(self.page, *resultado)
