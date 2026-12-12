"""
Sistema Arcoíris — punto de entrada.

El MISMO archivo sirve para las 3 plataformas, sin cambiar código:
  * Escritorio / .exe / .apk   ->  python src/main.py   |  flet build windows  |  flet build apk
  * Servidor web (Render, etc.) ->  se activa solo cuando existe la variable PORT
  * Probar la versión web en tu PC -> python src/main.py --web
"""
import os
import sys
from types import SimpleNamespace

import flet as ft

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import database  # noqa: E402
from views.activities_view import ActivitiesView  # noqa: E402
from views.attendance_view import AttendanceView  # noqa: E402
from views.medicamentos_view import MedicamentosView  # noqa: E402
from views.members_view import MembersView  # noqa: E402
from views.preencuentro_view import PreencuentroView  # noqa: E402
from views.rubrics_view import RubricsView  # noqa: E402
from views.shared import abrir_dialogo, cerrar_dialogo, es_web, mostrar_snackbar  # noqa: E402

# Cámbialas con variables de entorno en el servidor (ver README).
CLAVE_ADMIN = os.environ.get("ARCOIRIS_CLAVE_ADMIN", "1234")
CLAVE_ACCESO_WEB = os.environ.get("ARCOIRIS_CLAVE_ACCESO", "") or CLAVE_ADMIN


def construir_app(page: ft.Page):
    state = SimpleNamespace(criterio_orden="id", admin=False)
    vistas = {}

    # --- Callbacks entre vistas (antes usaban locals() y nunca se ejecutaban) ---
    def refrescar_asistencia():
        vistas["attendance"].actualizar_dropdown_actividades(recargar=True)

    def callback_members_changed():
        refrescar_asistencia()
        vistas["rubrics"].actualizar_dropdown_miembros_especiales()

    def callback_activity_created():
        refrescar_asistencia()

    def callback_rubrics_changed():
        vistas["members"].cargar_opciones_rubrica()
        vistas["members"].cargar_directorio_tabla()
        vistas["activities"].actualizar_dropdown_tipos_actividades()
        refrescar_asistencia()

    def callback_attendance_changed():
        pass

    def callback_db_replaced():
        vistas["members"].cargar_cumpleanos()
        vistas["members"].cargar_opciones_rubrica()
        vistas["members"].cargar_directorio_tabla()
        vistas["activities"].actualizar_dropdown_tipos_actividades()
        vistas["activities"].cargar_lista_actividades()
        vistas["rubrics"].cargar_tabla_rubricas_generales()
        vistas["rubrics"].actualizar_dropdown_miembros_especiales()
        refrescar_asistencia()
        if "pre" in vistas:
            vistas["pre"].refrescar_todo()
        if "meds" in vistas:
            vistas["meds"].refrescar_todo()

    vistas["attendance"] = AttendanceView(page, state, on_data_change=callback_attendance_changed)
    vistas["members"] = MembersView(page, state, on_data_change=callback_members_changed,
                                    on_db_replaced=callback_db_replaced)
    vistas["activities"] = ActivitiesView(page, on_activity_created=callback_activity_created)
    vistas["rubrics"] = RubricsView(page, on_data_change=callback_rubrics_changed)
    vistas["pre"] = PreencuentroView(page, on_data_change=callback_members_changed)
    vistas["meds"] = MedicamentosView(page)

    vistas["attendance"].actualizar_dropdown_actividades(recargar=True)
    vistas["members"].cargar_directorio_tabla()
    vistas["rubrics"].cargar_tabla_rubricas_generales()
    vistas["rubrics"].actualizar_dropdown_miembros_especiales()

    container_contenido = ft.Container(content=vistas["members"].view, expand=True, padding=10)

    # --- Modo administrador ---
    btn_admin = ft.IconButton(
        icon=ft.Icons.ADMIN_PANEL_SETTINGS,
        icon_color=ft.Colors.BLUE_800,
        icon_size=28,
        tooltip="Activar Modo Administrador",
    )

    def activar_admin(activo: bool):
        state.admin = activo
        vistas["members"].row_admin.visible = activo
        btn_admin.icon = ft.Icons.LOCK_OPEN if activo else ft.Icons.ADMIN_PANEL_SETTINGS
        btn_admin.icon_color = ft.Colors.GREEN_700 if activo else ft.Colors.BLUE_800
        btn_admin.tooltip = "Salir del Modo Administrador" if activo else "Activar Modo Administrador"
        page.update()

    def mostrar_login_admin(e):
        if state.admin:
            activar_admin(False)
            mostrar_snackbar(page, "🔒 Modo administrador desactivado.", ft.Colors.BLUE_GREY_700)
            return

        txt_password = ft.TextField(label="Contraseña de Administrador", password=True,
                                    can_reveal_password=True, width=280, autofocus=True)
        txt_error = ft.Text("", color=ft.Colors.RED_400, size=12)

        def validar_password(e_val):
            if txt_password.value == CLAVE_ADMIN:
                cerrar_dialogo(page, dialogo_login)
                activar_admin(True)
                mostrar_snackbar(page, "🔓 MODO ADMINISTRADOR ACTIVADO", ft.Colors.GREEN_600)
            else:
                txt_error.value = "Contraseña incorrecta."
                page.update()

        txt_password.on_submit = validar_password
        dialogo_login = ft.AlertDialog(
            title=ft.Row([ft.Icon(ft.Icons.LOCK, color=ft.Colors.AMBER_700), ft.Text("Acceso Restringido")]),
            content=ft.Column([
                ft.Text("Ingresa la clave para activar las herramientas avanzadas:"),
                txt_password,
                txt_error,
            ], tight=True, spacing=10),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: cerrar_dialogo(page, dialogo_login)),
                ft.FilledButton("Desbloquear", on_click=validar_password),
            ],
        )
        abrir_dialogo(page, dialogo_login)

    btn_admin.on_click = mostrar_login_admin

    header_app = ft.Container(
        content=ft.Row(
            [ft.Text("🌈 Sistema Arcoíris", size=20, weight=ft.FontWeight.BOLD), btn_admin],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
        padding=ft.Padding(15, 8, 15, 8),
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border_radius=8,
    )

    def on_nav_change(e):
        idx = e.control.selected_index
        if idx == 0:
            vistas["members"].cargar_cumpleanos()
            vistas["members"].cargar_directorio_tabla()
            container_contenido.content = vistas["members"].view
        elif idx == 1:
            vistas["pre"].refrescar_todo()
            container_contenido.content = vistas["pre"].view
        elif idx == 2:
            vistas["meds"].refrescar_todo()
            container_contenido.content = vistas["meds"].view
        elif idx == 3:
            vistas["activities"].actualizar_dropdown_tipos_actividades()
            vistas["activities"].cargar_lista_actividades()
            container_contenido.content = vistas["activities"].view
        elif idx == 4:
            vistas["attendance"].actualizar_dropdown_actividades(recargar=True)
            container_contenido.content = vistas["attendance"].view
        elif idx == 5:
            vistas["rubrics"].cargar_tabla_rubricas_generales()
            vistas["rubrics"].actualizar_dropdown_miembros_especiales()
            container_contenido.content = vistas["rubrics"].view
        page.update()

    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.PERSON_ADD_OUTLINED, selected_icon=ft.Icons.PERSON_ADD,
                                        label="Directorio"),
            ft.NavigationBarDestination(icon=ft.Icons.CATEGORY_OUTLINED, selected_icon=ft.Icons.CATEGORY,
                                        label="Preencuentro"),
            ft.NavigationBarDestination(icon=ft.Icons.MEDICATION_OUTLINED, selected_icon=ft.Icons.MEDICATION,
                                        label="Medicamentos"),
            ft.NavigationBarDestination(icon=ft.Icons.EVENT_NOTE_OUTLINED, selected_icon=ft.Icons.EVENT_NOTE,
                                        label="Actividades"),
            ft.NavigationBarDestination(icon=ft.Icons.CHECK_BOX_OUTLINED, selected_icon=ft.Icons.CHECK_BOX,
                                        label="Asistencia"),
            ft.NavigationBarDestination(icon=ft.Icons.TUNE_OUTLINED, selected_icon=ft.Icons.TUNE, label="Rúbricas"),
        ],
        on_change=on_nav_change,
    )

    page.add(ft.Column([header_app, container_contenido], expand=True))


