"""Utilidades compartidas por los scrapers: HTTP respetuoso, hora de Costa Rica y
detección de idioma / formato / sala especial."""
from __future__ import annotations

import datetime as dt
import logging
import re
import time

import requests

log = logging.getLogger("jale")

# Costa Rica no usa horario de verano: UTC-6 todo el año.
CR_TZ = dt.timezone(dt.timedelta(hours=-6), "America/Costa_Rica")

# Cuántos días hacia adelante guardamos (hoy incluido). Algunas cadenas publican
# preventas a varias semanas; subir este número aumenta las solicitudes a CCM y Cinépolis.
DIAS_ADELANTE = 7

# Pausa entre solicitudes al mismo sitio (segundos).
PAUSA = 0.8

USER_AGENT = (
    "Mozilla/5.0 (compatible; JaleAlCineCR/1.0; cartelera comunitaria, 2 consultas al dia)"
)


def ahora_cr() -> dt.datetime:
    return dt.datetime.now(CR_TZ)


def fechas_validas() -> list[str]:
    hoy = ahora_cr().date()
    return [(hoy + dt.timedelta(days=i)).isoformat() for i in range(DIAS_ADELANTE)]


class Cliente:
    """Sesión HTTP con pausa entre solicitudes, reintentos y contador."""

    def __init__(self, pausa: float = PAUSA, headers: dict | None = None):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "es-CR,es;q=0.9"})
        if headers:
            self.s.headers.update(headers)
        self.pausa = pausa
        self.solicitudes = 0
        self._ultima = 0.0

    def get(self, url: str, params: dict | None = None, intentos: int = 3) -> requests.Response:
        ultimo_error: Exception | None = None
        for intento in range(intentos):
            espera = self.pausa - (time.monotonic() - self._ultima)
            if espera > 0:
                time.sleep(espera)
            try:
                self.solicitudes += 1
                r = self.s.get(url, params=params, timeout=30)
                self._ultima = time.monotonic()
                if r.status_code >= 500 or r.status_code == 429:
                    raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
                r.raise_for_status()
                return r
            except requests.RequestException as e:  # noqa: PERF203
                self._ultima = time.monotonic()
                ultimo_error = e
                log.warning("  intento %d falló para %s: %s", intento + 1, url, e)
                time.sleep(2 * (intento + 1))
        raise RuntimeError(f"No se pudo obtener {url}: {ultimo_error}")

    def json(self, url: str, params: dict | None = None):
        r = self.get(url, params)
        return r.json() if r.content.strip() else None


# ---------------------------------------------------------------- formatos

# palabra clave (en mayúsculas, sin tildes) -> nombre de sala especial
_ESPECIALES = [
    (r"\bIMAX\b", "IMAX"),
    (r"\b4DX\b", "4DX"),
    (r"\bD-?BOX\b", "D-BOX"),
    (r"\bLASER\s?MAX\b", "LaserMax"),
    (r"\bMACRO\s?XE\b", "Macro XE"),
    (r"\bSCREEN\s?X\b", "ScreenX"),
    (r"\bVIP\b", "VIP"),
    (r"\bJUNIOR\b", "Junior"),
    (r"\bPREMIUM\b", "Premium"),
]

# Salas que el frontend agrupa como "premium" (VIP y Junior tienen filtro propio / ninguno)
PREMIUM = {"IMAX", "4DX", "D-BOX", "LaserMax", "Macro XE", "ScreenX", "Premium"}


def detectar_especial(*textos: str | None) -> str | None:
    t = " ".join(x for x in textos if x).upper()
    t = t.replace("VIP1", "VIP 1").replace("VIP2", "VIP 2")
    encontrados = []
    for patron, nombre in _ESPECIALES:
        if re.search(patron, t) and nombre not in encontrados:
            encontrados.append(nombre)
    return " ".join(encontrados) or None


def detectar_formato(*textos: str | None) -> str:
    t = " ".join(x for x in textos if x).upper()
    return "3D" if re.search(r"\b3D\b", t) else "2D"


def detectar_idioma(*textos: str | None) -> str | None:
    """dob = doblada, sub = subtitulada, esp = hablada en español (sin doblaje)."""
    t = " ".join(x for x in textos if x).upper()
    if re.search(r"\bSUB(TITULADA|TITLE|T)?\b", t):
        return "sub"
    if re.search(r"\bDOB(LADA)?\b", t):
        return "dob"
    if re.search(r"\bESP(AÑOL)?\b", t):
        return "esp"
    return None


def hhmm(valor: str) -> str:
    """'13:35:00' | '2026-11-29T13:35:00' -> '13:35'"""
    m = re.search(r"(\d{1,2}):(\d{2})", valor)
    if not m:
        raise ValueError(f"hora inválida: {valor!r}")
    return f"{int(m.group(1)):02d}:{m.group(2)}"
