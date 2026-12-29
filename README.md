# Sistema Arcoíris (`Arcoapp`) — v2.4

Sistema para administrar el grupo juvenil: padrón de integrantes, pase de lista, ranking ponderado por rúbricas, encuentros/retiros con reparto automático de corrillos por color, y reportes para Excel.

**Un solo código, tres plataformas:** Windows (`.exe`), Android (`.apk`) y navegador web (servidor). Ya no hay que editar `main.py` para cambiar de una a otra.

---

## 1. Estructura

```text
Arcoapp/
├── src/                         ← todo el código de la app (lo que se empaqueta en .exe/.apk)
│   ├── main.py                  # Arranque, login web, modo administrador y navegación
│   ├── database.py              # Ubicación de la BD por plataforma, esquema, respaldos
│   ├── logic.py                 # Reglas de negocio, ranking, colores, importación y reportes CSV
│   ├── reportes.py              # Excel del encuentro, plantilla de importación y gafetes PDF
│   ├── assets/icon.png          # Ícono de la app (se usa al compilar)
│   └── views/
│       ├── shared.py            # Descargas/subidas multiplataforma, diálogos, validaciones
│       ├── historial.py         # Detalle de asistencia y puntaje de un integrante
│       ├── members_view.py      # Directorio, edición, respaldos y Gestión de Encuentros
│       ├── activities_view.py   # Alta y lista de actividades
│       ├── attendance_view.py   # Pase de lista y ranking
│       └── rubrics_view.py      # Rúbricas estándar y Casos Especiales
├── pyproject.toml               # Configuración para `flet build apk` / `flet build windows`
├── requirements.txt             # Dependencias del servidor web (Render)
├── render.yaml                  # Despliegue en Render con disco persistente
├── .github/workflows/compilar.yml  # Compila APK y EXE en GitHub (opcional)
└── arcoiris.db                  # Tu base de datos local (NO se sube a GitHub)
```

## 2. ¿Dónde se guarda la base de datos?

| Cómo se ejecuta | Ubicación de `arcoiris.db` |
| :--- | :--- |
| `python main.py` o `python src/main.py` | Junto a `main.py` (o en la raíz si el código está en `src/`) |
| `.exe` / `.apk` compilados | Carpeta privada y permanente de la app (no se borra al actualizar) |
| Servidor web | La carpeta de la variable `ARCOIRIS_DATA_DIR` (ej. `/var/data`) |

Para pasar datos de un dispositivo a otro: **Respaldar BD** en uno → **Importar BD** en el otro. Antes de importar, la app guarda una copia automática `arcoiris.db.antes_de_importar`.

## 3. Ejecutar en tu PC

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/Mac: source .venv/bin/activate)
pip install "flet[all]==0.86.5" openpyxl
python src/main.py                # ventana de escritorio
python src/main.py --web          # versión web en http://localhost:8550 (pide contraseña)
```

## 4. Exportar / descargar archivos

Todos los botones de exportación (Directorio, Asistencia, Ranking, Lista del Encuentro y Respaldo) usan el mismo mecanismo:

- **Windows:** abre el diálogo *Guardar como*.
- **Android:** abre el selector del sistema (Descargas, Drive, etc.). No requiere permisos de almacenamiento.
- **Navegador (web):** el archivo se descarga directamente en el teléfono o PC de quien lo pide.

**Importar BD** abre el selector de archivos en las tres plataformas.

## 5. Compilar el `.exe` (Windows)

Requisitos: Visual Studio 2022 con la carga de trabajo *Desarrollo para el escritorio con C++* (ya lo tienes, porque antes compilabas).

```bash
pip install "flet[all]==0.86.5"
flet build windows
```
Comparte la carpeta completa `build\windows\` en un `.zip`.

## 6. Compilar el `.apk` (Android)

```bash
flet build apk
```
La primera vez, Flet descarga automáticamente Flutter, el JDK y el SDK de Android (tarda). El resultado queda en `build/apk/`. Envía el `.apk` al teléfono e instálalo (permitir "orígenes desconocidos").

### Alternativa sin instalar nada: GitHub Actions
Sube el proyecto a GitHub → pestaña **Actions** → **Compilar APK y EXE** → **Run workflow**. Al terminar, descarga ambos en *Artifacts*.

## 7. Publicar en un servidor (Render)

1. Sube el repositorio a GitHub (**sin** `arcoiris.db`: el `.gitignore` ya lo excluye).
2. En Render: **New + → Blueprint** y elige el repositorio (usa `render.yaml`), o crea un *Web Service* manual con:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python src/main.py`
3. Variables de entorno:

