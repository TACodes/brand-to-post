# Brand template

Phase 1 of the recipe copies this folder to `brands/<brand>/`. You can also copy it yourself:

```bash
cp -r brands/_template brands/acme
```

Everything under `brands/` except this template is git-ignored, so your brand data stays local.

```
brands/<brand>/
  brand_kit.json        colours, fonts, logo paths, style options, and where each came from
  assets/
    logo_on_light.png   official logo for light backgrounds (rasterised from the site's SVG)
    logo_on_dark.png    official logo for dark backgrounds
    fonts/              .ttf files + their licence (OFL) files
  inputs/
    brief.json          optional: a prepared brief (phase 1 then only asks to confirm it)
    instagram/          10–15 screenshots of the brand's recent Instagram posts (taken by a human)
  products/<slug>/      written by tools/fetch_product.py: product.json, facts.md, img_N.jpg,
                        and cutout_N.png from tools/cutout.py
```

## Rules
- **Permission.** Only use logos, packshots and screenshots of a brand you work for or have
  permission from. Logos and product photos are trademarks or copyrighted material of their owners.
- **Never redraw.** Logos and packaging are used as-is: the logo from the official file, products
  only as cutouts of official packshots. No image model generates them.
- **Fonts.** Use the brand's font only if its licence allows it. Otherwise use the closest open
  (OFL) font, keep its licence file in `assets/fonts/`, and mark the choice as an ASSUMPTION in
  `brand_kit.json` → `sources.fonts`.
- **Colour names are roles.** `tools/render.py` uses the keys in `colors` as roles (`accent`, `ink`,
  `muted`, `light`, …). Keep every key from the template and fill in the brand's colours. You can add
  more names and use them as a slide's `bg`.
