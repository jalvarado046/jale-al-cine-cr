"""Normalización de títulos entre cadenas: tabla de alias editable + coincidencia aproximada.

La tabla vive en scraper/alias.json:
    { "Título canónico": ["variante 1", "variante 2", ...], ... }
Las variantes se comparan sin tildes, sin mayúsculas y sin signos, así que basta con
escribirlas como aparecen en el sitio de la cadena.
"""
from __future__ import annotations

import difflib
import json
import re
import unicodedata
from pathlib import Path

ALIAS_PATH = Path(__file__).with_name("alias.json")

# Prioridad para elegir el título "bonito" cuando no hay alias: Cinépolis escribe bien los
# títulos en español; Nova los pone en MAYÚSCULAS; Cinemark los abrevia.
PRIORIDAD = ["cinepolis", "ccm", "nova", "cinemark", "magaly"]

_RUIDO = re.compile(r"\b(ifv|preventa|pre venta|estreno|-cr)\b")
_MINUSCULAS = {"a", "al", "de", "del", "el", "en", "la", "las", "los", "y", "o", "un", "una", "con", "por", "para"}


def clave(titulo: str) -> str:
    t = unicodedata.normalize("NFKD", titulo or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\(.*?\)", " ", t)          # "(2D DOB -CR)"
    t = _RUIDO.sub(" ", t)
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def slug(titulo: str) -> str:
    return clave(titulo).replace(" ", "-")[:60] or "sin-titulo"


def bonito(titulo: str) -> str:
    """Si viene TODO EN MAYÚSCULAS lo pasa a tipo oración conservando siglas cortas."""
    if titulo != titulo.upper():
        return titulo.strip()
    palabras = titulo.strip().lower().split()
    out = []
    for i, p in enumerate(palabras):
        out.append(p if (i > 0 and p in _MINUSCULAS) else p[:1].upper() + p[1:])
    return " ".join(out)


class Normalizador:
    def __init__(self, path: Path = ALIAS_PATH):
        self.path = path
        datos = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.alias: dict[str, str] = {}
        for canonico, variantes in datos.items():
            if canonico.startswith("_"):
                continue
            for v in [canonico, *variantes]:
                self.alias[clave(v)] = canonico
        self.nuevos: dict[str, dict] = {}   # títulos sin alias -> info para el aviso

    def _aproximado(self, k: str, candidatos: dict[str, str]) -> str | None:
        if not k:
            return None
        mejor, puntaje = None, 0.0
        for ck, canon in candidatos.items():
            r = difflib.SequenceMatcher(None, k, ck).ratio()
            # "hechizo" vs "hechizo bienvenidos a hexe": una es prefijo de palabra completa de la otra
            corto, largo = sorted((k, ck), key=len)
            if len(corto) >= 6 and (largo.startswith(corto + " ") or largo.endswith(" " + corto)):
                r = max(r, 0.9)
            if r > puntaje:
                mejor, puntaje = canon, r
        return mejor if puntaje >= 0.84 else None

    def resolver(self, crudos: list[tuple[str, str]]) -> dict[tuple[str, str], str]:
        """crudos = [(cadena, titulo_crudo)] -> {(cadena, crudo): titulo_canonico}"""
        res: dict[tuple[str, str], str] = {}
        pendientes = []
        for cadena, t in crudos:
            canon = self.alias.get(clave(t))
            if canon:
                res[(cadena, t)] = canon
            else:
                pendientes.append((cadena, t))

        # Los que no tienen alias: primero contra los canónicos conocidos, luego entre ellos
        # (en orden de prioridad de cadena, así el primero que aparece define el título).
        pendientes.sort(key=lambda x: PRIORIDAD.index(x[0]) if x[0] in PRIORIDAD else 99)
        conocidos = {clave(c): c for c in set(self.alias.values())}
        for cadena, t in pendientes:
            k = clave(t)
            canon = self._aproximado(k, conocidos)
            if canon is None:
                canon = bonito(re.sub(r"\s*\(.*?\)\s*$", "", t))
                conocidos[k] = canon
            res[(cadena, t)] = canon
            self.nuevos.setdefault(t, {"cadena": cadena, "titulo_crudo": t, "asignado_a": canon,
                                       "tipo": "aproximado" if clave(canon) != k else "nuevo"})
        return res
