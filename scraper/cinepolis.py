"""Cinépolis Costa Rica.

- Películas y cines: /wp-json/mapi/v1/sites-data
- Funciones de HOY: HTML de /movie/{slug}/ (<input data-site data-format data-room data-show-date ...>)
- Funciones de OTROS DÍAS: /wp-json/cw/v1/movie/events-options?events_date=YYYY-MM-DD&current_edi={id}
  (es lo que llama la página al tocar una fecha; devuelve el mismo HTML de horarios).
  El `current_edi` sale del <input name="field-reservation-edi"> de la página y las fechas
  disponibles del atributo data-dates="2026-11-29|2026-11-30|...".
"""
from __future__ import annotations

import html
import logging
import re

from .common import Cliente, detectar_especial, detectar_formato, detectar_idioma, fechas_validas, hhmm

log = logging.getLogger("jale")

NOMBRE = "Cinépolis"
BASE = "https://cinepolis.co.cr"

CINES = {
    1621: ("Cinépolis Paseo Metrópoli", "Cartago", "cinepolis-paseo-metropoli"),
    1622: ("Cinépolis Multicentro Desamparados", "San José", "cinepolis-multicentro"),
    1623: ("Cinépolis Paseo de las Flores", "Heredia", "cinepolis-paseo-de-las-flores"),
    1624: ("Cinépolis Terrazas Lindora VIP", "San José", "cinepolis-terrazas-lindora-vip"),
    1625: ("Cinépolis Lincoln", "San José", "cinepolis-lincoln"),
    1626: ("Cinépolis Lincoln VIP", "San José", "cinepolis-lincoln-vip"),
    1627: ("Cinépolis TerraMall", "Cartago", "cinepolis-terramall"),
    1628: ("Cinépolis TerraMall VIP", "Cartago", "cinepolis-terramall-vip"),
}

_INPUT = re.compile(r"<input\b[^>]*\bdata-show-time\b[^>]*>", re.S)
_ATTR = re.compile(r'(data-[a-z-]+)="([^"]*)"')


def _funciones_de_html(texto: str, titulo: str, duracion, validas: set[str]) -> list[dict]:
    out = []
    for tag in _INPUT.findall(texto):
        a = {k: html.unescape(v) for k, v in _ATTR.findall(tag)}
        try:
            site = int(a.get("data-site", "0"))
        except ValueError:
            continue
        fecha = a.get("data-show-date", "")
        if site not in CINES or fecha not in validas:
            continue
        fmt, sala = a.get("data-format", ""), a.get("data-room", "")
        out.append({
            "cine": f"cinepolis-{site}",
            "titulo": titulo,
            "duracion": duracion,
            "fecha": fecha,
            "hora": hhmm(a.get("data-show-time", "")),
            # Cinépolis marca DOB / SUBTITLE; sin marca = película hablada en español
            "idioma": detectar_idioma(fmt) or "esp",
            "formato": detectar_formato(fmt),
            "especial": detectar_especial(fmt, sala),
            "sala": sala.strip(),
        })
    return out


def scrape() -> dict:
    cli = Cliente()
    meta = cli.json(f"{BASE}/wp-json/mapi/v1/sites-data")
    if not meta or "movies" not in meta:
        raise RuntimeError("sites-data sin películas")
    validas = set(fechas_validas())
    hoy = min(validas)
    funciones, avisos = [], []

    for m in meta["movies"]:
        slug, titulo, duracion = m.get("slug"), (m.get("webName") or "").strip(), m.get("length")
        if not slug:
            continue
        try:
            pagina = cli.get(f"{BASE}/movie/{slug}/").text
        except Exception as e:
            avisos.append(f"{titulo}: {e}")
            continue
        funciones += _funciones_de_html(pagina, titulo, duracion, validas)

        edi = re.search(r'name="field-reservation-edi"\s+value="(\d+)"', pagina)
        fechas = re.search(r'data-dates="([^"]*)"', pagina)
        if not edi or not fechas:
            continue
        for fecha in sorted(set(fechas.group(1).split("|")) & validas):
            if fecha == hoy:
                continue  # ya vino en la página
            try:
                r = cli.get(f"{BASE}/wp-json/cw/v1/movie/events-options", {
                    "cinema": "", "events_date": fecha, "current_edi": edi.group(1),
                    "view_options": "", "page_experience": "", "post_type": "movie", "is_test": "",
                })
                cuerpo = r.json()
                if isinstance(cuerpo, dict):  # por si algún día lo envuelven
                    cuerpo = cuerpo.get("events") or cuerpo.get("data") or ""
                funciones += _funciones_de_html(str(cuerpo), titulo, duracion, validas)
            except Exception as e:
                avisos.append(f"{titulo}/{fecha}: {e}")

    con_funciones = {f["cine"] for f in funciones}
    cines = [{"id": f"cinepolis-{cid}", "nombre": n, "cadena": "cinepolis", "zona": z,
              "url": f"{BASE}/cinema/{slug}/"}
             for cid, (n, z, slug) in CINES.items() if f"cinepolis-{cid}" in con_funciones]
    if not funciones:
        raise RuntimeError("Cinépolis sin funciones: " + "; ".join(avisos[:3]))
    for e in avisos:
        log.warning("  Cinépolis parcial: %s", e)
    return {"cines": cines, "funciones": funciones, "solicitudes": cli.solicitudes, "avisos": avisos}