| Variable | Para qué |
| :--- | :--- |
| `ARCOIRIS_CLAVE_ACCESO` | Contraseña para **entrar** a la app web. Úsala larga, no `1234`. |
| `ARCOIRIS_CLAVE_ADMIN` | Contraseña del **modo administrador** (respaldos, vaciar BD, encuentros). |
| `ARCOIRIS_DATA_DIR` | Carpeta del disco persistente, ej. `/var/data`. |

4. **Disco persistente (muy importante):** en Render, sin disco, los archivos se borran en cada reinicio o nuevo deploy, así que se perderían los datos. Agrega un disco (pestaña *Disks*, montado en `/var/data`). Los discos solo están disponibles en planes de pago.
5. Abre la URL, entra con la contraseña, activa el modo administrador y usa **Importar BD** para subir tu `arcoiris.db` actual.

> En la versión web, la app siempre pide contraseña antes de mostrar datos, porque contiene teléfonos y direcciones de menores. Si no configuras `ARCOIRIS_CLAVE_ACCESO`, se usa la clave de administrador.

## 8. Esquema de base de datos

| Tabla | Contenido |
| :--- | :--- |
| `tipos_actividades` | Misa, Hora Santa, Adoración, Actividades extras, Reunión de colores, Escuelita (+ las que crees) |
| `rubricas` | Normal, Tarde, Estudia y Trabaja, Vive Lejos (`es_especial=0`) y Casos Especiales (`es_especial=1`) |
| `rubrica_actividades` | Porcentaje de cada actividad dentro de cada rúbrica (debe sumar 100%) |
| `miembros` | Ficha completa `ARC-001…`, historial de morrales, rúbrica, activo |
| `actividades` | Eventos fechados |
| `asistencias` | Pase de lista (miembro, actividad) |
| `retiros` | Encuentros |
| `participaciones` | Servidores/Encuentristas inscritos por encuentro con su color |

**Ranking:** `Puntaje = Σ (asistencias del tipo i ÷ actividades realizadas del tipo i) × porcentaje_i`

**Colores:**
- *Encuentristas:* los familiares (mismo tutor o mismos dos apellidos) **nunca quedan en el mismo color**; cada chico va al color con menos integrantes que no tenga a nadie de su familia.
- *Servidores:* reciben un color que aún no han vivido; si ya vivieron los 6, uno de los 4 que vivieron hace más tiempo. Se asigna primero a quien tiene menos opciones, para equilibrar.
- Repetir el reparto **reemplaza** la asignación de ese encuentro; ya no duplica colores en el historial.

## 9. Preencuentro y día del encuentro (v2.4)

Cada figura equivale a un color: ● Círculo = Celeste · ▲ Triángulo = Rojo · ■ Cuadrado = Amarillo · ▬ Rectángulo = Café · ◆ Rombo = Verde · ★ Estrella = Blanco.

**Preencuentro** (pestaña Preencuentro › "Preencuentro · figuras"): solo se da la **figura**, todavía sin color.
- Cada computadora elige un **número de mesa distinto** (Mesa 1, 2, 3) y deja las 6 figuras marcadas.
- La app **rota las 6 figuras** (sugiere la que tiene menos chicos en esa computadora, empezando en un punto distinto según la mesa). Así queda parejo aunque una mesa registre muchos más chicos que otra. Cada mesa necesita material de las 6 figuras.
- Si un familiar ya tiene figura, la app le da **otra distinta** para que no queden en el mismo corrillo.
- Si el chico ya estaba en la lista, su tarjeta pide los datos que le faltan (fecha de nacimiento, sexo, teléfonos, tutor).
- Si quedaron familiares con la misma figura (por ejemplo, al combinar las mesas), sale un aviso naranja con el botón **«Separar familias»**.
- Al final, cada mesa **Respalda BD** y el administrador usa **Combinar BD**.

**Día del encuentro** (pestaña Preencuentro › "Día del encuentro · llegada"):
- Al llegar, se busca al chico y se toca **«Llegó»**: recibe el **color de su figura**. Si no vivió el preencuentro, o un familiar ya tiene ese color, recibe el color con menos encuentristas que no tenga a nadie de su familia.
- Si alguien llega y no está en la lista, se registra ahí mismo.
- Cuando ya no vaya a llegar nadie: **«Quitar a los que no llegaron»** (siguen en el directorio para otro encuentro).
- Los gafetes muestran la figura solo de quien vivió el preencuentro.

