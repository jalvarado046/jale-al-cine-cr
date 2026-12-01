"""Nova Cinemas: un solo endpoint (admin-ajax de WordPress sobre Vista) con todos los días."""
from __future__ import annotations

from .common import Cliente, detectar_especial, detectar_formato, detectar_idioma, fechas_validas, hhmm

NOMBRE = "Nova Cinemas"
URL = "https://www.novacinemas.cr/wp-admin/admin-ajax.php"

CINES = {
    "9999": ("Nova Avenida Escazú", "San José"),
    "9998": ("Nova Alajuela (Plaza Real)", "Alajuela"),
    "9996": ("Nova Curridabat", "San José"),
    "9995": ("Nova Limón", "Limón"),
    "9994": ("Nova Tamarindo", "Guanacaste"),
}


def scrape() -> dict:
    cli = Cliente()
    data = cli.json(URL, {"action": "cinema_api_get_all_cinema_data"})
    if not data or "filmSessions" not in data:
        raise RuntimeError("Respuesta de Nova sin filmSessions")
    validas = set(fechas_validas())

    cines, funciones = [], []
    for cid, (nombre, zona) in CINES.items():
        films = {f["ScheduledFilmId"]: f for f in data["scheduledFilms"].get(cid, [])}
        sesiones = data["filmSessions"].get(cid, [])
        if not films and not sesiones:
            continue
        cines.append({"id": f"nova-{cid}", "nombre": nombre, "cadena": "nova", "zona": zona,
                      "url": "https://www.novacinemas.cr/"})
        for s in sesiones:
            fecha = s["Showtime"][:10]
            if fecha not in validas:
                continue
            f = films.get(s["ScheduledFilmId"], {})
            attrs = " ".join(s.get("SessionAttributesNames") or [])
            funciones.append({
                "cine": f"nova-{cid}",
                "titulo": f.get("Title", "").strip(),
                "duracion": int(f["RunTime"]) if str(f.get("RunTime", "")).isdigit() else None,
                "fecha": fecha,
                "hora": hhmm(s["Showtime"]),
                "idioma": detectar_idioma(attrs),
                "formato": detectar_formato(attrs),
                "especial": detectar_especial(s.get("ScreenName")),
                "sala": (s.get("ScreenName") or "").strip(),
            })
    return {"cines": cines, "funciones": funciones, "solicitudes": cli.solicitudes}
