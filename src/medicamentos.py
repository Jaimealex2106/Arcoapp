"""Medicamentos del encuentro: recepción (lo que entrega el tutor), tomas y devolución."""
from datetime import datetime, timedelta

import logic
from logic import conectar_bd

FRECUENCIAS = [
    ("Cada 4 horas", 4), ("Cada 6 horas", 6), ("Cada 8 horas", 8), ("Cada 12 horas", 12),
    ("Una vez al día", 24), ("Horario fijo (ver horas)", None), ("Solo si lo necesita", None),
]
HORAS_DE = dict(FRECUENCIAS)
VIAS = ["Oral (pastilla/jarabe)", "Inhalada", "Gotas", "Tópica (pomada)", "Inyectable", "Otra"]
CAMPOS = ["medicamento", "dosis", "via", "frecuencia", "cada_horas", "horario", "primera_toma", "motivo",
          "indicaciones", "cantidad", "entrego", "recibio"]
FMT = "%Y-%m-%d %H:%M"
ZONA = "America/Mexico_City"   # en Render el servidor está en hora UTC


def _ahora_dt():
    """Hora local de México (si el sistema tiene zonas horarias); si no, la hora de la computadora."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(ZONA)).replace(tzinfo=None)
    except Exception:
        return datetime.now()


def ahora():
    return _ahora_dt().strftime(FMT)


def leer_hora(texto):
    """'8:30', '08:30', '20:00' (hoy) o 'AAAA-MM-DD HH:MM' → texto AAAA-MM-DD HH:MM, o '' si no se entiende."""
    t = (texto or "").strip().lower().replace(".", ":").replace("hrs", "").replace("h", "").strip()
    if not t:
        return ""
    for fmt in (FMT, "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(t, fmt).strftime(FMT)
        except ValueError:
            pass
    try:
        if ":" in t:
            h, m = t.split(":", 1)
        else:
            h, m = t, "0"
        h, m = int(h), int(m[:2] or 0)
        if 0 <= h < 24 and 0 <= m < 60:
            return _ahora_dt().replace(hour=h, minute=m, second=0, microsecond=0).strftime(FMT)
    except ValueError:
        pass
    return ""


def personas_del_encuentro(retiro, texto, limite=10):
    """Encuentristas y servidores del encuentro que coinciden: [(id, nombre, tipo, color, salud)]."""
    q = logic._normalizar_nombre(texto)
    if len(q) < 2:
        return []
    with conectar_bd() as conn:
        filas = conn.execute("""
            SELECT m.id_unico, m.nombre_completo, p.tipo_participacion,
                   COALESCE(NULLIF(p.corillo_asignado, ''), 'Por Asignar'), COALESCE(m.salud, '')
            FROM participaciones p JOIN miembros m ON m.id_unico = p.miembro_id
            WHERE p.retiro_numero = ?
        """, (retiro,)).fetchall()
    palabras = q.split()
    res = [f for f in filas if all(p in logic._normalizar_nombre(f[1]) for p in palabras) or q in f[0].lower()]
    res.sort(key=lambda f: (f[2] != "Encuentrista", logic._normalizar_nombre(f[1])))
    return res[:limite]


def registrar(retiro, miembro_id, **datos):
    """Guarda un medicamento recibido. Devuelve (ok, mensaje, id)."""
    if not (datos.get("medicamento") or "").strip():
        return False, "Escribe el nombre del medicamento.", None
    valores = {c: (datos.get(c) or "") for c in CAMPOS}
    valores["cada_horas"] = HORAS_DE.get(valores["frecuencia"])
    valores["primera_toma"] = leer_hora(valores["primera_toma"])
    with conectar_bd() as conn:
        cur = conn.execute(
            f"INSERT INTO medicamentos (retiro_numero, miembro_id, fecha_recepcion, {', '.join(CAMPOS)}) "
            f"VALUES (?, ?, ?, {', '.join('?' for _ in CAMPOS)})",
            (retiro, miembro_id, ahora(), *[valores[c] for c in CAMPOS]))
        return True, "Medicamento registrado.", cur.lastrowid


def actualizar(med_id, **datos):
    valores = {c: datos[c] for c in CAMPOS if c in datos}
    if "frecuencia" in valores:
        valores["cada_horas"] = HORAS_DE.get(valores["frecuencia"])
    if "primera_toma" in valores:
        valores["primera_toma"] = leer_hora(valores["primera_toma"])
    if valores:
        with conectar_bd() as conn:
            conn.execute(f"UPDATE medicamentos SET {', '.join(k + ' = ?' for k in valores)} WHERE id = ?",
                         (*valores.values(), med_id))


def eliminar(med_id):
    with conectar_bd() as conn:
        conn.execute("DELETE FROM tomas_medicamento WHERE medicamento_id = ?", (med_id,))
        conn.execute("DELETE FROM medicamentos WHERE id = ?", (med_id,))


def dar_toma(med_id, dio="", cuando=None):
    cuando = leer_hora(cuando) if cuando else ahora()
    with conectar_bd() as conn:
        conn.execute("INSERT INTO tomas_medicamento (medicamento_id, fecha_hora, dio) VALUES (?, ?, ?)",
                     (med_id, cuando, (dio or "").strip()))
    return cuando


def deshacer_toma(med_id):
    with conectar_bd() as conn:
        fila = conn.execute("SELECT id FROM tomas_medicamento WHERE medicamento_id = ? ORDER BY fecha_hora DESC, id DESC "
                            "LIMIT 1", (med_id,)).fetchone()
        if fila:
            conn.execute("DELETE FROM tomas_medicamento WHERE id = ?", (fila[0],))
    return bool(fila)


def marcar_devuelto(med_id, devuelto=True):
    with conectar_bd() as conn:
        conn.execute("UPDATE medicamentos SET devuelto = ?, fecha_devolucion = ? WHERE id = ?",
                     (1 if devuelto else 0, ahora() if devuelto else "", med_id))


def _proxima(med, tomas):
    """datetime de la próxima toma, o None (solo si lo necesita / horario fijo sin horas / devuelto)."""
    if med["devuelto"]:
        return None
    horas = med["cada_horas"]
    if horas:
        if tomas:
            return datetime.strptime(tomas[-1][0], FMT) + timedelta(hours=float(horas))
        return datetime.strptime(med["primera_toma"], FMT) if med["primera_toma"] else None
    if med["frecuencia"].startswith("Horario fijo"):
        # Horas escritas en 'horario' (ej. "8:00, 14:00 y 20:00"): la siguiente que aún no se ha dado
        import re
        horas_fijas = sorted({(int(h), int(m or 0)) for h, m in re.findall(r"(\d{1,2})(?::(\d{2}))?", med["horario"] or "")
                              if int(h) < 24})
        if not horas_fijas:
            return None
        ultima = datetime.strptime(tomas[-1][0], FMT) if tomas else None
        base = _ahora_dt().replace(second=0, microsecond=0)
        for dias in range(0, 4):
            dia = (base + timedelta(days=dias)).date()
            for h, m in horas_fijas:
                momento = datetime(dia.year, dia.month, dia.day, h, m)
                # La toma cuenta como dada si se registró a menos de 90 min de esa hora
                if ultima and abs((ultima - momento).total_seconds()) <= 90 * 60:
                    continue
                if momento >= base - timedelta(hours=2) and (not ultima or momento > ultima):
                    return momento
        return None
    return None


def lista(retiro):
    """Medicamentos del encuentro con su estado: [dict]. Ordenados por color y nombre."""
    with conectar_bd() as conn:
        filas = conn.execute("""
            SELECT md.id, md.miembro_id, m.nombre_completo, COALESCE(p.tipo_participacion, ''),
                   COALESCE(NULLIF(p.corillo_asignado, ''), 'Por Asignar'), COALESCE(m.salud, ''),
                   md.medicamento, md.dosis, md.via, md.frecuencia, md.cada_horas, md.horario, md.primera_toma,
                   md.motivo, md.indicaciones, md.cantidad, md.entrego, md.recibio, md.fecha_recepcion,
                   md.devuelto, md.fecha_devolucion, COALESCE(m.tutor, ''), COALESCE(m.telefono_tutor, ''),
                   COALESCE(m.telefono_emergencia, ''), m.fecha_nacimiento, m.edad
            FROM medicamentos md JOIN miembros m ON m.id_unico = md.miembro_id
            LEFT JOIN participaciones p ON p.miembro_id = md.miembro_id AND p.retiro_numero = md.retiro_numero
            WHERE md.retiro_numero = ?
        """, (retiro,)).fetchall()
        tomas = {}
        for mid, fh, dio in conn.execute("""
            SELECT t.medicamento_id, t.fecha_hora, t.dio FROM tomas_medicamento t
            JOIN medicamentos md ON md.id = t.medicamento_id WHERE md.retiro_numero = ? ORDER BY t.fecha_hora
        """, (retiro,)):
            tomas.setdefault(mid, []).append((fh, dio))
    claves = ["id", "miembro_id", "nombre", "tipo", "color", "salud", "medicamento", "dosis", "via", "frecuencia",
              "cada_horas", "horario", "primera_toma", "motivo", "indicaciones", "cantidad", "entrego", "recibio",
              "fecha_recepcion", "devuelto", "fecha_devolucion", "tutor", "tel_tutor", "tel_emergencia",
              "fecha_nacimiento", "edad"]
    ahora_dt = _ahora_dt()
    res = []
    for f in filas:
        d = dict(zip(claves, f))
        d = {k: ("" if v is None and k not in ("cada_horas", "edad") else v) for k, v in d.items()}
        d["edad"] = logic.edad_de(d["fecha_nacimiento"], d["edad"])
        d["tomas"] = tomas.get(d["id"], [])
        d["proxima"] = _proxima(d, d["tomas"])
        if d["devuelto"]:
            d["estado"] = "devuelto"
        elif d["proxima"] is None:
            d["estado"] = "si_necesita" if d["frecuencia"] == "Solo si lo necesita" else "sin_hora"
        elif d["proxima"] <= ahora_dt:
            d["estado"] = "toca"
        elif d["proxima"] <= ahora_dt + timedelta(minutes=30):
            d["estado"] = "pronto"
        else:
            d["estado"] = "ok"
        res.append(d)
    orden = {c: i for i, c in enumerate(logic.COLORES)}
    res.sort(key=lambda d: (orden.get(d["color"], 99), logic._normalizar_nombre(d["nombre"]), d["medicamento"]))
    return res


def proximas(retiro):
    """Medicamentos con hora de toma (no devueltos), de la más urgente a la menos."""
    con_hora = [d for d in lista(retiro) if d["proxima"] is not None]
    return sorted(con_hora, key=lambda d: d["proxima"])


def texto_hora(dt):
    """'hoy 20:00', 'mañana 08:00' o '12/12 08:00'."""
    if not dt:
        return "—"
    hoy = _ahora_dt().date()
    if dt.date() == hoy:
        return f"hoy {dt:%H:%M}"
    if dt.date() == hoy + timedelta(days=1):
        return f"mañana {dt:%H:%M}"
    if dt.date() == hoy - timedelta(days=1):
        return f"ayer {dt:%H:%M}"
    return f"{dt:%d/%m %H:%M}"


def texto_frecuencia(m):
    """'Cada 8 horas', 'A las 9:00 y 21:00', 'Solo si lo necesita' (+ horas anotadas)."""
    frec, horas = m.get("frecuencia") or "", (m.get("horario") or "").strip()
    if frec.startswith("Horario fijo"):
        return f"A las {horas}" if horas else "Horario fijo"
    return frec + (f" ({horas})" if horas else "")


def texto_toma(fh):
    try:
        return texto_hora(datetime.strptime(fh, FMT))
    except ValueError:
        return fh
