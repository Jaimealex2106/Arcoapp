"""
Utilidades compartidas por todas las vistas.

Incluye la capa de compatibilidad multiplataforma:
  - descargar_archivo(): Windows (.exe) -> diálogo "Guardar como"
                         Android (.apk) -> selector del sistema (Descargas, Drive, etc.)
                         Navegador web  -> descarga directa del navegador
  - elegir_archivo():    lee el archivo elegido como bytes en las 3 plataformas.
"""
import inspect
import os
from datetime import datetime

import flet as ft


# ==================== COMPATIBILIDAD DE CONTROLES ====================

def al_seleccionar(dropdown, handler):
    """En Flet ≥0.70 el Dropdown usa `on_select` (ya no existe `on_change`).
    Asignar `on_change` no hace nada, por eso antes no respondían los desplegables."""
    clase = type(dropdown)
    campos = getattr(clase, "__dataclass_fields__", {})
    if "on_select" in campos or hasattr(clase, "on_select"):
        dropdown.on_select = handler
    else:
        dropdown.on_change = handler


def opcion(key, text=None):
    """Crea una opción de Dropdown en cualquier versión de Flet."""
    clase = getattr(ft, "DropdownOption", None) or ft.dropdown.Option
    return clase(key=str(key), text=text if text is not None else str(key))


def abrir_dialogo(page: ft.Page, dlg):
    if hasattr(page, "show_dialog"):
        page.show_dialog(dlg)
    elif hasattr(page, "open"):
        page.open(dlg)
    else:
        page.overlay.append(dlg)
        dlg.open = True
        page.update()


def cerrar_dialogo(page: ft.Page, dlg):
    dlg.open = False
    page.update()


def mostrar_snackbar(page: ft.Page, mensaje: str, color=ft.Colors.GREEN_700):
    snack = ft.SnackBar(
        content=ft.Text(mensaje, color=ft.Colors.WHITE),
        bgcolor=color,
        action="Cerrar",
    )
    try:
        abrir_dialogo(page, snack)
    except Exception:
        page.overlay.append(snack)
        snack.open = True
        page.update()


def confirmar(page: ft.Page, titulo: str, mensaje: str, al_confirmar, texto_boton="Sí, continuar",
              color=ft.Colors.RED_600):
    """Diálogo de confirmación. `al_confirmar` puede ser función normal o async."""

    async def aceptar(e):
        cerrar_dialogo(page, dlg)
        resultado = al_confirmar()
        if inspect.isawaitable(resultado):
            await resultado

    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Text(titulo, weight=ft.FontWeight.BOLD),
        content=ft.Text(mensaje),
        actions=[
            ft.TextButton("Cancelar", on_click=lambda e: cerrar_dialogo(page, dlg)),
            ft.FilledButton(texto_boton, on_click=aceptar, bgcolor=color, color=ft.Colors.WHITE),
        ],
    )
    abrir_dialogo(page, dlg)


# ==================== VALIDACIONES ====================

def validar_fecha(texto: str) -> bool:
    """Valida una fecha AAAA-MM-DD real (incluye años bisiestos). Vacío = válido (opcional)."""
    if not texto or not texto.strip():
        return True
    try:
        datetime.strptime(texto.strip(), "%Y-%m-%d")
        return True
    except ValueError:
        return False


def calcular_edad(fecha_str: str) -> int:
    try:
        nac = datetime.strptime((fecha_str or "").strip(), "%Y-%m-%d")
    except ValueError:
        return 0
    hoy = datetime.now()
    return max(0, hoy.year - nac.year - ((hoy.month, hoy.day) < (nac.month, nac.day)))


# ==================== PLATAFORMA ====================

def es_web(page: ft.Page) -> bool:
    return bool(getattr(page, "web", False))


def _nombre_plataforma(page: ft.Page) -> str:
    plat = getattr(page, "platform", None)
    return str(getattr(plat, "value", plat) or "").lower()


def es_movil(page: ft.Page) -> bool:
    return not es_web(page) and _nombre_plataforma(page) in ("android", "ios")


def carpeta_descargas() -> str:
    ruta = os.path.join(os.path.expanduser("~"), "Downloads")
    os.makedirs(ruta, exist_ok=True)
    return ruta


# ==================== DESCARGAS Y SUBIDAS ====================

_selectores = {}


def _selector(page: ft.Page):
    """Un FilePicker por sesión. En Flet ≥0.70 es un 'servicio' que se registra solo."""
    clave = id(page)
    fp = _selectores.get(clave)
    if fp is None:
        fp = ft.FilePicker()
        try:
            actuales = list(page.services)
            if not any(s is fp for s in actuales):
                page.services = actuales + [fp]
        except Exception:
            try:
                page.overlay.append(fp)  # Flet antiguo (<0.70)
            except Exception:
                pass
        try:
            page.update()
        except Exception:
            pass
        _selectores[clave] = fp
    return fp


