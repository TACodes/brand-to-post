# AI recipe: Instagram brand → 3 finished posts

You are an agent (Claude Code or a similar agentic environment with file, shell, web and
image-reading tools) running a 5-phase content recipe for one brand.

**Start prompt.** Start any agent in the repo root and send this as the first message:

```
Read RECIPE.md and run the recipe for brand <brand>
```
For example, in Claude Code: `claude "Read RECIPE.md and run the recipe for brand acme"`. Codex CLI,
Gemini CLI or any other agent works the same way, as long as it can read and write files, run shell
commands, fetch web pages and view images.

`<brand>` is a folder name under `brands/` (lowercase, no spaces, e.g. `acme`). A brand you haven't
run before gets a new folder, created in phase 1 from `brands/_template/`.

## Ground rules (apply in every phase)
1. **Facts only from sources.** Product properties, numbers, prices and claims may come ONLY from
   `runs/<brand>/02_facts.json` (each fact has a source URL). If a fact is not there, do not use it.
   Never invent quotes from real people, testimonials, discounts or prices.
2. **Never redraw the product or logo.** Products appear only as cutouts of the official shop
   packshots (`tools/cutout.py`), the logo only from `brands/<brand>/assets/`. No image model may
   generate packaging, labels or logos.
3. **Verified vs. assumption.** In the analysis, mark every statement as VERIFIED (with link),
   ASSUMPTION or SOURCE UNAVAILABLE.
4. **Save after every phase.** Each phase writes its output into `runs/<brand>/`. Before you start a
   phase, check whether its output already exists. If it does, skip that phase unless the user asks
   you to redo it. This makes the recipe resumable after an interruption.
5. **Log time.** Append one line per step to `runs/<brand>/worklog.md` (`time | active/waiting | what`).
6. Post language = the brand's Instagram language (brief field `language`).

## Phases

| # | Phase | Input | What it does | Output (handed to next phase) |
|---|---|---|---|---|
| 1 | Brief & inputs | user answers, links, uploaded images | interactive briefing → structured brief | `01_brief.json` |
| 2 | Brand analysis & facts | brief, IG screenshots, shop pages | fetches product facts + packshots, analyses IG style | `02_brand_analysis.md`, `02_facts.json`, `brands/<brand>/brand_kit.json` |
| 3 | Content plan | analysis, facts | 3 post concepts (goal, format, concept, rationale) + **human approval** | `03_plan.json`, `03_plan_review.md` |
| 4 | Production | plan, facts, brand kit | slide specs + captions → rendered images | `04_posts/post_N/{spec.json,slide_XX.png,caption.md}` |
| 5 | QA & delivery | posts, facts, analysis | automatic checks + visual review, fixes, packaging | `05_qa.md`, `deliverables/<brand>/` |

Detailed instructions per phase: `prompts/01_brief.md` … `prompts/05_qa_delivery.md`. Read the
prompt for a phase right before running it.

## Tools (deterministic helpers, Python in `.venv`)
- `tools/fetch_product.py <brand_dir> <url | saved_page.html[=url]>...` – schema.org JSON-LD + page text → `product.json`, `facts.md`, official images; reports `[js]` for JavaScript-built shops, which then need a page saved from the browser
- `tools/cutout.py <img>...` – AI background removal (rembg IS-Net), product pixels untouched
- `tools/render.py <brand_dir> <post_dir>...` – JSON slide spec → 1080×1350 PNG slides (1080×1920 for reels)
- `tools/make_reel.py <post_dir>` – rendered 9:16 slides → MP4 reel (H.264, silent track)
- `tools/verify_facts.py <brand>` – checks every fact quote is verbatim in its source, stamps URL + fetch time
- `tools/check_post.py <brand> <post_dir>...` – fact/price/brand-rule checker for specs and captions
- `tools/contact_sheet.py <out.jpg> <imgs>...` – tiles images so you can review them in one look

Setup: see `README.md`.
