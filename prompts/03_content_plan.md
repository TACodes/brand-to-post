# Phase 3 — Content plan (with human approval)

**Input:** `01_brief.json`, `02_brand_analysis.md`, `02_facts.json`
**Output:** `runs/<brand>/03_plan.json`, `runs/<brand>/03_plan_review.md`

## Steps
1. Propose exactly 3 posts. Together they should cover different goals, for example education
   (saves), engagement (comments) and product interest (clicks/purchase), unless the brief asks for
   something else. For each post define:

```json
{"post": 1, "goal": "saves|comments|reach|product interest|purchase",
 "format": "carousel|single image|story sequence|reel",
 "concept": "<one sentence>", "hook": "<first-slide headline>",
 "why_it_fits": "<2-3 sentences tied to findings in 02_brand_analysis.md>",
 "kpi": "<what success looks like, e.g. saves/reach ratio>",
 "product": "<slug>", "facts": ["<fact ids from 02_facts.json>"],
 "slides": [{"layout": "cover|info|stat|checklist|grid24|tree8|hero|cta", "purpose": "<what this slide does>"}],
 "caption_outline": "<hook line, body, CTA, hashtags>",
 "timing": "<when to post and why>"}
```
2. Self-check before you show the plan:
   - Every number or claim maps to a fact id.
   - The 3 concepts are different in goal and in product or topic.
   - The tone matches the analysis (for example, if the brand addresses followers informally, do the same).
   - The plan is relevant to the season or date. Check calendar facts yourself (e.g. the date a holiday
     season actually starts, the weekday of each posting date) and don't copy dates from the brief unchecked.
   - Every engagement mechanic is clear and makes sense: would a follower know exactly what to comment,
     and what they get back? ("Which window do you open first?" ✗, because everyone opens window 1 first.)
3. **Human checkpoint (required):** show the plan as a short table and ask the user to approve it
   or change it. Apply their changes.
4. Write `03_plan_review.md`: what the AI proposed, what the human changed and why, and the final
   decision. This file records the human edits, so the run does not depend on an unsaved
   conversation.
5. Save the final `03_plan.json`.