def _solo_parametros_validos(funcion, **kwargs):
    try:
        params = inspect.signature(funcion).parameters
        return {k: v for k, v in kwargs.items() if k in params}
    except (TypeError, ValueError):
        return kwargs


async def descargar_archivo(page: ft.Page, nombre: str, datos: bytes) -> bool:
    """Entrega un archivo al usuario en cualquier plataforma."""
    extension = os.path.splitext(nombre)[1]
    try:
        fp = _selector(page)
        kwargs = _solo_parametros_validos(
            fp.save_file, dialog_title="Guardar archivo", file_name=nombre, src_bytes=datos
        )
        ruta = await fp.save_file(**kwargs)
    except Exception as ex:
        if es_web(page) or es_movil(page):
            mostrar_snackbar(page, f"⚠️ No se pudo generar la descarga: {ex}", ft.Colors.RED_700)
            return False
        # Escritorio sin diálogo disponible: guardar directo en Descargas
        ruta = os.path.join(carpeta_descargas(), nombre)
        try:
            with open(ruta, "wb") as f:
                f.write(datos)
            mostrar_snackbar(page, f"✅ Guardado en Descargas: {nombre}")
            return True
        except Exception as ex2:
            mostrar_snackbar(page, f"⚠️ No se pudo guardar: {ex2}", ft.Colors.RED_700)
            return False

    if es_web(page):
        mostrar_snackbar(page, f"⬇️ Descarga iniciada: {nombre}")
        return True

    if not ruta:
        mostrar_snackbar(page, "ℹ️ Exportación cancelada.", ft.Colors.ORANGE_700)
        return False

    if not es_movil(page):
        # En Windows/Mac/Linux el diálogo solo devuelve la ruta: escribimos el archivo nosotros.
        if extension and not ruta.lower().endswith(extension.lower()):
            ruta += extension
        try:
            with open(ruta, "wb") as f:
                f.write(datos)
        except PermissionError:
            mostrar_snackbar(page, "⚠️ El archivo está abierto en otro programa (¿Excel?). Ciérralo e intenta de nuevo.",
                             ft.Colors.RED_700)
            return False
        except Exception as ex:
            mostrar_snackbar(page, f"⚠️ No se pudo guardar: {ex}", ft.Colors.RED_700)
            return False

    mostrar_snackbar(page, f"✅ Archivo guardado: {os.path.basename(str(ruta))}")
    return True


async def elegir_archivo(page: ft.Page, titulo="Selecciona un archivo"):
    """Abre el selector de archivos y devuelve (nombre, bytes) o None si se cancela."""
    fp = _selector(page)
    kwargs = _solo_parametros_validos(
        fp.pick_files, dialog_title=titulo, allow_multiple=False, with_data=True,
        cancel_upload_on_window_blur=False,
    )
    archivos = await fp.pick_files(**kwargs)
    if not archivos:
        return None
    archivo = archivos[0]
    datos = getattr(archivo, "bytes", None)
    if not datos and getattr(archivo, "path", None):
        with open(archivo.path, "rb") as f:
            datos = f.read()
    if not datos:
        return None
    return archivo.name, bytes(datos)


async def elegir_archivos(page: ft.Page, titulo="Selecciona los archivos"):
    """Como elegir_archivo, pero permite elegir varios. Devuelve [(nombre, bytes)]."""
    fp = _selector(page)
    kwargs = _solo_parametros_validos(
        fp.pick_files, dialog_title=titulo, allow_multiple=True, with_data=True,
        cancel_upload_on_window_blur=False,
    )
    archivos = await fp.pick_files(**kwargs) or []
    resultado = []
    for archivo in archivos:
        datos = getattr(archivo, "bytes", None)
        if not datos and getattr(archivo, "path", None):
            with open(archivo.path, "rb") as f:
                datos = f.read()
        if datos:
            resultado.append((archivo.name, bytes(datos)))
    return resultado


# Compatibilidad: vistas antiguas que llamaban exportar_csv(prefijo, filas, encabezados, page)
async def exportar_csv(prefijo_archivo, filas, encabezados, page):
    import csv
    import io
    buf = io.StringIO()
    escritor = csv.writer(buf)
    escritor.writerow(encabezados)
    escritor.writerows(filas)
    nombre = f"{prefijo_archivo}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return await descargar_archivo(page, nombre, buf.getvalue().encode("utf-8-sig"))
