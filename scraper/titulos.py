"""Normalización de títulos entre cadenas.

Cada cadena escribe distinto la misma película: "RE-ESTRENO DUNE 1", "Duna Parte Uno RE",
"RE: Duna: Parte Uno", "Duna parte 1". Para unirlas, en este orden:

1. Tabla de alias (scraper/alias.json): manda siempre. { "Título que se muestra": ["variante", ...] }
2. Marcas de reestreno / versión extendida: se detectan, se quitan del título y se guardan
   como etiqueta de la película ("reestreno", "version extendida").
3. Clave de comparación: sin tildes ni signos, números en cifras (uno/one/i → 1),
   sin palabras de relleno (parte, part, the...) y con un mini diccionario inglés → español
   editable en alias.json, sección "_palabras" (dune → duna, new → nuevo...).
4. Coincidencia aproximada SOLO si los números coinciden ("parte 1" nunca se une con "parte 3").
   Si se parecen bastante pero no tanto, la duración desempata (misma película = misma duración ±6 min).

Todo lo que no salió de la tabla de alias queda anotado en data/titulos_nuevos.json.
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

# Marcas que NO son parte del título. Se buscan en el título original (con mayúsculas y tildes).
_MARCAS = [
    (re.compile(r"\bre[\s\-]?estreno\b[\s:\-]*", re.I), "reestreno"),              # RE-ESTRENO DUNE 1
    (re.compile(r"^\s*re\s*[:\-]\s*", re.I), "reestreno"),                          # RE: Duna: Parte Uno
    (re.compile(r"[\s\-:]+re\.?\s*$", re.I), "reestreno"),                          # Duna Parte Uno RE
    (re.compile(r"\(\s*re\s*\)", re.I), "reestreno"),                               # Dune (RE)
    (re.compile(r"[\s\-:]*\bversi[oó]n\s+extendi\w*\.?\s*$", re.I), "version extendida"),
    (re.compile(r"[\s\-:]*\b(ext|extendida|extended(\s+cut)?)\.?\s*$", re.I), "version extendida"),
]

# Números en palabras / romanos → cifras (solo para comparar)
_NUMEROS = {"uno": "1", "one": "1", "dos": "2", "two": "2", "tres": "3", "three": "3", "cuatro": "4",
            "four": "4", "cinco": "5", "five": "5", "seis": "6", "six": "6", "ii": "2", "iii": "3", "iv": "4"}
# Palabras que no ayudan a distinguir (solo para comparar)
_RELLENO = {"parte", "part", "capitulo", "chapter", "vol", "volumen", "the", "el", "la", "los", "las"}


def clave(titulo: str) -> str:
    """Clave básica: minúsculas, sin tildes, sin signos ni paréntesis. Se usa para alias y slug."""
    t = unicodedata.normalize("NFKD", titulo or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\(.*?\)", " ", t)          # "(2D DOB -CR)"
    t = _RUIDO.sub(" ", t)
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def slug(titulo: str) -> str:
    return clave(titulo).replace(" ", "-")[:60] or "sin-titulo"


def separar_marcas(titulo: str) -> tuple[str, set[str]]:
    """'RE-ESTRENO DUNE 1' -> ('DUNE 1', {'reestreno'})"""
    t, marcas = (titulo or "").strip(), set()
    cambio = True
    while cambio:
        cambio = False
        for patron, marca in _MARCAS:
            nuevo = patron.sub(" ", t).strip(" -:")
            if nuevo != t and nuevo:
                t, cambio = re.sub(r"\s+", " ", nuevo), True
                marcas.add(marca)
    return t, marcas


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
        self.palabras = {clave(k): clave(v) for k, v in (datos.get("_palabras") or {}).items()
                         if not k.startswith("_")}
        self.alias: dict[str, str] = {}      # clave básica -> canónico
        self.alias_m: dict[str, str] = {}    # clave de comparación -> canónico
        for canonico, variantes in datos.items():
            if canonico.startswith("_"):
                continue
            for v in [canonico, *variantes]:
                self.alias[clave(v)] = canonico
                self.alias_m[self.comparable(v)] = canonico
        self.nuevos: dict[str, dict] = {}            # títulos que no salieron de la tabla -> aviso
        self.marcas: dict[str, set[str]] = {}        # canónico -> {"reestreno", ...}

    # ------------------------------------------------------------ claves
    def comparable(self, titulo: str) -> str:
        """'RE-ESTRENO DUNE 1' -> 'duna 1';  'SpiderMan New New Day RE' -> 'spiderman nuevo nuevo dia'"""
        k = clave(separar_marcas(titulo)[0])
        out = []
        for w in k.split():
            w = self.palabras.get(w, w)
            w = _NUMEROS.get(w, w)
            if w not in _RELLENO:
                out.append(w)
        return " ".join(out)

    @staticmethod
    def _numeros(k: str) -> list[str]:
        return re.findall(r"\d+", k)

    def _parecido(self, k: str, dur, candidatos: list[tuple[str, str, int | None]]):
        """Mejor candidato (canon, tipo) o None. candidatos = [(clave_comparable, canon, duracion)]"""
        if not k:
            return None
        sk, nk = k.replace(" ", ""), self._numeros(k)
        mejor, puntaje, tipo = None, 0.0, None
        for ck, canon, cdur in candidatos:
            if self._numeros(ck) != nk:          # "duna 1" nunca con "duna 3"
                continue
            r = difflib.SequenceMatcher(None, sk, ck.replace(" ", "")).ratio()
            corto, largo = sorted((k, ck), key=len)  # "hechizo" vs "hechizo bienvenidos a hexe"
            if len(corto) >= 6 and (largo.startswith(corto + " ") or largo.endswith(" " + corto)):
                r = max(r, 0.9)
            misma_dur = dur and cdur and abs(int(dur) - int(cdur)) <= 6
            if r >= 0.84:
                t = "aproximado"
            elif r >= 0.70 and misma_dur:
                t = "aproximado por duración"
            else:
                continue
            if r > puntaje:
                mejor, puntaje, tipo = canon, r, t
        return (mejor, tipo) if mejor else None

    # ------------------------------------------------------------ principal
    def resolver(self, crudos: list[tuple[str, str, int | None]]) -> dict[tuple[str, str], str]:
        """crudos = [(cadena, titulo_crudo, duracion)] -> {(cadena, crudo): titulo_canonico}"""
        res: dict[tuple[str, str], str] = {}
        vistos: list[tuple[str, str, int | None]] = []   # (comparable, canon, duracion) ya resueltos
        pendientes = []

        def anotar(cadena, t, canon, marcas, dur, tipo=None):
            res[(cadena, t)] = canon
            self.marcas.setdefault(canon, set()).update(marcas)
            vistos.append((self.comparable(t), canon, dur))
            if tipo:
                self.nuevos.setdefault(t, {"cadena": cadena, "titulo_crudo": t, "asignado_a": canon,
                                           "tipo": tipo, "marcas": sorted(marcas)})

        for cadena, t, dur in crudos:
            limpio, marcas = separar_marcas(t)
            canon = self.alias.get(clave(t)) or self.alias.get(clave(limpio)) or self.alias_m.get(self.comparable(t))
            if canon:
                anotar(cadena, t, canon, marcas, dur)
            else:
                pendientes.append((cadena, t, dur, limpio, marcas))

        # Sin alias: en orden de prioridad de cadena (la primera que aparece define el título)
        pendientes.sort(key=lambda x: PRIORIDAD.index(x[0]) if x[0] in PRIORIDAD else 99)
        for cadena, t, dur, limpio, marcas in pendientes:
            k = self.comparable(t)
            igual = next((c for ck, c, _ in vistos if ck == k), None)
            if igual:
                anotar(cadena, t, igual, marcas, dur, "igual sin marcas" if marcas else "igual")
                continue
            hallado = self._parecido(k, dur, vistos)
            if hallado:
                anotar(cadena, t, hallado[0], marcas, dur, hallado[1])
            else:
                anotar(cadena, t, bonito(re.sub(r"\s*\(.*?\)\s*$", "", limpio)), marcas, dur, "nuevo")
        return res
