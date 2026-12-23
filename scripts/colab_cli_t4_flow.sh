#!/usr/bin/env bash
# Colab CLI + T4 automation flow for the Mind2Web 2 official-track environment.
#
# Run from Linux/macOS/WSL (the Colab CLI does not support native Windows):
#   bash scripts/colab_cli_t4_flow.sh
#
# Environment:
#   COLAB_CLI_SESSION   Colab CLI session name (default: mw2-t4)
#   COLAB_CLI_GPU       GPU variant for a new session (default: T4)
#   COLAB_CLI_EVIDENCE  evidence directory (default: ledger/evidence/colab_cli_t4_latest)
#   COLAB_CLI_STOP=1    stop the session at the end (default: keep it)
#
# Requires an already authenticated google-colab-cli (`colab whoami` works).
# In WSL, where no OS keyring is available, install keyrings.alt into the tool
# venv and export PYTHON_KEYRING_BACKEND=keyrings.alt.file.PlaintextKeyring.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$HOME/.local/bin:$PATH"
SESSION="${COLAB_CLI_SESSION:-mw2-t4}"
GPU="${COLAB_CLI_GPU:-T4}"
EVIDENCE_DIR="${COLAB_CLI_EVIDENCE:-$ROOT/ledger/evidence/colab_cli_t4_latest}"
DRIVER="$ROOT/scripts/colab_cli_t4_driver.py"
BUNDLE="$(mktemp -t benchmark-colab-XXXXXX.bundle)"

if ! command -v colab >/dev/null 2>&1; then
  echo "colab CLI not found. Install it with: uv tool install google-colab-cli" >&2
  exit 2
fi

cleanup() { rm -f "$BUNDLE"; }
trap cleanup EXIT

if ! colab status -s "$SESSION" >/dev/null 2>&1; then
  echo "[flow] creating session '$SESSION' with GPU '$GPU'"
  colab new -s "$SESSION" --gpu "$GPU"
fi

STATUS="$(colab status -s "$SESSION")"
echo "$STATUS"
if [[ "$STATUS" != *"Hardware: $GPU"* ]]; then
  echo "[flow] warning: session '$SESSION' does not report Hardware: $GPU" >&2
fi

echo "[flow] bundling $(git -C "$ROOT" rev-parse --short HEAD)"
git -C "$ROOT" bundle create "$BUNDLE" main >/dev/null
colab upload -s "$SESSION" "$BUNDLE" /content/benchmark.bundle

ENV_ARGS=()
if [ -f "$ROOT/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  . "$ROOT/.env"
  set +a
fi
for name in HF_TOKEN OPENAI_API_KEY OPENAI_BASE_URL CORALBRICKS_MODEL MIND2WEB2_JUDGE_MODEL; do
  if [ -n "${!name:-}" ]; then
    ENV_ARGS+=(--env "$name=${!name}")
  fi
done

echo "[flow] running driver via colab exec"
colab exec -s "$SESSION" --timeout 1800 "${ENV_ARGS[@]}" -f "$DRIVER"

mkdir -p "$EVIDENCE_DIR"
colab download -s "$SESSION" /content/colab_t4_evidence.zip "$EVIDENCE_DIR/colab_t4_evidence.zip"
colab download -s "$SESSION" /content/benchmark-runs/colab_cli_t4_summary.json "$EVIDENCE_DIR/colab_t4_summary.json"

echo "[flow] evidence: $EVIDENCE_DIR/colab_t4_evidence.zip"
if [ "${COLAB_CLI_STOP:-0}" = "1" ]; then
  colab stop -s "$SESSION"
fi
