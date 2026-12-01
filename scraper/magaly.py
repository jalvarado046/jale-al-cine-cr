"""Cine Magaly (Barrio La California, San José). Dos salas: Sala Magaly y La Salita.

- Horarios: GET /loadShedule?date=YYYY-MM-DD  -> {"date", "html"} con una tabla de 7 días que
  empieza en la fecha pedida (filas = películas, columnas = días; cada hora es
  <a class="sala|salita"><span>04:30 PM</span></a>). Una sola solicitud cubre la semana.
- Duración e idioma: página /pelicula/{slug} ("95 Min", Formato "Subtitulada" / "Idioma Original").
"""
from __future__ import annotations

import datetime as dt
import html
import logging
import re

from .common import Cliente, ahora_cr, fechas_validas
from .titulos import clave

log = logging.getLogger("jale")

NOMBRE = "Cine Magaly"
BASE = "https://www.cinemagaly.com"
CINE_ID = "magaly-1"
SALAS = {"sala": "Sala Magaly", "salita": "La Salita"}

_FILA = re.compile(r"<tr>\s*<td[^>]*>(.*?)</td>(.*?)</tr>", re.S)
_CELDA = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
_HORA = re.compile(r'<a\s+href="([^"]*)"\s+class="(sala|salita)"[^>]*>\s*<span>\s*(\d{1,2}):(\d{2})\s*([AP]M)\s*</span>', re.S | re.I)


def _a24(h: str, m: str, ampm: str) -> str:
    h = int(h) % 12 + (12 if ampm.upper() == "PM" else 0)
    return f"{h:02d}:{m}"


def _slug(fila_html: str, titulo: str) -> str:
    m = re.search(r"/(?:seleccionar|pelicula)/([a-z0-9-]+?)(?:-\d+)?\"", fila_html)
    if m and "/pelicula/" in m.group(0):
        return m.group(1)
    m = re.search(r"/seleccionar/([a-z0-9-]+)-\d+\"", fila_html)
    return m.group(1) if m else clave(titulo).replace(" ", "-")


def _detalle(cli: Cliente, slug: str) -> tuple[int | None, str | None]:
    try:
        t = cli.get(f"{BASE}/pelicula/{slug}").text
    except Exception as e:
        log.warning("  Magaly: sin detalle de %s (%s)", slug, e)
        return None, None
    dur = re.search(r">\s*(\d{2,3})\s*Min\s*<", t)
    fmt = re.search(r"Formato</h4>\s*<p[^>]*>\s*([^<]+?)\s*</p>", t)
    f = (fmt.group(1) if fmt else "").lower()
    idioma = "sub" if "subtitul" in f else "dob" if "doblad" in f else "esp" if "original" in f or "espa" in f else None
    return (int(dur.group(1)) if dur else None), idioma


def scrape() -> dict:
    # Sin este encabezado loadShedule responde la página HTML en vez del JSON (lo manda su shedule.js).
    cli = Cliente(headers={"X-Requested-With": "XMLHttpRequest"})
    validas = set(fechas_validas())
    hoy = ahora_cr().date()
    datos = cli.json(f"{BASE}/loadShedule", {"date": hoy.isoformat()})
    if not datos or "html" not in datos:
        raise RuntimeError("loadShedule sin tabla")
    inicio = dt.date.fromisoformat(str(datos.get("date") or hoy.isoformat())[:10])
    tabla = datos["html"]

    funciones, detalles = [], {}
    for titulo_html, resto in _FILA.findall(tabla):
        titulo = html.unescape(re.sub(r"<[^>]+>", "", titulo_html)).strip()
        if not titulo:
            continue
        slug = _slug(resto, titulo)
        if slug not in detalles:
            detalles[slug] = _detalle(cli, slug)
        duracion, idioma = detalles[slug]
        for i, celda in enumerate(_CELDA.findall(resto)):
            fecha = (inicio + dt.timedelta(days=i)).isoformat()
            if fecha not in validas:
                continue
            for _href, sala, h, m, ampm in _HORA.findall(celda):
                funciones.append({
                    "cine": CINE_ID, "titulo": titulo, "duracion": duracion, "fecha": fecha,
                    "hora": _a24(h, m, ampm), "idioma": idioma, "formato": "2D", "especial": None,
                    "sala": SALAS[sala.lower()],
                })
    cines = [{"id": CINE_ID, "nombre": "Cine Magaly", "cadena": "magaly", "zona": "San José", "url": BASE + "/"}]
    return {"cines": cines, "funciones": funciones, "solicitudes": cli.solicitudes}
