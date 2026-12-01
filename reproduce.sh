#!/usr/bin/env bash
# Re-render a brand's posts from the saved phase outputs (no AI agent, no internet) and run all checks.
# Usage:  ./reproduce.sh <brand>      (run ./setup.sh first; needs runs/<brand>/04_posts/post_*/spec.json)
set -euo pipefail
cd "$(dirname "$0")"
if [ $# -ne 1 ]; then
  echo "Usage: ./reproduce.sh <brand>   (a folder under brands/ with a finished run in runs/<brand>/)"
  exit 2
fi
BRAND="$1"
PY=.venv/bin/python
[ -x "$PY" ] || { echo "Run ./setup.sh first."; exit 1; }
shopt -s nullglob
POSTS=(runs/"$BRAND"/04_posts/post_*/)
if [ ${#POSTS[@]} -eq 0 ]; then
  echo "No posts in runs/$BRAND/04_posts/. Run the recipe for '$BRAND' first (see README.md)."
  exit 1
fi

echo "== 1/4 facts: every quote must appear verbatim in the fetched shop pages"
"$PY" tools/verify_facts.py "$BRAND"
echo "== 2/4 render slides from runs/$BRAND/04_posts/*/spec.json"
"$PY" tools/render.py "brands/$BRAND" "${POSTS[@]}"
for d in "${POSTS[@]}"; do
  if grep -q '"9:16"' "$d/spec.json"; then
    echo "== 3/4 reel: $d"
    "$PY" tools/make_reel.py "$d"
  fi
done
echo "== 4/4 checks: numbers, prices, claims, sources, captions"
"$PY" tools/check_post.py "$BRAND" "${POSTS[@]}"
echo
echo "Done. Open runs/$BRAND/04_posts/post_N/slide_*.png and reel.mp4 (play it in a browser, e.g. Firefox)."
