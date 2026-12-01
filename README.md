# brand-to-post: from an Instagram brand to three finished posts

A repeatable, 5-phase **recipe for an AI coding agent** (Claude Code, Codex CLI, Gemini CLI, …). It
turns a brand's Instagram profile and webshop into three ready-to-post Instagram posts: carousels or
a reel, with captions, alt text and a QA report.

The agent does the judgement work: briefing, brand analysis, content plan, copywriting and visual
review. Small deterministic Python tools do everything that has to be exact:

- **Facts come only from the shop.** `fetch_product.py` saves each product page verbatim.
  `verify_facts.py` proves every quoted fact appears word for word in it, and `check_post.py`
  fails any number, price or claim it can't trace back to a source.
- **Packaging and logos are never generated.** Products appear only as cutouts of the official
  packshots (`cutout.py` adds an alpha mask and leaves the product pixels untouched). The logo comes
  only from the brand's own file. No image model draws labels or logos.
- **The visuals are reproducible.** Slides are typeset from a JSON spec (`render.py`), so the same
  spec always gives the same image.
- **People make the key decisions.** There are two required checkpoints: confirming the brief and
  approving the content plan.

![Example slides from the offline demo brand](docs/example.jpg)
*Slides from the offline demo: a fictional tea brand (made-up logo, drawn product, example.com
"shop"), rendered by `render.py`. Try it yourself below.*

## Requirements
- Linux or macOS (on Windows, use WSL)
- Python 3.11+
- An agent that can read/write files, run shell commands, fetch web pages and view images
- No API keys. The tools themselves never call an LLM.

