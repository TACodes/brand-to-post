# Contributing to brand-to-post

Thanks for helping! Bug reports, fixes, new layouts, language packs and prompt improvements are all welcome.

## Set up
```bash
git clone https://github.com/TACodes/brand-to-post.git && cd brand-to-post
./setup.sh
.venv/bin/python -m pip install -r requirements-dev.txt
```

## Before you open a pull request
```bash
.venv/bin/ruff check .
.venv/bin/python -m pytest
.venv/bin/python examples/demo/make_demo.py && ./reproduce.sh demo   # must end with 3× PASS
```
CI runs the lint and tests on every pull request.

## Ground rules
- **Never commit brand material.** No logos, packshots, product photos, scraped shop text or
  Instagram screenshots of real brands, not even in tests or issues. `brands/*`, `runs/` and
  `deliverables/` are git-ignored for this reason. Tests and examples use the fictional demo brand
  (`examples/demo/`) or data built in `tests/conftest.py`.
- **Keep the tools deterministic.** The same spec must always render the same image, and the tools
  must never call an LLM or an image model. Judgement belongs in the prompts, exact work in `tools/`.
- **Never generate packaging or logos.** Products are only ever cutouts of official packshots.
- **Add a test** for every new tool behaviour or bug fix (`tests/`, no network access).
- **Keep prompts and docs in English.** Posts themselves are written in the brand's language.

## Common contributions
- **A language pack:** add an entry to `LANGUAGES` in `tools/check_post.py` (forbidden claim words,
  weekday names) and a test in `tests/test_check_post.py`.
- **A layout:** add an `l_<name>` function to `tools/render.py`, register it in `LAYOUTS` and
  `DEFAULT_BG`, document its fields in `prompts/04_production.md`, and add it to `ALL_LAYOUTS` in
  `tests/test_render.py`.
- **A shop that doesn't parse:** extend `DESC_SELECTORS` / `GALLERY_SELECTORS` in
  `tools/fetch_product.py` and add an HTML snippet test in `tests/test_fetch_product.py`. Use a
  made-up snippet, not a copy of the real page.
- **Prompt changes:** describe in the pull request what went wrong in a real run and how the change
  fixes it.

## Reporting bugs
Use the issue templates. Include the command, the full error output and your OS and Python version.
If the bug involves a specific brand, describe it in words or reproduce it with the demo brand.
Please don't attach that brand's files.
