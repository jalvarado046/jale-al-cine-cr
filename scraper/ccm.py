"""CCM Cinemas. Por complejo: lista de películas -> fechas disponibles -> funciones por fecha.
Solo se piden las fechas dentro de DIAS_ADELANTE, para no hacer más solicitudes de la cuenta."""
from __future__ import annotations

import logging

from .common import Cliente, detectar_especial, detectar_formato, fechas_validas, hhmm

log = logging.getLogger("jale")

NOMBRE = "CCM Cinemas"
BASE = "https://www.ccmcinemas.com"

CINES = {
    401: ("CCM Plaza Mayor (Rohrmoser)", "San José"),
    402: ("CCM San Ramón", "Alajuela"),
    403: ("CCM San Carlos", "Zona norte"),
}


def _idioma(funcion: dict, idioma_grupo: str) -> str:
    if funcion.get("subtitulada"):
        return "sub"
    if funcion.get("doblada"):
        return "dob"
    # sin doblar ni subtitular y en español -> película hablada en español
    return "esp" if "espa" in (idioma_grupo or "").lower() else "sub"


def scrape() -> dict:
    cli = Cliente()
    validas = set(fechas_validas())
    cines, funciones, errores = [], [], []

    for cid, (nombre, zona) in CINES.items():
        try:
            pelis = cli.json(f"{BASE}/Funciones/GetPeliculasPorComplejo", {"codComplejo": cid}) or []
        except Exception as e:  # un complejo caído no tumba a los otros
            errores.append(f"{nombre}: {e}")
            continue
        cines.append({"id": f"ccm-{cid}", "nombre": nombre, "cadena": "ccm", "zona": zona,
                      "url": f"{BASE}/cartelera/cartelera"})
        vistas = set()
        for p in pelis:
            info = p.get("cachePeliculas") or {}
            cod = info.get("codPelicula") or p.get("codPelicula")
            if not cod or cod in vistas:
                continue
            vistas.add(cod)
            titulo = (info.get("titulo") or "").strip()
            duracion = info.get("duracion")
            try:
                fechas = cli.json(f"{BASE}/Peliculas/GetFechasDisponibles",
                                  {"codComplejo": cid, "codPelicula": cod}) or []
            except Exception as e:
                errores.append(f"{nombre}/{titulo}: {e}")
                continue
            for fecha in sorted({f[:10] for f in fechas} & validas):
                try:
                    grupos = cli.json(f"{BASE}/Peliculas/GetCacheFuncionesComplejoPeliculaFecha",
                                      {"complejoId": cid, "codPelicula": cod, "fecha": fecha}) or []
                except Exception as e:
                    errores.append(f"{nombre}/{titulo}/{fecha}: {e}")
                    continue
                for g in grupos:
                    tecno = g.get("tecnologiaNombre") or ""
                    for f in g.get("funciones") or []:
                        tipo_sala = f.get("nomTipoSala") or ""
                        funciones.append({
                            "cine": f"ccm-{cid}",
                            "titulo": titulo,
                            "duracion": duracion,
                            "fecha": fecha,
                            # horaComienzoOriginal = hora real; la "Ajustada" suma la tolerancia
                            "hora": hhmm(f["horaComienzoOriginal"]),
                            "idioma": _idioma(f, g.get("idioma")),
                            "formato": detectar_formato(tecno),
                            "especial": detectar_especial(tecno, tipo_sala if tipo_sala != "Normal" else ""),
                            "sala": f"Sala {f.get('codSala')}" + (f" {tipo_sala}" if tipo_sala not in ("", "Normal") else ""),
                        })
    if not cines:
        raise RuntimeError("; ".join(errores) or "CCM sin complejos")
    for e in errores:
        log.warning("  CCM parcial: %s", e)
    return {"cines": cines, "funciones": funciones, "solicitudes": cli.solicitudes, "avisos": errores}
