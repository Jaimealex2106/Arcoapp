"""Diálogo de historial de asistencia de un integrante (se abre desde Ranking y desde Directorio)."""
import flet as ft

import logic
from views.shared import abrir_dialogo, cerrar_dialogo, mostrar_snackbar


def mostrar_historial_integrante(page: ft.Page, m_id, fecha_inicio=None, fecha_fin=None):
    h = logic.historial_asistencia_miembro(m_id, fecha_inicio, fecha_fin)
    if not h:
        mostrar_snackbar(page, "⚠️ El integrante ya no existe.", ft.Colors.RED_700)
        return

    periodo = ""
    if fecha_inicio or fecha_fin:
        periodo = f"Periodo: {fecha_inicio or 'inicio'} a {fecha_fin or 'hoy'}"

    filas_desglose = []
    for d in h["desglose"]:
        cuenta = d["peso"] > 0
        filas_desglose.append(ft.Row([
            ft.Text(d["tipo"].capitalize(), expand=True, size=12,
                    color=None if cuenta else ft.Colors.GREY_500),
            ft.Text(f"{d['asistio']}/{d['realizadas']}", width=50, size=12, text_align=ft.TextAlign.RIGHT),
            ft.Text(f"{d['peso']:g}%" if cuenta else "no cuenta", width=70, size=12, text_align=ft.TextAlign.RIGHT,
                    color=ft.Colors.GREY_700),
            ft.Text(f"+{d['aporte']:g}", width=50, size=12, weight=ft.FontWeight.BOLD,
                    text_align=ft.TextAlign.RIGHT, color=ft.Colors.BLUE_800),
        ]))
    if not filas_desglose:
        filas_desglose.append(ft.Text("No hay actividades registradas en este periodo.", color=ft.Colors.GREY_600))

    filas_actividades = [
        ft.Row([
            ft.Icon(ft.Icons.CHECK_CIRCLE if asistio else (ft.Icons.EVENT_BUSY if permiso else ft.Icons.CANCEL),
                    size=16,
                    color=ft.Colors.GREEN_600 if asistio else (ft.Colors.ORANGE_700 if permiso else ft.Colors.RED_400)),
            ft.Text(fecha, size=12, width=85, color=ft.Colors.GREY_700),
            ft.Text(f"{tipo.capitalize()} — {titulo}" + ("  (permiso)" if permiso else ""), size=12, expand=True),
        ])
        for fecha, tipo, titulo, asistio, permiso in h["actividades"]
    ]

    dlg = ft.AlertDialog(
        title=ft.Text(f"📋 {h['nombre']}", weight=ft.FontWeight.BOLD, size=17),
        content=ft.Container(
            width=520, height=470,
            content=ft.Column([
                ft.Text(f"{m_id} · Rúbrica: {h['rubrica']}", size=12, color=ft.Colors.GREY_700),
                ft.Text(periodo, size=12, italic=True) if periodo else ft.Container(),
                ft.Container(
                    content=ft.Row([
                        ft.Column([ft.Text("Puntaje", size=11), ft.Text(f"{h['puntaje']}%", size=26,
                                   weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_800)], spacing=0),
                        ft.Column([ft.Text("Asistencias", size=11), ft.Text(f"{h['asistencias']} de {h['total']}",
                                   size=20, weight=ft.FontWeight.BOLD)], spacing=0),
                        ft.Column([ft.Text("Permisos", size=11), ft.Text(f"{h['permisos']}",
                                   size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.ORANGE_800)], spacing=0),
                    ], alignment=ft.MainAxisAlignment.SPACE_AROUND),
                    bgcolor=ft.Colors.BLUE_50, padding=10, border_radius=8,
                ),
                ft.Text("Cómo se calcula", weight=ft.FontWeight.BOLD),
                ft.Row([
                    ft.Text("Actividad", expand=True, size=11, color=ft.Colors.GREY_600),
                    ft.Text("Fue", width=50, size=11, color=ft.Colors.GREY_600, text_align=ft.TextAlign.RIGHT),
                    ft.Text("Peso", width=70, size=11, color=ft.Colors.GREY_600, text_align=ft.TextAlign.RIGHT),
                    ft.Text("Suma", width=50, size=11, color=ft.Colors.GREY_600, text_align=ft.TextAlign.RIGHT),
                ]),
                *filas_desglose,
                ft.Divider(),
                ft.Text("Actividad por actividad", weight=ft.FontWeight.BOLD),
                *filas_actividades,
            ], spacing=6, scroll=ft.ScrollMode.AUTO),
        ),
        actions=[ft.TextButton("Cerrar", on_click=lambda e: cerrar_dialogo(page, dlg))],
    )
    abrir_dialogo(page, dlg)