def pantalla_acceso_web(page: ft.Page):
    """En el servidor, nadie ve los datos (teléfonos, direcciones de menores) sin la contraseña."""
    txt = ft.TextField(label="Contraseña de acceso", password=True, can_reveal_password=True,
                       width=300, autofocus=True)
    lbl_error = ft.Text("", color=ft.Colors.RED_600)

    def entrar(e):
        if txt.value == CLAVE_ACCESO_WEB:
            page.controls.clear()
            construir_app(page)
        else:
            lbl_error.value = "Contraseña incorrecta."
            txt.value = ""
            page.update()

    txt.on_submit = entrar
    page.add(ft.Container(
        expand=True,
        alignment=ft.Alignment(0, 0),
        content=ft.Column([
            ft.Text("🌈", size=60),
            ft.Text("Sistema Arcoíris", size=26, weight=ft.FontWeight.BOLD),
            ft.Text("Ingresa la contraseña del equipo coordinador", color=ft.Colors.GREY_700),
            txt,
            lbl_error,
            ft.FilledButton("Entrar", icon=ft.Icons.LOGIN, on_click=entrar, width=300),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, tight=True, spacing=12),
    ))


def main(page: ft.Page):
    database.inicializar_base_de_datos()

    page.title = "Sistema Arcoíris - Gestión de Asistencia y Directorio"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 10
    try:
        page.window.width = 1200
        page.window.height = 900
        page.window.min_width = 380
    except Exception:
        pass

    if es_web(page):
        pantalla_acceso_web(page)
    else:
        construir_app(page)


def _modo_web() -> bool:
    modo = os.environ.get("ARCOIRIS_MODO", "").lower()
    if modo in ("escritorio", "desktop", "app"):
        return False
    return "--web" in sys.argv or modo == "web" or bool(os.environ.get("PORT"))


if __name__ == "__main__":
    if _modo_web():
        puerto = int(os.environ.get("PORT", 8550))
        print(f"Sistema Arcoíris (web) escuchando en el puerto {puerto}")
        ft.run(main, view=ft.AppView.WEB_BROWSER, host="0.0.0.0", port=puerto, assets_dir="assets")
    else:
        ft.run(main, assets_dir="assets")
