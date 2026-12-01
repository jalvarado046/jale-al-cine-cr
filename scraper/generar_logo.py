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
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 -14 268 232" role="img" aria-label="JAB Productions">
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


def main():
    ICONOS.mkdir(exist_ok=True)
    (ICONOS / "jab-logo.svg").write_text(svg(TINTA), encoding="utf-8")
    (ICONOS / "jab-logo-claro.svg").write_text(svg(PAPEL), encoding="utf-8")
    png(512, .10).save(ICONOS / "icon-512.png")
    png(192, .10).save(ICONOS / "icon-192.png")
    png(512, .20).save(ICONOS / "icon-maskable-512.png")   # zona segura de Android
    png(180, .12).save(ICONOS / "apple-touch-icon.png")
    png(32, .04, con_texto=False).save(ICONOS / "favicon-32.png")
    print("Logo e íconos generados en", ICONOS)


if __name__ == "__main__":
    main()