## Setup
```bash
git clone https://github.com/TACodes/brand-to-post.git && cd brand-to-post
./setup.sh
```
`setup.sh` creates an isolated `.venv` with all dependencies; nothing is installed system-wide.
If it reports that `venv` is missing (common on Ubuntu/Debian), run `sudo apt install python3-venv`
or install [uv](https://docs.astral.sh/uv/), then run `./setup.sh` again. The first background
removal downloads the segmentation model once (about 180 MB).

## Try it in one minute (offline, no agent)
```bash
.venv/bin/python examples/demo/make_demo.py   # creates the fictional brand "Lumen Tea Co."
./reproduce.sh demo                           # verifies facts, renders 13 slides + a reel, runs all checks
```
The result is in `runs/demo/04_posts/post_1–3/` (`slide_*.png`, `caption.md`, `reel.mp4`).
Open `examples/demo/make_demo.py` to see the inputs an agent produces: the fact base, slide specs and captions.

## Run the recipe
Start your agent in the repo folder and send:
```
Read RECIPE.md and run the recipe for brand <brand>
```
For example, with Claude Code: `claude "Read RECIPE.md and run the recipe for brand acme"`.

For a new brand, the agent copies [`brands/_template/`](brands/_template/README.md) to
`brands/<brand>/` and runs an interactive briefing. It then asks you for 10–15 screenshots of the
brand's Instagram posts in `brands/<brand>/inputs/instagram/`, because Instagram doesn't serve
posts to logged-out scripts.

Each phase saves its output to `runs/<brand>/` and is skipped if that output already exists, so an
interrupted run resumes from the last finished phase. The final posts are written to
`deliverables/<brand>/`. Music for reels is added in the Instagram app when posting.

The recipe was developed and tested in Claude Code. Other agents work too, but the quality of the
copy (especially in languages other than English) and of the visual review may vary.

## Phases
| # | Phase | Instructions | Output (`runs/<brand>/`) |
|---|---|---|---|
| 1 | Brief & inputs | `prompts/01_brief.md` | `01_brief.json` |
| 2 | Brand analysis & facts | `prompts/02_brand_analysis.md` | `02_brand_analysis.md`, `02_facts.json`, `brands/<brand>/brand_kit.json` |
| 3 | Content plan + **human approval** | `prompts/03_content_plan.md` | `03_plan.json`, `03_plan_review.md` |
| 4 | Production | `prompts/04_production.md` | `04_posts/post_N/{spec.json, slide_XX.png, caption.md, reel.mp4}` |
| 5 | QA & delivery | `prompts/05_qa_delivery.md` | `05_qa.md`, `deliverables/<brand>/` |

## Tools
All tools run with `.venv/bin/python tools/<tool>.py`. Run a tool without arguments to see its usage.

| Tool | What it does |
|---|---|
| `fetch_product.py <brand_dir> <url \| saved.html[=url]>...` | Product page → `product.json`, `facts.md` (verbatim text, offers, tables) and official images. Reads schema.org JSON-LD, with a plain-HTML fallback. For shops built with JavaScript it reports `[js]`; save the page in the browser (Ctrl+S → "Web Page, complete") and pass the `.html` file instead. |
| `cutout.py <img>...` | Removes the background from packshots (rembg, IS-Net). Only adds an alpha mask. |
| `render.py <brand_dir> <post_dir>...` | `spec.json` → 1080×1350 slides (1080×1920 + 4:5 cover for reels). Layouts: cover, info, stat, checklist, grid24, tree8, hero, cta. Stops with an error if the brand font can't draw a character in the text. |
| `make_reel.py <post_dir>` | 9:16 slides → MP4 (H.264, 30 fps, slow push-in, crossfades, silent audio track). |
| `verify_facts.py <brand>` | Every quote in `02_facts.json` must appear verbatim in its source; stamps the source URL and fetch time. |
| `check_post.py <brand> <post_dir>...` | Numbers, prices (and fact-backed amounts like delivery thresholds), forbidden claims, source lines, product warnings, caption length, hashtags, weekday/date consistency. |
| `contact_sheet.py <out.jpg> <img>...` | Tiles many images into one sheet for a quick visual review. |

To re-render a finished run without the agent (and without internet) and re-run all checks:
```bash
./reproduce.sh <brand>
```

## Configuration
- `brands/<brand>/brand_kit.json`: colours, fonts, logo, style options, and the source of each decision.
  See [`brands/_template/`](brands/_template/README.md).
- `brands/<brand>/brand_kit.json` → `colors`: colour *roles* (`accent`, `ink`, `muted`, `light`, `festive`, …).
- `tools/check_post.py` → `LANGUAGES`: forbidden claim words and weekday names per post language
  (`en` and `hr` included). The brief's `language` selects the list.
- `tools/cutout.py` → `MODEL` (default `isnet-general-use`).
- `tools/render.py` → `FEED` / `REEL` sizes and safe zones.

## Project layout
```
RECIPE.md, AGENTS.md, CLAUDE.md   start prompt and rules for the agent
prompts/                          instructions per phase
tools/                            deterministic Python helpers
brands/_template/                 starting point for a new brand (other brands/* are git-ignored)
runs/, deliverables/              created per brand while running (git-ignored)
examples/demo/                    offline demo: fictional brand generator + its OFL font
docs/                             images for this README
tests/                            pytest suite with a synthetic brand (no network, no third-party assets)
setup.sh, reproduce.sh            environment setup; offline re-render + checks
```

## Development
```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/ruff check .
.venv/bin/python -m pytest
```
CI runs the same commands on every push to `main` and on every pull request.

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the ground rules and the most
common changes (language packs, layouts, shop parsers).

## Limitations
- **Agents:** developed and tested with Claude Code. Other agents can follow the recipe, but the copy
  (especially in languages other than English) and the visual review may be weaker.
- **Instagram input is manual:** Instagram doesn't serve posts to logged-out scripts, so a person
  takes the screenshots.
- **Layouts:** 8 built-in layouts with a bold, upper-case look. Other styles need new layout
  functions in `render.py`.
- **Language packs:** `check_post.py` ships forbidden-word and weekday lists for English and
  Croatian. Other languages fall back to English until you add an entry to `LANGUAGES`.
- **Shops:** `fetch_product.py` works best with pages that publish schema.org Product data. Others
  use a plain-HTML fallback, which may need a site-specific selector. Shops built with JavaScript (common
  for large retailers) need the user to save each product page from the browser.

## Brand material and trademarks
This repository contains no brand assets. When you run the recipe, it downloads logos, product
photos and page text from the brand's website, and you add screenshots of its Instagram. That
material belongs to the brand owner. Use the recipe only for brands you work for or have permission
from, and don't publish the generated posts on the brand's behalf without its approval. `brands/*`,
`runs/` and `deliverables/` are git-ignored so this material doesn't end up in your repository by
accident.

## License
[MIT](LICENSE). The demo and test font in `examples/demo/fonts/` (Inter) is licensed under the
[SIL Open Font License](examples/demo/fonts/OFL.txt).
