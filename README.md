# Jale al cine CR 🎞️

Todos los horarios de los cines de Costa Rica (Cinépolis, Cinemark, Nova, CCM y Cine Magaly) en una sola
web app para el celular. Se actualiza sola dos veces al día con GitHub Actions y se publica en
GitHub Pages. Es gratis: no usa ninguna IA ni servicio pago.

## Cómo funciona

```
 GitHub Action (~6:23 a. m. y ~12:23 p. m. hora CR; si GitHub la atrasa, corre un poco después)
   └─ python -m scraper.run
        ├─ scraper/nova.py       1 solicitud    (admin-ajax de WordPress → Vista)
        ├─ scraper/ccm.py        ~85 solicitudes (película → fechas → funciones)
        ├─ scraper/cinepolis.py  ~50 solicitudes (página de película + events-options por día)
        ├─ scraper/cinemark.py   4 solicitudes  (api.cinemarkca.com/api/vista/data/billboard)
        └─ scraper/magaly.py     ~5 solicitudes (loadShedule: tabla de 7 días + ficha de cada película)
             │  cada cadena guarda su último dato bueno en data/cadenas/<cadena>.json
             ▼
        data/cartelera.json  ← lo único que lee la app (index.html + app.js)
```

- **Si una cadena falla**, se conserva su último archivo bueno y la app muestra
  “datos anteriores” y la hora de cada cadena en el pie de página.
- **Títulos**: `scraper/alias.json` une los nombres de cada cadena (“HUNGER GAMES 6 AMANECER” =
  “Los juegos del hambre: Amanecer en la cosecha”). Lo que no está en la tabla se une por
  parecido y queda anotado en `data/titulos_nuevos.json` y como aviso en la Action.
- **Días**: se guardan hasta 7 días (`DIAS_ADELANTE` en `scraper/common.py`). Cada cadena
  publica lo suyo; la app marca con puntos cuántas cadenas tienen horarios cada día.

## Correrlo en tu compu

```powershell
pip install -r requirements.txt
python -m scraper.run                 # todas las cadenas (~3 min)
python -m scraper.run nova --muestra  # una sola, con muestra de datos
python -m http.server 8000            # abrí http://localhost:8000
```

## Agregar un alias

1. Abrí `data/titulos_nuevos.json` (o el resumen de la última Action).
2. En `scraper/alias.json` agregá la variante a la lista del título correcto:
   `"Duna: Parte tres": ["DUNE: PARTE TRES", "Duna Parte 3"]`
3. Guardá el cambio. La siguiente actualización ya lo usa.