## 10. Unir la información de varias máquinas (secretaría)

1. Cada compañero usa el `.exe`, registra encuentristas (poniendo el **No. de Encuentro** correcto) y al final, en modo administrador, usa **Respaldar BD** y te envía el archivo `.db`.
2. Tú, en tu máquina (la principal), en modo administrador: **Combinar BD** → eliges uno o varios respaldos a la vez.
3. La app agrega a cada persona nueva con un **ID nuevo de tu base** (cada máquina numera por separado, así que su ARC-001 no choca con el tuyo), **omite** a quien ya existe con el mismo nombre (aunque cambien acentos o mayúsculas), conserva su participación en encuentros y matricula a los encuentristas cuyo encuentro ya existe en tu base.
4. También se traen las **figuras del preencuentro**; si un chico quedó en dos figuras distintas en dos máquinas, se conserva la de tu base y se avisa en el resumen.
5. Antes de combinar se guarda `arcoiris.db.antes_de_combinar`. Combinar dos veces el mismo archivo no duplica nada.

> **Importar BD** es distinto: **reemplaza** toda tu base por la del archivo. Úsalo solo para restaurar un respaldo tuyo.

## 11. Novedades de la v2.2

- **Editar integrante** ahora es un diálogo completo (se quitó el `BottomSheet`, cuyo parámetro `is_scroll_controlled` no existe en Flet 0.86 y provocaba el error). Se puede editar todo: datos personales, sexo, edad (manual si no hay fecha), contacto, tutor, corillo, rúbrica, número de encuentro, historial de morrales, activo, y **su participación en cada encuentro** (tipo, comisión y morral).
- **Gestión de Encuentros** tiene una 4.ª pestaña, **"Listas y PDF"**, con todas las descargas del encuentro:
  - **Lista de morrales (PDF)**: servidores y encuentristas con el color asignado, agrupados por color y con los adultos (Mamá/Papá) primero.
  - **Lista de servidores por comisión (PDF)**: agrupada por comisión con coordinadores primero. Una persona puede tener varias comisiones: se escriben separadas con ` / ` (ej. `Coro / Asesor`) y aparece en cada grupo.
  - **Excel completo**: ahora incluye también las hojas *Morrales* y *Comisiones*.
  - **Gafetes**.
- En **Previsualizar**, los botones de reparto quedan arriba y la lista ocupa el resto del espacio (ya no se esconden botones abajo). Cada servidor tiene su **comisión editable** en la misma fila (Enter para guardar).
- Pruebas: todas las pantallas y diálogos se revisan contra el código fuente real de Flet 0.86.5 (parámetros, íconos y colores que sí existen) y contra las reglas de diseño que producen el cuadro gris.

## 12. Novedades de la v2.1

**Directorio**
- 🎂 Tarjeta de cumpleaños del mes (con flechas para ver otros meses; resalta a quien cumple hoy).
- Campo **Sexo** (opcional) en el registro, la edición, la importación y las listas.
- **Importar Excel** (modo admin): descarga la plantilla, llénala y súbela (.xlsx o .csv). Antes de guardar muestra un resumen; omite a quien ya existe con el mismo nombre; los encuentristas se matriculan solos si su encuentro ya existe.
- Etiqueta **INACTIVO** y botón 📋 de historial de asistencia en cada ficha.

**Asistencia**
- Botón **Todos presentes** (marca a todos los que se ven en la lista; después solo desmarcas a los que faltaron).
- Los integrantes **inactivos** ya no salen en el pase de lista, el ranking ni los reportes de asistencia.
- **Promedio por corrillo** en el Ranking (también en el CSV exportado).
- 📋 **Historial por integrante**: puntaje, cómo se calcula por tipo de actividad y lista de asistencias y faltas (respeta el filtro de fechas del ranking).

**Encuentros**
- Pestaña 1: **renombrar y eliminar** encuentros (eliminar pide un segundo toque y revierte los colores que se habían sumado al historial).
- **Lista definitiva en Excel (.xlsx)**: hoja Resumen, hoja Servidores y una hoja por corrillo con sus colores, lista para imprimir.
- **Gafetes en PDF**: 8 por hoja carta, con el color y el santo del corrillo; todos, solo servidores o solo encuentristas.
- El reparto de encuentristas ahora, además de separar a las familias y dar el mismo número por color, **empareja edades y sexo** entre colores.

## 13. Correcciones de la v2.0

