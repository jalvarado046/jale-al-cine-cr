"""Logo JAB Productions: claqueta + letras "JAB" tipo esténcil + "PRODUCTIONS" pequeñito.

Genera, desde una sola geometría:
  icons/jab-logo.svg         negro sobre transparente (para usar en cualquier lado)
  icons/jab-logo-claro.svg   crema sobre transparente (encabezado de la app)
  icons/*.png                íconos de la PWA (logo crema sobre fondo negro)

    python -m scraper.generar_logo      (requiere Pillow: pip install pillow)
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

TINTA, PAPEL = "#151412", "#f3efe4"
ICONOS = Path(__file__).resolve().parent.parent / "icons"
W, H = 260, 214  # espacio de diseño

# ------------------------------------------------------------------ geometría


def arco(cx, cy, r, t0, t1, n=18):
    return [(cx + r * math.cos(math.radians(t0 + (t1 - t0) * i / n)),
             cy + r * math.sin(math.radians(t0 + (t1 - t0) * i / n))) for i in range(n + 1)]


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rotar(pts, ox, oy, grados):
    a = math.radians(grados)
    c, s = math.cos(a), math.sin(a)
    return [(ox + (x - ox) * c - (y - oy) * s, oy + (x - ox) * s + (y - oy) * c) for x, y in pts]


def franjas(x0, y0, x1, y1, paso=30, ancho=15, incl=12):
    """Rayas diagonales de claqueta dentro de un rectángulo."""
    out, x = [], x0 + 5
    while x + ancho + incl <= x1 - 4:
        out.append([(x, y1 - 3), (x + ancho, y1 - 3), (x + ancho + incl, y0 + 3), (x + incl, y0 + 3)])
        x += paso
    return out


ROT = -15          # apertura del brazo de la claqueta
PIVOTE = (1, 52)

BRAZO = rotar(rect(0, 26, 258, 50), *PIVOTE, ROT)
BRAZO_RAYAS = [rotar(p, *PIVOTE, ROT) for p in franjas(0, 26, 258, 50)]
BARRA = rect(0, 56, 260, 80)
BARRA_RAYAS = franjas(0, 56, 260, 80)

TOP, BASE = 88, 196
# J
J = [(48, TOP), (78, TOP), (78, 160), *arco(42, 160, 36, 0, 180), (6, 160), (6, 142), (36, 142),
     (36, 160), *arco(42, 160, 6, 180, 0), (48, 160)]
# A
A = [(91, BASE), (91, 122), *arco(125, 122, 34, 180, 270), *arco(135, 122, 34, 270, 360),
     (169, BASE), (139, BASE), (139, 166), (121, 166), (121, BASE)]
A_HUECO = rect(121, 118, 139, 144)
# B
B = [(182, TOP), (236, TOP), *arco(236, 112, 24, 270, 450), (229, 136), *arco(229, 166, 30, 270, 450), (182, BASE)]
B_HUECOS = [rect(212, 108, 233, 121), rect(212, 152, 235, 180)]

# cortes de esténcil (se "restan" de las letras)
CORTES = [rect(-2, 128, 262, 133), rect(-2, 172, 262, 175)]

TEXTO = "PRODUCTIONS"
TEXTO_Y = 211

# ------------------------------------------------------------------ SVG


def _d(*polis):
    return " ".join("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in p) + " Z" for p in polis)


def svg(color: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 -44 268 262" role="img" aria-label="JAB Productions">
  <defs><mask id="esténcil"><rect x="-10" y="-20" width="290" height="250" fill="#fff"/>
    <path d="{_d(*CORTES)}" fill="#000"/></mask></defs>
  <g fill="{color}" stroke="{color}" stroke-linejoin="round">
    <path d="{_d(BRAZO)}" fill="none" stroke-width="3"/>
    <path d="{_d(*BRAZO_RAYAS)}" stroke="none"/>
    <path d="{_d(BARRA)}" fill="none" stroke-width="3"/>
    <path d="{_d(*BARRA_RAYAS)}" stroke="none"/>
    <path d="{_d(J, A, A_HUECO, B, *B_HUECOS)}" fill-rule="evenodd" stroke="none" mask="url(#esténcil)"/>
  </g>
  <text x="130" y="{TEXTO_Y}" fill="{color}" text-anchor="middle" font-family="'Courier Prime','Courier New',monospace"
        font-weight="700" font-size="10.5" letter-spacing="9.2">{TEXTO}</text>
</svg>
"""

# ------------------------------------------------------------------ PNG


def png(tam: int, margen: float, con_texto: bool = True) -> Image.Image:
    S = tam * 4
    im = Image.new("RGB", (S, S), TINTA)
    d = ImageDraw.Draw(im)
    alto = H if con_texto else 198
    esc = S * (1 - 2 * margen) / max(W, alto)
    ox, oy = (S - W * esc) / 2, (S - alto * esc) / 2 + 6 * esc

    def t(p):
        return [(ox + x * esc, oy + y * esc) for x, y in p]

    lw = max(2, int(3 * esc))
    d.polygon(t(BRAZO), outline=PAPEL, width=lw)
    d.polygon(t(BARRA), outline=PAPEL, width=lw)
    for p in BRAZO_RAYAS + BARRA_RAYAS:
        d.polygon(t(p), fill=PAPEL)
    for p in (J, A, B):
        d.polygon(t(p), fill=PAPEL)
    for p in [A_HUECO, *B_HUECOS, *CORTES]:
        d.polygon(t(p), fill=TINTA)
    if con_texto:
        try:
            f = ImageFont.truetype("courbd.ttf", int(11 * esc))
        except OSError:
            f = ImageFont.load_default()
        paso = W * esc / len(TEXTO)
        for i, ch in enumerate(TEXTO):
            d.text((ox + paso * (i + .5), oy + TEXTO_Y * esc), ch, font=f, fill=PAPEL, anchor="ms")
    return im.resize((tam, tam), Image.LANCZOS)


