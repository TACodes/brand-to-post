# Phase 1 — Brief & inputs

**Input:** the user (interactive), or an existing `brands/<brand>/inputs/brief.json` (non-interactive re-run).
**Output:** `runs/<brand>/01_brief.json`

## Steps
1. If `brands/<brand>/inputs/brief.json` exists, copy it to `runs/<brand>/01_brief.json` and show a
   5-line summary of it. Ask once whether anything should change. If nothing changes, the phase is done.
2. Otherwise, run a short interactive briefing. Use your question tool if you have one, with at most
   4 questions per round and 2 rounds:
   - Round 1: Instagram profile URL · official website/webshop URL · which products or categories to
     promote (accept product URLs) · target audience.
   - Round 2: goal of the posts (education / engagement / product launch / sales) · role models or
     inspiration accounts · anything that must or must not appear · language.
   Offer sensible defaults derived from the website so the user can just confirm.
3. If `brands/<brand>/` does not exist yet, copy `brands/_template/` to it. Then ask the user to put
   reference files into `brands/<brand>/inputs/`:
   - `instagram/` — 10–15 screenshots of recent posts (grid + individual posts with captions).
     **Required human step:** Instagram does not serve post data to logged-out scripts, so the user
     takes these screenshots in their own browser.
   - optional: own product photos, logo files, mood references.
4. Write `01_brief.json` using this schema:

```json
{
  "brand": "", "instagram_url": "", "website": "", "language": "en",
  "products": [{"name": "", "url": ""}],
  "audience": "", "goals": [""], "inspiration": [""],
  "must_include": [""], "must_avoid": [""],
  "inputs": {"instagram_screenshots": "brands/<brand>/inputs/instagram/", "other": []},
  "date": "YYYY-MM-DD", "notes": ""
}
```
`language` is an ISO 639-1 code (`en`, `hr`, `de`, …). It sets the post language and the word lists
`tools/check_post.py` uses (see `LANGUAGES` in that file; unknown languages fall back to `en`).