1. **Desplegables que no respondían:** en Flet 0.86 el `Dropdown` usa `on_select`; `on_change` se ignoraba. Afectaba al cambio de actividad en Asistencia, al selector de encuentro, al cambio manual de color en Previsualizar y a Casos Especiales.
2. **Rúbricas que se "reparaban" solas:** al iniciar, la app volvía a crear las rúbricas borradas o renombradas y volvía a meter los 6 porcentajes en todas (también en las personalizadas y especiales), con lo que la suma pasaba de 100%. Ahora solo se siembran en una base nueva, y la pantalla avisa si alguna rúbrica no suma 100%.
3. **Refresco entre pestañas:** los callbacks usaban `locals()` y nunca se ejecutaban.
4. **Exportar Asistencia** fallaba (`ValueError`, 7 columnas).
5. `shared.py`: alias roto `ft.FilledButtonfle`.
6. **Descargas en web y Android:** antes los archivos se escribían en el disco del servidor o en `/sdcard`. Ahora se entregan al usuario en cada plataforma.
7. **Respaldo en Windows** usaba `tkinter` (no existe en el `.exe` compilado).
8. **Editar** a alguien con Caso Especial le quitaba su rúbrica (la regresaba a Normal). Ahora se conserva, y se pueden editar todos los campos (teléfonos, tutor, dirección, fecha, activo).
9. **Cambio manual de color** sobrescribía el color de un encuentro anterior en el historial.
10. Repetir **"Distribuir"** duplicaba colores en el historial.
11. **Mensajes (SnackBar)** del login admin no aparecían (`page.snack_bar` ya no existe).
12. Las conexiones a SQLite no se cerraban (`with` solo hace commit). Ahora sí.
13. Confirmación antes de **Vaciar BD**, **Importar**, y eliminar integrantes, actividades o rúbricas.
14. Validación del archivo al **Importar** (que sea SQLite y del Sistema Arcoíris), con copia de seguridad previa.
15. Nuevo: lista de actividades con opción de eliminar, contador de presentes, botón "Quitar Caso Especial", y la versión web protegida con contraseña.

## Versión 2.5

- **Familias separadas:** hermanos y familiares nunca quedan en la misma figura ni en el mismo color (preencuentro, llegada y reparto automático).
- Aviso **«Hay familiares juntos»** con botón **«Separar familias»** en Preencuentro (también lo avisa «Combinar BD»).
- **Datos faltantes:** al encontrar a un chico ya registrado, su tarjeta pide lo que falta (fecha de nacimiento, sexo, teléfono, tutor y su teléfono) y lo guarda al darle figura o marcar su llegada.
- El registro rápido ahora también pide el sexo.
- **Salud y notas:** cada chico tiene «Salud: alergias, medicamentos, padecimientos» y «Notas u observaciones» (en la tarjeta del preencuentro/llegada, en el registro rápido y en «Editar integrante»). Salen en la hoja de cada corrillo del Excel y en el PDF **«Salud y notas»** por corrillo.
- **Revisión final** (Preencuentro › Día del encuentro, o Gestión Encuentros › 3): muestra cuántos hay por corrillo, mujeres/hombres, edad promedio y salud; marca los problemas (corrillos desequilibrados, familiares juntos, sexos o edades disparejos, inscritos sin color, datos faltantes) y propone los cambios mínimos para corregirlos. Puedes desmarcar los que no quieras antes de aplicarlos.
- **Combinar BD** ahora también completa las fichas: si otra mesa capturó la fecha, el sexo, teléfonos, salud o notas de un chico que ya existía, se copian a la principal.
- **Medicamentos** (pestaña nueva): se recibe lo que entrega el tutor (medicamento, dosis, vía, cada cuánto u horas fijas, primera toma, motivo, indicaciones, cantidad, quién entregó y quién recibió), se registra cada toma con hora y quién la dio, avisa en rojo cuando ya le toca a alguien y se marca la devolución al final. Imprime el **formato en blanco** (una hoja horizontal para 15 renglones: varios adolescentes, con firma del tutor y casillas de tomas), el **formato lleno** con lo capturado y el **control por corrillo**. «Combinar BD» también junta medicamentos y tomas de otras mesas.


## Permisos en la asistencia (v2.6)
- En *Pase de lista* cada integrante tiene una casilla **P** (permiso) junto al interruptor de asistencia; son excluyentes (con permiso no está presente).
- El ranking muestra **asistencias y permisos**; si hay empate, desempata quien tenga más permisos.
- Los exportes de asistencia y ranking incluyen la columna de permisos; el historial del integrante marca las actividades con permiso.
