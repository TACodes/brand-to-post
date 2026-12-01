#!/usr/bin/env bash
# One-step setup: creates an isolated Python environment in .venv and installs all dependencies.
# Usage:  ./setup.sh            (Linux / macOS; on Windows use WSL)
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "Python 3 was not found. Install Python 3.11 or newer: https://www.python.org/downloads/"
  exit 1
fi
if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "Python 3.11+ is required, found: $("$PY" --version 2>&1)"
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  if "$PY" -m venv .venv >/dev/null 2>&1; then
    echo "[ok] created .venv ($("$PY" --version 2>&1))"
  else
    rm -rf .venv  # Debian/Ubuntu leave a half-created folder when python3-venv is missing
    if command -v uv >/dev/null 2>&1; then
      uv venv --python "$PY" .venv && echo "[ok] created .venv with uv"
    else
      echo "Python's 'venv' module is not installed. Fix it with ONE of these, then run ./setup.sh again:"
      echo "  Ubuntu/Debian (needs sudo):  sudo apt install python3-venv"
      echo "  Without sudo (installs uv):  curl -LsSf https://astral.sh/uv/install.sh | sh"
      exit 1
    fi
  fi
fi

echo "[..] installing dependencies (2-3 min the first time)"
if .venv/bin/python -m pip --version >/dev/null 2>&1; then
  .venv/bin/python -m pip install -q --upgrade pip
  .venv/bin/python -m pip install -q -r requirements.txt
else
  uv pip install --python .venv/bin/python -r requirements.txt
fi

.venv/bin/python -c "import PIL, bs4, httpx, rembg, imageio_ffmpeg" \
  && echo "[ok] dependencies installed"
.venv/bin/python -c "import cairosvg" 2>/dev/null \
  || echo "[warn] cairosvg needs the system Cairo library (only used to convert a NEW brand's SVG logo): sudo apt install libcairo2  /  brew install cairo"

echo
echo "Done. See it work offline first (fictional demo brand, ~1 min):"
echo "  .venv/bin/python examples/demo/make_demo.py && ./reproduce.sh demo"
echo
echo "Run the full recipe: start your agent in this folder and send:"
echo "  Read RECIPE.md and run the recipe for brand <brand>"
echo "e.g. with Claude Code:  claude \"Read RECIPE.md and run the recipe for brand <brand>\""
echo "Re-render a finished run without the agent:  ./reproduce.sh <brand>"
