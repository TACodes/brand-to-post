# Phase 4 — Production

**Input:** `03_plan.json`, `02_facts.json`, `02_brand_analysis.md`, `brands/<brand>/brand_kit.json`
**Output:** `runs/<brand>/04_posts/post_N/` → `spec.json`, `slide_XX.png`, `caption.md`

## Steps (per post)
1. Write `spec.json`. The renderer layouts and their fields are:

| layout | fields |
|---|---|
| cover | kicker, title, subtitle, product, swipe, bg |
| info | label, title, body, note, product, big, logo_big, timeline{steps[],active}, source, bg |
| stat | label, stat, stat_size, title, body, product, source, bg |
| checklist | title, items["head \| detail"], product, source, bg |
| grid24 | kicker, title, subtitle, highlight[n], footer, product, bg |
| tree8 | kicker, title, subtitle, items[8 short names], palette[], footer, bg |
| hero | kicker, title, subtitle, product, chips[], source, bg |
| cta | title, body, price, button, product, bg |

   Every layout needs `title`; `stat` also needs `stat`, `checklist` needs `items`, and `tree8` needs exactly
   8 `items`. Every slide may have `source` (footnote) and `bg`.
   `product` = `"<slug>/cutout_N"`. `bg` = a colour name from the brand kit. Optional on any slide with a
   product: `"halo": true` (light disc behind dark packs). `big` = an oversized background numeral,
   `logo_big` = the brand logo as the slide image, `stat_size` = font size of the stat (default 250).
   Post-level fields: `"size": "9:16"` +
   `"seconds_per_slide"` for reels, `"products": [slugs]` for products named in text but not shown,
   `"allow_prices": true` (see below). Copy rules:
   - Headlines ≤ 6 words, body ≤ 35 words per slide, one idea per slide.
   - Labels, kickers, chips and timeline steps must mean something to a follower on their own. Write a short
     benefit or plain phrase ("Naočale ispod vizira", "Ugodno i na suncu"), not a bare spec-sheet noun
     ("Ventilacija", "Veličina", "Material") that says nothing by itself.
   - Use `timeline` only for a real sequence (weeks, steps of a routine). Independent product features are
     not steps; show them as separate slides or a checklist.
   - A headline may not claim more than its fact. If the shop says "won't get too hot", don't write
     "no overheating"; shorten the fact's own words instead.
   - Reels (9:16) are read in 2–4 seconds per frame: use cover / stat / hero / cta layouts, ≤ 5 frames,
     one short statement per frame. Avoid checklist layouts in reels, because they look empty and small in 9:16.
   - Product warnings (facts whose id ends in `-warning` in `02_facts.json`) go into the caption **in full**,
     e.g. "Not intended for children. Pregnant and breastfeeding women should consult a doctor."
     Don't shorten them to "not for children": `check_post.py` fails the post if the warning is incomplete.
   - Write natively in the post language, never translated from English. Only shorten a headline
     where the result is still grammatically complete (see the language checklist in phase 5).
   - Add `"source": "Source: <short url>"` (with "Source" in the post language) on slides that state
     product facts or numbers.
   - **No prices on images by default.** Prices change (sales, stock) and an image can't be edited after
     posting. Add a price only if the brief asks for it (`"allow_prices": true` in spec.json); it must then
     match `02_facts.json`, and the caption must give the date the price applies to.
2. Render: `.venv/bin/python tools/render.py brands/<brand> runs/<brand>/04_posts/post_N`
   If the renderer reports that the brand font can't draw a character (e.g. "→" or an emoji), rewrite that
   text without it; the character would otherwise appear as an empty box.
   For a reel (`"size": "9:16"`) also run `.venv/bin/python tools/make_reel.py runs/<brand>/04_posts/post_N`.
   It writes `reel.mp4`, and the renderer adds `cover_4x5.png` for the profile grid.
3. Write `caption.md`:

The section headings stay in English (`check_post.py` reads the text between `## Caption` and
`## Alt text`); everything under them is in the post language.

```
# Post N — <format>
**Goal:** … · **Format:** … · **Why:** … · **When:** <weekday D. M. YYYY. hh:mm>

## Caption
<hook line>
<body with line breaks, brand tone, emoji as the analysis says>
<CTA>
<5–10 hashtags in the brand's style>

## Alt text
<one sentence per slide>

## Facts used
- <fact id> — <source url>
```
4. Make a contact sheet of the post's slides and look at it
   (`.venv/bin/python tools/contact_sheet.py runs/<brand>/04_posts/post_N/preview.jpg runs/<brand>/04_posts/post_N/slide_*.png`). Fix any text overflow, crowding,
   weak hierarchy or empty areas by editing `spec.json` and re-rendering. Keep the design
   tweaks in the spec, not in hand-edited images, so a re-run reproduces them.
