"""Cinemark Costa Rica (sitio Modyo + Vista).

La página carga window.billboard_app desde la API que usa su propio widget:
  GET https://api.cinemarkca.com/api/vista/data/billboard?cinema_id={tag}
(la ruta sale de resolvePath('billboard') en site-theme-*.js). Devuelve una lista por día,
cada película con movie_versions[] y sessions[] {day, hour, showtime}. No hace falta Playwright.
"""
from __future__ import annotations

import re

from .common import Cliente, detectar_especial, detectar_formato, detectar_idioma, fechas_validas, hhmm

NOMBRE = "Cinemark"
API = "https://api.cinemarkca.com/api/vista/data/billboard"

CINES = {
    "770": ("Cinemark Multiplaza Escazú", "San José"),
    "773": ("Cinemark Multiplaza Curridabat", "San José"),
    "2204": ("Cinemark CityMall Alajuela", "Alajuela"),
    "2210": ("Cinemark Oxígeno", "Heredia"),
}


def _formato_version(titulo_version: str) -> str:
    """'Hechizo (2D DOB -CR)' -> '2D DOB'"""
    m = re.search(r"\(([^()]*)\)\s*$", titulo_version or "")
    return (m.group(1) if m else "").replace("-CR", "").strip()


def scrape() -> dict:
    cli = Cliente(pausa=1.2, headers={
        "Origin": "https://www.cinemarkca.com",
        "Referer": "https://www.cinemarkca.com/costa-rica/",
    })
    validas = set(fechas_validas())
    cines, funciones, avisos = [], [], []

    for tag, (nombre, zona) in CINES.items():
        try:
            dias = cli.json(API, {"cinema_id": tag}) or []
        except Exception as e:
            avisos.append(f"{nombre}: {e}")
            continue
        cines.append({"id": f"cinemark-{tag}", "nombre": nombre, "cadena": "cinemark", "zona": zona,
                      "url": f"https://www.cinemarkca.com/costa-rica/?tag={tag}"})
        vistas = set()
        for dia in dias:
            for peli in dia.get("movies") or []:
                titulo = (peli.get("title") or "").strip()
                dur = peli.get("runtime")
                dur = int(dur) if str(dur or "").isdigit() else None
                for ver in peli.get("movie_versions") or []:
                    fmt = _formato_version(ver.get("title", ""))
                    for s in ver.get("sessions") or []:
                        sid = s.get("id") or (ver.get("id"), s.get("showtime"))
                        fecha = (s.get("showtime") or s.get("day") or "")[:10]
                        if sid in vistas or fecha not in validas:
                            continue
                        vistas.add(sid)
                        funciones.append({
                            "cine": f"cinemark-{tag}",
                            "titulo": titulo,
                            "duracion": dur,
                            "fecha": fecha,
                            "hora": hhmm(s.get("showtime") or s.get("hour")),
                            "idioma": detectar_idioma(fmt),
                            "formato": detectar_formato(fmt),
                            "especial": detectar_especial(fmt),
                            "sala": "",
                        })
    if not cines:
        raise RuntimeError("; ".join(avisos) or "Cinemark sin cines")
    return {"cines": cines, "funciones": funciones, "solicitudes": cli.solicitudes, "avisos": avisos}
