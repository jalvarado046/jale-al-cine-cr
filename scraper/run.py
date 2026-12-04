"""Orquestador: corre cada cadena aislada, guarda sus últimos datos buenos y arma data/cartelera.json.

Uso:
    python -m scraper.run                 # todas las cadenas
    python -m scraper.run nova ccm        # solo algunas (las demás usan su último dato bueno)
    python -m scraper.run --solo-unir     # no consulta sitios, solo vuelve a generar el JSON
    python -m scraper.run nova --muestra  # imprime una muestra de lo obtenido
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
import traceback
from collections import Counter
from pathlib import Path

from . import ccm, cinemark, cinepolis, magaly, nova
from .common import PREMIUM, ahora_cr
from .titulos import PRIORIDAD, Normalizador, slug

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"
CADENAS_DIR = DATA / "cadenas"
ESTADO = CADENAS_DIR / "_estado.json"

MODULOS = {"nova": nova, "ccm": ccm, "cinepolis": cinepolis, "cinemark": cinemark, "magaly": magaly}

log = logging.getLogger("jale")


def _leer(p: Path, defecto):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def _escribir(p: Path, obj, compacto=False):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    texto = json.dumps(obj, ensure_ascii=False, separators=(",", ":")) if compacto \
        else json.dumps(obj, ensure_ascii=False, indent=2)
    tmp.write_text(texto + "\n", encoding="utf-8")
    tmp.replace(p)


def _gh(nivel: str, msg: str):
    """Anotación visible en el resumen de GitHub Actions."""
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::{nivel}::{msg}")


def correr_cadena(nombre: str, muestra: bool = False) -> bool:
    mod = MODULOS[nombre]
    estado = _leer(ESTADO, {})
    e = estado.setdefault(nombre, {})
    e["nombre"] = mod.NOMBRE
    e["ultimo_intento"] = ahora_cr().isoformat(timespec="seconds")
    t0 = time.monotonic()
    log.info("▶ %s ...", mod.NOMBRE)
    try:
        r = mod.scrape()
        if not r["funciones"]:
            raise RuntimeError("0 funciones (¿cambió el sitio?)")
        _escribir(CADENAS_DIR / f"{nombre}.json", {
            "cadena": nombre, "actualizado": e["ultimo_intento"],
            "cines": r["cines"], "funciones": r["funciones"],
        }, compacto=True)
        e.update(ok=True, error=None, actualizado=e["ultimo_intento"],
                 avisos=r.get("avisos", [])[:10], solicitudes=r.get("solicitudes"))
        log.info("  ✔ %d cines, %d funciones, %d solicitudes, %.0fs", len(r["cines"]),
                 len(r["funciones"]), r.get("solicitudes", 0), time.monotonic() - t0)
        if muestra:
            _mostrar_muestra(nombre, r)
        ok = True
    except Exception as ex:  # el fallo de una cadena no rompe las demás
        e.update(ok=False, error=str(ex)[:300])
        log.error("  ✘ %s falló: %s", mod.NOMBRE, ex)
        log.debug(traceback.format_exc())
        _gh("warning", f"{mod.NOMBRE} falló; se conservan sus datos de {e.get('actualizado', 'nunca')}: {ex}")
        ok = False
    _escribir(ESTADO, estado)
    return ok


def _mostrar_muestra(nombre: str, r: dict):
    f = r["funciones"]
    print(f"\n=== Muestra {nombre} ===")
    print("Cines:", ", ".join(f"{c['nombre']} [{c['zona']}]" for c in r["cines"]))
    print("Fechas:", dict(sorted(Counter(x["fecha"] for x in f).items())))
    print("Títulos:", sorted({x["titulo"] for x in f}))
    print("Idiomas:", dict(Counter(x["idioma"] for x in f)), " Formatos:", dict(Counter(x["formato"] for x in f)),
          " Especiales:", dict(Counter(x["especial"] for x in f if x["especial"])))
    for x in sorted(f, key=lambda x: (x["fecha"], x["cine"], x["hora"]))[:6]:
        print("  ", json.dumps(x, ensure_ascii=False))
    print()


def unir() -> dict:
    estado = _leer(ESTADO, {})
    hoy = ahora_cr().date().isoformat()
    cines, crudas = {}, []
    cadenas = {}
    for nombre, mod in MODULOS.items():
        datos = _leer(CADENAS_DIR / f"{nombre}.json", None)
        e = estado.get(nombre, {})
        fechas = []
        if datos:
            for c in datos["cines"]:
                cines[c["id"]] = c
            for fn in datos["funciones"]:
                if fn["fecha"] >= hoy:
                    crudas.append((nombre, fn))
            fechas = sorted({fn["fecha"] for _, fn in crudas if _ == nombre})
        cadenas[nombre] = {
            "nombre": mod.NOMBRE,
            "ok": bool(e.get("ok")) and datos is not None,
            "actualizado": datos["actualizado"] if datos else None,
            "ultimo_intento": e.get("ultimo_intento"),
            "error": e.get("error"),
            "fechas": fechas,
        }

    norm = Normalizador()
    # una duración por (cadena, título): sirve de desempate al comparar títulos parecidos
    durs: dict[tuple[str, str], int | None] = {}
    for cad, fn in crudas:
        if durs.get((cad, fn["titulo"])) is None:
            durs[(cad, fn["titulo"])] = fn.get("duracion")
    mapa = norm.resolver(sorted(((c, t, d) for (c, t), d in durs.items()), key=lambda x: (x[0], x[1])))

    peliculas: dict[str, dict] = {}
    funciones, vistas = [], set()
    for cad, fn in sorted(crudas, key=lambda x: PRIORIDAD.index(x[0])):
        titulo = mapa[(cad, fn["titulo"])]
        pid = slug(titulo)
        p = peliculas.setdefault(pid, {"id": pid, "titulo": titulo, "duracion": None, "cadenas": [],
                                       "marcas": sorted(norm.marcas.get(titulo, ()))})
        if p["duracion"] is None and fn.get("duracion"):
            p["duracion"] = int(fn["duracion"])
        if cad not in p["cadenas"]:
            p["cadenas"].append(cad)
        k = (fn["cine"], pid, fn["fecha"], fn["hora"], fn["idioma"], fn["formato"], fn["especial"])
        if k in vistas:
            continue
        vistas.add(k)
        funciones.append({"cine": fn["cine"], "pelicula": pid, "fecha": fn["fecha"], "hora": fn["hora"],
                          "idioma": fn["idioma"], "formato": fn["formato"], "especial": fn["especial"],
                          "sala": fn.get("sala") or ""})
    funciones.sort(key=lambda f: (f["fecha"], f["hora"], f["cine"]))

    salida = {
        "generado": ahora_cr().isoformat(timespec="seconds"),
        "zona_horaria": "America/Costa_Rica",
        "salas_premium": sorted(PREMIUM),
        "cadenas": cadenas,
        "cines": sorted(cines.values(), key=lambda c: (c["zona"], c["nombre"])),
        "peliculas": sorted(peliculas.values(), key=lambda p: p["titulo"].lower()),
        "funciones": funciones,
    }
    _escribir(DATA / "cartelera.json", salida, compacto=True)

    nuevos = sorted(norm.nuevos.values(), key=lambda x: x["titulo_crudo"])
    _escribir(DATA / "titulos_nuevos.json", {
        "_ayuda": "Títulos que no están en scraper/alias.json. 'igual' / 'igual sin marcas' = mismo título "
                  "(quitando RE, reestreno, Ext...), no hace falta hacer nada. 'aproximado' y 'aproximado por "
                  "duración' = se unió por parecido: revisá que esté bien. 'nuevo' = quedó como película aparte; "
                  "si es la misma que otra, agregalo a alias.json (o la palabra en inglés a '_palabras').",
        "titulos": nuevos})
    for n in nuevos:
        if n["tipo"].startswith("igual"):
            continue
        msg = f"Título sin alias [{n['cadena']}] '{n['titulo_crudo']}' → {n['tipo']}: '{n['asignado_a']}'"
        log.warning("  %s", msg)
        _gh("notice", msg)
    log.info("✔ cartelera.json: %d cines, %d películas, %d funciones",
             len(salida["cines"]), len(salida["peliculas"]), len(funciones))
    return salida


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cadenas", nargs="*", default=[], help=" | ".join(MODULOS))
    ap.add_argument("--solo-unir", action="store_true")
    ap.add_argument("--muestra", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    malas = [c for c in a.cadenas if c not in MODULOS]
    if malas:
        ap.error(f"cadena desconocida: {malas}; opciones: {list(MODULOS)}")
    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.INFO, format="%(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    resultados = {}
    if not a.solo_unir:
        for nombre in a.cadenas or MODULOS:
            resultados[nombre] = correr_cadena(nombre, a.muestra)
    salida = unir()
    if not salida["funciones"]:
        log.error("No hay ninguna función: ni datos nuevos ni anteriores.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
