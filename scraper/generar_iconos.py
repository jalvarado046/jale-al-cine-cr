"""Genera los íconos PNG de la PWA (requiere Pillow: pip install pillow).
    python -m scraper.generar_iconos
"""
from pathlib import Path

from PIL import Image, ImageDraw

TINTA, PAPEL = (21, 20, 18), (243, 239, 228)
DESTINO = Path(__file__).resolve().parent.parent / "icons"


def dibujar(tam: int, margen: float) -> Image.Image:
    S = tam * 4  # supermuestreo para bordes suaves
    im = Image.new("RGB", (S, S), TINTA)
    d = ImageDraw.Draw(im)
    # rayos de fondo tipo cartel
    import math
    cx = cy = S / 2
    for i in range(0, 360, 20):
        a1, a2 = math.radians(i), math.radians(i + 10)
        R = S
        d.polygon([(cx, cy), (cx + R * math.cos(a1), cy + R * math.sin(a1)), (cx + R * math.cos(a2), cy + R * math.sin(a2))], fill=(40, 38, 35))
    r = S * (0.5 - margen)
    g = S * 0.045
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=PAPEL, outline=PAPEL)
    d.ellipse([cx - r + g, cy - r + g, cx + r - g, cy + r - g], fill=PAPEL, outline=TINTA, width=int(g))
    # agujeros del rollo
    for ang, rr in [(-90, .66), (-152, .66), (-28, .66)]:
        a = math.radians(ang)
        hx, hy = cx + r * rr * math.cos(a), cy + r * rr * math.sin(a)
        hr = r * 0.13
        d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=TINTA)
    # ojos de pastel
    for ox in (-0.22, 0.22):
        ex, ey, rx, ry = cx + r * ox, cy - r * 0.02, r * 0.13, r * 0.2
        d.ellipse([ex - rx, ey - ry, ex + rx, ey + ry], fill=TINTA)
        d.polygon([(ex, ey), (ex + rx * 0.55, ey - ry * 0.75), (ex + rx * 0.85, ey - ry * 0.2)], fill=PAPEL)
    # sonrisa
    w = r * 0.38
    top = cy + r * 0.22
    d.chord([cx - w, top - r * 0.22, cx + w, top + r * 0.42], 0, 180, fill=TINTA)
    d.chord([cx - w * 0.45, top + r * 0.08, cx + w * 0.45, top + r * 0.36], 180, 360, fill=PAPEL)  # lengua
    for sx in (-1, 1):  # cachetes
        d.arc([cx + sx * w - r * 0.09, top - r * 0.08, cx + sx * w + r * 0.09, top + r * 0.1],
              90 if sx < 0 else -90, 270 if sx < 0 else 90, fill=TINTA, width=int(g * 0.8))
    return im.resize((tam, tam), Image.LANCZOS)


def main():
    DESTINO.mkdir(exist_ok=True)
    dibujar(192, 0.06).save(DESTINO / "icon-192.png")
    dibujar(512, 0.06).save(DESTINO / "icon-512.png")
    dibujar(512, 0.16).save(DESTINO / "icon-maskable-512.png")  # zona segura para Android
    dibujar(180, 0.08).save(DESTINO / "apple-touch-icon.png")
    dibujar(32, 0.02).save(DESTINO / "favicon-32.png")
    print("Íconos generados en", DESTINO)


if __name__ == "__main__":
    main()