# ------------------------------------------------------------------ ícono de la app: "JALE AL CINE"
# Misma estética que el logo JAB (claqueta + letras gruesas con cortes de esténcil), pero con el
# nombre de la app. Las letras salen de Arial Black y se estiran al ancho de la claqueta.

def _fuente(tam: int) -> ImageFont.FreeTypeFont:
    for f in ("ariblk.ttf", "Arial Black.ttf", "impact.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, tam)
        except OSError:
            continue
    return ImageFont.load_default()


def _linea(texto: str, ancho: int, alto: int) -> Image.Image:
    """Renderiza una línea en grande, la recorta y la ajusta exacto a ancho x alto (máscara L)."""
    f = _fuente(400)
    x0, y0, x1, y1 = f.getbbox(texto)
    m = Image.new("L", (x1 - x0 + 20, y1 - y0 + 20), 0)
    ImageDraw.Draw(m).text((10 - x0, 10 - y0), texto, font=f, fill=255)
    return m.crop(m.getbbox()).resize((max(1, int(ancho)), max(1, int(alto))), Image.LANCZOS)


# líneas: (texto, y_arriba, alto) en el espacio de diseño de 260 de ancho
APP_LINEAS = [("JALE AL", 88, 46), ("CINE", 142, 60)]
APP_CORTES = [rect(-2, 108, 262, 112), rect(-2, 166, 262, 170)]
APP_SUB = "COSTA RICA"


def png_app(tam: int, margen: float, con_texto: bool = True) -> Image.Image:
    S = tam * 4
    im = Image.new("RGB", (S, S), TINTA)
    alto = H if con_texto else 204
    esc = S * (1 - 2 * margen) / max(W, alto)
    ox, oy = (S - W * esc) / 2, (S - alto * esc) / 2 + 6 * esc
    _pintar_app(im, ox, oy, esc, TINTA, con_texto)
    return im.resize((tam, tam), Image.LANCZOS)


def logo_jale(ancho: int) -> Image.Image:
    """Logo "Jale al cine" en crema sobre fondo transparente (encabezado de la página)."""
    esc = ancho * 4 / W
    # el brazo abierto de la claqueta sube hasta y≈-40 en el espacio de diseño
    im = Image.new("RGBA", (int((W + 6) * esc), int((H + 46) * esc)), (0, 0, 0, 0))
    _pintar_app(im, 3 * esc, 42 * esc, esc, (0, 0, 0, 0), True)
    return im.resize((im.width // 4, im.height // 4), Image.LANCZOS)


def _pintar_app(im: Image.Image, ox: float, oy: float, esc: float, fondo, con_texto: bool):
    d = ImageDraw.Draw(im)

    def t(p):
        return [(ox + x * esc, oy + y * esc) for x, y in p]

    lw = max(2, int(3 * esc))
    d.polygon(t(BRAZO), outline=PAPEL, width=lw)
    d.polygon(t(BARRA), outline=PAPEL, width=lw)
    for p in BRAZO_RAYAS + BARRA_RAYAS:
        d.polygon(t(p), fill=PAPEL)
    for texto, y, h in APP_LINEAS:
        mascara = _linea(texto, W * esc, h * esc)
        im.paste(PAPEL, (int(ox), int(oy + y * esc)), mascara)
    for p in APP_CORTES:
        d.polygon(t(p), fill=fondo)
    if con_texto:
        try:
            f = ImageFont.truetype("courbd.ttf", int(11 * esc))
        except OSError:
            f = _fuente(int(10 * esc))
        paso = W * esc / len(APP_SUB)
        for i, ch in enumerate(APP_SUB):
            d.text((ox + paso * (i + .5), oy + TEXTO_Y * esc), ch, font=f, fill=PAPEL, anchor="ms")


def main():
    ICONOS.mkdir(exist_ok=True)
    # Logo de marca JAB (encabezado de la página)
    (ICONOS / "jab-logo.svg").write_text(svg(TINTA), encoding="utf-8")
    (ICONOS / "jab-logo-claro.svg").write_text(svg(PAPEL), encoding="utf-8")
    png(512, .10).save(ICONOS / "jab-logo-512.png")
    # Logo "Jale al cine" para el encabezado (doble resolución para pantallas retina)
    logo_jale(640).save(ICONOS / "jale-logo-claro.png", optimize=True)
    # Ícono de la app "Jale al cine" (pantalla de inicio, pestaña del navegador)
    png_app(512, .10).save(ICONOS / "icon-512.png")
    png_app(192, .10).save(ICONOS / "icon-192.png")
    png_app(512, .20).save(ICONOS / "icon-maskable-512.png")   # zona segura de Android
    png_app(180, .12).save(ICONOS / "apple-touch-icon.png")
    png_app(32, .03, con_texto=False).save(ICONOS / "favicon-32.png")
    print("Logo e íconos generados en", ICONOS)


if __name__ == "__main__":
    main()
