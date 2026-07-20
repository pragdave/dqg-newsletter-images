#!/usr/bin/env bash
# Sets up (or reuses) a local virtualenv and runs dqg-newsletter.
#
# Usage:
#   ./run.sh run /path/to/heic/photos
#   ./run.sh convert /path/to/heic/photos
#   ./run.sh select
#   ./run.sh layout
#   ./run.sh render
#
# --config defaults to config.yaml; pass --config path/to/other.yaml to override.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR=".venv"

if [ ! -d "$VENV_DIR" ]; then
    echo "==> Creating virtualenv at $VENV_DIR"
    python3 -m venv "$VENV_DIR"
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

echo "==> Installing dependencies"
pip install --quiet --upgrade pip
pip install --quiet -e .

exec dqg-newsletter "$@"
