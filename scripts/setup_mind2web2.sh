#!/usr/bin/env bash
set -euo pipefail

mkdir -p "$HOME/bench"
cd "$HOME/bench"
if [ ! -x "$HOME/.local/bin/uv" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$HOME/.local/bin:$PATH"

if [ ! -d Mind2Web-2/.git ]; then
  git clone https://github.com/OSU-NLP-Group/Mind2Web-2.git
fi
cd Mind2Web-2
git rev-parse HEAD
uv sync
uv run patchright install chromium
