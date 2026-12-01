# Phase 5 — QA & delivery

**Input:** `04_posts/*`, `02_facts.json`, `02_brand_analysis.md`
**Output:** `runs/<brand>/05_qa.md`, `deliverables/<brand>/`

## A. Automatic checks
Run:
```
.venv/bin/python tools/verify_facts.py <brand>
.venv/bin/python tools/check_post.py <brand> runs/<brand>/04_posts/post_*
```
Save the output of `check_post.py` to `runs/<brand>/05_check_output.txt`.
They flag: quotes that are not verbatim in the sources, numbers or prices not found in the referenced
facts, prices on images, forbidden phrases (cures, guarantees, superlatives the shop doesn't use),
missing source lines, shortened product warnings, caption length, hashtag count, and weekday/date mismatches.
Every flag must be fixed or explicitly justified in `05_qa.md`.

## B. Visual review (vision)
Look at every slide at full size and check:
- Logo and packshot are unmodified, sharp, not cropped and not covered by text.
- Text is readable at phone size: ≥ 28 px body, contrast OK, no orphans or overflow.
- Brand consistency: the palette from the brand kit, typography hierarchy, logo on every slide.
- Language: read every headline, slide and caption as a native-speaker editor of the post language
  would, and rewrite anything that sounds translated. Check specifically:
  - elliptical headlines ("Winter is here. The sun isn't."): in inflected languages the omitted verb
    must still agree in gender and number with its new subject
  - agreement of adjectives and participles with the noun they describe
  - noun phrases that only work in English when the post is in another language
  - anglicisms where the post language has a natural word (e.g. "swipe", "softgel", "bench")
  - promises in the future tense ("we will tell you", not "we tell you")
  - correct diacritics and one consistent form of address (formal or informal "you")
  - labels, kickers, chips and timeline steps that are bare technical nouns ("Ventilacija") and mean
    nothing to a follower on their own: rewrite them as short benefits
  - headlines that claim more than their fact ("no overheating" for "won't get too hot")
  If the brief names a human reviewer, ask them for a language check before delivery.
- The post achieves its goal: does the first slide stop the scroll, and is the CTA clear?

## C. Write `05_qa.md`
A table per post: check → pass/fix → note. Then list what may vary on a re-run and what must not.

## D. Package `deliverables/<brand>/`
```
deliverables/<brand>/
  post_1/ slide_01.png … caption.md   (+ reel.mp4, cover_4x5.png for reels)
  post_2/ …
  post_3/ …
  inputs_and_sources.md   (IG profile, all URLs, screenshot list, fetch dates)
```
