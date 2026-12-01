# Phase 2 — Brand analysis & fact base

**Input:** `01_brief.json`, Instagram screenshots, the brand's website/webshop.
**Output:** `runs/<brand>/02_facts.json`, `runs/<brand>/02_brand_analysis.md`, `brands/<brand>/brand_kit.json`

## A. Product facts (deterministic)
1. For every product URL in the brief:
   `.venv/bin/python tools/fetch_product.py brands/<brand> <url> ...`
   If it reports `[js]`, the shop builds its pages with JavaScript and the live HTML has no product data.
   Ask the user to open each such page in their browser, wait until it has fully loaded (open collapsed
   description/spec sections), save it with **Ctrl+S → "Web Page, complete"** into
   `brands/<brand>/inputs/pages/`, then run
   `.venv/bin/python tools/fetch_product.py brands/<brand> "brands/<brand>/inputs/pages/<file>.html=<url>"`.
   Don't transcribe facts from screenshots unless the user explicitly accepts that the facts can then no
   longer be verified word for word; if they do, say so in `02_brand_analysis.md` and `05_qa.md`.
2. Read each `brands/<brand>/products/<slug>/facts.md`. Extract the atomic facts you might use in a
   post into `02_facts.json`. Copy each fact as close to the source wording as possible:

```json
[{"id": "crea-dose", "product": "<slug>", "claim": "Daily serving 3–5 g",
  "quote": "<verbatim sentence from facts.md>", "source": "<product url>",
  "fetched": "<ISO time>", "type": "spec|benefit|price|regulatory|content"}]
```
   Rules: prices are `type: price` and are valid only on the fetch date. Copy health claims only
   if the shop states them, and keep their exact meaning; never strengthen them. Product warnings
   (e.g. "not intended for children") get an id ending in `-warning`; `check_post.py` then requires
   them in full in the caption. Run `.venv/bin/python tools/verify_facts.py <brand>` until it reports
   0 facts that are not verbatim.
3. Look at the packshots (`img_*.jpg`) and choose the cleanest one per product: plain background,
   no promo gifts or bundles in the frame. Cut it out:
   `.venv/bin/python tools/cutout.py brands/<brand>/products/<slug>/img_N.jpg`

## B. Visual identity → brand kit
1. Download the logo (SVG preferred) from the website header into `brands/<brand>/assets/`, and
   rasterise it to PNG in a dark and a light variant (cairosvg).
2. Get the brand colours from the website CSS/HTML (the most frequent hex values) and the
   packaging. Get the web font from the CSS. If the font is proprietary, pick the closest open
   (OFL) font and mark it as an ASSUMPTION.
3. Write or update `brands/<brand>/brand_kit.json` (colours, fonts, logo paths, handle, sources). Keep every
   colour key from `brands/_template/brand_kit.json`: the renderer uses them as roles (`accent` = the
   main brand colour, `ink` = text, `festive*` = seasonal palette, …).

## C. Instagram analysis (vision)
1. Make one contact sheet of all screenshots:
   `.venv/bin/python tools/contact_sheet.py runs/<brand>/ig_sheet.jpg brands/<brand>/inputs/instagram/* --cols 4 --cell 480`
   Then open individual screenshots wherever you need to read the caption text.
2. Write `02_brand_analysis.md` with these sections, and give each conclusion an evidence pointer
   (screenshot filename or URL) and a status tag **[VERIFIED] / [ASSUMPTION] / [SOURCE UNAVAILABLE]**:
   - Profile: handle, bio, follower/post counts (as seen on the screenshot date)
   - Audience
   - Tone of voice: formal/informal address (e.g. tu/vous, du/Sie), humour, emoji, CTA phrasing, hashtags
   - Recurring themes and content pillars, with the approximate share of each
   - Visual style: colours, typography on graphics, photo vs. graphic ratio, how products and
     people are shown, recurring layout devices
   - Formats used (single image / carousel / reel), and what seems to get the most engagement
   - Seasonal context: what is relevant in the next 2–4 weeks (from shop banners and the calendar)
   - Opportunities: what the brand does little of but would fit
   - Sources used + sources that were unavailable, and why
