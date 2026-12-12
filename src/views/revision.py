"""Revisión final del encuentro (después de terminar el registro de llegada).

Muestra cómo quedó cada corrillo, los problemas (familiares juntos, corrillos o sexos disparejos,
edades, datos faltantes) y propone cambios que se pueden aplicar o descartar uno por uno.
"""
import flet as ft

import logic
import reportes
from views.shared import abrir_dialogo, cerrar_dialogo, descargar_archivo, mostrar_snackbar

_ICONO = {"error": "❌", "aviso": "⚠️", "info": "ℹ️"}
_COLOR_TEXTO = {"error": ft.Colors.RED_800, "aviso": ft.Colors.ORANGE_900, "info": ft.Colors.BLUE_900}


def _hex(color):
    rgb, oscuro = reportes.COLOR_RGB[color]
    return "#{:02X}{:02X}{:02X}".format(*rgb), (ft.Colors.BLACK if oscuro else ft.Colors.WHITE)


def abrir_revision_final(page, retiro, al_cambiar=None):
    """Abre el diálogo de revisión final del encuentro `retiro`."""
    cuerpo = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO)
    estado = {"propuesta": [], "checks": []}

    def tarjeta_color(color, datos):
        fondo, tinta = _hex(color)
        sexo = " · ".join(f"{'M' if s == 'Mujer' else 'H'} {n}" for s, n in datos["sexo"].items())
        if datos["sin_sexo"]:
            sexo += f" · ? {datos['sin_sexo']}"
        lineas = [
            ft.Text(color, color=tinta, weight=ft.FontWeight.BOLD, size=13),
            ft.Text(str(datos["total"]), color=tinta, size=24, weight=ft.FontWeight.BOLD),
            ft.Text(sexo, color=tinta, size=11),
            ft.Text(f"{datos['edad']:.0f} años" if datos["edad"] is not None else "edad —", color=tinta, size=11),
        ]
        if datos["salud"]:
            lineas.append(ft.Text(f"⚕ {datos['salud']} con salud", color=tinta, size=11, weight=ft.FontWeight.BOLD))
        return ft.Container(col={"xs": 6, "sm": 4, "md": 2}, bgcolor=fondo, border_radius=10, padding=8,
                            border=ft.Border.all(1, ft.Colors.GREY_400),
                            content=ft.Column(lineas, spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER))

    def construir():
        cuerpo.controls.clear()
        rev = logic.revision_final(retiro)
        cuerpo.controls.append(ft.Text(f"{rev['total']} encuentristas con color · M = mujeres, H = hombres",
                                       size=12, color=ft.Colors.GREY_700))
        cuerpo.controls.append(ft.ResponsiveRow([tarjeta_color(c, rev["tabla"][c]) for c in logic.COLORES],
                                                run_spacing=8, spacing=8))
        graves = [p for p in rev["problemas"] if p[0] in ("error", "aviso")]
        cuerpo.controls.append(ft.Text("Problemas encontrados" if graves else "✅ Todo en orden: ya puedes sacar la "
                                       "lista final (Gestión Encuentros › 4).", size=15, weight=ft.FontWeight.BOLD,
                                       color=None if graves else ft.Colors.GREEN_800))
        for nivel, texto in rev["problemas"]:
            cuerpo.controls.append(ft.Text(f"{_ICONO[nivel]} {texto}", size=13, color=_COLOR_TEXTO[nivel],
                                           weight=ft.FontWeight.BOLD if nivel == "error" else None))

        # Propuesta de correcciones
        estado["propuesta"] = logic.propuesta_equilibrio(retiro) if rev["total"] else []
        estado["checks"] = []
        if estado["propuesta"]:
            cuerpo.controls.append(ft.Divider())
            cuerpo.controls.append(ft.Text("Cambios sugeridos", size=15, weight=ft.FontWeight.BOLD))
            cuerpo.controls.append(ft.Text(
                "Desmarca los que no quieras. A quien cambie hay que entregarle el morral nuevo. "
                "Para mover a alguien a mano usa la lista «Ya llegaron» o Gestión Encuentros › 3.",
                size=12, color=ft.Colors.GREY_700))
            for m_id, nombre, de, a in estado["propuesta"]:
                chk = ft.Checkbox(value=True, data=(m_id, nombre, de, a),
                                  label=f"{nombre}: {de} → {a}")
                estado["checks"].append(chk)
                cuerpo.controls.append(chk)
            cuerpo.controls.append(ft.FilledButton("Aplicar cambios marcados", icon=ft.Icons.DONE_ALL,
                                                   on_click=aplicar))
        elif rev["total"]:
            cuerpo.controls.append(ft.Text("No hay cambios que mejoren el reparto.", size=12, color=ft.Colors.GREY_700))

        # Salud y notas
        if rev["salud"]:
            cuerpo.controls.append(ft.Divider())
            cuerpo.controls.append(ft.Text("Salud y notas", size=15, weight=ft.FontWeight.BOLD))
            for color, nombre, salud, notas in rev["salud"]:
                fondo, tinta = _hex(color)
                detalle = " · ".join(x for x in (f"⚕ {salud}" if salud else "", f"📝 {notas}" if notas else "") if x)
                cuerpo.controls.append(ft.Row([
                    ft.Container(ft.Text(color, size=11, color=tinta, weight=ft.FontWeight.BOLD), bgcolor=fondo,
                                 padding=ft.Padding(6, 2, 6, 2), border_radius=6, width=80),
                    ft.Text(f"{nombre}: {detalle}", size=12, expand=True),
                ], vertical_alignment=ft.CrossAxisAlignment.START))

    def aplicar(e):
        elegidos = [c.data for c in estado["checks"] if c.value]
        if not elegidos:
            mostrar_snackbar(page, "No marcaste ningún cambio.", ft.Colors.ORANGE_700)
            return
        n = logic.aplicar_cambios_color(retiro, elegidos)
        mostrar_snackbar(page, f"✅ {n} cambio(s) aplicados. Entrega los morrales nuevos.")
        construir()
        page.update()
        if callable(al_cambiar):
            al_cambiar()

    async def pdf_salud(e):
        resultado = reportes.generar_pdf_salud(retiro)
        if not resultado:
            mostrar_snackbar(page, "Nadie tiene datos de salud ni notas.", ft.Colors.ORANGE_700)
            return
        await descargar_archivo(page, *resultado)

    def volver_a_revisar(e):
        construir()
        page.update()

    construir()
    dlg = ft.AlertDialog(
        title=ft.Text(f"Revisión final · Encuentro #{retiro}", weight=ft.FontWeight.BOLD),
        content=ft.Container(width=720, height=560, content=cuerpo),
        actions=[
            ft.TextButton("Salud y notas (PDF)", icon=ft.Icons.MEDICAL_INFORMATION, on_click=pdf_salud),
            ft.TextButton("Revisar otra vez", icon=ft.Icons.REFRESH, on_click=volver_a_revisar),
            ft.FilledButton("Cerrar", on_click=lambda ev: cerrar_dialogo(page, dlg)),
        ],
    )
    abrir_dialogo(page, dlg)
